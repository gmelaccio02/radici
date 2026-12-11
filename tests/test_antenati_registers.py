from __future__ import annotations

import json
import urllib.parse
from pathlib import Path

import pytest

from radici import cli
from radici.http import HttpError
from radici.providers import antenati
from radici.providers.antenati import classify_register, parse_registry_page, registry_search_url, search_registers

FIX = Path(__file__).parent / "fixtures" / "antenati_registry"


class FakeClient:
    def __init__(self, blocked: bool = False):
        self.min_interval = 0.0
        self.urls: list[str] = []
        self.blocked = blocked

    def get_text(self, url: str, use_cache: bool = True) -> str:  # noqa: ARG002
        self.urls.append(url)
        if self.blocked:
            raise HttpError(url, 403, "Forbidden")
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        year = query.get("anno")
        page = query.get("s_page", "1")
        path = FIX / f"carignano_{year}_p{page}.html"
        return path.read_text(encoding="utf-8") if path.is_file() else "<html>0 risultati</html>"


def test_parse_registry_page_fields_and_total():
    registers, total = parse_registry_page((FIX / "carignano_1811_p1.html").read_text(encoding="utf-8"))
    assert total == 7
    assert [r["id"] for r in registers] == ["90000001", "90000002", "90000003", "90000004", "90000005"]
    first = registers[0]
    assert first["type"] == "Nati"
    assert first["title"] == "1811"
    assert first["signature"] == "9"
    assert first["archive"] == "Archivio di Stato di Torino"
    assert first["context"] == "Stato civile napoleonico > Carignano"
    assert first["ark_url"] == "https://antenati.cultura.gov.it/ark:/12657/an_ua90000001"
    assert registers[1]["part"] == "Parte II"
    assert registers[2]["is_index"] and registers[2]["index_kind"] == "index"


def test_parse_registry_unescapes_and_strips_markup():
    registers, _ = parse_registry_page((FIX / "carignano_1811_p2.html").read_text(encoding="utf-8"))
    odd = registers[1]
    # escaped markup in the page stays literal text, never markup
    assert odd["context"] == "Stato civile napoleonico > Carignano <b>"
    assert odd["title"] == "1811 & vol. 2"
    assert odd["part"] == "Vol 2"


def test_classify_register():
    assert classify_register("1866-1875", "Indici decennali")["index_kind"] == "decennial"
    assert classify_register("1811", "Nati")["is_index"] is False
    assert classify_register("1811", "Nati")["part"] is None
    assert classify_register("1810-1811", "Nati")["years"] == [1810, 1811]


def test_search_url_encodes_archive_facet():
    url = registry_search_url("Carignano", 1811, "Archivio di Stato di Torino", page=2)
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    assert query == {
        "localita": "Carignano",
        "anno": "1811",
        "s_facet_query": 'conservatore_s:"Archivio di Stato di Torino"',
        "s_page": "2",
    }
    assert "+" not in url


def test_search_registers_lists_all_pages_and_look_back():
    client = FakeClient()
    result = search_registers("Carignano", 1811, client=client)
    ids = {r["id"] for r in result["registers"]}
    # every 1811 register across both pages, plus the 1810-1811 volume and the decennial index,
    # but not the 1810-only register found by the look-back query
    assert ids == {f"9000000{i}" for i in range(1, 8)} | {"90000010", "90000012"}
    assert result["total_reported"] == 7
    assert client.min_interval >= antenati.REGISTRY_MIN_INTERVAL
    assert sum("anno=1811" in u for u in client.urls) == 2


def test_search_registers_type_and_archive_filters():
    result = search_registers("Carignano", 1811, kind="nati", archive="Archivio di Stato di Torino", client=FakeClient())
    ids = {r["id"] for r in result["registers"]}
    assert ids == {"90000001", "90000002", "90000003", "90000010", "90000012"}
    result = search_registers("Carignano", 1811, kind="matrimoni", client=FakeClient(), look_back=0)
    assert {r["type"] for r in result["registers"]} == {"Matrimoni", "Matrimoni, pubblicazioni"}


def test_search_registers_count_images(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(antenati, "resolve_manifest_url", lambda url, c: url + "/manifest")

    class M:
        canvases = [1, 2, 3]

    import radici.providers.iiif as iiif

    monkeypatch.setattr(iiif, "load_manifest", lambda url, c: M())
    result = search_registers("Carignano", 1811, kind="nati", client=client, look_back=0, count_images=True)
    assert all(r["images"] == 3 and r["manifest_url"].endswith("/manifest") for r in result["registers"])


def test_challenge_page_is_reported_as_block(tmp_path):
    class Challenge(FakeClient):
        def get_text(self, url, use_cache=True):
            return (FIX / "challenge.html").read_text(encoding="utf-8")

    with pytest.raises(HttpError) as info:
        search_registers("Carignano", 1811, client=Challenge())
    assert info.value.status == 403


def test_cli_registers_json(monkeypatch, capsys):
    monkeypatch.setattr(antenati, "make_client", lambda *a, **k: FakeClient())
    assert cli.main(["antenati", "registers", "--place", "Carignano", "--year", "1811", "--type", "nati", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["query"]["type"] == "nati"
    assert any(r["index_kind"] == "decennial" for r in data["registers"])


def test_cli_registers_text_flags_indexes(monkeypatch, capsys):
    monkeypatch.setattr(antenati, "make_client", lambda *a, **k: FakeClient())
    assert cli.main(["antenati", "registers", "-p", "Carignano", "-y", "1811"]) == 0
    out = capsys.readouterr().out
    assert "[INDEX] Nati, indice" in out
    assert "[DECENNIAL INDEX]" in out
    assert "Index registers listed: 2." in out


def test_cli_registers_blocked_without_browser(monkeypatch, capsys):
    from radici.providers import antenati_browser as ab

    monkeypatch.setattr(antenati, "make_client", lambda *a, **k: FakeClient(blocked=True))
    monkeypatch.setattr(ab.AntenatiBrowserSession, "is_browser_running", lambda self: False)
    assert cli.main(["antenati", "registers", "-p", "Carignano", "-y", "1811"]) == 1
    assert "radici antenati browser" in capsys.readouterr().err


def test_cli_registers_falls_back_to_running_browser(monkeypatch, capsys):
    from radici.providers import antenati_browser as ab

    monkeypatch.setattr(antenati, "make_client", lambda *a, **k: FakeClient(blocked=True))
    monkeypatch.setattr(ab.AntenatiBrowserSession, "is_browser_running", lambda self: True)
    monkeypatch.setattr(ab, "BrowserClient", lambda session: FakeClient())
    assert cli.main(["antenati", "registers", "-p", "Carignano", "-y", "1811", "--json"]) == 0
    captured = capsys.readouterr()
    assert "dedicated browser session" in captured.err
    assert json.loads(captured.out)["registers"]
