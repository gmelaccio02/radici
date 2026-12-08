from __future__ import annotations

from radici.providers.familysearch import collection_url, fulltext_url, search_url


def test_indexed_search_url_uses_discovered_parameters() -> None:
    url = search_url("Rossi", "Giovanni", "Bari", 1810, 1812, "123")
    assert url.startswith("https://www.familysearch.org/search/record/results?")
    assert "q.surname=Rossi" in url
    assert "q.givenName=Giovanni" in url
    assert "q.anyPlace=Bari" in url
    assert "birthLikePlace" not in url
    emigrant = search_url("Rossi", "Giovanni", "Argentina", birth_place="Italy")
    assert "q.anyPlace=Argentina" in emigrant and "q.birthLikePlace=Italy" in emigrant
    assert "q.recordYear.from=1810" in url
    assert "q.recordYear.to=1812" in url
    assert "f.collectionId=123" in url


def test_fulltext_and_collection_urls() -> None:
    url = fulltext_url("Giovanni OR Jean", "Bari", 1811, 1811, "123")
    assert "/search/full-text/results?" in url
    assert "q.text=Giovanni+OR+Jean" in url
    assert "q.recordPlace=Bari" in url
    assert collection_url("123").endswith("/search/collection/123")
