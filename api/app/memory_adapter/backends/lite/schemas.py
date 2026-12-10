"""Internal Qdrant passage and filter types used by the offline indexer."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class PassageHit(BaseModel):
    """One passage of an organization's approved knowledge, with enough to cite it."""

    org_id: UUID
    passage_id: str
    kind: Literal["document", "fact"] = "document"
    source_id: str  # stable per logical source, e.g. "delivery-policy"
    source_title: str
    version_number: int | None
    version_state: Literal["ready", "superseded"]
    page_start: int | None  # 1-based
    page_end: int | None
    bbox: list[float] | None  # [x0, y0, x1, y1] on page_start, in PDF points
    quote: str
    heading_path: list[str]
    doc_date: date | None
    # Report §4.1.3: a value found only in a document is historical, never current.
    temporal: Literal["historical", "current"] = "historical"
    score: float | None = None
    deleted: bool = False


class Filters(BaseModel):
    source_ids: list[str] = []
    include_superseded: bool = False
