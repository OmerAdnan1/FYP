"""Types Memory returns. Proposed shape from the M4 plan: they move to `contracts/`
once the team approves the contract PR, and only additive changes are expected.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel


class Evidence(BaseModel):
    """One passage of an organization's approved knowledge, with enough to cite it."""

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
