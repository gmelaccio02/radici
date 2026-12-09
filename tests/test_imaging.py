from __future__ import annotations

import pytest
from PIL import Image, UnidentifiedImageError

from radici.imaging import BLOCKED_FORMATS, allowed_formats, open_image


def test_only_eps_is_blocked():
    formats = allowed_formats()
    assert "EPS" not in formats
    assert BLOCKED_FORMATS == {"EPS"}
    for fmt in ("JPEG", "JPEG2000", "TIFF", "PNG", "WEBP", "GIF", "BMP", "PSD"):
        assert fmt in formats


@pytest.mark.parametrize("fmt,suffix", [("JPEG", ".jpg"), ("PNG", ".png"), ("TIFF", ".tif"), ("WEBP", ".webp"), ("GIF", ".gif"), ("BMP", ".bmp")])
def test_common_formats_open(tmp_path, fmt, suffix):
    path = tmp_path / f"page{suffix}"
    Image.new("RGB", (8, 6), "white").save(path, format=fmt)
    with open_image(path) as img:
        assert img.size == (8, 6)


def test_eps_is_refused(tmp_path):
    path = tmp_path / "page.eps"
    path.write_bytes(b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 8 6\nshowpage\n")
    with pytest.raises(UnidentifiedImageError):
        open_image(path)
