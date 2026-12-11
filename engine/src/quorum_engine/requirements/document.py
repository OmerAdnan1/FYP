"""The RFP as plain values: lines read from the file, then blocks and sections (M6 plan
steps 1-2). Readers (PDF, DOCX) produce `Line`s; `segment.py` turns them into sections.
"""

from dataclasses import dataclass, field

MAX_PAGES = 500  # report limit
MAX_BYTES = 50 * 1024 * 1024  # 50 MB, report limit


class RfpUnreadable(Exception):
    """The file can't be read as an RFP. `code` becomes the Job's error code."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class Line:
    """One visual line of text. `page` is None for a DOCX (no pages)."""

    text: str
    page: int | None
    bbox: tuple[float, float, float, float] | None = None
    size: float = 0.0  # font size in points; 0 when unknown (DOCX)
    bold: bool = False
    hidden: bool = False  # white or tiny text a reader would not see
    heading_level: int = 0  # set by readers that know it (DOCX styles); 0 = unknown
    table_row: list[str] | None = None  # the cells, when the line is a table row
    table_header: list[str] | None = None  # the table's column names
    ocr: bool = False  # read from a page picture by the model (scanned PDF)


@dataclass
class Block:
    """A paragraph, list item, table row or heading."""

    index: int
    text: str
    page: int | None
    clause: str  # the nearest clause number at or above this block, "" if none
    heading_path: list[str]
    is_heading: bool = False
    bbox: tuple[float, float, float, float] | None = None
    table_header: list[str] | None = None
    table_row: list[str] | None = None
    lead_in: str = ""  # "The supplier shall provide:" carried down to list items


@dataclass
class Section:
    """The blocks under one heading: the unit the model reads."""

    id: str  # "S1", "S2", ... in document order
    clause: str
    heading: str
    heading_path: list[str]
    page: int | None
    blocks: list[Block] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(block.text for block in self.blocks)


def location(page: int | None, heading_path: list[str], index: int) -> str:
    """Display text for a place in the RFP: "p. 4", or the heading path for a DOCX."""
    if page is not None:
        return f"p. {page}"
    path = " > ".join(heading_path[-2:]) or "Document"
    return f"{path}, para {index + 1}"
