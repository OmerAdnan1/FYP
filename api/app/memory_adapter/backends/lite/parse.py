"""Turn a PDF into passages that keep their page, position and heading path.

Kept small on purpose: PyMuPDF's own text blocks, headings told apart by font size, and
passages cut at headings, page breaks and a word limit. Docling and OCR can replace
`read_blocks` later without changing what comes out (see the M4 plan, phase 3).
"""

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

MAX_WORDS = 220  # about 300 tokens: well inside bge's 512-token input


@dataclass
class Block:
    page: int  # 1-based
    text: str
    bbox: tuple[float, float, float, float]
    size: float  # largest font size in the block


@dataclass
class Passage:
    text: str
    page_start: int
    page_end: int
    bbox: list[float]
    heading_path: list[str] = field(default_factory=list)


def read_blocks(pdf_path: Path) -> list[Block]:
    blocks: list[Block] = []
    with pymupdf.open(pdf_path) as doc:
        for page_index, page in enumerate(doc):
            for raw in page.get_text("dict")["blocks"]:
                lines = raw.get("lines", [])
                spans = [span for line in lines for span in line["spans"]]
                text = " ".join(
                    " ".join(span["text"] for span in line["spans"]).strip() for line in lines
                ).strip()
                if not text or not spans:
                    continue
                size = max(span["size"] for span in spans)
                # NFKC turns PDF ligatures such as "ﬁ" into plain letters, so search finds them.
                text = " ".join(unicodedata.normalize("NFKC", text).split())
                blocks.append(Block(page_index + 1, text, raw["bbox"], size))
    return blocks


def heading_levels(blocks: list[Block]) -> dict[float, int]:
    """Font sizes bigger than body text, largest first: {size: level}. Level 0 is the title."""
    if not blocks:
        return {}
    sizes = [round(block.size, 1) for block in blocks]
    body = max(set(sizes), key=sizes.count)  # the most common size is body text
    bigger = sorted({size for size in sizes if size > body * 1.1}, reverse=True)
    return {size: level for level, size in enumerate(bigger)}


def to_passages(blocks: list[Block]) -> list[Passage]:
    levels = heading_levels(blocks)
    headings: list[str] = []
    passages: list[Passage] = []
    current: Passage | None = None

    for block in blocks:
        level = levels.get(round(block.size, 1))
        if level is not None:
            headings = headings[:level] + [block.text]
            current = None  # a heading always starts a new passage
            continue
        words = len(block.text.split())
        if (
            current is None
            or block.page != current.page_end
            or len(current.text.split()) + words > MAX_WORDS
        ):
            current = Passage(block.text, block.page, block.page, list(block.bbox), list(headings))
            passages.append(current)
            continue
        current.text = f"{current.text}\n{block.text}"
        current.bbox = _union(current.bbox, block.bbox)
    return passages


def parse_pdf(pdf_path: Path) -> list[Passage]:
    return to_passages(read_blocks(pdf_path))


def _union(a: list[float], b: tuple[float, float, float, float]) -> list[float]:
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
