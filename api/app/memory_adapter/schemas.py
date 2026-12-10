"""What Memory hands to Documentation: one `Evidence` shape for every caller (M4 plan, section 3).

The fields are a superset of the evidence entries in `claims/*.json` (contract.md §4.5:
`evidence_id`, `source_title`, `location`, `quote`), so a claim can copy them straight in.
Optional fields stay `None` when a Memory backend can't fill them (for example no bbox).
"""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

MAX_QUERY_CHARACTERS = 500


class Evidence(BaseModel):
    evidence_id: str  # stable id from the backend
    kind: Literal["document", "fact"]
    source_id: str
    source_title: str
    version_number: int | None  # None for a fact
    state: Literal["current", "superseded", "deleted"]
    location: str  # display text: "p. 4", or a heading path when there are no pages
    page: int | None = None
    bbox: list[float] | None = None  # [x0, y0, x1, y1] on `page`, when the backend supports it
    quote: str  # empty when deleted
    heading_path: list[str] = []
    doc_date: date | None = None
    approved_at: datetime | None = None
    # Rule 4: a value found only in a document is historical; a fact valid today is current.
    temporal: Literal["historical", "current"]
    valid_from: date | None = None  # facts only
    valid_to: date | None = None
    score: float | None = None  # search only


class EvidenceQuery(BaseModel):
    text: str = Field(min_length=1)
    top_k: int = Field(default=8, ge=1, le=20)
    source_ids: list[Annotated[str, Field(min_length=1, max_length=256)]] = Field(
        default_factory=list, max_length=100
    )
    include_superseded: bool = False
    kinds: list[Literal["document", "fact"]] = ["document", "fact"]

    @field_validator("text", mode="before")
    @classmethod
    def cut_long_text(cls, text: object) -> object:
        # A long question is cut, never rejected: the writer pastes whole requirements.
        if isinstance(text, str):
            return text[:MAX_QUERY_CHARACTERS]
        return text


class NewFact(BaseModel):
    statement: str = Field(min_length=1, max_length=1000)
    origin: Literal["document_version", "meeting_outcome", "manual"]
    origin_id: str | None
    valid_from: date
    valid_to: date | None = None


class Capabilities(BaseModel):
    page_images: bool
    bbox: bool
    facts: bool
