"""Draft one section: write, validate, check claims, regenerate (plan D5, D6; report rule 3).

    write ──► validate (+ format check) ──► claim check ──► unsupported? ──► rewrite (≤ 2)
                 │ fails twice                                   │ still unsupported
                 ▼                                               ▼
           stub with one gap                     gap claims become {{< gap >}};
                                                 conflicts stay for the reviewer (rule 9)

The claim checker is M5. It is passed in, so this file runs with a fake in tests.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
from typing import Protocol

from pydantic import BaseModel

from quorum_engine.drafting.types import (
    ClaimState,
    DraftClaim,
    Evidence,
    InputSlot,
    OutlineSection,
    Requirement,
    SectionDraft,
)
from quorum_engine.drafting.validate import validate
from quorum_engine.drafting.writer import heading_for, write_section
from quorum_engine.llm import LLM

MAX_REGENERATIONS = 2
STUB_GAP = "Section could not be drafted"
# Fixed text on purpose: quoting the unsupported sentence would keep an invented (or
# injected, rule 6) claim in the exported document.
CLAIM_GAP = "Company evidence is needed for a statement here"
_REGENERATE = {"gap", "conflict"}


class ClaimVerdict(BaseModel):
    state: ClaimState
    reason: str


class ClaimChecker(Protocol):
    def check(self, claims: list[DraftClaim], evidence: list[Evidence]) -> list[ClaimVerdict]:
        """One verdict per claim, in the same order."""
        ...


class CheckedClaim(BaseModel):
    sentence: str
    evidence_ids: list[str]
    state: ClaimState
    reason: str


@dataclass
class SectionResult:
    markdown: str
    claims: list[CheckedClaim] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    inputs: list[InputSlot] = field(default_factory=list)
    regenerations: int = 0
    stubbed: bool = False
    model_calls: int = 0


def draft_section(
    llm: LLM,
    checker: ClaimChecker,
    section: OutlineSection,
    requirements: list[Requirement],
    evidence: list[Evidence],
    *,
    extra_check: Callable[[SectionDraft], list[str]] | None = None,
) -> SectionResult:
    """`extra_check` is the M1 format check for this section (it needs Pandoc, so the
    caller supplies it)."""
    evidence_ids = {item.evidence_id for item in evidence}
    write = partial(write_section, llm, section, requirements, evidence)

    def problems_of(draft: SectionDraft) -> list[str]:
        problems = validate(draft, key=section.key, title=section.title, evidence_ids=evidence_ids)
        if not problems and extra_check is not None:
            problems = extra_check(draft)
        return problems

    draft = write()
    calls = 1
    problems = problems_of(draft)
    if problems:  # one retry with the problems listed, then give up on this section
        draft = write(feedback=problems, previous=draft)
        calls += 1
        if problems_of(draft):
            return _stub(section, calls)

    verdicts = checker.check(draft.claims, evidence)
    regenerations = 0
    while regenerations < MAX_REGENERATIONS and (feedback := _claim_feedback(draft, verdicts)):
        regenerations += 1
        rewrite = write(feedback=feedback, previous=draft)
        calls += 1
        if problems_of(rewrite):
            continue  # keep the last valid draft; its unsupported claims are dealt with below
        draft = rewrite
        verdicts = checker.check(draft.claims, evidence)

    result = _finish(draft, verdicts, regenerations, calls)
    # Gaps were put in after the last check: check the final text once more, so a bad
    # result is a stub here instead of failing the whole run at commit time.
    if extra_check is not None and extra_check(SectionDraft(markdown=result.markdown)):
        return _stub(section, calls)
    return result


def _claim_feedback(draft: SectionDraft, verdicts: list[ClaimVerdict]) -> list[str]:
    feedback = []
    for claim, verdict in zip(draft.claims, verdicts, strict=True):
        if verdict.state in _REGENERATE:
            feedback.append(
                f'The claim "{claim.sentence}" is not supported by the evidence '
                f"({verdict.state}: {verdict.reason}). Rewrite it using only the evidence, "
                "or replace it with a gap."
            )
    return feedback


def _finish(
    draft: SectionDraft, verdicts: list[ClaimVerdict], regenerations: int, calls: int
) -> SectionResult:
    """Claims still without evidence become gaps in the text. Conflicts and partial claims
    stay as they are, marked, for the reviewer to decide."""
    markdown = draft.markdown
    claims: list[CheckedClaim] = []
    gaps = list(draft.gaps)
    for claim, verdict in zip(draft.claims, verdicts, strict=True):
        if verdict.state == "gap":
            markdown = _replace_in_body(markdown, claim.sentence, f'{{{{< gap "{CLAIM_GAP}" >}}}}')
            gaps.append(CLAIM_GAP)
            continue
        claims.append(
            CheckedClaim(
                sentence=claim.sentence,
                evidence_ids=claim.evidence_ids,
                state=verdict.state,
                reason=verdict.reason,
            )
        )
    return SectionResult(
        markdown=markdown,
        claims=claims,
        gaps=gaps,
        inputs=draft.inputs,
        regenerations=regenerations,
        model_calls=calls,
    )


def _replace_in_body(markdown: str, sentence: str, replacement: str) -> str:
    """Replace the sentence below the heading; the validator made sure it appears there
    exactly once."""
    heading, _, body = markdown.partition("\n")
    return f"{heading}\n{body.replace(sentence, replacement, 1)}"


def _stub(section: OutlineSection, calls: int) -> SectionResult:
    markdown = f'{heading_for(section)}\n\n{{{{< gap "{STUB_GAP}" >}}}}\n'
    return SectionResult(markdown=markdown, gaps=[STUB_GAP], stubbed=True, model_calls=calls)
