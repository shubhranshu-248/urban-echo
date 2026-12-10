"""Server-side image checks. The browser already compresses and strips metadata,
but the server never trusts that: it decodes, bounds and re-encodes every image."""

import hashlib
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELS = 40_000_000  # refuse decompression bombs
MAX_SIDE = 1600

Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class InvalidImageError(ValueError):
    pass


@dataclass(frozen=True)
class CleanImage:
    data: bytes
    media_type: str
    width: int
    height: int
    sha256: str


def clean(raw: bytes) -> CleanImage:
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            if probe.format not in ALLOWED_FORMATS:
                raise InvalidImageError("Only JPEG, PNG or WebP photos are accepted.")
            probe.verify()
        with Image.open(io.BytesIO(raw)) as opened:
            # Apply the camera's orientation, then drop all EXIF by re-encoding.
            img: Image.Image = ImageOps.exif_transpose(opened).convert("RGB")
            img.thumbnail((MAX_SIDE, MAX_SIDE))
            out = io.BytesIO()
            # Re-encoding without exif= writes no metadata (GPS, device, time).
            img.save(out, format="JPEG", quality=82, optimize=True)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise InvalidImageError("This file is not a readable image.") from exc
    data = out.getvalue()
    return CleanImage(
        data=data,
        media_type="image/jpeg",
        width=img.width,
        height=img.height,
        sha256=hashlib.sha256(data).hexdigest(),
    )
