from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import pytest

from radici import cli
from radici.providers import fs_session
from radici.providers.fs_session import (
    AuthError,
    FamilySearchSession,
    build_fulltext_search_endpoint,
    build_indexed_search_endpoint,
    convert_tree_to_import,
    parse_film_items,
    parse_fulltext_results,
    parse_indexed_results,
)
from radici.research import gedcom_import

FIXTURES = Path(__file__).parent / "fixtures" / "familysearch"


class FakeCDPTransport:
    """In-memory CDP transport returning canned HTTP responses by URL substring."""

    def __init__(self, routes: dict[str, list[tuple[int, str]] | tuple[int, str]]) -> None:
        self.routes = {k: (list(v) if isinstance(v, list) else [v]) for k, v in routes.items()}
        self.calls: list[str] = []
        self.tabs: list[dict[str, Any]] = [
            {"type": "page", "url": "https://www.familysearch.org/", "webSocketDebuggerUrl": "ws://fake/1"}
        ]

    def list_targets(self, port: int) -> list[dict[str, Any]]:  # noqa: ARG002
        return self.tabs

    def new_tab(self, port: int, url: str) -> dict[str, Any]:  # noqa: ARG002
        tab = {"type": "page", "url": url, "webSocketDebuggerUrl": "ws://fake/new"}
        self.tabs.append(tab)
        return tab

    def evaluate(self, ws_url: str, expression: str, timeout: float = 120.0) -> Any:  # noqa: ARG002
        self.calls.append(expression)
        for needle, queue in self.routes.items():
            if needle in expression:
                status, body = queue.pop(0) if len(queue) > 1 else queue[0]
                return {"status": status, "body": body}
        return {"status": 404, "body": "not found"}


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_url_builders() -> None:
    idx = build_indexed_search_endpoint(
        surname="Rossi",
        given="Giovanni",
        birth_place="Carignano",
        any_place="Torino",
        year_from=1810,
        year_to=1812,
        collection="999",
        count=25,
    )
    assert idx.startswith("/service/search/hr/v2/personas?")
    assert "q.surname=Rossi" in idx
    assert "q.givenName=Giovanni" in idx
    assert "q.birthLikePlace=Carignano" in idx
    assert "q.anyPlace=Torino" in idx
    assert "q.anyDate.from=1810" in idx
    assert "q.anyDate.to=1812" in idx
    assert "f.collectionId=999" in idx
    assert "count=25" in idx

    ft = build_fulltext_search_endpoint("Giovanni Rossi", place="Carignano", year_from=1811, year_to=1811, collection="999")
    assert ft.startswith("/service/search/fulltext/search?")
    assert "q.text=Giovanni+Rossi" in ft
    assert ft.count("f.recordYear=1811") == 1
    span = build_fulltext_search_endpoint("Rossi", year_from=1850, year_to=1852)
    assert [p for p in span.split("&") if p.startswith("f.recordYear=")] == [
        "f.recordYear=1850", "f.recordYear=1851", "f.recordYear=1852"
    ]
    assert "q.recordPlace=Carignano" in ft
    assert "f.collectionId=999" in ft


def test_parse_search_and_fulltext_and_film_fixtures() -> None:
    idx_rows = parse_indexed_results(json.loads(_fixture("indexed_search.json")))
    assert len(idx_rows) == 1
    assert idx_rows[0]["name"] == "Giovanni Rossi"
    assert any("Birth: 12 Mar 1811, Carignano" in f for f in idx_rows[0]["facts"])
    assert "ParentChild:Marco Rossi" in idx_rows[0]["relationships"]
    assert "XXXX-0001" in idx_rows[0]["ark"]

    ft_rows = parse_fulltext_results(json.loads(_fixture("fulltext_search.json")), query_text="Giovanni Rossi")
    assert len(ft_rows) == 1
    assert ft_rows[0]["date"] == "1811"
    assert "Giovanni Rossi" in ft_rows[0]["snippets"][0]

    film_items = parse_film_items(json.loads(_fixture("film_waypoints.json")))
    assert len(film_items) == 2
    assert film_items[0]["n"] == 1
    assert "Nati 1811" in film_items[0]["title"]


def test_401_raises_auth_error() -> None:
    transport = FakeCDPTransport({"/platform/tree/persons/": (401, "Unauthorized")})
    session = FamilySearchSession(transport=transport)
    with pytest.raises(AuthError, match="radici fs login"):
        session.get_json("/platform/tree/persons/TEST-100")


def test_retry_on_429_with_backoff() -> None:
    sleeps: list[float] = []
    transport = FakeCDPTransport({
        "/service/search/hr/v2/personas": [
            (429, ""),
            (503, ""),
            (200, _fixture("indexed_search.json")),
        ]
    })
    session = FamilySearchSession(
        transport=transport,
        delay=0.0,
        backoff_base=1.5,
        sleep_fn=sleeps.append,
    )
    data = session.get_json("/service/search/hr/v2/personas?q.surname=Rossi")
    assert data["results"] == 1
    assert sleeps == [1.5, 3.0]


def test_convert_tree_to_import_preserves_living_and_parent_direction() -> None:
    tree_data = json.loads(_fixture("tree.json"))
    people, rels = convert_tree_to_import(tree_data)
    by_ref = {p["ref"]: p for p in people}
    assert by_ref["TEST-200"]["living"] is True
    assert by_ref["TEST-200"]["given"] == "Elena"
    assert by_ref["TEST-200"]["surname"] == "Moretti"
    assert by_ref["TEST-200"]["sex"] == "F"
    assert by_ref["TEST-100"]["living"] is False
    assert by_ref["TEST-100"]["birth"] == {"date": "1910", "date_quality": "exact", "place": "Carignano, Italy"}
    assert by_ref["TEST-100"]["death"] == {"date": "1975", "date_quality": "exact", "place": "Torino, Italy"}

    assert {"type": "parent", "from_ref": "TEST-100", "to_ref": "TEST-200"} in rels
    assert {"type": "parent", "from_ref": "TEST-101", "to_ref": "TEST-200"} in rels
    assert {"type": "spouse", "from_ref": "TEST-100", "to_ref": "TEST-101"} in rels


def test_cli_tree_import_image_and_search(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    fake_jpg = b"\xff\xd8\xff\xe0FAKEJPEG"
    transport = FakeCDPTransport({
        "/service/search/hr/v2/personas": (200, _fixture("indexed_search.json")),
        "/service/search/fulltext/search": (200, _fixture("fulltext_search.json")),
        "/platform/records/collections/999/waypoints": (200, _fixture("film_waypoints.json")),
        "/das/v2/3:1:3Q9M-0000-0001": (200, json.dumps({"apid": "TH-123-456"})),
        "/service/records/storage/dascloud/das/v2/TH-123-456/dist.jpg": (200, base64.b64encode(fake_jpg).decode("ascii")),
        "/platform/tree/persons/TEST-100": (200, _fixture("person.json")),
        "/platform/tree/ancestry": (200, _fixture("tree.json")),
    })
    monkeypatch.setattr(fs_session, "FamilySearchSession", lambda **kw: FamilySearchSession(transport=transport, **kw))

    imported: dict[str, Any] = {}

    def fake_import_records(directory: str, people: list[dict[str, Any]], relationships: list[dict[str, str]], **kwargs: Any) -> None:
        imported["directory"] = directory
        imported["people"] = people
        imported["relationships"] = relationships
        imported["kwargs"] = kwargs

    monkeypatch.setattr(gedcom_import, "import_records", fake_import_records, raising=False)

    search_out = tmp_path / "search.json"
    assert cli.main(["fs", "search", "--surname", "Rossi", "-o", str(search_out)]) == 0
    assert search_out.exists()
    assert "Giovanni Rossi" in capsys.readouterr().out

    assert cli.main(["fs", "fulltext", "Rossi", "--json"]) == 0
    ft_out = json.loads(capsys.readouterr().out)
    assert ft_out["results"] == 1

    assert cli.main(["fs", "film", "999", "--from-image", "2", "--to-image", "2", "--list"]) == 0
    assert "Matrimoni 1811" in capsys.readouterr().out

    img_out = tmp_path / "page.jpg"
    assert cli.main(["fs", "image", "https://www.familysearch.org/ark:/61903/3:1:3Q9M-0000-0001", "-o", str(img_out)]) == 0
    assert img_out.read_bytes() == fake_jpg

    assert cli.main(["fs", "person", "TEST-100"]) == 0
    assert "Giovanni Rossi" in capsys.readouterr().out

    ws_dir = tmp_path / "research_ws"
    assert cli.main(["fs", "tree", "TEST-200", "--generations", "2", "--import", str(ws_dir)]) == 0
    assert imported["directory"] == str(ws_dir)
    assert imported["kwargs"]["system"] == "familysearch"
    assert imported["kwargs"]["provenance"] == "tree"
    assert len(imported["people"]) == 3


def test_film_data_and_dgs_numbers() -> None:
    from radici.providers.fs_session import film_title, is_dgs_number, parse_film_data

    assert is_dgs_number("004567890") and is_dgs_number("123456789")
    assert not is_dgs_number("2043436")  # a collection ID, not a film
    data = {
        "images": [
            "https://familysearch.org/ark:/61903/3:1:TEST-AAA1/image.xml",
            "https://familysearch.org/ark:/61903/3:1:TEST-AAA2/image.xml",
        ],
        "catalogs": [{"data": {"title": [{"text": "Registri parrocchiali (Esempio)"}]}}],
    }
    items = parse_film_data(data)
    assert [it["n"] for it in items] == [1, 2]
    assert items[1]["ark"] == "3:1:TEST-AAA2"
    assert items[1]["url"].endswith("/ark:/61903/3:1:TEST-AAA2")
    assert film_title(data) == "Registri parrocchiali (Esempio)"


def test_formal_dates_become_radici_dates() -> None:
    from radici.providers.fs_session import _importable_date, formal_to_gedcom

    assert formal_to_gedcom("+1807-07-04") == "4 JUL 1807"
    assert formal_to_gedcom("A+1807") == "ABT 1807"
    assert formal_to_gedcom("+1800/+1810") == "BET 1800 AND 1810"
    assert formal_to_gedcom("/+1810") == "BEF 1810"
    assert _importable_date("+1821-08-30", "30 de agosto de 1821") == {"date": "1821-08-30", "date_quality": "exact"}
    # a localized date without a standard form is left empty, never guessed
    assert _importable_date("", "30 de agosto de 1821")["date"] == ""


def test_pedigree_numbers_rebuild_links() -> None:
    from radici.providers.fs_session import convert_tree_to_import

    def person(pid: str, asc: str = "", desc: str = "") -> dict:
        display = {"name": pid}
        if asc:
            display["ascendancyNumber"] = asc
        if desc:
            display["descendancyNumber"] = desc
        return {"id": pid, "living": False, "display": display, "names": []}

    ancestry = {"persons": [person("ROOT", "1"), person("WIFE", "1-S"), person("DAD", "2"), person("MUM", "3"),
                            person("GDAD", "4")]}
    _, links = convert_tree_to_import(ancestry, "ancestry")
    pairs = {(lk["type"], lk["from_ref"], lk["to_ref"]) for lk in links}
    assert ("parent", "DAD", "ROOT") in pairs and ("parent", "MUM", "ROOT") in pairs
    assert ("parent", "GDAD", "DAD") in pairs
    assert ("spouse", "DAD", "MUM") in pairs

    descendancy = {"persons": [person("ROOT", desc="1"), person("WIFE", desc="1-S1"), person("KID", desc="1.1"),
                               person("KIDWIFE", desc="1.1-S1"), person("GRANDKID", desc="1.1.1")]}
    _, links = convert_tree_to_import(descendancy, "descendancy")
    pairs = {(lk["type"], lk["from_ref"], lk["to_ref"]) for lk in links}
    assert {("parent", "ROOT", "KID"), ("parent", "WIFE", "KID"), ("parent", "KID", "GRANDKID")} <= pairs
    assert ("spouse", "ROOT", "WIFE") in pairs
