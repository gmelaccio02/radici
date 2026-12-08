"""Security regression tests: path traversal, unsafe hrefs, non-image and oversized images."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from PIL import Image

from radici import imaging
from radici.paths import safe_child
from radici.render.report import render_report
from radici.transcribe.io import iter_transcriptions


def test_safe_child_blocks_traversal_and_symlinks(tmp_path: Path) -> None:
    root = tmp_path / "reg"
    root.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("secret", encoding="utf-8")

    for bad in ("", "../secret.txt", "/etc/passwd", "a/../../secret.txt"):
        with pytest.raises(ValueError):
            safe_child(root, bad)

    link = root / "escape"
    link.symlink_to(outside)
    with pytest.raises(ValueError):
        safe_child(root, "escape")

    ok = root / "images" / "p001.jpg"
    ok.parent.mkdir()
    ok.write_bytes(b"ok")
    assert safe_child(root, "images/p001.jpg") == ok.resolve()


def test_iter_transcriptions_blocks_traversal(tmp_path: Path) -> None:
    root = tmp_path / "reg"
    root.mkdir()
    with pytest.raises(ValueError):
        list(iter_transcriptions(root, sub="../outside"))


def test_report_blocks_unsafe_href_schemes(tmp_path: Path) -> None:
    register = tmp_path / "register"
    shutil.copytree(Path(__file__).parent / "fixtures/report_register", register)
    reg_path = register / "register.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    for bad in ("javascript:alert(1)", "data:text/html,<script>alert(1)</script>", "https://evil.test/x.jpg", "../outside.jpg"):
        reg["pages"][0]["file"] = bad
        reg_path.write_text(json.dumps(reg), encoding="utf-8")
        output = render_report(register)
        assert f'href="{bad}"' not in output
        assert "javascript:" not in output


def test_report_does_not_embed_non_image_file(tmp_path: Path) -> None:
    register = tmp_path / "register"
    shutil.copytree(Path(__file__).parent / "fixtures/report_register", register)
    image_dir = register / "images"
    image_dir.mkdir()
    (image_dir / "p001.jpg").write_text("not actually a jpeg", encoding="utf-8")
    output = render_report(register)
    assert "data:image/" not in output


def test_open_image_rejects_oversized_image(tmp_path: Path, monkeypatch) -> None:
    img_path = tmp_path / "big.png"
    Image.new("RGB", (50, 50), "white").save(img_path, "PNG")
    monkeypatch.setattr(imaging, "MAX_IMAGE_PIXELS", 100)
    with pytest.raises(Image.DecompressionBombError):
        with imaging.open_image(img_path):
            pass


def test_report_skips_oversized_image(tmp_path: Path, monkeypatch) -> None:
    register = tmp_path / "register"
    shutil.copytree(Path(__file__).parent / "fixtures/report_register", register)
    image_dir = register / "images"
    image_dir.mkdir()
    Image.new("RGB", (50, 50), "white").save(image_dir / "p001.jpg", "JPEG")
    monkeypatch.setattr(imaging, "MAX_IMAGE_PIXELS", 100)
    output = render_report(register)
    assert "data:image/" not in output
