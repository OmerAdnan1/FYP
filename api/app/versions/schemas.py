"""Request and response shapes for documents and versions."""

import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

Sha = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
SectionKey = Annotated[str, StringConstraints(pattern=r"^s-[0-9a-f]{8}$")]
# One line, no surrounding spaces: it becomes a Markdown heading.
SectionTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\r\n]+$"),
]

MAX_SECTION_CHARS = 200_000


class CreateDocumentIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    document_type: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]

    @field_validator("title")
    @classmethod
    def no_shortcodes(cls, title: str) -> str:
        # Quarto expands shortcodes in the front matter too ({{< env SECRET >}}).
        if re.search(r"\{\{[<%]", title):
            raise ValueError("a title can't contain a shortcode")
        return title


class InputIn(BaseModel):
    """A current value a person supplies for `{{< input key >}}` (rule 4)."""

    value: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    unit: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    source_note: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
    ]
    expected_head: Sha


class SaveSectionIn(BaseModel):
    content: Annotated[str, Field(max_length=MAX_SECTION_CHARS)]
    expected_head: Sha


class OrderItem(BaseModel):
    """An existing section (`key`) or a new one (`title`)."""

    key: SectionKey | None = None
    title: SectionTitle | None = None

    @model_validator(mode="after")
    def exactly_one(self) -> "OrderItem":
        if (self.key is None) == (self.title is None):
            raise ValueError("give either key or title")
        return self


class OrderIn(BaseModel):
    expected_head: Sha
    sections: Annotated[list[OrderItem], Field(min_length=1, max_length=100)]


class SubmitIn(BaseModel):
    expected_head: Sha


class DecisionIn(BaseModel):
    decision: Literal["approve", "return"]


class SectionOut(BaseModel):
    key: str
    title: str
    source: str


class VersionOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    title: str
    document_type: str
    template_ref: str
    number: int
    state: str
    head_sha: str | None
    commit_sha: str | None
    tag: str | None
    based_on_id: uuid.UUID | None
    author_id: uuid.UUID
    sections: list[SectionOut]
    inputs: dict
    assets: list[str]


class AssetOut(BaseModel):
    name: str  # img-<hash>.<ext>
    markdown: str  # what to put in a section to show it
    version: VersionOut


class VersionSummary(BaseModel):
    id: uuid.UUID
    number: int
    state: str


class DocumentOut(BaseModel):
    id: uuid.UUID
    title: str
    document_type: str
    template_ref: str
    versions: list[VersionSummary]


class CommitOut(BaseModel):
    sha: str
    message: str
    author_id: str
    author_name: str
    committed_at: datetime
