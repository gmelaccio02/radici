"""Tests for `research relationship`, `research ancestors` and `research tree --sosa` (invented data)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from radici.cli import main
from radici.research.kinship import (
    ancestors_report,
    find_relationship,
    italian_degree,
    relationship_name,
    relationship_report,
)
from radici.research.model import (
    Event,
    EventPerson,
    Person,
    PersonName,
    Relationship,
    load_workspace,
)

# P1 Giovanni Rossi + P2 Maria Bianchi -> P3 Luigi, P4 Anna
# P3 -> P5 Carlo ; P4 -> P6 Teresa ; P6 -> P7 Paolo (from_tree link)
# P1 + P11 Rosa Neri -> P10 Pietro (half-brother of P3)
# P1 alone -> P12 Franco (other parent unknown)
# P13 Ugo Verdi: unrelated
PEOPLE = {
    "P1": ("Giovanni", "Rossi", "M"),
    "P2": ("Maria", "Bianchi", "F"),
    "P3": ("Luigi", "Rossi", "M"),
    "P4": ("Anna", "Rossi", "F"),
    "P5": ("Carlo", "Rossi", "M"),
    "P6": ("Teresa", "Gallo", "F"),
    "P7": ("Paolo", "Gallo", "M"),
    "P10": ("Pietro", "Rossi", "M"),
    "P11": ("Rosa", "Neri", "F"),
    "P12": ("Franco", "Rossi", "M"),
    "P13": ("Ugo", "Verdi", "M"),
}
LINKS = [
    ("P1", "P3"), ("P2", "P3"), ("P1", "P4"), ("P2", "P4"),
    ("P3", "P5"), ("P4", "P6"), ("P1", "P10"), ("P11", "P10"), ("P1", "P12"),
]


def _build(ws_dir: Path) -> None:
    assert main(["research", "init", str(ws_dir), "--title", "Rossi kin", "--question", "Q"]) == 0
    ws = load_workspace(ws_dir)
    for pid, (given, surname, sex) in PEOPLE.items():
        ws.people.append(
            Person(id=pid, names=[PersonName(given=given, surname=surname)], sex=sex, living=False, provenance="document")
        )
    for idx, (par, child) in enumerate(LINKS, start=1):
        ws.relationships.append(
            Relationship(id=f"R{idx}", type="parent", person1=par, person2=child, status="proven", provenance="document")
        )
    ws.relationships.append(
        Relationship(id="R99", type="parent", person1="P6", person2="P7", status="from_tree", provenance="tree")
    )
    ws.events.extend(
        [
            Event(id="E1", type="birth", date="1820", date_quality="exact", persons=[EventPerson("P1")]),
            Event(id="E2", type="baptism", date="ABT 1815", date_quality="about", persons=[EventPerson("P2")]),
            Event(id="E3", type="birth", date="1850-03-02", persons=[EventPerson("P3")]),
        ]
    )
    ws.save()


@pytest.fixture()
def ws_dir(tmp_path: Path) -> Path:
    d = tmp_path / "ws"
    _build(d)
    return d


def _first(ws_dir: Path, a: str, b: str, **kw):
    rep = relationship_report(load_workspace(ws_dir), a, b, **kw)
    return rep, rep["common_ancestors"][0] if rep["common_ancestors"] else None


def test_relationship_names_unit() -> None:
    assert relationship_name(1, 1, "M") == "brother"
    assert relationship_name(2, 2) == "first cousin"
    assert relationship_name(3, 4) == "second cousin once removed"
    assert relationship_name(4, 2) == "first cousin twice removed"
    assert relationship_name(1, 2, "M") == "uncle"
    assert relationship_name(1, 3, "F") == "great-aunt"
    assert relationship_name(2, 1, "F") == "niece"
    assert relationship_name(0, 3, "M") == "great-grandfather"
    assert relationship_name(2, 0, "U") == "grandchild"
    assert relationship_name(1, 1, "M", half=True) == "half-brother"
    assert italian_degree(2, 2)["degree"] == 4
    assert italian_degree(0, 3)["line"] == "retta"
    assert "sesto" in italian_degree(4, 3)["note"]


def test_siblings_cousins_uncle_and_degrees(ws_dir: Path) -> None:
    _, sib = _first(ws_dir, "P3", "P4")
    assert sib["relationship"] == "brother"
    assert {a["id"] for a in sib["ancestors"]} == {"P1", "P2"}
    assert sib["italian_civil_law"]["degree"] == 2
    assert sib["canonical_degree"] == 1

    _, cous = _first(ws_dir, "P5", "P6")
    assert cous["relationship"] == "first cousin"
    assert cous["italian_civil_law"] == {
        "degree": 4,
        "line": "collaterale",
        "label": "parentela in linea collaterale di 4° grado",
        "note": "",
    }
    assert cous["canonical_degree"] == 2
    assert [s["id"] for s in cous["path_from_person1"]] == ["P5", "P3", "P1"]

    _, unc = _first(ws_dir, "P3", "P6")
    assert unc["relationship"] == "uncle"
    assert unc["italian_civil_law"]["degree"] == 3

    _, rem = _first(ws_dir, "P5", "P7")
    assert rem["relationship"] == "first cousin once removed"
    assert rem["italian_civil_law"]["degree"] == 5


def test_direct_line(ws_dir: Path) -> None:
    _, item = _first(ws_dir, "P1", "P7")
    assert item["direct_line"] is True
    assert item["relationship"] == "great-grandfather"
    assert item["italian_civil_law"]["line"] == "retta"
    assert item["italian_civil_law"]["degree"] == 3
    _, back = _first(ws_dir, "P7", "P1")
    assert back["relationship"] == "great-grandson"


def test_half_relationships(ws_dir: Path) -> None:
    _, half = _first(ws_dir, "P3", "P10")
    assert half["half"] is True
    assert half["relationship"] == "half-brother"
    _, unknown = _first(ws_dir, "P3", "P12")
    assert unknown["half"] is False
    assert unknown["relationship"] == "brother"
    assert any("may be half" in n for n in unknown["notes"])


def test_no_common_ancestor_and_proven_only(ws_dir: Path, capsys) -> None:
    rep, item = _first(ws_dir, "P3", "P13")
    assert rep["found"] is False and item is None
    assert main(["research", "relationship", str(ws_dir), "P3", "P13"]) == 0
    assert "No common ancestor" in capsys.readouterr().out
    # P6->P7 is only from_tree: with --proven-only, P7 is disconnected
    rep, item = _first(ws_dir, "P1", "P7", proven_only=True)
    assert item is None
    assert main(["research", "relationship", str(ws_dir), "P1", "P1"]) == 1
    assert main(["research", "relationship", str(ws_dir), "P1", "P99"]) == 1


def test_multiple_mrca_groups_double_cousins(tmp_path: Path) -> None:
    d = tmp_path / "double"
    assert main(["research", "init", str(d), "--title", "T", "--question", "Q"]) == 0
    ws = load_workspace(d)
    for i in range(1, 11):
        ws.people.append(Person(id=f"P{i}", names=[PersonName(given=f"N{i}", surname="Rossi")], sex="M" if i % 2 else "F", living=False))
    # G1+G2 -> brothers P5,P7 ; G3+G4 -> sisters P6,P8 ; P5+P6 -> P9 ; P7+P8 -> P10
    links = [("P1", "P5"), ("P2", "P5"), ("P1", "P7"), ("P2", "P7"),
             ("P3", "P6"), ("P4", "P6"), ("P3", "P8"), ("P4", "P8"),
             ("P5", "P9"), ("P6", "P9"), ("P7", "P10"), ("P8", "P10")]
    for idx, (a, b) in enumerate(links, start=1):
        ws.relationships.append(Relationship(id=f"R{idx}", type="parent", person1=a, person2=b))
    ws.save()
    results = find_relationship(load_workspace(d), "P9", "P10")
    assert len(results) == 2
    assert {tuple(r.ancestors) for r in results} == {("P1", "P2"), ("P3", "P4")}
    assert all(r.d1 == 2 and r.d2 == 2 and not r.half for r in results)


def test_relationship_cli_json_and_html_escaped(ws_dir: Path, tmp_path: Path, capsys) -> None:
    ws = load_workspace(ws_dir)
    ws.people[0].names[0].given = "<script>alert(1)</script>"
    ws.save()
    out_html = tmp_path / "rel.html"
    assert main(["research", "relationship", str(ws_dir), "P5", "P6", "--json", "--html", str(out_html)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["common_ancestors"][0]["relationship"] == "first cousin"
    page = out_html.read_text(encoding="utf-8")
    assert "<script>" not in page
    assert "&lt;script&gt;" in page
    assert "http" not in page.replace("http://www.w3.org", "")
    assert main(["research", "relationship", str(ws_dir), "P5", "P6"]) == 0
    text = capsys.readouterr().out
    assert "gen 2: P1" in text and "art. 76" in text and "Canonical degree: 2" in text


def test_ancestors_sosa_furthest_missing(ws_dir: Path, capsys) -> None:
    rep = ancestors_report(load_workspace(ws_dir), "P5")
    by_sosa = {e["sosa"]: e["id"] for e in rep["ancestors"]}
    assert by_sosa == {1: "P5", 2: "P3", 4: "P1", 5: "P2"}
    assert rep["furthest"]["deepest_generation"] == 3
    earliest = rep["furthest"]["earliest_born"][0]
    assert earliest["id"] == "P2" and earliest["birth_approximate"] is True
    missing = {e["id"]: e["missing"] for e in rep["missing_parents"]}
    assert missing["P5"] == ["mother"]
    assert missing["P1"] == ["father", "mother"]

    assert main(["research", "ancestors", str(ws_dir), "P5", "--sosa", "--furthest", "--missing-parents"]) == 0
    out = capsys.readouterr().out
    assert "4. P1 Giovanni Rossi b. 1820" in out
    assert "~ABT 1815" in out
    assert "missing mother" in out
    assert main(["research", "ancestors", str(ws_dir), "P5", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["root"]["id"] == "P5"
    assert main(["research", "ancestors", str(ws_dir), "P404"]) == 1


def test_ancestors_unknown_sex_and_living(tmp_path: Path) -> None:
    d = tmp_path / "u"
    assert main(["research", "init", str(d), "--title", "T", "--question", "Q"]) == 0
    ws = load_workspace(d)
    ws.people.extend(
        [
            Person(id="P1", names=[PersonName(given="Lucia", surname="Rossi")], sex="F", living=True),
            Person(id="P2", names=[PersonName(given="Ada", surname="Rossi")], sex="U", living=False),
        ]
    )
    ws.relationships.append(Relationship(id="R1", type="parent", person1="P2", person2="P1"))
    ws.save()
    rep = ancestors_report(load_workspace(d), "P1")
    assert rep["ancestors"][0]["name"] == "Living person"
    assert rep["ancestors"][1]["sosa"] == 2
    assert any("unknown sex" in n for n in rep["notes"])


def test_tree_text_sosa(ws_dir: Path, capsys) -> None:
    assert main(["research", "tree", str(ws_dir), "--root", "P5", "--text", "--sosa"]) == 0
    out = capsys.readouterr().out
    assert "^ #2 P3" in out and "^ #4 P1" in out and "^ #5 P2" in out
    assert main(["research", "tree", str(ws_dir), "--root", "P5", "--text"]) == 0
    assert "#2" not in capsys.readouterr().out
