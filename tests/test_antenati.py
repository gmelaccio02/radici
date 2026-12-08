"""Tests for radici.providers.antenati (no network: fake client + HTML fixtures)."""
import argparse
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from radici.http import HttpError
from radici.providers import antenati

FIXTURES = Path(__file__).parent / "fixtures"


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class FakeSite:
    def __init__(self):
        self.min_interval = 0.0
        self.calls: list[str] = []
        self.search_pages = {"1": read("antenati_search_page1.html"), "2": read("antenati_search_page2.html")}
        self.details = {i: read(f"antenati_detail_{i}.html") for i in ("1001", "1002", "1003")}

    def get_text(self, url, use_cache=True):
        self.calls.append(url)
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        if parts.path == "/search-nominative/":
            return self.search_pages.get(query["s_page"][0], read("antenati_search_page3.html"))
        if parts.path == "/detail-nominative/":
            return self.details[query["s_id"][0]]
        if parts.path.startswith("/ark:"):
            return read("antenati_register_page.html")
        raise HttpError(url, 404, "not found")


def test_resolve_manifest_url_from_page_and_passthrough():
    site = FakeSite()
    url = antenati.resolve_manifest_url("https://antenati.cultura.gov.it/ark:/12657/an_ua15425066", site)
    assert url == "https://dam-antenati.cultura.gov.it/antenati/containers/w9Xx3Py/manifest"
    manifest = "https://dam-antenati.cultura.gov.it/antenati/containers/abc/manifest"
    assert antenati.resolve_manifest_url(manifest, site) == manifest
    assert len(site.calls) == 1


def test_resolve_manifest_url_missing():
    class Empty:
        min_interval = 0.5

        def get_text(self, url, use_cache=True):
            return "<html>nothing</html>"

    with pytest.raises(antenati.AntenatiError):
        antenati.resolve_manifest_url("https://antenati.cultura.gov.it/ark:/1/x", Empty())


def test_search_names_with_details_and_pagination():
    site = FakeSite()
    messages: list[str] = []
    records = antenati.search_names("Rossi", "Carignano", site, progress=messages.append)
    assert [r["id"] for r in records] == ["1001", "1002", "1003"]
    first = records[0]
    assert first["name"] == "ROSSI Giovanni"
    assert first["fields"][:3] == ["ROSSI Giovanni", "Nato", "Anno registro"]
    assert "Rossi Carlo" in first["fields"]
    assert first["ark_links"] == ["https://antenati.cultura.gov.it/ark:/12657/an_ua15425066/wl9eXmD"]
    assert first["detail_url"].endswith("detail-nominative/?s_id=1001")
    assert records[1]["ark_links"] == []
    assert messages[0] == "records found by the portal: 3"

    search_calls = [c for c in site.calls if "search-nominative" in c]
    assert len(search_calls) == 3  # page 3 has no new ids: stop
    query = parse_qs(urlsplit(search_calls[0]).query)
    assert query["cognome"] == ["Rossi"]
    assert query["s_facet_query"] == ['localita_ss:"Carignano"']
    assert query["s_page"] == ["1"]


def test_search_names_without_place_or_details():
    site = FakeSite()
    records = antenati.search_names("Rossi", None, site, fetch_details=False)
    assert [r["name"] for r in records] == ["ROSSI Giovanni", "ROSSI Maria", "ROSSI Pietro"]
    assert all("fields" not in r for r in records)
    assert not any("detail-nominative" in c for c in site.calls)
    assert "s_facet_query" not in urlsplit(site.calls[0]).query


def test_pace_never_below_minimum():
    site = FakeSite()
    antenati.search_names("Rossi", None, site, fetch_details=False)
    assert site.min_interval >= 0.3
    client = antenati.make_client(0.0)
    assert client.min_interval >= 0.3
    assert client.headers["Referer"].startswith("https://antenati.cultura.gov.it")
    assert "Mozilla" in client.headers["User-Agent"]


def test_is_antenati_url():
    assert antenati.is_antenati_url("https://antenati.cultura.gov.it/ark:/12657/an_ua1")
    assert antenati.is_antenati_url("https://dam-antenati.cultura.gov.it/antenati/containers/x/manifest")
    assert not antenati.is_antenati_url("https://example.org/manifest")


def test_cli_names_registers():
    parser = argparse.ArgumentParser()
    antenati.register(parser.add_subparsers())
    args = parser.parse_args(["names", "Rossi", "--place", "Carignano", "-o", "out.json", "--no-details"])
    assert (args.surname, args.place, args.output, args.no_details) == ("Rossi", "Carignano", "out.json", True)
    assert args.func is antenati._cmd_names
