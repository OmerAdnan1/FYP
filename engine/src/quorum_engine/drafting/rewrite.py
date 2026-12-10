"""Rewrite a passage or a whole section as the author asks (M10 Suggestions, plan phase 1).

    request ──► write the new text ──► validate it as a section of its own
                                        + format check of the whole new section
                                    ──► claim check ──► regenerate (≤ 2) ──► gaps

It reuses the M7 loop and validator, so a suggestion meets the same rules as a generated
section (report rules 3 and 4). The new text is checked on its own, inside a stand-in
heading: the rest of the section is the author's and is not this rewrite's business.

Nothing here writes to the document. The result is a proposal; only the author accepts it
(rule 9).
"""

import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache

from pydantic import BaseModel

from quorum_engine.drafting.loop import CheckedClaim, ClaimChecker, write_and_check
from quorum_engine.drafting.splice import SpliceError, body_of, splice
from quorum_engine.drafting.types import DraftClaim, Evidence, InputSlot, SectionDraft
from quorum_engine.drafting.validate import find_numbers, validate
from quorum_engine.drafting.writer import (
    evidence_block,
    feedback_block,
    load_prompt,
    prompt_hash,
    with_evidence_ids,
)
from quorum_engine.llm import LLM

_PROMPTS = ("rewrite_system.md", "rewrite.md")
_STAND_IN_TITLE = "Rewrite"
_INPUT = re.compile(r"\{\{<\s*input\s+([a-z][a-z0-9_]{0,63})\s*>\}\}")
_WHOLE_SECTION = "(the text to rewrite is the whole section)"
# A link or picture target: "](target". Evidence or document text could ask for a link to
# somewhere else (rule 6), so a rewrite keeps only links the author already had.
_LINK_TARGET = re.compile(r"\]\(([^)\s]*)")


class RewriteDraft(BaseModel):
    """What the model returns for a rewrite (structured output)."""

    text: str
    claims: list[DraftClaim] = []
    gaps: list[str] = []
    inputs: list[InputSlot] = []


@dataclass
class RewriteResult:
    failed: bool
    section: str | None = None  # the whole section with the new text in place
    proposed: str | None = None  # the new text that replaces the original
    claims: list[CheckedClaim] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    regenerations: int = 0
    model_calls: int = 0


@cache
def rewrite_prompt_version() -> str:
    return prompt_hash(*_PROMPTS)


def rewrite_text(
    llm: LLM,
    checker: ClaimChecker,
    *,
    key: str,
    section: str,
    original: str,
    instruction: str,
    evidence: list[Evidence],
    extra_check: Callable[[SectionDraft], list[str]] | None = None,
) -> RewriteResult:
    """Propose new text for `original`, which must appear exactly once in the body of
    `section` (the section file as it is now). `extra_check` is the M1 format check; it
    sees the whole new section."""
    try:
        splice(section, original, original)
    except SpliceError:
        return RewriteResult(failed=True)

    stand_in = f"## {_STAND_IN_TITLE} {{#sec-{key.removeprefix('s-')}}}"
    evidence_ids = {item.evidence_id for item in evidence}
    allowed_numbers = {hit.text for hit in find_numbers(original)}
    known_inputs = set(_INPUT.findall(original))
    known_links = set(_LINK_TARGET.findall(original))
    context = _WHOLE_SECTION if original.strip() == body_of(section) else section
    lead = original[: len(original) - len(original.lstrip())]
    trail = original[len(original.rstrip()) :]

    def new_section(draft: SectionDraft) -> str:
        return splice(section, original, lead + body_of(draft.markdown) + trail)

    def write(feedback: list[str] | None, previous: SectionDraft | None) -> SectionDraft:
        shown = SectionDraft(markdown=body_of(previous.markdown)) if previous else None
        answer = _ask(llm, instruction, original, context, evidence, feedback, shown)
        declared = {slot.key for slot in answer.inputs}
        inputs = answer.inputs + [
            InputSlot(key=name, label=name) for name in sorted(known_inputs - declared)
        ]
        return SectionDraft(
            markdown=f"{stand_in}\n\n{answer.text.strip()}\n",
            claims=answer.claims,
            gaps=answer.gaps,
            inputs=inputs,
        )

    def problems_of(draft: SectionDraft) -> list[str]:
        problems = validate(
            draft,
            key=key,
            title=_STAND_IN_TITLE,
            evidence_ids=evidence_ids,
            allowed_numbers=allowed_numbers,
        )
        for target in sorted(set(_LINK_TARGET.findall(draft.markdown)) - known_links):
            problems.append(f'Do not add links: "{target[:80]}" is not in the text to rewrite.')
        if not problems and extra_check is not None:
            problems = extra_check(SectionDraft(markdown=new_section(draft)))
        return problems

    result = write_and_check(write, problems_of, checker, evidence)
    if result.stubbed:
        return RewriteResult(failed=True, model_calls=result.model_calls)

    final = SectionDraft(markdown=result.markdown)
    full = new_section(final)
    # Gaps were put in after the last check, so the format check runs once more.
    if extra_check is not None and extra_check(SectionDraft(markdown=full)):
        return RewriteResult(failed=True, model_calls=result.model_calls)
    return RewriteResult(
        failed=False,
        section=full,
        proposed=lead + body_of(final.markdown) + trail,
        claims=result.claims,
        gaps=result.gaps,
        regenerations=result.regenerations,
        model_calls=result.model_calls,
    )


def _ask(
    llm: LLM,
    instruction: str,
    original: str,
    context: str,
    evidence: list[Evidence],
    feedback: list[str] | None,
    previous: SectionDraft | None,
) -> RewriteDraft:
    """One model call. Labels E1..En are turned back into evidence ids."""
    labels = {f"E{number}": item.evidence_id for number, item in enumerate(evidence, start=1)}
    tag = secrets.token_hex(6)
    user = load_prompt("rewrite.md").format(
        instruction=instruction,
        tag=tag,
        original=original,
        context=context,
        evidence=evidence_block(evidence),
        feedback=feedback_block(feedback, previous, tag),
    )
    answer = llm.complete_json(load_prompt("rewrite_system.md"), user, RewriteDraft)
    mapped = with_evidence_ids(SectionDraft(markdown="", claims=answer.claims), labels)
    return answer.model_copy(update={"claims": mapped.claims})
