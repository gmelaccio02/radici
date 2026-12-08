from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from radici.cli import main
from radici.zoom import zoom_page


def _make_register(tmp_path: Path, rel_file: str = "images/p001.jpg") -> Path:
    reg = tmp_path / "reg"
    (reg / "images").mkdir(parents=True)
    img = Image.new("RGB", (200, 100), color=(120, 130, 140))
    img.save(reg / "images" / "p001.jpg", format="JPEG")
    (reg / "register.json").write_text(
        json.dumps({
            "schema": "radici/register/1",
            "title": "Zoom Test",
            "pages": [{"n": 1, "file": rel_file}],
        }),
        encoding="utf-8",
    )
    return reg


def test_zoom_pixel_box_and_default_path(tmp_path: Path) -> None:
    reg = _make_register(tmp_path)
    out = zoom_page(reg, 1, "10,20,60,70", scale=2.0)
    assert out == reg / "zoom" / "p001_10_20.jpg"
    assert out.is_file()
    with Image.open(out) as cropped:
        assert cropped.size == (100, 100)
        assert cropped.mode == "L"


def test_zoom_fraction_and_cli(tmp_path: Path, capsys) -> None:
    reg = _make_register(tmp_path)
    custom = tmp_path / "custom.jpg"
    rc = main(["zoom", str(reg), "--page", "1", "--box", "0.25,0.5,0.75,1.0", "--fraction", "--scale", "1", "-o", str(custom)])
    assert rc == 0
    assert str(custom) in capsys.readouterr().out
    with Image.open(custom) as cropped:
        assert cropped.size == (100, 50)
        assert cropped.mode == "L"


def test_zoom_blocks_path_traversal(tmp_path: Path) -> None:
    outside = tmp_path / "secret.jpg"
    Image.new("RGB", (50, 50)).save(outside, format="JPEG")
    reg = _make_register(tmp_path, rel_file="../secret.jpg")
    with pytest.raises(ValueError, match="escapes register directory"):
        zoom_page(reg, 1, "0,0,10,10")
