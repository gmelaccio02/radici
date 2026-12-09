"""Tests for pure-Python GEDCOM 7.0 export and validation."""
from __future__ import annotations

from pathlib import Path

from radici.cli import main
from radici.research.gedcom import export_gedcom, format_gedcom_date, validate_gedcom
from radici.research.model import (
    Event,
    EventPerson,
    Person,
    PersonName,
    Relationship,
    Source,
    load_workspace,
)

EXAMPLE_DIR = Path(__file__).resolve().parent.parent / "examples" / "research-rossi"


def test_format_gedcom_date() -> None:
    assert format_gedcom_date("1822-03-19") == "19 MAR 1822"
    assert format_gedcom_date("1822-03", "about") == "ABT MAR 1822"
    assert format_gedcom_date("ABT 1818") == "ABT 1818"
    assert format_gedcom_date("BEF 1850") == "BEF 1850"
    assert format_gedcom_date("BET 1815 AND 1823") == "BET 1815 AND 1823"


def test_export_example_rossi_gedcom(tmp_path: Path) -> None:
    out_ged = tmp_path / "rossi.ged"
    rc = main(["research", "export-gedcom", str(EXAMPLE_DIR), "-o", str(out_ged)])
    assert rc == 0
    text = out_ged.read_text(encoding="utf-8")
    assert validate_gedcom(text) == []
    assert text.startswith("0 HEAD\n")
    assert "2 VERS 7.0\n" in text
    assert "1 SOUR radici\n" in text
    assert text.endswith("0 TRLR\n")
    assert "1 NAME Giovanni /Rossi/\n" in text
    assert "1 CHR\n" in text
    assert "1 MARR\n" in text
    assert "1 IMMI\n" in text
    assert "1 FAMC @F1@\n" in text
    assert "1 FAMS @F1@\n" in text
    assert "0 @S4@ SOUR\n" in text
    assert "1 WWW https://example.invalid/cemla/fictional-412\n" in text


def test_living_person_excluded_and_no_dates_leaked(tmp_path: Path) -> None:
    ws_dir = tmp_path / "living"
    assert main(["research", "init", str(ws_dir), "--title", "T", "--question", "Q"]) == 0
    ws = load_workspace(ws_dir)
    ws.people.append(
        Person(
            id="P1",
            names=[PersonName(given="Hidden", surname="Living")],
            sex="M",
            living=True,
            notes="Line 1\nLine 2",
        )
    )
    ws.people.append(
        Person(
            id="P2",
            names=[PersonName(given="Old", surname="Ancestor")],
            sex="F",
            living=False,
            notes="Note line 1\nNote line 2",
        )
    )
    ws.sources.append(Source(id="S1", citation="Line A\nLine B", kind="original"))
    ws.events.append(
        Event(
            id="E1",
            type="birth",
            date="1990-01-01",
            place="Secret City",
            persons=[EventPerson(person="P1", role="principal")],
            assertions=[],
        )
    )
    ws.save()

    ged, warnings = export_gedcom(load_workspace(ws_dir))
    assert validate_gedcom(ged) == []
    assert any("P1" in w for w in warnings)
    assert "Hidden" not in ged
    assert "1990" not in ged
    assert "Secret City" not in ged
    assert "2 CONT Note line 2" in ged
    assert "2 CONT Line B" in ged

    # Placeholder mode still omits dates and places
    ged_ph, _ = export_gedcom(load_workspace(ws_dir), include_living_placeholder=True)
    assert validate_gedcom(ged_ph) == []
    assert "1 NAME Living\n" in ged_ph
    assert "1990" not in ged_ph
    assert "Secret City" not in ged_ph


def test_export_uses_relationships_and_emits_status_note(tmp_path: Path) -> None:
    ws_dir = tmp_path / "rel_ged"
    assert main(["research", "init", str(ws_dir), "--title", "T", "--question", "Q"]) == 0
    ws = load_workspace(ws_dir)
    ws.people.append(Person(id="P1", names=[PersonName(given="Pietro", surname="Rossi")], sex="M", living=False))
    ws.people.append(Person(id="P2", names=[PersonName(given="Anna", surname="Ferrero")], sex="F", living=False))
    ws.people.append(Person(id="P3", names=[PersonName(given="Giovanni", surname="Rossi")], sex="M", living=False))
    ws.relationships.append(
        Relationship(id="R1", type="spouse", person1="P1", person2="P2", status="from_tree", provenance="tree")
    )
    ws.relationships.append(
        Relationship(id="R2", type="parent", person1="P1", person2="P3", status="conflict", provenance="mixed")
    )
    ws.relationships.append(
        Relationship(id="R3", type="parent", person1="P2", person2="P3", status="from_tree", provenance="tree")
    )
    ws.save()

    ged, _ = export_gedcom(load_workspace(ws_dir))
    assert validate_gedcom(ged) == []
    assert "0 @F1@ FAM\n" in ged
    assert "1 HUSB @P1@\n" in ged
    assert "1 WIFE @P2@\n" in ged
    assert "1 CHIL @P3@\n" in ged
    assert "1 NOTE Relationship R1 (spouse): from_tree\n" in ged
    assert "1 NOTE Relationship R2 (parent): conflict\n" in ged


def test_validate_gedcom_detects_errors() -> None:
    bad = "0 HEAD\n2 VERS 7.0\n0 @I1@ INDI\n0 @I1@ INDI\n1 FAMC @F99@\n"
    errors = validate_gedcom(bad)
    joined = "\n".join(errors)
    assert "level jump" in joined
    assert "duplicate xref @I1@" in joined
    assert "unresolved xref pointer @F99@" in joined
    assert "must end with '0 TRLR'" in joined
