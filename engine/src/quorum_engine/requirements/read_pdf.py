"""Read a PDF RFP into lines with font size, weight, colour and position (plan step 1).

Table rows become one line each with their cells and the table's column names, so a
compliance-matrix row keeps its header (plan step 2). Hidden text (white or tiny) is kept
as separate lines marked `hidden`; the injection scan removes and counts them (rule 6).
A scanned PDF has no text layer: with a vision model its pages are read as pictures (#46).
"""

import pymupdf

from quorum_engine.llm import VisionLLM
from quorum_engine.requirements import ocr
from quorum_engine.requirements.document import MAX_BYTES, MAX_PAGES, Line, RfpUnreadable

OCR_DPI = 150  # sharp enough to read 9 pt text, small enough to send
HIDDEN_MAX_SIZE = 4.0  # points: smaller text is not meant to be read
_NEAR_WHITE = 0xF0  # every colour channel at or above this is invisible on white paper
_BOLD_FLAG = 1 << 4


def read_pdf(data: bytes, vision: VisionLLM | None = None) -> list[Line]:
    """A scanned PDF (no text layer) is read page by page by `vision`, when one is given;
    those lines are marked `ocr`."""
    if len(data) > MAX_BYTES:
        raise RfpUnreadable("rfp_too_large")
    try:
        pdf = pymupdf.open(stream=data, filetype="pdf")
    except (pymupdf.FileDataError, RuntimeError, ValueError) as error:
        raise RfpUnreadable("rfp_not_pdf") from error
    with pdf:
        if pdf.page_count > MAX_PAGES:
            raise RfpUnreadable("rfp_too_large")
        lines: list[Line] = []
        for page in pdf:
            lines += _page_lines(page, page.number + 1)
        if not _has_text(lines) and vision is not None:
            lines = _ocr_lines(pdf, vision)
    if not _has_text(lines):
        raise RfpUnreadable("rfp_no_text_layer")
    return lines


def _has_text(lines: list[Line]) -> bool:
    return any(line.text.strip() for line in lines)


def _ocr_lines(pdf: pymupdf.Document, vision: VisionLLM) -> list[Line]:
    """One model call per page picture. No bbox: the model gives text, not positions."""
    lines = []
    for page in pdf:
        png = page.get_pixmap(dpi=OCR_DPI).tobytes("png")
        page_number = page.number + 1
        for text in ocr.read_page(png, page_number, vision):
            lines.append(Line(text=text, page=page_number, ocr=True))
    return lines


def _page_lines(page: pymupdf.Page, page_number: int) -> list[Line]:
    tables = page.find_tables().tables
    table_boxes = [pymupdf.Rect(table.bbox) for table in tables]
    found: list[Line] = []
    for block in page.get_text("dict")["blocks"]:
        for raw in block.get("lines", []):
            box = pymupdf.Rect(raw["bbox"])
            if any(table_box.intersects(box) for table_box in table_boxes):
                continue  # read below, row by row
            found += _split_hidden(raw["spans"], page_number, tuple(raw["bbox"]))
    found += _table_lines(tables, page_number)
    # Reading order: top to bottom, then left to right.
    found.sort(key=lambda line: (line.bbox[1], line.bbox[0]) if line.bbox else (0, 0))
    return found


def _split_hidden(spans: list[dict], page_number: int, bbox: tuple) -> list[Line]:
    """One line for the visible text and one for any hidden text in it."""
    visible = [span for span in spans if not _is_hidden(span)]
    hidden = [span for span in spans if _is_hidden(span)]
    lines = []
    for group, is_hidden in ((visible, False), (hidden, True)):
        text = "".join(span["text"] for span in group).strip()
        if not text:
            continue
        lines.append(
            Line(
                text=text,
                page=page_number,
                bbox=bbox,
                size=max(span["size"] for span in group),
                bold=all(span["flags"] & _BOLD_FLAG for span in group if span["text"].strip()),
                hidden=is_hidden,
            )
        )
    return lines


def _is_hidden(span: dict) -> bool:
    if not span["text"].strip():
        return False
    color = span["color"]
    red, green, blue = (color >> 16) & 0xFF, (color >> 8) & 0xFF, color & 0xFF
    near_white = min(red, green, blue) >= _NEAR_WHITE
    return near_white or span["size"] < HIDDEN_MAX_SIZE


def _table_lines(tables: list, page_number: int) -> list[Line]:
    lines = []
    for table in tables:
        rows = [[_cell(cell) for cell in row] for row in table.extract()]
        if not rows:
            continue
        header = [_cell(name) for name in table.header.names]
        body = rows if table.header.external else rows[1:]
        row_boxes = [row.bbox for row in table.rows]
        offset = 0 if table.header.external else 1
        for number, cells in enumerate(body):
            if not any(cells):
                continue
            box = row_boxes[number + offset] if number + offset < len(row_boxes) else table.bbox
            if (
                lines
                and header
                and header[0].casefold() in {"ref", "reference", "id"}
                and not cells[0]
                and len(cells) == len(lines[-1].table_row or [])
                and lines[-1].table_header == header
                and number > 0
            ):
                previous = lines[-1]
                previous.table_row = [
                    " ".join(filter(None, pair))
                    for pair in zip(previous.table_row, cells, strict=True)
                ]
                previous.text = " | ".join(filter(None, previous.table_row))
                previous.bbox = tuple(pymupdf.Rect(previous.bbox) | pymupdf.Rect(box))
                continue
            lines.append(
                Line(
                    text=" | ".join(cell for cell in cells if cell),
                    page=page_number,
                    bbox=tuple(box),
                    table_row=cells,
                    table_header=header,
                )
            )
    return lines


def _cell(value: object) -> str:
    return " ".join(str(value or "").split())
