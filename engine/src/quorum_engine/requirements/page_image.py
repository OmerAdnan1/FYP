"""One RFP page as a picture, with a requirement's clause boxed (M6 ticket #43).

The author checks an extraction against the source by looking at the real page. Only PDFs
have pages; a Word RFP shows its surrounding paragraphs instead.
"""

import pymupdf

from quorum_engine.requirements.document import RfpUnreadable

DPI = 110  # sharp enough to read in the side panel, small enough to send quickly
RED = (0.85, 0.1, 0.1)


def page_png(data: bytes, page: int, box: tuple[float, float, float, float] | None = None) -> bytes:
    """Page `page` (counted from 1) as PNG bytes; `box` is drawn in red in PDF points."""
    if b"%PDF-" not in data[:1024]:  # PDF readers allow junk before the header
        raise RfpUnreadable("no_page_images")
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        if not 1 <= page <= pdf.page_count:
            raise RfpUnreadable("page_out_of_range")
        sheet = pdf[page - 1]
        if box:
            # Drawn on this in-memory copy only; the stored file never changes.
            sheet.draw_rect(pymupdf.Rect(box) + (-3, -3, 3, 3), color=RED, width=2)
        return sheet.get_pixmap(dpi=DPI).tobytes("png")
