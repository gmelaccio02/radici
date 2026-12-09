"""Tests for the radici research workspace model, validation, report, and CLI."""
from __future__ import annotations

import json
from pathlib import Path

from radici.cli import main
from radici.research.model import (
    Assertion,
    Event,
    EventPerson,
    Hypothesis,
    LogEntry,
    Origin,
    Person,
    PersonName,
    Relationship,
    Source,
    is_valid_date,
    load_workspace,
    relationship_warnings,
    validate_workspace,
)
from radici.research.report import render_research_report

EXAMPLE_DIR = Path(__file__).resolve().parent.parent / "examples" / "research-rossi"


def test_example_workspace_validates_cleanly() -> None:
    ws = load_workspace(EXAMPLE_DIR)
    assert validate_workspace(ws) == []
    assert len(ws.people) == 3
    assert len(ws.sources) == 4
    assert len(ws.hypotheses) == 2
    assert any(h.status == "rejected" for h in ws.hypotheses)
    assert any(e.result == "negative" for e in ws.log)
    assert any(e.result == "discarded" and e.reason for e in ws.log)


def test_cli_init_check_log_timeline_report(tmp_path: Path, capsys) -> None:
    ws_dir = tmp_path / "proj"
    rc = main(
        [
            "research",
            "init",
            str(ws_dir),
            "--title",
            "Bianchi Research",
            "--question",
            "Where was Carlo Bianchi born?",
            "--places",
            "Torino,Milano",
            "--years",
            "1830-1880",
            "--archives",
            "ASTo",
        ]
    )
    assert rc == 0
    assert (ws_dir / "research.json").is_file()
    assert (ws_dir / "README.md").is_file()

    assert main(["research", "check", str(ws_dir)]) == 0

    # Discarded without reason fails
    rc_bad = main(
        [
            "research",
            "log",
            str(ws_dir),
            "--repository",
            "ASTo",
            "--query",
            "Carlo Bianchi",
            "--result",
            "discarded",
        ]
    )
    assert rc_bad == 1

    # Valid negative log entry
    rc_log = main(
        [
            "research",
            "log",
            str(ws_dir),
            "--repository",
            "ASTo",
            "--query",
            "Carlo Bianchi 1840",
            "--result",
            "negative",
            "--years",
            "1835-1845",
            "--terms",
            "Bianchi Carlo",
            "--next-step",
            "Check parish registers",
        ]
    )
    assert rc_log == 0
    ws = load_workspace(ws_dir)
    assert len(ws.log) == 1
    assert ws.log[0].id == "L1"
    assert ws.next_id("L") == "L2"

    # Timeline on example workspace (text and JSON)
    capsys.readouterr()
    assert main(["research", "timeline", str(EXAMPLE_DIR), "P1"]) == 0
    out_txt = capsys.readouterr().out
    assert "1822-03-19" in out_txt
    assert "1882-10-14" in out_txt

    assert main(["research", "timeline", str(EXAMPLE_DIR), "P1", "--json"]) == 0
    out_json = json.loads(capsys.readouterr().out)
    assert out_json["person"] == "P1"
    dates = [e["date"] for e in out_json["events"]]
    assert dates == sorted(dates)

    # Report generation
    dossier = tmp_path / "dossier.html"
    assert main(["research", "report", str(EXAMPLE_DIR), "-o", str(dossier)]) == 0
    html_text = dossier.read_text(encoding="utf-8")
    assert "#source-S1" in html_text
    assert 'id="source-S1"' in html_text
    assert "Discarded Leads" in html_text
    assert "Rossini" in html_text


def test_validation_catches_broken_references_and_dates(tmp_path: Path) -> None:
    assert is_valid_date("1818")
    assert is_valid_date("1818-04-05")
    assert is_valid_date("ABT 1818")
    assert is_valid_date("BEF 1850")
    assert is_valid_date("BET 1815 AND 1823")
    assert not is_valid_date("circa 1818")

    ws_dir = tmp_path / "broken"
    assert main(["research", "init", str(ws_dir), "--title", "T", "--question", "Q"]) == 0
    ws = load_workspace(ws_dir)
    ws.people.append(Person(id="P1", names=[PersonName(given="A", surname="B")], sex="M", living=False))
    ws.sources.append(Source(id="S1", citation="Cit", kind="original"))
    ws.assertions.append(Assertion(id="A1", source="S99", statement="Bad source ref"))
    ws.events.append(
        Event(
            id="E1",
            type="birth",
            date="not-a-date",
            persons=[EventPerson(person="P99", role="principal")],
            assertions=["A99"],
        )
    )
    ws.hypotheses.append(Hypothesis(id="H1", statement="Test", status="open", for_assertions=["A99"]))
    ws.log.append(
        LogEntry(id="L1", date="2026-01-01", repository="R", query="Q", result="discarded", reason="")
    )
    ws.save()

    errors = validate_workspace(load_workspace(ws_dir))
    joined = "\n".join(errors)
    assert "unknown source S99" in joined
    assert "unknown person P99" in joined
    assert "unknown assertion A99" in joined
    assert "unknown 'for' assertion A99" in joined
    assert "invalid date" in joined
    assert "discarded lead must include" in joined
    assert main(["research", "check", str(ws_dir)]) == 1


def test_report_redacts_living_person_and_escapes_html(tmp_path: Path) -> None:
    ws_dir = tmp_path / "privacy"
    assert main(["research", "init", str(ws_dir), "--title", "<script>alert(1)</script>", "--question", "Q"]) == 0
    ws = load_workspace(ws_dir)
    ws.people.append(
        Person(
            id="P1",
            names=[PersonName(given="Secret", surname="Person")],
            sex="F",
            living=True,
            notes="Private note 1995",
        )
    )
    ws.events.append(
        Event(
            id="E1",
            type="birth",
            date="1995-05-05",
            place="Private Town",
            persons=[EventPerson(person="P1", role="principal")],
            assertions=[],
        )
    )
    ws.save()

    html_text = render_research_report(ws_dir, tmp_path / "out.html")
    assert "Living person" in html_text
    assert "Secret" not in html_text
    assert "1995-05-05" not in html_text
    assert "Private Town" not in html_text
    assert "<script>alert(1)</script>" not in html_text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_text


def test_relationships_provenance_origin_and_compat(tmp_path: Path) -> None:
    ws_dir = tmp_path / "rel_ws"
    assert main(["research", "init", str(ws_dir), "--title", "T", "--question", "Q"]) == 0
    # Backward compatibility: workspace without relationships.json loads cleanly
    rel_file = ws_dir / "relationships.json"
    if rel_file.is_file():
        rel_file.unlink()
    ws = load_workspace(ws_dir)
    assert ws.relationships == []
    assert validate_workspace(ws) == []

    ws.people.append(
        Person(
            id="P1",
            names=[PersonName(given="Marco", surname="Rossi")],
            sex="M",
            living=False,
            provenance="tree",
            origin=Origin(system="gedcom", ref="@I1@"),
        )
    )
    ws.people.append(
        Person(
            id="P2",
            names=[PersonName(given="Luca", surname="Rossi")],
            sex="M",
            living=False,
            provenance="document",
        )
    )
    ws.relationships.append(
        Relationship(
            id="R1",
            type="parent",
            person1="P1",
            person2="P2",
            status="proven",
            provenance="document",
            assertions=[],
        )
    )
    ws.save()
    loaded = load_workspace(ws_dir)
    assert validate_workspace(loaded) == []
    assert loaded.people[0].origin == Origin(system="gedcom", ref="@I1@")
    warns = relationship_warnings(loaded)
    assert any("R1" in w and "no assertions" in w for w in warns)

    # Self-loop & unknown person/assertion errors
    loaded.relationships.append(
        Relationship(
            id="R2",
            type="spouse",
            person1="P1",
            person2="P1",
            status="from_tree",
            assertions=["A99"],
        )
    )
    errs = validate_workspace(loaded)
    joined = "\n".join(errs)
    assert "cannot be the same" in joined
    assert "unknown assertion A99" in joined
