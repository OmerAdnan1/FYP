"""Segment RFP lines while keeping their exact wording for source verification."""

import re
from statistics import median

from quorum_engine.requirements.document import Block, Line, Section

_LIST_ITEM = re.compile(r"^(?:[-*•]|\(?[a-zivx]+\)|\d+[.)])\s+", re.IGNORECASE)
_CLAUSE = re.compile(r"^(?:(?:section|clause)\s+)?([A-Z]\.\d+|\d+(?:\.\d+)*)(?=[.):\s]|$)", re.I)


def segment(lines: list[Line]) -> list[Section]:
    sections: list[Section] = []
    lead_in = ""
    clause = ""
    sizes = [line.size for line in lines if line.size and not line.bold]
    body_size = median(sizes) if sizes else 0
    for index, line in enumerate(lines):
        text = line.text.strip()
        if not text:
            continue
        number = _CLAUSE.match(text)
        heading = bool(
            line.heading_level
            or (body_size and line.size > body_size * 1.1)
            or (line.bold and number)
        )
        if heading or number:
            clause = number[1] if number else ""
        if heading or not sections:
            path = [text] if heading else []
            sections.append(
                Section(f"S{len(sections) + 1}", clause, text if heading else "", path, line.page)
            )
        section = sections[-1]
        item = _LIST_ITEM.match(text)
        if not item:
            lead_in = ""
        previous = section.blocks[-1] if section.blocks else None
        if (
            previous
            and not (heading or number or item or line.table_row)
            and previous.page == line.page
            and not previous.is_heading
            and not _LIST_ITEM.match(previous.text)
            and not previous.text.rstrip().endswith((".", ":", ";", "!", "?"))
        ):
            previous.text += " " + text
            if previous.bbox and line.bbox:
                x0, y0, x1, y1 = previous.bbox
                a, b, c, d = line.bbox
                previous.bbox = min(x0, a), min(y0, b), max(x1, c), max(y1, d)
        else:
            section.blocks.append(
                Block(
                    index,
                    line.text,
                    line.page,
                    clause,
                    section.heading_path,
                    is_heading=heading,
                    bbox=line.bbox,
                    lead_in=lead_in,
                )
            )
        if text.endswith(":"):
            lead_in = text
    return sections
