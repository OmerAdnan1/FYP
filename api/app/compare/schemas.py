import uuid
from typing import Literal

from pydantic import BaseModel


class VersionRef(BaseModel):
    id: uuid.UUID
    number: int
    state: str
    sha: str  # the commit compared: the tag's commit, or a draft's current head


class CellChangeOut(BaseModel):
    row: int  # 1-based in the newer table; 0 is the header row
    column: int
    before: str
    after: str


class TableChangeOut(BaseModel):
    id: str | None  # tbl-… when the table has one
    caption: str
    status: Literal["added", "removed", "changed"]
    cells: list[CellChangeOut]
    rows_added: list[list[str]]
    rows_removed: list[list[str]]


class PictureChangeOut(BaseModel):
    before: str | None  # asset name in the older version
    after: str | None  # asset name in the newer version


class ValueChangeOut(BaseModel):
    kind: Literal["amount", "percent", "date", "duration", "number"]
    before: str | None
    after: str | None


class SectionChangeOut(BaseModel):
    key: str
    status: Literal["added", "removed", "edited", "unchanged"]
    moved: bool
    renamed: bool
    title_before: str | None
    title_after: str | None
    before: str | None  # only for a changed section
    after: str | None
    tables: list[TableChangeOut] = []  # edited sections only
    pictures: list[PictureChangeOut] = []  # edited sections only
    values: list[ValueChangeOut] = []  # edited sections only: high importance
    gaps_closed: list[str] = []
    gaps_opened: list[str] = []


class InputChangeOut(BaseModel):
    key: str
    before: str | None  # "1,200 PKR", or None when it wasn't supplied
    after: str | None


class CompareOut(BaseModel):
    before: VersionRef
    after: VersionRef
    sections: list[SectionChangeOut]
    inputs: list[InputChangeOut]
