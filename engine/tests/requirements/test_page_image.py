from pathlib import Path

import pymupdf
import pytest

from quorum_engine.requirements.document import RfpUnreadable
from quorum_engine.requirements.page_image import page_png

BETA = Path("seed/rfp/beta-rfp-2026-21/beta-rfp-2026-21.pdf").read_bytes()


def red_pixels(png: bytes) -> int:
    pixmap = pymupdf.Pixmap(png)
    samples, n = pixmap.samples, pixmap.n
    return sum(
        1
        for i in range(0, len(samples), n)
        if samples[i] > 200 and samples[i + 1] < 80 and samples[i + 2] < 80
    )


def test_a_page_is_a_png_with_the_clause_box_drawn_in_red() -> None:
    plain = page_png(BETA, 2)
    boxed = page_png(BETA, 2, box=(72, 100, 400, 130))
    assert plain.startswith(b"\x89PNG")
    assert red_pixels(plain) == 0
    assert red_pixels(boxed) > 100


@pytest.mark.parametrize("page", [0, 99])
def test_a_page_outside_the_rfp_is_refused(page: int) -> None:
    with pytest.raises(RfpUnreadable) as error:
        page_png(BETA, page)
    assert error.value.code == "page_out_of_range"


def test_a_word_rfp_has_no_pages_to_show() -> None:
    docx = Path("seed/rfp/beta-rfp-2026-21/beta-rfp-2026-21.docx").read_bytes()
    with pytest.raises(RfpUnreadable) as error:
        page_png(docx, 1)
    assert error.value.code == "no_page_images"
