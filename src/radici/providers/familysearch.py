"""Build FamilySearch search links to open in a browser (alternative to ``radici fs``); never makes network requests."""
from __future__ import annotations

import argparse
import json
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import urlencode

SEARCH_URL = "https://www.familysearch.org/search/record/results"
FULLTEXT_URL = "https://www.familysearch.org/search/full-text/results"


def _url(base: str, params: dict[str, str | None]) -> str:
    return f"{base}?{urlencode({key: value for key, value in params.items() if value})}"


def search_url(
    surname: str,
    given: str | None = None,
    place: str | None = None,
    year_from: str | int | None = None,
    year_to: str | int | None = None,
    collection: str | None = None,
    birth_place: str | None = None,
) -> str:
    """Build a FamilySearch indexed-record search URL without requesting it.

    ``place`` matches any place in the record (residence, event, arrival...);
    ``birth_place`` is only for the birthplace, which for emigrants is usually
    a different country from where the record was made.
    """
    return _url(SEARCH_URL, {
        "q.surname": surname,
        "q.givenName": given,
        "q.birthLikePlace": birth_place,
        "q.anyPlace": place,
        "q.recordYear.from": str(year_from) if year_from else None,
        "q.recordYear.to": str(year_to) if year_to else None,
        "f.collectionId": collection,
    })


def fulltext_url(
    text: str,
    place: str | None = None,
    year_from: str | int | None = None,
    year_to: str | int | None = None,
    collection: str | None = None,
) -> str:
    """Build a FamilySearch full-text search URL without requesting it."""
    return _url(FULLTEXT_URL, {
        "q.text": text,
        "q.recordPlace": place,
        "q.recordYear.from": str(year_from) if year_from else None,
        "q.recordYear.to": str(year_to) if year_to else None,
        "f.collectionId": collection,
    })


def collection_url(collection: str) -> str:
    """Build the public collection landing-page URL without requesting it."""
    return f"https://www.familysearch.org/search/collection/{collection}"


def _variants(given: str) -> Iterable[str]:
    data_path = Path(__file__).parents[1] / "data" / "name_variants.json"
    variants = json.loads(data_path.read_text(encoding="utf-8"))
    values = variants.get(given.casefold(), [given])
    seen: set[str] = set()
    for value in [given, *values]:
        if value.casefold() not in seen:
            seen.add(value.casefold())
            yield value


def _command(args: argparse.Namespace) -> int:
    names = _variants(args.given) if args.variants and args.given else [args.given]
    for name in names:
        print(search_url(args.surname, name, args.place, args.year_from, args.year_to, args.collection, args.birth_place))
    if args.fulltext:
        print(fulltext_url(args.fulltext, args.place, args.year_from, args.year_to, args.collection))
    if args.collection:
        print(collection_url(args.collection))
    return 0


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("fs-links", help="print FamilySearch search links to open in a browser (alternative to `radici fs`)")
    parser.add_argument("--surname", required=True)
    parser.add_argument("--given")
    parser.add_argument("--place", help="any place in the record (event, residence, arrival)")
    parser.add_argument("--birth-place", help="birthplace only, e.g. the home town of an emigrant")
    parser.add_argument("--from", dest="year_from", type=int)
    parser.add_argument("--to", dest="year_to", type=int)
    parser.add_argument("--collection")
    parser.add_argument("--fulltext")
    parser.add_argument("--variants", action="store_true")
    parser.set_defaults(func=_command)
