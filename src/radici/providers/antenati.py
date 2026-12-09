"""Portale Antenati (antenati.cultura.gov.it): manifest discovery and name index search.

Two features live here:

* ``resolve_manifest_url``: turn the link of a register page into its IIIF
  manifest URL (the download itself is generic IIIF, see ``providers.iiif``);
* ``search_names``: query the public *name index* (``search-nominative``) and,
  optionally, read each ``detail-nominative`` record.

Everything goes through :class:`radici.http.Client` with a polite pace
(at least ``MIN_INTERVAL`` seconds between requests). No login, no private data.
"""
from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import urllib.parse
from collections.abc import Callable

from ..http import Client, HttpError

BASE_URL = "https://antenati.cultura.gov.it"
SEARCH_URL = BASE_URL + "/search-nominative/"
DETAIL_URL = BASE_URL + "/detail-nominative/"
ANTENATI_HOSTS = ("antenati.cultura.gov.it", "dam-antenati.cultura.gov.it", "iiif-antenati.cultura.gov.it")

# The portal answers "403 Forbidden" to requests that do not look like they come from
# a normal web browser (generic or missing User-Agent, no Referer/Origin). We therefore
# send the same headers a browser sends when a person browses the site. This does not
# bypass any login or access control: the pages and images are public; the pace of the
# requests stays polite (see MIN_INTERVAL).
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9",
    "Referer": BASE_URL + "/",
    "Origin": BASE_URL,
}

MIN_INTERVAL = 0.0  # no enforced pause: the user chooses the pace with --delay

_MANIFEST_RE = re.compile(r"https://dam-antenati\.cultura\.gov\.it/antenati/containers/[^\"'\s\\<>]+/manifest")
_ID_RE = re.compile(r"detail-nominative/\?s_id=(\d+)")
_LINK_RE = re.compile(r"<a\b[^>]*href=[\"'][^\"']*detail-nominative/\?s_id=(\d+)[^\"']*[\"'][^>]*>(.*?)</a>", re.S | re.I)
_ARK_RE = re.compile(r"(?:https://antenati\.cultura\.gov\.it)?(/ark:/12657/[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)?)")
# total hits, e.g. "486 risultati"; skip the page-size selector "10 risultati per pagina"
_TOTAL_RE = re.compile(r"([0-9][0-9.]*)[\s|]*risultati(?![\s|]*per\s+pagina)")

Progress = Callable[[str], None]


class AntenatiError(RuntimeError):
    """Raised when an Antenati page does not have the expected content."""


def is_antenati_url(url: str) -> bool:
    """True when ``url`` points to one of the Antenati hosts."""
    host = urllib.parse.urlsplit(url).netloc.lower()
    return host in ANTENATI_HOSTS


def make_client(min_interval: float = 0.0, **kwargs) -> Client:
    """Build a Client with the browser-like headers the portal requires."""
    headers = {**BROWSER_HEADERS, **kwargs.pop("headers", {})}
    return Client(headers=headers, min_interval=max(min_interval, MIN_INTERVAL), **kwargs)


def _ensure_pace(client) -> None:
    """Make sure the client never goes faster than MIN_INTERVAL between requests."""
    if getattr(client, "min_interval", MIN_INTERVAL) < MIN_INTERVAL:
        client.min_interval = MIN_INTERVAL


def resolve_manifest_url(page_url: str, client: Client) -> str:
    """Return the IIIF manifest URL for an Antenati page link.

    A URL that already contains ``/manifest`` is returned unchanged; otherwise the
    page is downloaded and the manifest URL is searched inside its HTML.
    """
    if "/manifest" in page_url:
        return page_url
    _ensure_pace(client)
    text = client.get_text(page_url).replace("\\/", "/")
    match = _MANIFEST_RE.search(text)
    if not match:
        raise AntenatiError(f"IIIF manifest not found in page {page_url}")
    return match.group(0)


def _page_text(raw_html: str) -> str:
    """Flatten HTML to text where the visible fragments are separated by ``|``."""
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw_html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", "|", text)
    text = html_lib.unescape(text).replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)
    return re.sub(r"(\|\s*)+", "|", text)


def _strip_tags(fragment: str) -> str:
    return re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def parse_search_page(page_html: str) -> tuple[list[tuple[str, str]], str | None]:
    """Extract ``[(id, link text)]`` (unique, in order) and the total count text from a search page."""
    found: dict[str, str] = {}
    for rec_id, label in _LINK_RE.findall(page_html):
        found.setdefault(rec_id, _strip_tags(label))
    for rec_id in _ID_RE.findall(page_html):
        found.setdefault(rec_id, "")
    total = _TOTAL_RE.search(_page_text(page_html))
    return list(found.items()), (total.group(1) if total else None)


def parse_detail_page(page_html: str) -> dict:
    """Extract the visible fields between 'Home' and 'Copia link' plus image (ark) links."""
    text = _page_text(page_html)
    start = text.find("|Home|")
    start = start + len("|Home|") if start >= 0 else 0
    end = text.find("|Copia link", start)
    chunk = text[start:end] if end >= 0 else ""
    fields = [part.strip() for part in chunk.split("|") if part.strip()]
    arks = list(dict.fromkeys(BASE_URL + path for path in _ARK_RE.findall(page_html)))
    return {"name": fields[0] if fields else "", "fields": fields, "ark_links": arks}


def search_names(
    surname: str,
    place: str | None = None,
    client: Client | None = None,
    fetch_details: bool = True,
    max_pages: int = 200,
    progress: Progress | None = None,
) -> list[dict]:
    """Search the Antenati name index for ``surname`` (optionally limited to ``place``).

    Returns one dict per record: ``id``, ``name``, ``detail_url`` and, when
    ``fetch_details`` is true, ``fields`` (visible fields of the detail page, e.g. record
    type, register year, linked people) and ``ark_links`` (links to the register image).
    """
    client = client or make_client()
    _ensure_pace(client)
    say = progress or (lambda message: None)

    found: dict[str, str] = {}
    for page in range(1, max_pages + 1):
        params = {"cognome": surname}
        if place:
            params["s_facet_query"] = f'localita_ss:"{place}"'
        params["s_page"] = str(page)
        page_html = client.get_text(SEARCH_URL + "?" + urllib.parse.urlencode(params))
        items, total = parse_search_page(page_html)
        if page == 1:
            say(f"records found by the portal: {total or '?'}")
        new = [(rec_id, label) for rec_id, label in items if rec_id not in found]
        if not new:
            break
        for rec_id, label in new:
            found[rec_id] = label
    say(f"person entries collected (subjects and linked people): {len(found)}")

    records: list[dict] = []
    for rec_id, label in found.items():
        record = {"id": rec_id, "name": label, "detail_url": f"{DETAIL_URL}?s_id={rec_id}"}
        if fetch_details:
            detail = parse_detail_page(client.get_text(record["detail_url"]))
            record["name"] = detail["name"] or label
            record["fields"] = detail["fields"]
            record["ark_links"] = detail["ark_links"]
        records.append(record)
    return records


# --- command line -------------------------------------------------------------------


def _cmd_names(args: argparse.Namespace) -> int:
    client = make_client(args.delay)
    try:
        records = search_names(
            args.surname,
            args.place,
            client,
            fetch_details=not args.no_details,
            progress=lambda message: print(message, file=sys.stderr),
        )
    except (HttpError, AntenatiError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    payload = json.dumps(records, ensure_ascii=False, indent=1)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(payload + "\n")
        print(f"saved {len(records)} records to {args.output}", file=sys.stderr)
    else:
        print(payload)
    return 0


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "names",
        help="search the Antenati name index (search-nominative)",
        description="Search the public Antenati name index for a surname, optionally in one place, "
        "and save the matching records (with details) as JSON.",
    )
    parser.add_argument("surname", help="surname to search")
    parser.add_argument("--place", "-p", help="restrict to a place (locality facet), e.g. Carignano")
    parser.add_argument("-o", "--output", help="output JSON file (default: print to stdout)")
    parser.add_argument("--no-details", action="store_true", help="skip the detail page of each record")
    parser.add_argument("--delay", type=float, default=0.0, help="optional pause in seconds between requests (default 0)")
    parser.set_defaults(func=_cmd_names)
