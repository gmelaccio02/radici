from __future__ import annotations

import json
from pathlib import Path

from radici.cite import citation, register_citation


def test_evidence_citation_uses_title_metadata_and_source() -> None:
    fixture = Path(__file__).parent / "fixtures/report_register/register.json"
    register = json.loads(fixture.read_text(encoding="utf-8"))
    result = citation(register, 1, "31")
    assert "State Archive" in result
    assert "Testville" in result
    assert "1811" in result
    assert "Births" in result
    assert "image 1, record 31" in result
    assert "https://example.test/ark:/12345/test" in result
    assert "accessed " in result


def test_short_citation_is_shorter() -> None:
    register = {"title": "Archive > Series", "source_url": "https://example.test/a"}
    assert len(citation(register, 3, style="short")) < len(citation(register, 3))


def test_image_citation_prefers_stable_canvas_ark() -> None:
    register = {
        "title": "Archive > Series",
        "source_url": "https://example.test/register",
        "manifest_url": "https://example.test/manifest",
        "pages": [{"n": 2, "canvas_id": "https://antenati.test/ark:/12345/register/canvas"}],
    }
    result = citation(register, 2)
    assert "https://antenati.test/ark:/12345/register/canvas" in result
    assert "https://example.test/register" not in result


def test_image_citation_falls_back_to_source_then_manifest() -> None:
    register = {
        "title": "Archive > Series",
        "source_url": "https://example.test/register",
        "manifest_url": "https://example.test/manifest",
        "pages": [{"n": 1, "canvas_id": "https://example.test/canvas/1"}],
    }
    assert "https://example.test/register" in citation(register, 1)
    del register["source_url"]
    assert "https://example.test/manifest" in citation(register, 1)


def test_register_citation_does_not_name_an_image() -> None:
    result = register_citation({"title": "Archive > Series", "source_url": "https://example.test/register"})
    assert "Archive" in result
    assert "image" not in result
