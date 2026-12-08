"""Safe Pillow image loading with an explicit pixel limit."""
from __future__ import annotations

from pathlib import Path

from PIL import Image

MAX_IMAGE_PIXELS = 250_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


def open_image(path: str | Path) -> Image.Image:
    """Open an image file with Pillow under the explicit ``MAX_IMAGE_PIXELS`` cap."""
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    return Image.open(path)
