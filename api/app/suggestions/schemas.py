"""What the web app sends and sees for suggestions (M10)."""

import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.jobs.schemas import JobOut
from app.versions.schemas import SectionKey, Sha

MAX_INSTRUCTION_CHARS = 1_000
MAX_PASSAGE_CHARS = 4_000


class PassageIn(BaseModel):
    """The selected text, copied from the section's saved source (`SectionOut.source`). It
    must appear there exactly once, below the heading."""

    text: Annotated[str, StringConstraints(min_length=1, max_length=MAX_PASSAGE_CHARS)]


class TargetIn(BaseModel):
    """A passage of a section, or (no passage) the whole section."""

    section_key: SectionKey
    passage: PassageIn | None = None


class SuggestIn(BaseModel):
    instruction: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_INSTRUCTION_CHARS),
    ]
    head_sha: Sha  # the head the author saw when choosing the targets
    # A hard bound for parsing; the setting `suggestion_max_sections` is the real limit.
    targets: Annotated[list[TargetIn], Field(min_length=1, max_length=100)]


class SuggestOut(BaseModel):
    job: JobOut
    request_id: uuid.UUID


class SuggestionOut(BaseModel):
    id: uuid.UUID
    request_id: uuid.UUID
    section_key: str
    scope: str  # passage or section
    instruction: str
    original: str
    proposed: str | None
    claims: list[dict]
    state: str  # pending, ready, failed, stale, accepted, rejected
    failure_code: str | None


class AcceptOut(BaseModel):
    suggestion: SuggestionOut
    head_sha: str
