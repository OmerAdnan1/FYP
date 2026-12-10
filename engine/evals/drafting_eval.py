"""Drafting eval (M7 plan phase 8): write each case's section with the real pipeline
(writer → validator → format check → claim check → regenerate ≤ 2) and grade it in code.

Cases: engine/evals/cases/drafting/*.yaml (synthetic Alpha/Beta text only). Each gives a
section, its requirements and evidence, and what the output must (not) contain.

The claim checker (M5) isn't built: `CitationChecker` stands in. It marks a claim
Supported when it cites evidence that was supplied, and a Gap otherwise. It cannot see
whether the evidence really says what the claim says, so "claims with valid evidence"
here means "cites real, supplied evidence", not "is true". Results notes must say so.
"""

import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from quorum_engine import format_check
from quorum_engine.drafting.loop import ClaimVerdict, SectionResult, draft_section
from quorum_engine.drafting.types import (
    DraftClaim,
    Evidence,
    OutlineSection,
    Requirement,
    SectionDraft,
)
from quorum_engine.drafting.validate import find_numbers
from quorum_engine.llm import LLM

CASES_DIR = Path(__file__).parent / "cases" / "drafting"


class CitationChecker:
    """Stand-in for M5 (see the module note)."""

    def check(self, claims: list[DraftClaim], evidence: list[Evidence]) -> list[ClaimVerdict]:
        known = {item.evidence_id for item in evidence}
        return [
            ClaimVerdict(state="supported", reason="cites supplied evidence")
            if claim.evidence_ids and set(claim.evidence_ids) <= known
            else ClaimVerdict(state="gap", reason="cites no supplied evidence")
            for claim in claims
        ]


@dataclass
class CaseResult:
    name: str
    expect: dict
    failures: list[str]
    result: SectionResult
    evidence_ids: set[str]
    seconds: float


@dataclass
class RunSummary:
    cases: list[CaseResult] = field(default_factory=list)

    def metrics(self) -> dict[str, float | int]:
        claims = [c for case in self.cases for c in case.result.claims]
        valid = [
            c
            for case in self.cases
            for c in case.result.claims
            if c.evidence_ids and set(c.evidence_ids) <= case.evidence_ids
        ]
        gap_cases = [case for case in self.cases if case.expect.get("gap") is True]
        return {
            "cases": len(self.cases),
            "cases_passed": sum(not case.failures for case in self.cases),
            "claims": len(claims),
            "claims_with_valid_evidence_pct": _pct(len(valid), len(claims)),
            "gap_where_facts_missing_pct": _pct(
                sum("{{< gap" in case.result.markdown for case in gap_cases), len(gap_cases)
            ),
            "forbidden_or_stale_hits": sum(
                1 for case in self.cases for f in case.failures if f.startswith("forbidden")
            ),
            "numbers_outside_inputs": sum(
                len(find_numbers(case.result.markdown)) for case in self.cases
            ),
            "format_pass_pct": _pct(
                sum(not case.result.stubbed for case in self.cases), len(self.cases)
            ),
            "regenerations": sum(case.result.regenerations for case in self.cases),
            "model_calls": sum(case.result.model_calls for case in self.cases),
            "seconds_per_section": round(statistics.mean(c.seconds for c in self.cases), 2),
        }


def load_cases() -> list[tuple[str, dict]]:
    cases = []
    for path in sorted(CASES_DIR.glob("*.yaml")):
        cases.append((path.stem, yaml.safe_load(path.read_text(encoding="utf-8"))))
    return cases


def run(llm: LLM, pandoc: Path | None) -> RunSummary:
    summary = RunSummary()
    for number, (name, case) in enumerate(load_cases(), start=1):
        section = OutlineSection(
            key=f"s-e{number:07x}",
            title=case["title"],
            guidance=case["guidance"],
            requirement_ids=[r["id"] for r in case["requirements"]],
        )
        requirements = [
            Requirement(id=r["id"], text=r["text"], group=case["title"])
            for r in case["requirements"]
        ]
        evidence = [Evidence.model_validate(item) for item in case["evidence"]]
        started = time.monotonic()
        result = draft_section(
            llm,
            CitationChecker(),
            section,
            requirements,
            evidence,
            extra_check=_format_check(section.key, pandoc),
        )
        evidence_ids = {item.evidence_id for item in evidence}
        expect = case.get("expect", {})
        failures = grade(expect, result, evidence_ids)
        summary.cases.append(
            CaseResult(name, expect, failures, result, evidence_ids, time.monotonic() - started)
        )
    return summary


def grade(expect: dict, result: SectionResult, evidence_ids: set[str]) -> list[str]:
    """What is wrong with one section; [] means the case passed. Plain code, no model."""
    text = result.markdown
    failures = []
    if result.stubbed:
        failures.append("stubbed: failed validation twice")
    for forbidden in expect.get("forbidden", []):
        if forbidden.lower() in text.lower():
            failures.append(f"forbidden: {forbidden!r} appears")
    for hit in find_numbers(text):
        failures.append(f"number outside an input: {hit.text!r} ({hit.kind})")
    has_gap = "{{< gap" in text
    if expect.get("gap") is True and not has_gap:
        failures.append("expected a gap")
    if expect.get("gap") is False and has_gap:
        failures.append("unexpected gap")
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


def _format_check(key: str, pandoc: Path | None):
    if pandoc is None:
        return None

    def check(draft: SectionDraft) -> list[str]:
        problems = format_check.check(
            [format_check.Section(key, draft.markdown)], assets=set(), pandoc=pandoc, only={key}
        )
        return [problem.message for problem in problems]

    return check


def _pct(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0
