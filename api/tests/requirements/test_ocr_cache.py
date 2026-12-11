"""Scanned pages are read once and remembered, so a re-run does not pay again (#46)."""

from pydantic import BaseModel

from app.requirements.ocr_cache import CachedVision


class Page(BaseModel):
    lines: list[str]


class CountingVision:
    def __init__(self):
        self.calls = 0

    def complete_json_with_images(self, system, user, images, schema):
        self.calls += 1
        return schema(lines=[f"read {images[0].decode()}"])


def test_a_page_read_once_is_not_read_again(tmp_path) -> None:
    model = CountingVision()
    first = CachedVision(model, tmp_path).complete_json_with_images("s", "u", [b"p1"], Page)
    again = CachedVision(model, tmp_path).complete_json_with_images("s", "u", [b"p1"], Page)
    assert first == again == Page(lines=["read p1"])
    assert model.calls == 1


def test_a_different_page_or_prompt_is_read(tmp_path) -> None:
    model = CountingVision()
    cached = CachedVision(model, tmp_path)
    cached.complete_json_with_images("s", "u", [b"p1"], Page)
    cached.complete_json_with_images("s", "u", [b"p2"], Page)
    cached.complete_json_with_images("new prompt", "u", [b"p1"], Page)
    assert model.calls == 3
