"""Tests for coverage, find, summary and original-image verification (invented data)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from radici.cli import main
from radici.research.model import (
    Assertion,
    Hypothesis,
    Person,
    PersonName,
    Source,
    load_workspace,
    validate_workspace,
)
from radici.research.workspace_tools import find, verification_status

EXAMPLE_DIR = Path(__file__).resolve().parent.parent / "examples" / "research-rossi"


def _ws(tmp_path: Path) -> Path:
    d = tmp_path / "ws"
    assert main(["research", "init", str(d), "--title", "Ricerca Rossi", "--question", "Who was Tomà's father?"]) == 0
    ws = load_workspace(d)
    ws.people.extend(
        [
            Person(
                id="P1",
                names=[PersonName(given="Tomà", surname="Rossi"), PersonName(given="Tommaso", surname="Rossetti")],
                sex="M",
                living=False,
                notes="sailor from Genova",
            ),
            Person(id="P2", names=[PersonName(given="Segreto", surname="Rossi")], sex="F", living=True),
        ]
    )
    ws.sources.extend(
        [
            Source(id="S1", citation="Parrocchia San Lorenzo, Battesimi 1850, f. 12", kind="original", provenance="document"),
            Source(id="S2", citation="Online index, baptisms", kind="derivative", provenance="document"),
            Source(id="S3", citation="Online tree of a cousin", kind="authored", provenance="tree"),
        ]
    )
    ws.assertions.extend(
        [
            Assertion(id="A1", source="S1", statement="Tomà baptized 3 Feb 1850", person="P1"),
            Assertion(id="A2", source="S2", statement="Father named Giovanni", person="P1"),
            Assertion(id="A3", source="S3", statement="Mother named Maria Bianchi", person="P1"),
        ]
    )
    ws.hypotheses.append(Hypothesis(id="H1", statement="Giovanni Rossi of Genova is the father"))
    ws.save()
    return d


def _log(d: Path, *extra: str) -> int:
    return main(["research", "log", str(d), "--repository", "Archivio di Stato", "--query", "births 1850", *extra])


def test_log_coverage_fields_and_validation(tmp_path: Path, capsys) -> None:
    d = _ws(tmp_path)
    assert _log(d, "--result", "negative", "--collection", "Nati 1850", "--coverage", "images 1-40 full; 41-60 top half only",
                "--images", "1-60", "--completeness", "partial", "--quality", "faded") == 0
    assert _log(d, "--result", "positive", "--collection", "Nati 1851", "--images", "5", "--completeness", "full") == 0
    assert _log(d, "--result", "negative", "--images", "40-1") == 1
    assert _log(d, "--result", "negative", "--images", "abc") == 1
    ws = load_workspace(d)
    assert ws.log[0].coverage.startswith("images 1-40")
    assert ws.log[0].images == "1-60" and ws.log[0].completeness == "partial" and ws.log[0].quality == "faded"
    assert validate_workspace(ws) == []
    raw = (d / "log.jsonl").read_text(encoding="utf-8").splitlines()
    assert "completeness" not in json.loads(raw[1]) or json.loads(raw[1])["completeness"] == "full"
    ws.log[1].quality = "blurry"
    assert any("quality" in e or "blurry" in e for e in validate_workspace(ws))
    capsys.readouterr()

    assert main(["research", "coverage", str(d)]) == 0
    out = capsys.readouterr().out
    assert "Archivio di Stato / Nati 1850" in out
    assert " ! L1" in out and "completeness partial" in out and "quality faded" in out
    assert "To revisit" in out and "L2 (" not in out.split("To revisit")[1]
    assert main(["research", "coverage", str(d), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert [g["collection"] for g in data["coverage"]] == ["Nati 1850", "Nati 1851"]
    assert data["coverage"][1]["entries"][0]["flags"] == []


def test_coverage_empty_and_old_log_without_coverage(tmp_path: Path, capsys) -> None:
    d = _ws(tmp_path)
    assert main(["research", "coverage", str(d)]) == 0
    assert "No searches logged" in capsys.readouterr().out
    assert _log(d, "--result", "negative") == 0
    capsys.readouterr()
    assert main(["research", "coverage", str(d)]) == 0
    assert "coverage not recorded" in capsys.readouterr().out


def test_find_accent_case_and_types(tmp_path: Path, capsys) -> None:
    d = _ws(tmp_path)
    assert _log(d, "--result", "discarded", "--reason", "surname on image is ROSSINI", "--coverage", "image 7 only") == 0
    ws = load_workspace(d)
    ids = {(h["type"], h["id"]) for h in find(ws, "TOMA")}
    assert ("person", "P1") in ids and ("assertion", "A1") in ids and ("research", "research.json") in ids
    assert {h["id"] for h in find(ws, "rossetti")} == {"P1"}  # alt name
    assert {h["id"] for h in find(ws, "rossini")} == {"L1"}  # log reason
    assert {h["id"] for h in find(ws, "image 7")} == {"L1"}  # coverage
    assert {h["id"] for h in find(ws, "genova sailor")} == {"P1"}  # all words, any order
    assert find(ws, "   ") == []
    living = [h for h in find(ws, "segreto") if h["id"] == "P2"][0]
    assert living["label"] == "Living person" and living["text"] == ""
    capsys.readouterr()
    assert main(["research", "find", str(d), "san lorenzo", "--json"]) == 0
    hits = json.loads(capsys.readouterr().out)["hits"]
    assert [(h["type"], h["id"]) for h in hits] == [("source", "S1")]
    assert main(["research", "find", str(d), "zzzz"]) == 0
    assert "No matches" in capsys.readouterr().out


def test_summary_proven_vs_hypothesis(tmp_path: Path, capsys) -> None:
    d = _ws(tmp_path)
    assert _log(d, "--result", "negative", "--next-step", "check Nati 1851") == 0
    assert _log(d, "--result", "negative") == 0
    assert _log(d, "--result", "positive", "--sources", "S1") == 0
    capsys.readouterr()
    assert main(["research", "summary", str(d), "--json", "--last", "2"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert {x["id"] for x in data["proven"]} == {"A1", "A2"}
    assert {x["id"] for x in data["hypotheses"]} == {"A3", "H1"}
    assert data["negative_searches"] == 2
    assert data["open_questions"]["next_steps"] == ["check Nati 1851"]
    assert [e["id"] for e in data["recent_log"]] == ["L2", "L3"]
    assert data["verification"]["records"] == 3
    assert main(["research", "summary", str(d)]) == 0
    out = capsys.readouterr().out
    assert "PROVEN" in out and "HYPOTHESES" in out and "next: check Nati 1851" in out
    assert "3 records identified, 0 verified on original" in out


def test_verify_assertion_and_source(tmp_path: Path, capsys) -> None:
    d = _ws(tmp_path)
    assert main(["research", "verify", str(d), "A1"]) == 0
    assert main(["research", "verify", str(d), "S2"]) == 0
    ws = load_workspace(d)
    status = verification_status(ws)
    assert sorted(status.verified) == ["A1", "A2"]
    assert [x["id"] for x in status.to_verify] == ["A3"]
    assert validate_workspace(ws) == []
    capsys.readouterr()
    assert main(["research", "check", str(d)]) == 0
    out = capsys.readouterr().out
    assert "3 records identified, 2 verified on original" in out
    assert "A3 [S3, from tree]" in out
    assert main(["research", "verify", str(d), "S2", "--undo"]) == 0
    assert verification_status(load_workspace(d)).verified == ["A1"]
    assert "verified_on_original" not in (d / "sources.json").read_text(encoding="utf-8")
    assert main(["research", "verify", str(d), "A404"]) == 1


def test_old_workspace_still_loads_and_checks(tmp_path: Path, capsys) -> None:
    d = tmp_path / "old"
    shutil.copytree(EXAMPLE_DIR, d)
    before = {p.name: p.read_text(encoding="utf-8") for p in d.glob("*.json*")}
    assert main(["research", "check", str(d)]) == 0
    for cmd in (["coverage"], ["summary"], ["find", "rossi"]):
        assert main(["research", cmd[0], str(d), *cmd[1:]]) == 0
    after = {p.name: p.read_text(encoding="utf-8") for p in d.glob("*.json*")}
    assert before == after  # read-only commands do not rewrite files
    ws = load_workspace(d)
    ws.save()
    assert validate_workspace(load_workspace(d)) == []
