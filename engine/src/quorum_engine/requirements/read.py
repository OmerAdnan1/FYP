"""Pick the reader for an uploaded RFP by its first bytes, never by its file name."""

from pathlib import Path

from quorum_engine.llm import VisionLLM
from quorum_engine.requirements.document import Line, RfpUnreadable
from quorum_engine.requirements.read_docx import read_docx
from quorum_engine.requirements.read_pdf import read_pdf

_PDF_MAGIC = b"%PDF-"
_ZIP_MAGIC = b"PK\x03\x04"  # a DOCX is a zip file


def read_rfp(
    data: bytes, *, pandoc: Path | None = None, vision: VisionLLM | None = None
) -> list[Line]:
    """The RFP's lines from a PDF or a DOCX. `pandoc` is the configured Pandoc path;
    `vision` reads scanned PDF pages (without it a scanned PDF is refused)."""
    # PDF readers accept up to 1 KB of junk before the header, so look there too.
    if _PDF_MAGIC in data[:1024]:
        return read_pdf(data, vision)
    if data.startswith(_ZIP_MAGIC):
        return read_docx(data, pandoc)
    raise RfpUnreadable("rfp_unsupported_type")
