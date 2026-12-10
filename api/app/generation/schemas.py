"""What the web app sees of a Generate run."""

import uuid

from pydantic import BaseModel


class CoverageRow(BaseModel):
    requirement_id: str
    state: str  # supported, partial, conflict, gap, missing_input, not_applicable
    section_key: str | None


class CoverageOut(BaseModel):
    version_id: uuid.UUID
    head_sha: str | None
    counts: dict[str, int]
    requirements: list[CoverageRow]
