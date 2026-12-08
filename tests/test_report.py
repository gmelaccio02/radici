from __future__ import annotations

import json
import shutil
from pathlib import Path

from PIL import Image

from radici.render.report import render_report


def test_report_is_self_contained_and_escapes_text(tmp_path: Path) -> None:
    source = Path(__file__).parent / "fixtures/report_register"
    register = tmp_path / "register"
    shutil.copytree(source, register)
    image_dir = register / "images"
    image_dir.mkdir()
    Image.new("RGB", (12, 8), "white").save(image_dir / "p001.jpg", "JPEG")
    report = render_report(register)
    output = (register / "report.html").read_text(encoding="utf-8")
    assert report == output
    assert "data:image/jpeg;base64," in output
    assert '<script src=' not in output
    assert "cdn" not in output.lower()
    assert "&lt;Anna&gt;" in output
    assert "<mark class=\"uncertain\">[?]</mark>" in output
    assert "href=\"images/p001.jpg\"" in output


def test_report_can_disable_thumbnails(tmp_path: Path) -> None:
    source = Path(__file__).parent / "fixtures/report_register"
    register = tmp_path / "register"
    shutil.copytree(source, register)
    output = render_report(register, thumbs=False)
    assert "data:image/" not in output


def test_report_register_header_and_continuation_index(tmp_path: Path) -> None:
    register = tmp_path / "register"
    shutil.copytree(Path(__file__).parent / "fixtures/report_register", register)
    transcription_path = register / "transcriptions/p001.json"
    transcription = json.loads(transcription_path.read_text(encoding="utf-8"))
    first = transcription["pages"][0]["blocks"][0]
    first["continues_on_next"] = True
    transcription["pages"][0]["blocks"].append(
        {
            "kind": "record",
            "number": "1",
            "margin": "Anna continued",
            "continues_from_previous": True,
            "original": "continued text",
            "fields": {"given_name": "continued"},
        }
    )
    transcription_path.write_text(json.dumps(transcription), encoding="utf-8")

    output = render_report(register)
    top_header = output.split("<header class=\"top\">", 1)[1].split("</header>", 1)[0]
    assert "image" not in top_header
    assert "Record 1 (continued)" in output
    index = output.split('<table id="index">', 1)[1].split("</table>", 1)[0]
    assert index.count("<tr ") == 1
    assert "continued" not in index
    assert "article.record" in output
