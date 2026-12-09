import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.versions.schemas import SectionKey


class CommentIn(BaseModel):
    section_key: SectionKey
    start: Annotated[int, Field(ge=0)]  # UTF-16 code units, as the browser counts
    end: Annotated[int, Field(ge=1)]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class CommentOut(BaseModel):
    id: uuid.UUID
    version_id: uuid.UUID
    section_key: str
    start: int
    end: int
    quote: str  # the commented words, read from the version's commit
    text: str
    author_id: uuid.UUID
    author_name: str
    created_at: datetime
    resolved: bool


class LastReviewedOut(BaseModel):
    """The version of this document the user last approved or returned, if any."""

    version_id: uuid.UUID | None
    number: int | None
