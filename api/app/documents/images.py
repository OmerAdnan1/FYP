"""Check an uploaded picture and clean it before it goes into a document's assets/.

Only PNG, JPEG and GIF are accepted (Word and PDF both handle them). SVG is refused: it can
carry scripts and links. The type comes from the file's content, never from its name.
PNG and JPEG are saved again without their metadata, so a phone photo's GPS position and
camera details never reach a document. The stored name is a hash of the stored bytes, so
uploading the same picture twice gives the same name.
"""

import hashlib
import io
import re
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 40_000_000  # far above any document picture; stops "decompression bombs"
_EXTENSIONS = {"PNG": "png", "JPEG": "jpg", "GIF": "gif"}
_EXIF_ORIENTATION = 0x0112
_NAME = re.compile(r"img-[0-9a-f]{16}\.(png|jpg|gif)")
_MEDIA_TYPES = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif"}


class BadImage(Exception):
    """Not a picture this system accepts. The message is safe to show to the user."""


@dataclass(frozen=True)
class CleanImage:
    name: str  # img-<hash>.<ext>
    data: bytes


def clean(data: bytes) -> CleanImage:
    if len(data) > MAX_BYTES:
        raise BadImage("Pictures can be at most 10 MB.")
    image = _open_checked(data)
    if image.format == "GIF":
        stored = data  # GIFs carry no camera metadata; saving again can break animation
    else:
        stored = _without_metadata(image)
    digest = hashlib.sha256(stored).hexdigest()[:16]
    return CleanImage(name=f"img-{digest}.{_EXTENSIONS[image.format]}", data=stored)


def media_type(name: str) -> str | None:
    """The media type for a stored picture name, or None if it isn't one."""
    match = _NAME.fullmatch(name)
    return _MEDIA_TYPES[match.group(1)] if match else None


def _open_checked(data: bytes) -> Image.Image:
    try:
        # verify() reads the whole file and checks it, but leaves the image unusable,
        # so the picture is opened a second time to be used.
        with Image.open(io.BytesIO(data)) as probe:
            if probe.format not in _EXTENSIONS:
                raise BadImage("Upload a PNG, JPEG or GIF picture.")
            if probe.width * probe.height > MAX_PIXELS:
                raise BadImage("This picture has too many pixels.")
            probe.verify()
        image = Image.open(io.BytesIO(data))
        image.load()
        return image
    except BadImage:
        raise
    except Image.DecompressionBombError as error:
        raise BadImage("This picture has too many pixels.") from error
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as error:
        raise BadImage("This file is not a picture, or it is damaged.") from error


def _without_metadata(image: Image.Image) -> bytes:
    output = io.BytesIO()
    icc_profile = image.info.get("icc_profile")  # colours, not personal data: keep it
    image.info.pop("comment", None)  # Pillow would copy a JPEG comment into the new file
    if image.format == "PNG":
        image.save(output, "PNG", icc_profile=icc_profile)
        return output.getvalue()

    # JPEG. A phone stores "rotate me" in metadata; turn the pixels upright before the
    # metadata goes, or the photo shows sideways.
    if image.getexif().get(_EXIF_ORIENTATION, 1) != 1:
        upright = ImageOps.exif_transpose(image)
        upright.save(output, "JPEG", quality=90, icc_profile=icc_profile)
    else:
        image.save(output, "JPEG", quality="keep", icc_profile=icc_profile)
    return output.getvalue()
