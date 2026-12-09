"""Safe Pillow image loading with an explicit pixel limit."""
from __future__ import annotations

from pathlib import Path

from PIL import Image

MAX_IMAGE_PIXELS = 250_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

# EPS is the only format Pillow decodes by running an external program
# (Ghostscript); a crafted file from a remote server could abuse it. Every
# other format Pillow can open stays available.
BLOCKED_FORMATS = frozenset({"EPS"})


def allowed_formats() -> tuple[str, ...]:
    """Return every format Pillow can open here, minus ``BLOCKED_FORMATS``."""
    Image.init()
    return tuple(sorted(set(Image.OPEN) - BLOCKED_FORMATS))


def open_image(path: str | Path) -> Image.Image:
    """Open an image under the ``MAX_IMAGE_PIXELS`` cap, refusing ``BLOCKED_FORMATS``."""
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    return Image.open(path, formats=allowed_formats())
