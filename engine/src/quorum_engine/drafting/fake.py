"""A fake model for `USE_FAKES=true`: no network, the same answer for the same section.

It reads the writer's own prompt (section.md) for the heading and the evidence labels, and
answers with one claim citing E1, or a gap when there is no evidence. It answers the M10
rewrite prompt the same way. Its text holds no
numbers, so it always passes the validator. Prompts carry a random data-block tag, so
answers can't be keyed by a hash of the prompt (plan section 6, changed 2026-12-10).
"""

import re

from pydantic import BaseModel

from quorum_engine.drafting.rewrite import RewriteDraft
from quorum_engine.drafting.types import DraftClaim, SectionDraft
from quorum_engine.requirements import fake_structure
from quorum_engine.requirements.consolidate import ConflictAnswer
from quorum_engine.requirements.coverage import NetAnswer
from quorum_engine.requirements.extract import Candidates
from quorum_engine.requirements.fake import (
    fake_candidates,
    fake_conflicts,
    fake_net,
    fake_split,
    fake_triage,
)
from quorum_engine.requirements.grouping import GroupAnswer, fake_groups
from quorum_engine.requirements.ocr import OcrPage
from quorum_engine.requirements.split import SplitAnswer
from quorum_engine.requirements.structure import DetailsAnswer, OutlineAnswer
from quorum_engine.requirements.triage import Triage

_HEADING = re.compile(r"^Heading \(copy it exactly as the first line\): (.+)$", re.MULTILINE)
_FIRST_EVIDENCE = re.compile(r"^\[E1\] ", re.MULTILINE)

SENTENCE = "We meet this need as set out in our company evidence."
NO_EVIDENCE_GAP = "Company evidence for this section was not found"
OCR_PAGE = [
    "4 Scope of services",
    "4.1 The supplier must provide a service desk.",
    "4.2 Bidders shall describe how new staff are onboarded.",
]


class FakeLLM:
    def complete_json[T: BaseModel](self, system: str, user: str, schema: type[T]) -> T:
        if schema is Candidates:
            return schema.model_validate(fake_candidates(user).model_dump())
        if schema is GroupAnswer:
            return schema.model_validate(fake_groups(user).model_dump())
        if schema is DetailsAnswer:
            return schema.model_validate(fake_structure.details(user).model_dump())
        if schema is OutlineAnswer:
            return schema.model_validate(fake_structure.outline(user).model_dump())
        if schema is Triage:
            return schema.model_validate(fake_triage(user).model_dump())
        if schema is NetAnswer:
            return schema.model_validate(fake_net(user).model_dump())
        if schema is SplitAnswer:
            return schema.model_validate(fake_split(user).model_dump())
        if schema is ConflictAnswer:
            return schema.model_validate(fake_conflicts(user).model_dump())
        if schema is RewriteDraft:
            return schema.model_validate(_rewrite(user).model_dump())
        if schema is not SectionDraft:
            raise NotImplementedError(f"FakeLLM has no answer for {schema.__name__}")
        heading = _HEADING.search(user)
        if heading is None:
            raise NotImplementedError("FakeLLM only answers the section prompt")

        if _FIRST_EVIDENCE.search(user):
            draft = SectionDraft(
                markdown=f"{heading.group(1)}\n\n{SENTENCE}\n",
                claims=[DraftClaim(sentence=SENTENCE, evidence_ids=["E1"])],
            )
        else:
            draft = SectionDraft(
                markdown=f'{heading.group(1)}\n\n{{{{< gap "{NO_EVIDENCE_GAP}" >}}}}\n',
                gaps=[NO_EVIDENCE_GAP],
            )
        return schema.model_validate(draft.model_dump())

    def complete_json_with_images[T: BaseModel](
        self, system: str, user: str, images: list[bytes], schema: type[T]
    ) -> T:
        """Every scanned page "reads" as the same synthetic page (tests only, no real OCR)."""
        if schema is not OcrPage:
            raise NotImplementedError(f"FakeLLM has no picture answer for {schema.__name__}")
        return schema.model_validate({"lines": OCR_PAGE})


def _rewrite(user: str) -> RewriteDraft:
    if _FIRST_EVIDENCE.search(user):
        return RewriteDraft(
            text=SENTENCE, claims=[DraftClaim(sentence=SENTENCE, evidence_ids=["E1"])]
        )
    return RewriteDraft(text=f'{{{{< gap "{NO_EVIDENCE_GAP}" >}}}}', gaps=[NO_EVIDENCE_GAP])
