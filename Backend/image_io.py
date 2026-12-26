"""Helpers for opening uploaded images safely and consistently.

All ingestion paths (synchronous endpoint, shared queue and MCP) go through
:func:`open_image_auto_oriented` so that camera photos with an EXIF
orientation tag are decoded upright before entering the pipeline.
"""

from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageOps


def open_image_auto_oriented(data: bytes) -> Image.Image:
    """Decode *data* into a fully loaded Pillow image, upright per EXIF.

    Raises the same exceptions as ``PIL.Image.open`` / ``load()`` for
    invalid or truncated files.  Metadata orientation is applied with
    ``ImageOps.exif_transpose``; if the EXIF block is malformed the image is
    returned as decoded.
    """
    img = Image.open(BytesIO(data))
    img.load()
    try:
        return ImageOps.exif_transpose(img)
    except Exception:  # noqa: BLE001 - malformed EXIF must not break processing
        return img
