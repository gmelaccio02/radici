"""Tests for GEDCOM 5.5.1 / 7.0 import and the import_records API."""
from __future__ import annotations

from pathlib import Path

from radici.cli import main
from radici.research.gedcom_import import (
    decode_gedcom_bytes,
    import_gedcom_file,
    import_records,
    parse_gedcom_date,
)
from radici.research.model import load_workspace, validate_workspace

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "gedcom"
EXAMPLE_GED = (
    Path(__file__).resolve().parent.parent
    / "examples"
    / "research-rossi"
    / "tree-import"
    / "rossi_family.ged"
)


def test_parse_gedcom_date_qualifiers() -> None:
    assert parse_gedcom_date("19 MAR 1822") == ("1822-03-19", "exact")
    assert parse_gedcom_date("ABT 1820") == ("ABT 1820", "about")
    assert parse_gedcom_date("EST 1825") == ("ABT 1825", "about")
    assert parse_gedcom_date("BEF 1890") == ("BEF 1890", "before")
    assert parse_gedcom_date("AFT 1892") == ("AFT 1892", "after")
    assert parse_gedcom_date("CAL 1880") == ("CAL 1880", "calculated")
    assert parse_gedcom_date("BET 1850 AND 1852") == ("BET 1850 AND 1852", "between")


def test_decode_utf8_bom_and_latin1(tmp_path: Path) -> None:
    bom_bytes = b"\xef\xbb\xbf" + (FIXTURES_DIR / "sample_70_utf8_bom.ged").read_bytes()
    decoded_bom = decode_gedcom_bytes(bom_bytes)
    assert decoded_bom.startswith("0 HEAD")

    latin_bytes = "0 HEAD\n1 CHAR ANSI\n0 @I1@ INDI\n1 NAME Josè /Rossi/\n0 TRLR\n".encode("latin-1")
    decoded_latin = decode_gedcom_bytes(latin_bytes)
    assert "Josè /Rossi/" in decoded_latin


def test_import_551_and_idempotent_reimport(tmp_path: Path) -> None:
    ws_dir = tmp_path / "ws"
    assert main(["research", "init", str(ws_dir), "--title", "T", "--question", "Q"]) == 0

    ged_path = FIXTURES_DIR / "sample_551_latin1.ged"
    c1 = import_gedcom_file(ws_dir, ged_path, provenance="tree")
    assert c1["people_created"] == 5
    assert c1["people_updated"] == 0
    assert c1["relationships_created"] == 3
    assert c1["sources_created"] == 1

    ws = load_workspace(ws_dir)
    assert validate_workspace(ws) == []
    by_ref = {p.origin.ref: p for p in ws.people if p.origin}
    assert by_ref["@I1@"].living is False
    assert "Second line of note" in by_ref["@I1@"].notes
    assert "Occupation: Carpenter" in by_ref["@I1@"].notes
    assert by_ref["@I4@"].living is True  # born 1935, no death
    assert by_ref["@I5@"].living is True  # LIVING Y and unknown birth
    assert "Parish Register of Carignano (Fictional)" in ws.sources[0].citation
    assert all(p.provenance == "tree" for p in ws.people)
    assert all(r.status == "from_tree" for r in ws.relationships)

    # Re-importing the exact same file updates in place without duplicating
    c2 = import_gedcom_file(ws_dir, ged_path, provenance="tree")
    assert c2["people_created"] == 0
    assert c2["people_updated"] == 5
    assert c2["relationships_created"] == 0
    assert c2["relationships_updated"] == 3
    ws2 = load_workspace(ws_dir)
    assert len(ws2.people) == 5
    assert len(ws2.relationships) == 3
    assert len(ws2.sources) == 1


def test_cli_import_gedcom_as_user_and_example_ged(tmp_path: Path) -> None:
    ws_dir = tmp_path / "ws_cli"
    assert main(["research", "init", str(ws_dir), "--title", "T", "--question", "Q"]) == 0

    rc = main(["research", "import-gedcom", str(ws_dir), str(EXAMPLE_GED), "--as", "user"])
    assert rc == 0
    ws = load_workspace(ws_dir)
    assert validate_workspace(ws) == []
    assert len(ws.people) == 7
    assert all(p.provenance == "user" for p in ws.people)
    assert all(r.status == "from_user" for r in ws.relationships)


def test_import_records_api(tmp_path: Path) -> None:
    ws_dir = tmp_path / "ws_api"
    assert main(["research", "init", str(ws_dir), "--title", "T", "--question", "Q"]) == 0

    counts = import_records(
        ws_dir,
        people=[
            {
                "ref": "FS-1",
                "given": "Carlo",
                "surname": "Bianchi",
                "sex": "M",
                "living": False,
                "birth": {"date": "1845-02-10", "place": "Torino"},
                "death": {"date": "1912", "place": "Torino"},
            },
            {
                "ref": "FS-2",
                "given": "Elena",
                "surname": "Bianchi",
                "sex": "F",
                "living": True,
                "birth": {"date": "1950", "place": "Torino"},
            },
        ],
        relationships=[{"type": "parent", "from_ref": "FS-1", "to_ref": "FS-2"}],
        system="familysearch",
        provenance="tree",
    )
    assert counts["people_created"] == 2
    assert counts["relationships_created"] == 1
    assert counts["events_created"] == 3
    ws = load_workspace(ws_dir)
    assert validate_workspace(ws) == []
    assert ws.people[0].origin.system == "familysearch"
    assert ws.people[0].origin.ref == "FS-1"


def test_cli_import_gedcom_auto_merge(tmp_path: Path, capsys) -> None:
    import shutil

    example_dir = Path(__file__).resolve().parent.parent / "examples" / "research-rossi"
    ws_dir = tmp_path / "ws_auto"
    shutil.copytree(example_dir, ws_dir)

    rc = main(["research", "import-gedcom", str(ws_dir), str(EXAMPLE_GED), "--auto-merge"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Auto-merged" in out
    ws = load_workspace(ws_dir)
    assert validate_workspace(ws) == []
    p1 = ws.person_by_id()["P1"]
    assert p1.provenance == "mixed"
