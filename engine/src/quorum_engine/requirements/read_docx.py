"""Read a DOCX RFP into lines through Quarto's Pandoc (#45, plan "Changes during build").

Pandoc turns the DOCX into its JSON tree, so headings, lists and tables keep their
structure; a small walker turns the tree into `Line`s. A DOCX has no pages (`page=None`).

Word's automatic list numbering is not in the text, so list items get their marker back
from the list's start number and style ("(a) …", "1. …"); segmentation then gives them
clause refs like "4.2(a)", as it does for a PDF.

Pandoc drops colour and size, so white, tiny or hidden (`w:vanish`) runs are found in
`word/document.xml` first and taken out before Pandoc reads the file. Their text comes back
as `hidden` lines, which the injection scan removes and counts (rule 6).
"""

import io
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from quorum_engine import format_check
from quorum_engine.requirements.document import MAX_BYTES, Line, RfpUnreadable

DOCUMENT_XML = "word/document.xml"
MAX_UNZIPPED_BYTES = 4 * MAX_BYTES  # a zip bomb is refused before it is unpacked
HIDDEN_MAX_HALF_POINTS = 8  # w:sz counts half-points: under 4 pt, as in the PDF reader
_NEAR_WHITE = 0xF0  # every colour channel at or above this is invisible on white paper
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def read_docx(data: bytes, pandoc: Path | None = None) -> list[Line]:
    """`pandoc` is the configured Pandoc path; None finds Quarto's own."""
    if len(data) > MAX_BYTES:
        raise RfpUnreadable("rfp_too_large")
    visible, hidden = _take_out_hidden_text(data)
    try:
        pandoc_path = format_check.find_pandoc(pandoc)
    except format_check.PandocUnavailable as error:
        raise RfpUnreadable("pandoc_missing") from error
    try:
        tree = format_check.to_ast(pandoc_path, visible, reader="docx")
    except format_check.PandocUnavailable as error:
        raise RfpUnreadable("rfp_not_docx") from error

    lines = _title_lines(tree.get("meta", {}))
    for block in tree["blocks"]:
        lines += _block_lines(block)
    lines += [Line(text=text, page=None, hidden=True) for text in hidden]
    return lines


# --- Hidden text (from the Word XML) ---


def _take_out_hidden_text(data: bytes) -> tuple[bytes, list[str]]:
    """The DOCX without its hidden runs, and the hidden text (one item per paragraph)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as docx:
            if sum(info.file_size for info in docx.infolist()) > MAX_UNZIPPED_BYTES:
                raise RfpUnreadable("rfp_too_large")
            xml = docx.read(DOCUMENT_XML)
            root = ET.fromstring(xml)
            hidden = [
                text for paragraph in root.iter(f"{_W}p") if (text := _remove_hidden(paragraph))
            ]
            if not hidden:
                return data, []
            return _replace_document_xml(docx, xml, root), hidden
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as error:
        # KeyError: the zip has no word/document.xml, so it is not a Word file.
        raise RfpUnreadable("rfp_not_docx") from error


def _remove_hidden(paragraph: ET.Element) -> str:
    """Remove this paragraph's hidden runs and return their text."""
    texts = []
    # Runs can sit inside links, tracked insertions and so on, so look at every parent.
    for parent in list(paragraph.iter()):
        for child in list(parent):
            if child.tag == f"{_W}r" and _is_hidden(child):
                texts.append("".join(t.text or "" for t in child.iter(f"{_W}t")))
                parent.remove(child)
    return " ".join("".join(texts).split())


def _is_hidden(run: ET.Element) -> bool:
    properties = run.find(f"{_W}rPr")
    if properties is None:
        return False
    if properties.find(f"{_W}vanish") is not None:
        return True
    size = properties.find(f"{_W}sz")
    if size is not None and int(size.get(f"{_W}val", "0") or 0) < HIDDEN_MAX_HALF_POINTS:
        return True
    color = properties.find(f"{_W}color")
    value = color.get(f"{_W}val", "") if color is not None else ""
    if len(value) != 6 or value.casefold() == "auto":
        return False
    try:
        channels = [int(value[i : i + 2], 16) for i in (0, 2, 4)]
    except ValueError:
        return False
    return min(channels) >= _NEAR_WHITE


def _replace_document_xml(docx: zipfile.ZipFile, xml: bytes, root: ET.Element) -> bytes:
    """A copy of the DOCX with the cleaned document.xml in it."""
    # Keep Word's namespace prefixes (w:, r:, …): Pandoc looks elements up by them.
    for _event, (prefix, uri) in ET.iterparse(io.BytesIO(xml), events=["start-ns"]):
        if prefix:
            ET.register_namespace(prefix, uri)
    cleaned = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as copy:
        for info in docx.infolist():
            content = cleaned if info.filename == DOCUMENT_XML else docx.read(info)
            copy.writestr(info.filename, content)
    return output.getvalue()


# --- The Pandoc tree ---


def _title_lines(meta: dict) -> list[Line]:
    """Pandoc moves Word's Title and Subtitle paragraphs into the metadata."""
    lines = []
    for key in ("title", "subtitle"):
        value = meta.get(key)
        if value and value["t"] == "MetaInlines":
            lines.append(Line(text=_text(value["c"]), page=None, heading_level=1))
    return lines


def _block_lines(block: dict, marker: str = "") -> list[Line]:
    """The lines for one Pandoc block. `marker` ("(a) ", "• ") starts a list item."""
    kind, content = block["t"], block.get("c")
    if kind == "Header":
        level, _attr, inlines = content
        return _line(_text(inlines), heading_level=level)
    if kind in ("Para", "Plain"):
        return _line(marker + _text(content))
    if kind == "LineBlock":
        return _line(marker + " ".join(_text(row) for row in content))
    if kind == "BulletList":
        return _list_lines(content, ["• "] * len(content))
    if kind == "OrderedList":
        (start, style, delimiter), items = content
        numbers = range(start, start + len(items))
        markers = [_marker(n, style["t"], delimiter["t"]) for n in numbers]
        return _list_lines(items, markers)
    if kind == "Table":
        return _table_lines(content)
    if kind in ("Div", "Figure"):
        return _blocks_lines(content[-1], marker)
    if kind == "BlockQuote":
        return _blocks_lines(content, marker)
    if kind == "DefinitionList":
        lines = []
        for term, definitions in content:
            lines += _line(_text(term))
            for definition in definitions:
                lines += _blocks_lines(definition)
        return lines
    return []  # code, raw markup and rules hold no RFP text


def _blocks_lines(blocks: list, marker: str = "") -> list[Line]:
    """Lines for several blocks; only the first one carries the list marker."""
    lines = []
    for number, block in enumerate(blocks):
        lines += _block_lines(block, marker if number == 0 else "")
    return lines


def _list_lines(items: list, markers: list[str]) -> list[Line]:
    lines = []
    for item, marker in zip(items, markers, strict=True):
        lines += _blocks_lines(item, marker)
    return lines


def _line(text: str, heading_level: int = 0) -> list[Line]:
    text = " ".join(text.split())
    return [Line(text=text, page=None, heading_level=heading_level)] if text else []


def _marker(number: int, style: str, delimiter: str) -> str:
    """ "(a) ", "1. ", "iv) " … for item `number` of an ordered list."""
    if style == "LowerAlpha" and number <= 26:
        label = chr(ord("a") + number - 1)
    elif style == "UpperAlpha" and number <= 26:
        label = chr(ord("A") + number - 1)
    elif style == "LowerRoman":
        label = _roman(number).lower()
    elif style == "UpperRoman":
        label = _roman(number)
    else:
        label = str(number)
    if delimiter == "TwoParens":
        return f"({label}) "
    if delimiter == "OneParen":
        return f"{label}) "
    return f"{label}. "


def _roman(number: int) -> str:
    values = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC")]
    values += [(50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    result = ""
    for value, letters in values:
        while number >= value:
            result += letters
            number -= value
    return result


def _table_lines(content: list) -> list[Line]:
    """One line per body row, with its cells and the table's column names."""
    _attr, _caption, _columns, head, bodies, _foot = content
    rows = []
    for body in bodies:
        _body_attr, _row_head_columns, head_rows, body_rows = body
        rows += head_rows + body_rows
    head_rows = head[1]
    if head_rows:
        header = _cells(head_rows[-1])
    elif rows:
        header = _cells(rows.pop(0))  # no marked header row: the first row names the columns
    else:
        return []
    lines = []
    for row in rows:
        cells = _cells(row)
        if any(cells):
            text = " | ".join(cell for cell in cells if cell)
            lines.append(Line(text=text, page=None, table_row=cells, table_header=header))
    return lines


def _cells(row: list) -> list[str]:
    _attr, cells = row
    texts = []
    for _cell_attr, _align, _rows, _columns, blocks in cells:
        text = " ".join(line.text for line in _blocks_lines(blocks))
        texts.append(" ".join(text.split()))
    return texts


def _text(inlines: list) -> str:
    """Plain text of Pandoc inline elements."""
    parts = []
    for inline in inlines:
        kind, content = inline["t"], inline.get("c")
        if kind == "Str":
            parts.append(content)
        elif kind in ("Space", "SoftBreak", "LineBreak"):
            parts.append(" ")
        elif kind in ("Code", "Math", "RawInline"):
            parts.append(content[-1])
        elif kind == "Quoted":
            quote_type, inner = content
            left, right = ("“", "”") if quote_type["t"] == "DoubleQuote" else ("‘", "’")
            parts.append(left + _text(inner) + right)
        elif kind in ("Link", "Image", "Span", "Cite"):
            parts.append(_text(content[1]))  # [attr or citations, inlines, …]
        elif kind == "Note":
            continue  # footnotes are not part of the sentence they are attached to
        else:  # Emph, Strong, Underline, Strikeout, SmallCaps, Superscript, Subscript
            parts.append(_text(content))
    return "".join(parts)
