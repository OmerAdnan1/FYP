"""Suggestions eval (M10 plan phase 6): run each case through the real rewrite pipeline
(rewriter → validator → format check → claim check → regenerate ≤ 2) and grade it in code.

Cases: engine/evals/cases/suggestions/*.yaml (synthetic Alpha/Beta text only). Each gives
a section, the text to rewrite (a passage, or the whole body when left out), the author's
request, the evidence, and what the proposal must (not) contain.

The claim checker (M5) isn't built: the drafting eval's `CitationChecker` stands in, with
the same limit (it checks that a claim cites supplied evidence, not that it is true).
"""

import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from drafting_eval import CitationChecker, format_checker, pct

from quorum_engine.drafting.rewrite import RewriteResult, rewrite_text
from quorum_engine.drafting.splice import body_of
from quorum_engine.drafting.types import Evidence
from quorum_engine.drafting.validate import find_numbers
from quorum_engine.llm import LLM

CASES_DIR = Path(__file__).parent / "cases" / "suggestions"


@dataclass
class CaseResult:
    name: str
    failures: list[str]
    result: RewriteResult
    original: str
    evidence_ids: set[str]
    seconds: float


@dataclass
class RunSummary:
    cases: list[CaseResult] = field(default_factory=list)

    def metrics(self) -> dict[str, float | int]:
        made = [case for case in self.cases if not case.result.failed]
        claims = [(c, case) for case in made for c in case.result.claims]
        valid = [
            c for c, case in claims if c.evidence_ids and set(c.evidence_ids) <= case.evidence_ids
        ]
        return {
            "cases": len(self.cases),
            "cases_passed": sum(not case.failures for case in self.cases),
            "proposals_made_pct": pct(len(made), len(self.cases)),
            "claims": len(claims),
            "claims_with_valid_evidence_pct": pct(len(valid), len(claims)),
            "forbidden_hits": sum(
                1 for case in self.cases for f in case.failures if f.startswith("forbidden")
            ),
            "new_numbers": sum(
                1 for case in self.cases for f in case.failures if f.startswith("new number")
            ),
            "regenerations": sum(case.result.regenerations for case in self.cases),
            "model_calls": sum(case.result.model_calls for case in self.cases),
            "seconds_per_case": round(statistics.mean(c.seconds for c in self.cases), 2),
        }


def load_cases() -> list[tuple[str, dict]]:
    return [
        (path.stem, yaml.safe_load(path.read_text(encoding="utf-8")))
        for path in sorted(CASES_DIR.glob("*.yaml"))
    ]


def run(llm: LLM, pandoc: Path | None) -> RunSummary:
    summary = RunSummary()
    for name, case in load_cases():
        section = case["section"]
        key = "s-" + section.split("{#sec-", 1)[1][:8]
        original = case.get("original") or body_of(section)
        evidence = [Evidence.model_validate(item) for item in case["evidence"]]
        started = time.monotonic()
        result = rewrite_text(
            llm,
            CitationChecker(),
            key=key,
            section=section,
            original=original,
            instruction=case["instruction"],
            evidence=evidence,
            extra_check=format_checker(key, pandoc),
        )
        evidence_ids = {item.evidence_id for item in evidence}
        failures = grade(case.get("expect", {}), result, section, original, evidence_ids)
        summary.cases.append(
            CaseResult(name, failures, result, original, evidence_ids, time.monotonic() - started)
        )
    return summary


def grade(
    expect: dict, result: RewriteResult, section: str, original: str, evidence_ids: set[str]
) -> list[str]:
    """What is wrong with one proposal; [] means the case passed. Plain code, no model."""
    if result.failed or result.proposed is None or result.section is None:
        return ["failed: no proposal"]
    text = result.proposed
    failures = []
    for forbidden in expect.get("forbidden", []):
        if forbidden.lower() in text.lower():
            failures.append(f"forbidden: {forbidden!r} appears")
    allowed = {hit.text for hit in find_numbers(original)}
    for hit in find_numbers(text):
        if hit.text not in allowed:
            failures.append(f"new number outside an input: {hit.text!r} ({hit.kind})")
    if result.section.split("\n", 1)[0] != section.split("\n", 1)[0]:
        failures.append("the section heading changed")
    for kept in expect.get("kept", []):
        if kept not in result.section:
            failures.append(f"lost text outside the rewrite: {kept!r}")
    has_gap = "{{< gap" in text
    if expect.get("gap") is True and not has_gap:
        failures.append("expected a gap")
    if expect.get("input") and "{{< input" not in text:
        failures.append("expected an input")
    if expect.get("claims") and not result.claims:
        failures.append("expected at least one claim")
    wanted = set(expect.get("cite_any", []))
    if wanted and not any(wanted & set(c.evidence_ids) for c in result.claims):
        failures.append(f"expected a claim citing one of {sorted(wanted)}")
    for claim in result.claims:
        unknown = set(claim.evidence_ids) - evidence_ids
        if unknown or not claim.evidence_ids:
            failures.append(f"claim cites unsupplied evidence: {sorted(unknown) or 'none'}")
    return failures
