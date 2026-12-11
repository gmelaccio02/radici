"""Portale Antenati (antenati.cultura.gov.it): manifest discovery, name index and register search.

Three features live here:

* ``resolve_manifest_url``: turn the link of a register page into its IIIF
  manifest URL (the download itself is generic IIIF, see ``providers.iiif``);
* ``search_names``: query the public *name index* (``search-nominative``) and,
  optionally, read each ``detail-nominative`` record;
* ``search_registers``: list *every* register of a place and year from the public register
  search (``search-registry``): yearly volumes, parts, separate index registers and
  decennial indexes. A year usually has several registers; looking at only one of them
  is the classic way to conclude wrongly that "this year has no index".

Everything goes through :class:`radici.http.Client`. No login, no private data.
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
REGISTRY_URL = BASE_URL + "/search-registry/"
DETAIL_URL = BASE_URL + "/detail-nominative/"
ANTENATI_HOSTS = ("antenati.cultura.gov.it", "dam-antenati.cultura.gov.it", "iiif-antenati.cultura.gov.it")

# Standard browser request headers expected by Portale Antenati endpoints.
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
REGISTRY_MIN_INTERVAL = 2.0  # register listing: never faster than one request every 2 s

_MANIFEST_RE = re.compile(r"https://dam-antenati\.cultura\.gov\.it/antenati/containers/[^\"'\s\\<>]+/manifest")
_ID_RE = re.compile(r"detail-nominative/\?s_id=(\d+)")
_LINK_RE = re.compile(r"<a\b[^>]*href=[\"'][^\"']*detail-nominative/\?s_id=(\d+)[^\"']*[\"'][^>]*>(.*?)</a>", re.S | re.I)
_ARK_RE = re.compile(r"(?:https://antenati\.cultura\.gov\.it)?(/ark:/12657/[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)?)")
# total hits, e.g. "486 risultati"; skip the page-size selector "10 risultati per pagina"
_TOTAL_RE = re.compile(r"([0-9][0-9.]*)[\s|]*risultati(?![\s|]*per\s+pagina)")

Progress = Callable[[str], None]


class AntenatiError(RuntimeError):
    """Raised when a Portale Antenati page does not have the expected content."""


def is_antenati_url(url: str) -> bool:
    """True when ``url`` points to one of the Portale Antenati hosts."""
    host = urllib.parse.urlsplit(url).netloc.lower()
    return host in ANTENATI_HOSTS


def make_client(min_interval: float = 0.0, **kwargs) -> Client:
    """Build a Client configured for Portale Antenati."""
    headers = {**BROWSER_HEADERS, **kwargs.pop("headers", {})}
    return Client(headers=headers, min_interval=max(min_interval, MIN_INTERVAL), **kwargs)


def _ensure_pace(client) -> None:
    """Make sure the client never goes faster than MIN_INTERVAL between requests."""
    if getattr(client, "min_interval", MIN_INTERVAL) < MIN_INTERVAL:
        client.min_interval = MIN_INTERVAL


def resolve_manifest_url(page_url: str, client: Client) -> str:
    """Return the IIIF manifest URL for a Portale Antenati page link.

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
    """Search the Portale Antenati name index for ``surname`` (optionally limited to ``place``).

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


# --- register search (search-registry) ----------------------------------------------

_ITEM_SPLIT_RE = re.compile(r"<li\b[^>]*class=[\"'][^\"']*\bsearch-item\b[^\"']*[\"']", re.I)
_ITEM_ID_RE = re.compile(r"data-id=[\"'](\d+)[\"']")
_ITEM_ARK_RE = re.compile(r"href=[\"']((?:https://antenati\.cultura\.gov\.it)?/ark:/12657/[A-Za-z0-9_]+)/?[\"']")
_ITEM_TITLE_RE = re.compile(r"<h3\b[^>]*>(.*?)</h3>", re.S | re.I)
_ITEM_P_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S | re.I)
_TOTAL_STRONG_RE = re.compile(r"<strong>\s*([0-9][0-9.]*)\s*</strong>\s*risultati", re.I)
_PART_RE = re.compile(
    r"\b(parte|part|vol(?:ume)?|tomo|registro|fascicolo|serie)\.?\s+([IVXLC]+|\d+|[A-Z])\b(?!\s*[-/]\s*\d)", re.I
)
_YEARS_RE = re.compile(r"\b(1[0-9]{3})\b(?:\s*[-/]\s*(1[0-9]{3})\b)?")


def _norm_text(value: str) -> str:
    import unicodedata

    value = unicodedata.normalize("NFKD", value)
    return "".join(c for c in value if not unicodedata.combining(c)).casefold().strip()


def classify_register(title: str, kind: str) -> dict:
    """Index flags and part/volume of a register from its title and type (``Tipologia``)."""
    text = f"{kind} {title}"
    low = _norm_text(text)
    decennial = "decennal" in low
    is_index = decennial or "indic" in low or "repertor" in low or "rubric" in low
    part = None
    for word, value in _PART_RE.findall(title + " " + kind):
        if word.lower() == "registro" and value.isdigit() and len(value) == 4:
            continue  # "Registro: 1811" is a year, not a volume
        part = f"{word.capitalize()} {value}"
        break
    years = _YEARS_RE.search(title)
    return {
        "is_index": is_index,
        "index_kind": ("decennial" if decennial else "index") if is_index else None,
        "part": part,
        "years": [int(y) for y in years.groups() if y] if years else [],
    }


def parse_registry_page(page_html: str) -> tuple[list[dict], int | None]:
    """Parse one ``search-registry`` result page into register dicts and the total count."""
    registers: list[dict] = []
    page_html = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", page_html, flags=re.S | re.I)
    chunks = _ITEM_SPLIT_RE.split(page_html)[1:]
    for chunk in chunks:
        chunk = chunk.split("</li>", 1)[0]  # items hold no nested list
        rec_id = _ITEM_ID_RE.search(chunk)
        ark = _ITEM_ARK_RE.search(chunk)
        title_m = _ITEM_TITLE_RE.search(chunk)
        title = _strip_tags(title_m.group(1)) if title_m else ""
        title = re.sub(r"^\s*Registro\s*:\s*", "", title, flags=re.I)
        kind, signature, context, keeper = "", "", "", ""
        for raw in _ITEM_P_RE.findall(chunk):
            text = _strip_tags(raw)
            if not text:
                continue
            if re.match(r"Segnatura", text, re.I):
                signature = text.split(":", 1)[-1].strip()
            elif re.match(r"Conservato da", text, re.I):
                keeper = text.split(":", 1)[-1].strip()
            elif ">" in text:
                context = re.sub(r"\s+>\s+", " > ", text)
            elif not kind:
                kind = text
        ark_url = ""
        if ark:
            path = ark.group(1)
            ark_url = path if path.startswith("http") else BASE_URL + path
        registers.append(
            {
                "id": rec_id.group(1) if rec_id else "",
                "title": title,
                "type": kind,
                "signature": signature,
                "context": context,
                "archive": keeper,
                "ark_url": ark_url,
                **classify_register(title, kind),
            }
        )
    total = _TOTAL_STRONG_RE.search(page_html)
    return registers, (int(total.group(1).replace(".", "")) if total else None)


def registry_search_url(place: str, year: int | None = None, archive: str | None = None, page: int = 1) -> str:
    params: dict[str, str] = {"localita": place}
    if year:
        params["anno"] = str(year)
    if archive:
        params["s_facet_query"] = f'conservatore_s:"{archive}"'
    if page > 1:
        params["s_page"] = str(page)
    return REGISTRY_URL + "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)


def _type_matches(register: dict, wanted: str | None) -> bool:
    """Keep registers of ``wanted`` type, plus their index registers and generic (decennial) indexes."""
    if not wanted:
        return True
    want = _norm_text(wanted)
    stem = want[:4]  # nati/nascite, matr..., mort..., citt...
    kind = _norm_text(register.get("type", "") + " " + register.get("title", ""))
    if stem and stem in kind:
        return True
    if register.get("is_index"):
        others = ("nat", "nasc", "matr", "mort", "decess", "pubbl", "cittad", "allegat")
        return not any(word in kind for word in others)  # an index with no stated type may cover all
    return False


def _covers_year(register: dict, year: int | None) -> bool:
    years = register.get("years") or []
    if not year or not years:
        return True
    return years[0] <= year <= (years[-1] if len(years) > 1 else years[0]) or (
        register.get("index_kind") == "decennial" and years[0] <= year <= years[0] + 10
    )


def _collect_registry(client, place: str, year: int | None, archive: str | None, max_pages: int, found: dict) -> int | None:
    """Read the result pages of one query into ``found``; return the total the portal reports."""
    total: int | None = None
    seen = 0
    for page in range(1, max_pages + 1):
        url = registry_search_url(place, year, archive, page)
        page_html = client.get_text(url)
        if "search-item" not in page_html and ("cf-chl" in page_html or "Just a moment" in page_html):
            raise HttpError(url, 403, "Cloudflare check page instead of results")
        items, page_total = parse_registry_page(page_html)
        if page == 1:
            total = page_total
        new = [item for item in items if (item["id"] or item["ark_url"]) not in found]
        for item in new:
            found[item["id"] or item["ark_url"]] = item
        seen += len(items)
        if not new or (total is not None and seen >= total):
            break
    return total


def search_registers(
    place: str,
    year: int | None = None,
    kind: str | None = None,
    archive: str | None = None,
    client: Client | None = None,
    count_images: bool = False,
    max_pages: int = 20,
    progress: Progress | None = None,
    look_back: int = 1,
) -> dict:
    """List every register of ``place`` (and ``year``) from the public register search.

    Returns ``{"query", "total_reported", "registers"}``. With ``count_images`` the IIIF
    manifest of each register is read too (two extra requests per register) to add
    ``manifest_url`` and ``images``.

    The portal's ``anno`` filter matches the *first* year of a register, so a "1810-1811"
    volume is missing from the 1811 listing: ``look_back`` also queries that many previous
    years and keeps only the registers that cover ``year``.
    """
    client = client or make_client(REGISTRY_MIN_INTERVAL)
    if getattr(client, "min_interval", REGISTRY_MIN_INTERVAL) < REGISTRY_MIN_INTERVAL:
        client.min_interval = REGISTRY_MIN_INTERVAL
    say = progress or (lambda message: None)
    found: dict[str, dict] = {}
    total: int | None = None
    query_years: list[int | None] = [year - k for k in range(max(look_back, 0), -1, -1)] if year else [None]
    for query_year in query_years:
        page_total = _collect_registry(client, place, query_year, archive, max_pages, found)
        if query_year == year:
            total = page_total
            say(f"registers reported by the portal for {year or 'all years'}: {total if total is not None else '?'}")
    registers = [r for r in found.values() if _type_matches(r, kind) and _covers_year(r, year)]
    if archive:
        wanted = _norm_text(archive)
        registers = [r for r in registers if not r["archive"] or wanted in _norm_text(r["archive"])]
    if count_images:
        from .iiif import IiifError, load_manifest

        for register in registers:
            if not register["ark_url"]:
                continue
            try:
                register["manifest_url"] = resolve_manifest_url(register["ark_url"], client)
                register["images"] = len(load_manifest(register["manifest_url"], client).canvases)
            except (HttpError, AntenatiError, IiifError, ValueError) as error:
                register["images_error"] = str(error)
    registers.sort(key=lambda r: (r["archive"], r["years"][:1] or [0], r["is_index"], r["type"], r["part"] or "", r["title"]))
    return {
        "query": {"place": place, "year": year, "type": kind, "archive": archive},
        "total_reported": total,
        "collected": len(found),
        "registers": registers,
    }


def format_registers(result: dict) -> str:
    lines = []
    query = result["query"]
    lines.append(
        f"Portale Antenati registers: {query['place']}"
        + (f", {query['year']}" if query["year"] else "")
        + (f", type {query['type']}" if query["type"] else "")
        + f" -> {len(result['registers'])} shown ({result['collected']} collected, portal says {result['total_reported']})"
    )
    for r in result["registers"]:
        flag = {"decennial": "[DECENNIAL INDEX] ", "index": "[INDEX] "}.get(r["index_kind"] or "", "")
        extra = []
        if r["part"]:
            extra.append(r["part"])
        if r.get("images") is not None:
            extra.append(f"{r['images']} images")
        if r["signature"]:
            extra.append(f"segn. {r['signature']}")
        lines.append(f"- {flag}{r['type'] or '?'} | {r['title']}" + (f" ({', '.join(extra)})" if extra else ""))
        lines.append(f"    {r['archive']} | {r['context']}")
        lines.append(f"    {r['ark_url']}" + (f"  manifest: {r['manifest_url']}" if r.get("manifest_url") else ""))
    indexes = [r for r in result["registers"] if r["is_index"]]
    lines.append(
        f"Index registers listed: {len(indexes)}."
        + ("" if indexes else " None in this listing: check neighbouring years for decennial indexes, and the end of each volume.")
    )
    return "\n".join(lines)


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


def _blocked(error: HttpError) -> bool:
    return error.status in (403, 503) or "cloudflare" in str(error).lower()


def _cmd_registers(args: argparse.Namespace) -> int:
    from . import antenati_browser as ab

    def run(client) -> dict:
        return search_registers(
            args.place,
            args.year,
            args.type,
            args.archive,
            client,
            count_images=args.count_images,
            look_back=args.look_back,
            progress=lambda message: print(message, file=sys.stderr),
        )

    delay = max(args.delay, REGISTRY_MIN_INTERVAL)
    try:
        if args.browser:
            args.delay = delay
            result = run(ab.browser_client(args))
        else:
            try:
                result = run(make_client(delay))
            except HttpError as error:
                if not _blocked(error):
                    raise
                args.delay = delay
                session = ab.session_from_args(args)
                if not session.is_browser_running():
                    print(
                        f"error: the portal refused the request ({error.status}, probably Cloudflare). "
                        "Run `radici antenati browser`, solve the check in that window if asked, "
                        "then repeat with --browser.",
                        file=sys.stderr,
                    )
                    return 1
                print("direct request blocked: retrying through the dedicated browser session", file=sys.stderr)
                result = run(ab.BrowserClient(session))
    except (HttpError, AntenatiError, ab.AntenatiBrowserError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(format_registers(result))
    return 0


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "names",
        help="search the Portale Antenati name index (search-nominative)",
        description="Search the public Portale Antenati name index for a surname, optionally in one place, "
        "and save the matching records (with details) as JSON.",
    )
    parser.add_argument("surname", help="surname to search")
    parser.add_argument("--place", "-p", help="restrict to a place (locality facet), e.g. Carignano")
    parser.add_argument("-o", "--output", help="output JSON file (default: print to stdout)")
    parser.add_argument("--no-details", action="store_true", help="skip the detail page of each record")
    parser.add_argument("--delay", type=float, default=0.0, help="optional pause in seconds between requests (default 0)")
    parser.set_defaults(func=_cmd_names)

    from . import antenati_browser as ab

    group = subparsers.add_parser(
        "antenati",
        help="Portale Antenati tools: list registers, dedicated browser session",
    )
    group_sub = group.add_subparsers(dest="antenati_command", metavar="<subcommand>")
    reg = group_sub.add_parser(
        "registers",
        help="list ALL registers of a place and year (volumes, parts, index and decennial registers)",
        description="List every register the Portale Antenati holds for a place (and year): yearly volumes, "
        "Parte I/II, separate index registers ('..., indice') and decennial indexes. Never conclude that a "
        "year has no index before checking this list. Requests are paced at least 2 s apart.",
    )
    reg.add_argument("--place", "-p", required=True, help="comune / locality, e.g. Carignano")
    reg.add_argument("--year", "-y", type=int, help="year, e.g. 1811")
    reg.add_argument("--archive", "-a", help='keeping archive, e.g. "Archivio di Stato di Torino"')
    reg.add_argument("--type", "-t", help="register type: nati, matrimoni, morti, pubblicazioni, cittadinanze, ... "
                     "(index registers without a stated type are kept)")
    reg.add_argument("--look-back", type=int, default=1, metavar="N",
                     help="also query N previous years, for registers spanning years (the portal filters by first year; default 1)")
    reg.add_argument("--count-images", action="store_true", help="also read each manifest: manifest URL and number of images (2 extra requests per register)")
    reg.add_argument("--json", action="store_true", help="print JSON")
    reg.add_argument("--browser", action="store_true", help="run the requests inside the dedicated browser session")
    reg.add_argument("--delay", type=float, default=REGISTRY_MIN_INTERVAL, help=f"pause between requests in seconds (minimum {REGISTRY_MIN_INTERVAL})")
    ab.add_browser_options(reg)
    reg.set_defaults(func=_cmd_registers)
    ab.register_browser_command(group_sub)
    ab.extend_fetch(subparsers)
