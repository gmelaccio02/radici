"""Tests for radici research intake interview, planner, and CLI."""
from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path

from radici.cli import main
from radici.research.intake import build_plan, load_intake, next_question, plan_status, validate_intake


def test_record_guide_coverage_and_confidence() -> None:
    guide = json.loads(files("radici.data").joinpath("record_guide.json").read_text(encoding="utf-8"))
    countries = {entry["country"] for entry in guide["entries"]}
    expected = {
        "Italy",
        "France",
        "Spain",
        "Germany",
        "United Kingdom & Ireland",
        "United States",
        "Argentina",
        "Brazil",
        "Uruguay",
        "Chile",
        "Peru",
        "Ecuador",
        "Mexico",
        "Canada",
        "Australia",
    }
    assert expected.issubset(countries)
    for entry in guide["entries"]:
        assert entry["confidence"] == "general"
    assert guide["fallback"]["confidence"] == "general"


def test_emigrant_missing_exact_place_asks_places_next(tmp_path: Path, capsys) -> None:
    ws_dir = tmp_path / "emigrant"
    assert main(["research", "intake", str(ws_dir), "--goal", "Emigrato Italia -> Argentina 1880"]) == 0
    assert main(["research", "intake", str(ws_dir), "--answer", "places", "Italy, Argentina"]) == 0
    assert main(["research", "intake", str(ws_dir), "--next", "--json"]) == 0
    out = capsys.readouterr().out
    # First call printed "Updated ..."; last JSON block starts at first '{'
    payload = json.loads(out[out.index("{") :])
    assert payload["topic"] == "places"
    assert "gap_note" in payload


def test_emigrant_with_place_and_years_builds_plan_and_links_hypotheses(tmp_path: Path, capsys) -> None:
    ws_dir = tmp_path / "rossi"
    ws_dir.mkdir()
    (ws_dir / "hypotheses.json").write_text(
        json.dumps(
            {
                "schema": "radici/research/1",
                "items": [
                    {
                        "id": "H1",
                        "statement": "Carlo Rossi emigrated from Carignano, Italy to Buenos Aires, Argentina around 1880.",
                        "status": "open",
                        "for": [],
                        "against": [],
                        "decisive_document": "Marriage act or arrival list",
                        "reasoning": "Family oral history",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    assert main(["research", "intake", str(ws_dir), "--goal", "Trace Carlo Rossi Italy to Argentina 1880"]) == 0
    assert main(["research", "intake", str(ws_dir), "--answer", "subject_names", "Carlo Rossi"]) == 0
    assert main(["research", "intake", str(ws_dir), "--answer", "places", "Carignano, Torino, Italy; Buenos Aires, Argentina"]) == 0
    assert main(["research", "intake", str(ws_dir), "--answer", "approximate_dates", "1860-1890"]) == 0
    assert main(["research", "intake", str(ws_dir), "--fact", "Born in Piedmont around 1860", "--provenance", "user"]) == 0
    assert main(["research", "intake", str(ws_dir), "--document", "photo", "Family portrait in Buenos Aires"]) == 0

    capsys.readouterr()
    assert main(["research", "intake", str(ws_dir), "--plan", "--json"]) == 0
    plan_data = json.loads(capsys.readouterr().out)
    assert validate_intake(plan_data) == []

    steps = plan_data["plan"]["steps"]
    assert len(steps) >= 3
    # First step must verify existing user/tree claims
    assert "Verify existing user/tree claims" in steps[0]["lead"]
    assert steps[0].get("hypothesis") == "H1"

    all_docs = " ".join(" ".join(s["documents_needed"]) for s in steps).lower()
    assert "marriage" in all_docs or "matrimon" in all_docs
    assert "leva" in all_docs or "conscription" in all_docs
    assert "arrival" in all_docs or "passenger" in all_docs


def test_post_1925_birth_triggers_privacy_warning_and_question(tmp_path: Path) -> None:
    ws_dir = tmp_path / "privacy"
    assert main(["research", "intake", str(ws_dir), "--goal", "Trace Giulia Bianchi born in Milan in 1950"]) == 0
    assert main(["research", "intake", str(ws_dir), "--answer", "subject_names", "Giulia Bianchi"]) == 0
    assert main(["research", "intake", str(ws_dir), "--answer", "places", "Milan, Italy"]) == 0
    assert main(["research", "intake", str(ws_dir), "--answer", "approximate_dates", "1950"]) == 0
    assert main(["research", "intake", str(ws_dir), "--answer", "existing_trees", "none"]) == 0

    q = next_question(ws_dir)
    assert q is not None
    assert q["topic"] == "living_people"

    intake = build_plan(ws_dir)
    warnings = intake["plan"].get("privacy_warnings", [])
    assert any("1925" in w or "living" in w.lower() for w in warnings)


def test_approve_changes_status_and_plan_status_helper(tmp_path: Path) -> None:
    ws_dir = tmp_path / "approve"
    assert plan_status(ws_dir) is not None

    assert main(["research", "intake", str(ws_dir), "--goal", "Find birth of Mario Bianchi in Torino 1875"]) == 0
    assert main(["research", "intake", str(ws_dir), "--answer", "places", "Torino, Italy"]) == 0
    assert main(["research", "intake", str(ws_dir), "--plan"]) == 0
    assert plan_status(ws_dir) is not None

    assert main(["research", "intake", str(ws_dir), "--approve"]) == 0
    assert plan_status(ws_dir) is None
    saved = load_intake(ws_dir)
    assert saved["plan"]["approved"] is True
    assert saved["status"] == "complete"


def test_interactive_session_skip_and_fine(tmp_path: Path, monkeypatch) -> None:
    ws_dir = tmp_path / "interactive"
    inputs = iter(["Find Luigi Rossi", "", "fine"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))
    assert main(["research", "intake", str(ws_dir)]) == 0
    saved = load_intake(ws_dir)
    assert saved["goal"] == "Find Luigi Rossi"
    assert len(saved["plan"]["steps"]) >= 1


def test_next_question_skips_known_topics_and_stops_after_approval(tmp_path) -> None:
    from radici.research.intake import load_intake, next_question, save_intake

    ws = tmp_path / "ws"
    ws.mkdir()
    data = load_intake(ws)
    data["goal"] = "Find the parents of a man born in 1862 in Mondovi, Cuneo, Italy"
    data["answers"].append(
        {"topic": "places", "question": "Where?", "answer": "Mondovi, Cuneo, Italy", "asked_at": "2026-12-09"}
    )
    save_intake(ws, data)
    asked = next_question(ws)
    assert asked is not None and asked["topic"] not in {"goal", "places", "approximate_dates"}
    data["plan"]["approved"] = True
    save_intake(ws, data)
    assert next_question(ws) is None
