"""Tests for tree reconstruction (`radici research tree`)."""
from __future__ import annotations

from pathlib import Path

from radici.cli import main
from radici.research.gedcom import validate_gedcom
from radici.research.model import (
    Assertion,
    Origin,
    Person,
    PersonName,
    Relationship,
    Source,
    load_workspace,
    validate_workspace,
)


def _build_sample_tree(ws_dir: Path) -> None:
    assert main(["research", "init", str(ws_dir), "--title", "Rossi Tree", "--question", "Q"]) == 0
    ws = load_workspace(ws_dir)
    ws.sources.append(Source(id="S1", citation="Parish Births 1855", kind="original"))
    ws.assertions.append(Assertion(id="A1", source="S1", statement="Giovanni is father of Luigi", person="P3"))

    ws.people.extend(
        [
            Person(id="P1", names=[PersonName(given="Pietro", surname="Rossi")], sex="M", living=False, provenance="tree"),
            Person(id="P2", names=[PersonName(given="Anna", surname="Ferrero")], sex="F", living=False, provenance="user"),
            Person(id="P3", names=[PersonName(given="Giovanni", surname="Rossi")], sex="M", living=False, provenance="document"),
            Person(id="P4", names=[PersonName(given="Maria", surname="Bianchi")], sex="F", living=False, provenance="document"),
            Person(id="P5", names=[PersonName(given="Luigi", surname="Rossi")], sex="M", living=False, provenance="document"),
            Person(id="P6", names=[PersonName(given="Secret", surname="Rossi")], sex="F", living=True, provenance="tree", origin=Origin("gedcom", "@I6@")),
        ]
    )
    ws.relationships.extend(
        [
            Relationship(id="R1", type="parent", person1="P1", person2="P3", status="from_tree", provenance="tree"),
            Relationship(id="R2", type="parent", person1="P2", person2="P3", status="from_user", provenance="user"),
            Relationship(id="R3", type="parent", person1="P3", person2="P5", status="proven", provenance="document", assertions=["A1"]),
            Relationship(id="R4", type="parent", person1="P4", person2="P5", status="conflict", provenance="mixed"),
            Relationship(id="R5", type="parent", person1="P5", person2="P6", status="from_tree", provenance="tree"),
        ]
    )
    ws.save()


def test_tree_text_html_gedcom_and_outdir(tmp_path: Path, capsys) -> None:
    ws_dir = tmp_path / "ws"
    _build_sample_tree(ws_dir)

    out_dir = tmp_path / "sub_ws"
    out_ged = tmp_path / "sub.ged"
    out_html = tmp_path / "tree.html"

    rc = main(
        [
            "research",
            "tree",
            str(ws_dir),
            "--root",
            "P3",
            "--ancestors",
            "1",
            "--descendants",
            "2",
            "-o",
            str(out_dir),
            "--gedcom",
            str(out_ged),
            "--html",
            str(out_html),
            "--text",
        ]
    )
    assert rc == 0
    stdout = capsys.readouterr().out
    assert "Giovanni Rossi" in stdout
    assert "[proven]" in stdout
    assert "from tree" in stdout
    assert "from user" in stdout
    assert "Living person" in stdout
    assert "Secret" not in stdout

    # Subset workspace is valid
    sub_ws = load_workspace(out_dir)
    assert validate_workspace(sub_ws) == []
    assert {p.id for p in sub_ws.people} == {"P1", "P2", "P3", "P5", "P6"}

    # Subset GEDCOM is valid and redacts P6
    ged_text = out_ged.read_text(encoding="utf-8")
    assert validate_gedcom(ged_text) == []
    assert "Secret" not in ged_text

    # HTML tree has SVG, legend, colors, and redacts P6
    html_text = out_html.read_text(encoding="utf-8")
    assert "<svg" in html_text
    assert "proven" in html_text
    assert "from tree" in html_text
    assert "conflict" in html_text
    assert "Living person" in html_text
    assert "Secret" not in html_text


def test_tree_line_and_proven_only(tmp_path: Path, capsys) -> None:
    ws_dir = tmp_path / "ws_filter"
    _build_sample_tree(ws_dir)

    # Paternal line from P5 should include P3 (father) and P1 (paternal grandfather), not P4 (mother)
    assert main(["research", "tree", str(ws_dir), "--root", "P5", "--ancestors", "2", "--line", "paternal", "--text"]) == 0
    out_pat = capsys.readouterr().out
    assert "P1 Pietro Rossi" in out_pat
    assert "P3 Giovanni Rossi" in out_pat
    assert "Maria Bianchi" not in out_pat

    # Maternal line from P5 should include P4 (mother), not P3 (father)
    assert main(["research", "tree", str(ws_dir), "--root", "P5", "--ancestors", "2", "--line", "maternal", "--text"]) == 0
    out_mat = capsys.readouterr().out
    assert "P4 Maria Bianchi" in out_mat
    assert "P3 Giovanni Rossi" not in out_mat

    # --proven-only from P5 should keep P3 (proven link R3) and exclude P4 (conflict R4) and P6 (from_tree R5)
    assert main(["research", "tree", str(ws_dir), "--root", "P5", "--proven-only", "--text"]) == 0
    out_prov = capsys.readouterr().out
    assert "P3 Giovanni Rossi" in out_prov
    assert "Maria Bianchi" not in out_prov
    assert "Living person" not in out_prov
