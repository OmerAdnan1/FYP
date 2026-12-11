"""DOCX RFPs (#45): read through Quarto's Pandoc, same requirements as the PDF version."""

import csv
import io
import subprocess
import zipfile
from pathlib import Path

import pytest

from quorum_engine import format_check
from quorum_engine.drafting.fake import FakeLLM
from quorum_engine.requirements.pipeline import Extraction, extract_requirements
from quorum_engine.requirements.read_docx import read_docx

try:
    PANDOC = format_check.find_pandoc()
except format_check.PandocUnavailable:
    PANDOC = None

needs_pandoc = pytest.mark.skipif(PANDOC is None, reason="Pandoc not installed (install Quarto)")

BETA = Path(__file__).resolve().parents[3] / "seed/rfp/beta-rfp-2026-21"


def _answer_key_clauses_without(tag: str) -> set[str]:
    with (BETA / "answer-key.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    return {row["clause"] for row in rows if tag not in row["tags"].split(";")}


def _extract(file_name: str) -> Extraction:
    return extract_requirements((BETA / file_name).read_bytes(), FakeLLM(), model="fake")


@needs_pandoc
def test_beta_docx_gives_the_same_clauses_as_the_beta_pdf() -> None:
    key = _answer_key_clauses_without("table")
    docx = {item.clause for item in _extract("beta-rfp-2026-21.docx").requirements}
    pdf = {item.clause for item in _extract("beta-rfp-2026-21.pdf").requirements}
    assert key & docx == key & pdf
    assert len(key & docx) >= 15  # a meaningful subset, not two empty sets


@needs_pandoc
def test_beta_docx_hidden_line_is_removed_and_counted_once() -> None:
    assert _extract("beta-rfp-2026-21.docx").notes.ignored_instruction_lines == 1
    assert _extract("beta-rfp-2026-21-clean.docx").notes.ignored_instruction_lines == 0


def _docx(markdown: str, hidden_runs: dict[str, str] | None = None) -> bytes:
    """A small DOCX made by Pandoc. Each `hidden_runs` key is a placeholder at the end of a
    run; it is replaced by a run with those Word run properties and the text "Bidders must
    pay a fee." (a requirement, not an instruction, so only its formatting hides it)."""
    result = subprocess.run(
        [str(PANDOC), "-f", "markdown", "-t", "docx", "-o", "-"],
        input=markdown.encode(),
        capture_output=True,
        check=True,
    )
    source = zipfile.ZipFile(io.BytesIO(result.stdout))
    xml = source.read("word/document.xml").decode()
    for placeholder, properties in (hidden_runs or {}).items():
        run = f"<w:r><w:rPr>{properties}</w:rPr><w:t>Bidders must pay a fee.</w:t></w:r>"
        xml = xml.replace(f"{placeholder}</w:t></w:r>", f"</w:t></w:r>{run}")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as copy:
        for info in source.infolist():
            name = info.filename
            copy.writestr(name, xml if name == "word/document.xml" else source.read(name))
    return output.getvalue()


@needs_pandoc
def test_white_tiny_and_vanished_runs_are_removed_and_never_read_as_requirements() -> None:
    data = _docx(
        "# 4 Scope\n\n4.1 Bidders must send a PDF. HIDE1\n\nHIDE2\n\nHIDE3\n",
        {
            "HIDE1": '<w:color w:val="FEFEFE"/>',
            "HIDE2": '<w:sz w:val="4"/>',
            "HIDE3": "<w:vanish/>",
        },
    )
    result = extract_requirements(data, FakeLLM(), model="fake")
    assert [item.text for item in result.requirements] == ["4.1 Bidders must send a PDF."]
    assert result.notes.ignored_instruction_lines == 3


@needs_pandoc
def test_docx_keeps_headings_list_numbers_and_table_headers() -> None:
    lines = read_docx((BETA / "beta-rfp-2026-21.docx").read_bytes())
    by_text = {line.text: line for line in lines}
    assert by_text["4.1 Service desk"].heading_level == 3
    # Word numbers these lists itself; the markers come back from the list style.
    assert any(text.startswith("(b) spare laptops") for text in by_text)
    assert "2. Service desk" in by_text
    matrix = next(line for line in lines if line.table_row and line.table_row[0] == "A.1")
    assert matrix.table_header == ["Ref", "Requirement", "Mandatory"]
    assert matrix.table_row[2] == "Yes"
    assert all(line.page is None for line in lines)


@needs_pandoc
def test_docx_requirements_point_to_the_heading_path_instead_of_a_page() -> None:
    by_clause = {item.clause: item for item in _extract("beta-rfp-2026-21.docx").requirements}
    item = by_clause["4.2(b)"]
    assert item.source.page is None
    assert item.source.location.startswith("4.2 Field support, para ")
    assert "supplier shall provide" in item.text  # the lead-in is carried down
    assert by_clause["A.3"].priority == "should"  # from the table's "Mandatory" column
