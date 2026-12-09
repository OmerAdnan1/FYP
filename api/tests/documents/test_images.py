import io
import re

import pytest
from PIL import Image, PngImagePlugin

from app.documents import images
from app.documents.images import BadImage

GPS_IFD = 0x8825
ORIENTATION = 0x0112


def picture(fmt: str, size=(40, 20), **save_options) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, "red").save(output, fmt, **save_options)
    return output.getvalue()


def exif_with(**tags) -> Image.Exif:
    exif = Image.Exif()
    for tag, value in tags.items():
        exif[{"gps": GPS_IFD, "orientation": ORIENTATION}[tag]] = value
    return exif


def reopen(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


@pytest.mark.parametrize(("fmt", "extension"), [("PNG", "png"), ("JPEG", "jpg"), ("GIF", "gif")])
def test_accepted_pictures_get_a_content_hash_name(fmt, extension):
    cleaned = images.clean(picture(fmt))

    assert re.fullmatch(rf"img-[0-9a-f]{{16}}\.{extension}", cleaned.name)
    assert reopen(cleaned.data).format == fmt


def test_the_same_picture_gets_the_same_name():
    data = picture("PNG")

    assert images.clean(data).name == images.clean(data).name


def test_jpeg_metadata_is_removed():
    data = picture("JPEG", exif=exif_with(gps={2: (31.0, 30.0, 0.0)}), comment=b"Alpha phone")

    cleaned = reopen(images.clean(data).data)

    assert not cleaned.getexif()
    assert "comment" not in cleaned.info


def test_png_metadata_is_removed():
    text = PngImagePlugin.PngInfo()
    text.add_text("Author", "someone")
    data = picture("PNG", pnginfo=text, exif=exif_with(gps={2: (31.0, 30.0, 0.0)}))

    cleaned = reopen(images.clean(data).data)

    assert not cleaned.getexif()
    assert "Author" not in cleaned.info


def test_a_rotated_phone_photo_is_turned_upright():
    # Orientation 6: the camera was turned; the photo must be shown rotated 90 degrees.
    data = picture("JPEG", size=(40, 20), exif=exif_with(orientation=6))

    cleaned = reopen(images.clean(data).data)

    assert cleaned.size == (20, 40)
    assert not cleaned.getexif()


@pytest.mark.parametrize(
    "data",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b"just text",
        b"",
        picture("BMP"),
        picture("PNG")[:60],  # damaged
    ],
)
def test_other_files_are_refused(data):
    with pytest.raises(BadImage):
        images.clean(data)


def test_too_large_files_are_refused():
    with pytest.raises(BadImage, match="10 MB"):
        images.clean(b"\x89PNG" + bytes(images.MAX_BYTES))


def test_too_many_pixels_are_refused():
    output = io.BytesIO()
    Image.new("1", (8000, 6000)).save(output, "PNG")  # small file, 48 million pixels

    with pytest.raises(BadImage, match="too many pixels"):
        images.clean(output.getvalue())
