"""Segment RFP lines while keeping their exact wording for source verification."""

import re
from collections import Counter, defaultdict
from statistics import median

from quorum_engine.requirements.document import Block, Line, Section

_LIST_ITEM = re.compile(r"^(?:[-*•]|\(?[a-zivx]+\)|\d+[.)])\s+", re.IGNORECASE)
# "4.2", "B.1", and a lettered sub-clause written on to it like "4.1(a)".
_CLAUSE = re.compile(
    r"^(?:(?:section|clause)\s+)?([A-Z]\.\d+|\d+(?:\.\d+)*)(\([a-z0-9]{1,4}\))?(?=[.):\s]|$)", re.I
)
# "1. Executive summary": an item of a numbered list, not a new clause "1".
_NUMBERED_ITEM = re.compile(r"^\d+[.)]\s")


def _page_furniture(lines: list[Line]) -> set[int]:
    pages = defaultdict(list)
    for index, line in enumerate(lines):
        if line.page is not None and line.text.strip():
            pages[line.page].append(index)
    if len(pages) < 2:
        return set()
    counts = Counter()
    ends = set()
    for indices in pages.values():
        edge = {indices[0], indices[-1]}
        counts.update({lines[i].text.strip() for i in edge})
        ends.update(edge)
    return {i for i in ends if counts[lines[i].text.strip()] / len(pages) >= 0.6}


def segment(lines: list[Line]) -> list[Section]:
    furniture = _page_furniture(lines)
    contents = False
    sections: list[Section] = []
    lead_in = ""
    clause = ""
    sizes = [line.size for line in lines if line.size and not line.bold]
    body_size = median(sizes) if sizes else 0
    for index, line in enumerate(lines):
        text = line.text.strip()
        if not text or index in furniture:
            continue
        number = _CLAUSE.match(text)
        if number and _NUMBERED_ITEM.match(text) and clause and not line.heading_level:
            number = None  # inside a clause, "1." numbers a list item
        heading = bool(
            line.heading_level
            or (body_size and line.size > body_size * 1.1)
            or (line.bold and number)
        )
        if heading:
            contents = text.casefold() in {"contents", "table of contents"}
        if contents:
            continue
        if heading or number:
            clause = number[1] + (number[2] or "") if number else ""
        if heading or not sections:
            path = [text] if heading else []
            sections.append(
                Section(f"S{len(sections) + 1}", clause, text if heading else "", path, line.page)
            )
        section = sections[-1]
        item = _LIST_ITEM.match(text)
        block_clause = clause
        if item and text.startswith("("):
            block_clause += item[0].strip()
        if not item:
            lead_in = ""
        previous = section.blocks[-1] if section.blocks else None
        if (
            previous
            and not (heading or number or item or line.table_row)
            and previous.page == line.page
            and not previous.table_row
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
                    block_clause,
                    section.heading_path,
                    is_heading=heading,
                    bbox=line.bbox,
                    lead_in=lead_in,
                    table_header=line.table_header,
                    table_row=line.table_row,
                )
            )
        if text.endswith(":"):
            lead_in = text
    return sections
