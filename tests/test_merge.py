"""Tests for duplicate detection and person merging."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from radici.cli import main
from radici.research.gedcom_import import import_gedcom_file
from radici.research.merge import find_candidates, merge_people
from radici.research.model import (
    Event,
    EventPerson,
    Origin,
    Person,
    PersonName,
    load_workspace,
    save_workspace,
    validate_workspace,
)

EXAMPLE_DIR = Path(__file__).resolve().parent.parent / "examples" / "research-rossi"
EXAMPLE_GED = EXAMPLE_DIR / "tree-import" / "rossi_family.ged"


def test_rossi_import_proposes_giovanni_and_merges_cleanly(tmp_path: Path) -> None:
    ws_dir = tmp_path / "research-rossi"
    shutil.copytree(EXAMPLE_DIR, ws_dir)

    counts = import_gedcom_file(ws_dir, EXAMPLE_GED, provenance="tree")
    assert counts["people_created"] == 7
    assert counts["candidates"]

    giovanni_cands = [c for c in counts["candidates"] if c["person1"] == "P1"]
    assert len(giovanni_cands) == 1
    cand = giovanni_cands[0]
    assert cand["score"] >= 0.9
    drop_id = cand["person2"]

    ws = load_workspace(ws_dir)
    drop_person = ws.person_by_id()[drop_id]
    assert drop_person.origin is not None
    assert drop_person.origin.ref == "@I3@"

    events_before_p1 = {e.id for e in ws.events if any(ep.person == "P1" for ep in e.persons)}
    events_before_drop = {e.id for e in ws.events if any(ep.person == drop_id for ep in e.persons)}

    summary = merge_people(ws, "P1", drop_id)
    assert summary["provenance"] == "mixed"
    save_workspace(ws)

    ws_after = load_workspace(ws_dir)
    assert drop_id not in ws_after.person_by_id()
    p1 = ws_after.person_by_id()["P1"]
    assert p1.provenance == "mixed"
    assert p1.origin is not None
    assert p1.origin.ref == "@I3@"
    assert "Blacksmith" in p1.notes

    events_after_p1 = {e.id for e in ws_after.events if any(ep.person == "P1" for ep in e.persons)}
    assert (events_before_p1 | events_before_drop).issubset(events_after_p1)

    # Relationships for P1 are preserved; after merging Maria Bianchi too, spouse P1-P2 is deduplicated
    maria_cands = [c for c in counts["candidates"] if c["person1"] == "P2"]
    assert len(maria_cands) == 1
    merge_people(ws_after, "P2", maria_cands[0]["person2"])
    save_workspace(ws_after)
    ws_after = load_workspace(ws_dir)

    p1_spouse_p2 = [
        r
        for r in ws_after.relationships
        if r.type == "spouse" and {r.person1, r.person2} == {"P1", "P2"}
    ]
    assert len(p1_spouse_p2) == 1
    assert p1_spouse_p2[0].provenance == "mixed"
    assert p1_spouse_p2[0].status == "proven"
    assert validate_workspace(ws_after) == []
    assert main(["research", "check", str(ws_dir)]) == 0


def test_find_candidates_variants_accents_dates_and_places(tmp_path: Path) -> None:
    ws_dir = tmp_path / "ws"
    assert main(["research", "init", str(ws_dir), "--title", "T", "--question", "Q"]) == 0
    ws = load_workspace(ws_dir)
    ws.people = [
        Person(
            id="P1",
            names=[PersonName(given="Giovanni", surname="Ferrè")],
            sex="M",
            living=False,
            provenance="document",
            origin=Origin(system="gedcom", ref="@I1@"),
        ),
        Person(
            id="P2",
            names=[PersonName(given="Juan", surname="Ferre")],
            sex="M",
            living=False,
            provenance="tree",
            origin=Origin(system="familysearch", ref="FS-1"),
        ),
        Person(
            id="P3",
            names=[PersonName(given="Giovanni", surname="Ferre")],
            sex="M",
            living=False,
            provenance="tree",
        ),
    ]
    ws.events = [
        Event(
            id="E1",
            type="birth",
            date="1820-05-01",
            date_quality="exact",
            place="Carignano, Torino, Italy",
            persons=[EventPerson(person="P1", role="principal")],
        ),
        Event(
            id="E2",
            type="birth",
            date="ABT 1821",
            date_quality="about",
            place="Carignano",
            persons=[EventPerson(person="P2", role="principal")],
        ),
        Event(
            id="E3",
            type="birth",
            date="1785",
            date_quality="exact",
            place="Carignano",
            persons=[EventPerson(person="P3", role="principal")],
        ),
    ]
    save_workspace(ws)

    cands = find_candidates(ws, min_score=0.6)
    assert len(cands) == 1
    assert {cands[0]["person1"], cands[0]["person2"]} == {"P1", "P2"}
    assert "same surname" in cands[0]["reasons"]
    assert "given name variant" in cands[0]["reasons"]

    # Merge P2 into P1 and verify multiple origins are preserved in origins list
    merge_people(ws, "P1", "P2")
    p1 = ws.person_by_id()["P1"]
    assert p1.provenance == "mixed"
    assert {(o.system, o.ref) for o in p1.origins} == {("gedcom", "@I1@"), ("familysearch", "FS-1")}
    assert len(p1.names) == 2
    assert validate_workspace(ws) == []


def test_cli_duplicates_and_merge_dry_run(tmp_path: Path, capsys) -> None:
    ws_dir = tmp_path / "ws_cli"
    shutil.copytree(EXAMPLE_DIR, ws_dir)
    assert main(["research", "import-gedcom", str(ws_dir), str(EXAMPLE_GED)]) == 0
    out = capsys.readouterr().out
    assert "possible duplicates: use radici research duplicates/merge" in out

    assert main(["research", "duplicates", str(ws_dir), "--min-score", "0.8", "--json"]) == 0
    dup_json = json.loads(capsys.readouterr().out)
    assert any(d["person1"] == "P1" and d["score"] >= 0.9 for d in dup_json)
    giovanni_dup = next(d for d in dup_json if d["person1"] == "P1")

    # Dry-run does not modify workspace
    assert (
        main(["research", "merge", str(ws_dir), "P1", giovanni_dup["person2"], "--dry-run"]) == 0
    )
    assert "[dry-run]" in capsys.readouterr().out
    assert giovanni_dup["person2"] in load_workspace(ws_dir).person_by_id()

    # Real merge removes duplicate and passes check
    assert main(["research", "merge", str(ws_dir), "P1", giovanni_dup["person2"]]) == 0
    assert giovanni_dup["person2"] not in load_workspace(ws_dir).person_by_id()
    assert main(["research", "check", str(ws_dir)]) == 0
