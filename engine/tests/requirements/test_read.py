"""Choosing the reader for an uploaded RFP, and refusing files that are not PDF or DOCX."""

import io
import zipfile
from pathlib import Path

import pytest

from quorum_engine import format_check
from quorum_engine.requirements.document import RfpUnreadable
from quorum_engine.requirements.read import read_rfp

BETA = Path(__file__).resolve().parents[3] / "seed/rfp/beta-rfp-2026-21"


def _zip(files: dict[str, str]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return output.getvalue()


def _code(data: bytes) -> str:
    with pytest.raises(RfpUnreadable) as error:
        read_rfp(data)
    return error.value.code


def test_files_that_are_not_pdf_or_docx_are_refused() -> None:
    assert _code(b"Plain text pretending to be an RFP.") == "rfp_unsupported_type"
    assert _code(b"\x89PNG\r\n\x1a\n") == "rfp_unsupported_type"


def test_a_zip_that_is_not_a_word_file_is_refused() -> None:
    assert _code(_zip({"notes.txt": "hello"})) == "rfp_not_docx"
    assert _code(b"PK\x03\x04 broken zip") == "rfp_not_docx"
    assert _code(_zip({"word/document.xml": "<not closed"})) == "rfp_not_docx"


def test_a_docx_without_pandoc_gives_a_clear_code(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_pandoc(configured: Path | None = None) -> Path:
        raise format_check.PandocUnavailable("Pandoc not found")

    monkeypatch.setattr(format_check, "find_pandoc", no_pandoc)
    assert _code((BETA / "beta-rfp-2026-21.docx").read_bytes()) == "pandoc_missing"


def test_pdf_files_still_go_to_the_pdf_reader() -> None:
    lines = read_rfp((BETA / "beta-rfp-2026-21.pdf").read_bytes())
    assert lines[0].page == 1
