"""FamilySearch browser session client and ``radici fs`` CLI commands.

Uses a dedicated Chrome/Chromium instance with ``--remote-debugging-port`` and
a separate user profile so the user's personal browser is untouched. Requests
run inside the logged-in ``www.familysearch.org`` page context via Chrome
DevTools Protocol (CDP) so session cookies and tokens apply automatically.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import platform
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

DEFAULT_PORT = 9333
DEFAULT_PROFILE_DIR = Path.home() / ".radici" / "familysearch-browser"
BASE_URL = "https://www.familysearch.org"
LOGIN_URL = f"{BASE_URL}/auth/familysearch/login"
DEFAULT_TIMEOUT = 120.0


class FamilySearchError(RuntimeError):
    """Base error for FamilySearch session operations."""


class AuthError(FamilySearchError):
    """Raised when the browser session is not authenticated (HTTP 401/403)."""


class BrowserNotRunningError(FamilySearchError):
    """Raised when the dedicated Chrome instance is unavailable."""


class CDPTransport(Protocol):
    """Minimal CDP transport interface (injectable for offline tests)."""

    def list_targets(self, port: int) -> list[dict[str, Any]]: ...

    def new_tab(self, port: int, url: str) -> dict[str, Any]: ...

    def evaluate(self, ws_url: str, expression: str, timeout: float = DEFAULT_TIMEOUT) -> Any: ...


@dataclass
class WebSocketCDPTransport:
    """Real CDP transport using ``urllib.request`` for HTTP and ``websocket-client`` for WS."""

    def list_targets(self, port: int) -> list[dict[str, Any]]:
        url = f"http://127.0.0.1:{port}/json"
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:  # noqa: S310
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise BrowserNotRunningError(
                f"Dedicated browser not reachable on port {port}. Run `radici fs login` first."
            ) from exc

    def new_tab(self, port: int, url: str) -> dict[str, Any]:
        endpoint = f"http://127.0.0.1:{port}/json/new?{urllib.parse.quote(url, safe=':/?=&')}"
        req = urllib.request.Request(endpoint, method="PUT")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise BrowserNotRunningError(f"Could not open tab on port {port}: {exc}") from exc

    def evaluate(self, ws_url: str, expression: str, timeout: float = DEFAULT_TIMEOUT) -> Any:
        import websocket

        ws = websocket.create_connection(ws_url, timeout=timeout)
        try:
            payload = {
                "id": 1,
                "method": "Runtime.evaluate",
                "params": {
                    "expression": expression,
                    "returnByValue": True,
                    "awaitPromise": True,
                    "timeout": int(timeout * 1000),
                },
            }
            ws.send(json.dumps(payload))
            while True:
                raw = ws.recv()
                msg = json.loads(raw)
                if msg.get("id") != 1:
                    continue
                result = msg.get("result") or {}
                if "exceptionDetails" in result:
                    details = json.dumps(result["exceptionDetails"])[:300]
                    raise FamilySearchError(f"Browser evaluation failed: {details}")
                return (result.get("result") or {}).get("value")
        finally:
            ws.close()


def default_profile_dir() -> Path:
    """Return the configured persistent profile directory for the dedicated browser."""
    env = os.environ.get("RADICI_FS_PROFILE")
    if env:
        return Path(env).expanduser()
    return DEFAULT_PROFILE_DIR


def find_chrome_executable() -> str | None:
    """Locate Chrome, Chromium, or Playwright Chrome for Testing on macOS, Linux, or Windows."""
    system = platform.system()
    candidates: list[Path] = []
    which_names: tuple[str, ...] = ()

    if system == "Darwin":
        candidates.extend([
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
            Path("/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary"),
        ])
        pw_root = Path.home() / "Library" / "Caches" / "ms-playwright"
        if pw_root.is_dir():
            candidates.extend(sorted(pw_root.glob("chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing")))
            candidates.extend(sorted(pw_root.glob("chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium")))
        which_names = ("google-chrome", "chromium")
    elif system == "Windows":
        for env_key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_key)
            if base:
                candidates.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
                candidates.append(Path(base) / "Chromium" / "Application" / "chrome.exe")
        local = os.environ.get("LOCALAPPDATA")
        if local:
            pw_root = Path(local) / "ms-playwright"
            if pw_root.is_dir():
                candidates.extend(sorted(pw_root.glob("chromium-*/chrome-win*/chrome.exe")))
        which_names = ("chrome", "chrome.exe", "chromium")
    else:
        which_names = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
        candidates.extend([
            Path("/usr/bin/google-chrome"),
            Path("/usr/bin/chromium"),
            Path("/usr/bin/chromium-browser"),
        ])
        pw_root = Path.home() / ".cache" / "ms-playwright"
        if pw_root.is_dir():
            candidates.extend(sorted(pw_root.glob("chromium-*/chrome-linux*/chrome")))

    for path in candidates:
        if path.is_file():
            return str(path)
    for name in which_names:
        found = shutil.which(name)
        if found:
            return found
    return None


def _build_fetch_js(
    path_or_url: str,
    method: str = "GET",
    accept: str = "application/json",
    body: str | None = None,
    content_type: str | None = None,
    binary: bool = False,
    use_bearer: bool = False,
) -> str:
    """Build an async JS expression to run inside the FamilySearch page via CDP."""
    headers: dict[str, str] = {}
    if accept:
        headers["Accept"] = accept
    if content_type:
        headers["Content-Type"] = content_type

    return (
        "(async () => {"
        f"  const url = {json.dumps(path_or_url)};"
        f"  const headers = {json.dumps(headers)};"
        + (
            "  const m = document.cookie.match(/fssessionid=([^;]+)/);"
            "  if (m) headers['Authorization'] = 'Bearer ' + m[1];"
            if use_bearer
            else ""
        )
        + f"  const opts = {{ method: {json.dumps(method)}, headers, credentials: 'include' }};"
        + (f"  opts.body = {json.dumps(body)};" if body is not None else "")
        + "  const resp = await fetch(url, opts);"
        + (
            "  if (!resp.ok) return { status: resp.status, body: '' };"
            "  const buf = new Uint8Array(await resp.arrayBuffer());"
            "  let bin = '';"
            "  const chunk = 0x8000;"
            "  for (let i = 0; i < buf.length; i += chunk) {"
            "    bin += String.fromCharCode.apply(null, buf.subarray(i, i + chunk));"
            "  }"
            "  return { status: resp.status, body: btoa(bin) };"
            if binary
            else "  const text = await resp.text();"
            "  return { status: resp.status, body: text };"
        )
        + "})()"
    )


class FamilySearchSession:
    """Manages a dedicated Chrome session and executes authenticated FamilySearch requests."""

    def __init__(
        self,
        port: int = DEFAULT_PORT,
        profile_dir: Path | str | None = None,
        delay: float = 0.0,
        max_retries: int = 3,
        backoff_base: float = 2.0,
        transport: CDPTransport | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        launcher: Callable[[list[str]], Any] | None = None,
    ) -> None:
        self.port = port
        self.profile_dir = Path(profile_dir).expanduser() if profile_dir else default_profile_dir()
        self.delay = max(0.0, float(delay))
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.transport: CDPTransport = transport or WebSocketCDPTransport()
        self._sleep = sleep_fn
        self._launcher = launcher
        self._last_request_at: float | None = None

    def is_browser_running(self) -> bool:
        try:
            self.transport.list_targets(self.port)
            return True
        except BrowserNotRunningError:
            return False

    def ensure_browser(self, start_url: str = BASE_URL) -> None:
        """Start the dedicated Chrome instance if it is not already listening."""
        if self.is_browser_running():
            return
        exe = find_chrome_executable()
        if not exe:
            raise BrowserNotRunningError(
                "Could not find Chrome or Chromium. Install Google Chrome/Chromium or Playwright Chromium."
            )
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            exe,
            f"--remote-debugging-port={self.port}",
            f"--user-data-dir={self.profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            start_url,
        ]
        if self._launcher is not None:
            self._launcher(cmd)
        else:
            subprocess.Popen(  # noqa: S603
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        for _ in range(30):
            if self.is_browser_running():
                return
            self._sleep(0.5)
        raise BrowserNotRunningError(
            f"Launched browser on port {self.port}, but CDP endpoint did not become ready."
        )

    def ensure_tab(self, target_url: str = BASE_URL) -> str:
        """Return the WebSocket debugger URL of a ``www.familysearch.org`` page tab."""
        targets = self.transport.list_targets(self.port)
        for target in targets:
            if target.get("type") == "page" and "familysearch.org" in (target.get("url") or ""):
                ws_url = target.get("webSocketDebuggerUrl")
                if ws_url:
                    return str(ws_url)
        created = self.transport.new_tab(self.port, target_url)
        ws_url = created.get("webSocketDebuggerUrl")
        if not ws_url:
            raise BrowserNotRunningError("Opened FamilySearch tab, but no WebSocket debugger URL was returned.")
        return str(ws_url)

    def _respect_delay(self) -> None:
        if self.delay <= 0 or self._last_request_at is None:
            return
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self.delay:
            self._sleep(self.delay - elapsed)

    def request(
        self,
        path_or_url: str,
        *,
        method: str = "GET",
        accept: str = "application/json",
        body: str | None = None,
        content_type: str | None = None,
        binary: bool = False,
        use_bearer: bool | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> tuple[int, str]:
        """Execute an HTTP request inside the browser page with retry on 429/5xx."""
        if use_bearer is None:
            use_bearer = path_or_url.startswith("/platform/") or "/platform/" in path_or_url

        ws_url = self.ensure_tab()
        js = _build_fetch_js(
            path_or_url,
            method=method,
            accept=accept,
            body=body,
            content_type=content_type,
            binary=binary,
            use_bearer=use_bearer,
        )

        for attempt in range(self.max_retries + 1):
            self._respect_delay()
            self._last_request_at = time.monotonic()
            res = self.transport.evaluate(ws_url, js, timeout=timeout)
            if not isinstance(res, dict) or "status" not in res:
                raise FamilySearchError(f"Unexpected CDP response: {res!r}")
            status = int(res["status"])
            payload = str(res.get("body") or "")
            if status in (401, 403):
                raise AuthError(
                    f"FamilySearch returned HTTP {status}. Please sign in with `radici fs login`."
                )
            if status == 429 or 500 <= status < 600:
                if attempt < self.max_retries:
                    self._sleep(self.backoff_base * (2**attempt))
                    continue
                raise FamilySearchError(f"FamilySearch returned HTTP {status} after {self.max_retries + 1} attempts.")
            return status, payload
        raise FamilySearchError("Request failed after retries.")

    def get_json(
        self,
        path_or_url: str,
        *,
        accept: str = "application/json",
        use_bearer: bool | None = None,
    ) -> dict[str, Any]:
        status, body = self.request(path_or_url, accept=accept, use_bearer=use_bearer)
        if status < 200 or status >= 300:
            raise FamilySearchError(f"HTTP {status} for {path_or_url}: {body[:200]}")
        try:
            return json.loads(body, strict=False)
        except json.JSONDecodeError as exc:
            raise FamilySearchError(f"Invalid JSON from {path_or_url}: {exc}") from exc

    def get_bytes(self, path_or_url: str) -> bytes:
        status, b64 = self.request(path_or_url, accept="*/*", binary=True)
        if status < 200 or status >= 300:
            raise FamilySearchError(f"HTTP {status} downloading {path_or_url}")
        return base64.b64decode(b64)

    def current_user(self) -> dict[str, Any] | None:
        """Return the logged-in user dict, or ``None`` if not authenticated."""
        try:
            data = self.get_json("/platform/users/current", accept="application/x-fs-v1+json", use_bearer=True)
        except AuthError:
            return None
        users = data.get("users") or []
        return users[0] if users else data

    def login(self, timeout_seconds: float = 600.0, poll_interval: float = 2.0) -> dict[str, Any]:
        """Open the dedicated browser on the sign-in page and wait until authenticated."""
        self.ensure_browser(LOGIN_URL)
        self.ensure_tab(LOGIN_URL)
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() <= deadline:
            user = self.current_user()
            if user:
                return user
            self._sleep(poll_interval)
        raise AuthError("Timed out waiting for FamilySearch login (10 minutes).")


# ---------------------------------------------------------------------------
# URL builders and response parsers
# ---------------------------------------------------------------------------

def build_indexed_search_endpoint(
    surname: str | None = None,
    given: str | None = None,
    birth_place: str | None = None,
    any_place: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    collection: str | None = None,
    count: int = 40,
) -> str:
    params: dict[str, str] = {}
    if surname:
        params["q.surname"] = surname
    if given:
        params["q.givenName"] = given
    if birth_place:
        params["q.birthLikePlace"] = birth_place
    if any_place:
        params["q.anyPlace"] = any_place
    if year_from is not None:
        params["q.recordYear.from"] = str(year_from)
    if year_to is not None:
        params["q.recordYear.to"] = str(year_to)
    if collection:
        params["f.collectionId"] = collection
    params["count"] = str(count)
    return "/service/search/hr/v2/personas?" + urllib.parse.urlencode(params)


def build_fulltext_search_endpoint(
    text: str,
    place: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    collection: str | None = None,
    count: int = 50,
    offset: int = 0,
) -> str:
    params: dict[str, str] = {"q.text": text}
    if place:
        params["q.recordPlace"] = place
    if year_from is not None:
        params["q.recordYear.from"] = str(year_from)
    if year_to is not None:
        params["q.recordYear.to"] = str(year_to)
    if collection:
        params["f.collectionId"] = collection
    params["count"] = str(count)
    if offset:
        params["offset"] = str(offset)
    return "/service/search/fulltext/search?" + urllib.parse.urlencode(params)


def _person_name(person: dict[str, Any]) -> str:
    names = person.get("names") or []
    if not names:
        return "?"
    forms = names[0].get("nameForms") or []
    if not forms:
        return "?"
    return forms[0].get("fullText") or "?"


def parse_indexed_results(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract normalized rows from ``/service/search/hr/v2/personas`` JSON."""
    rows: list[dict[str, Any]] = []
    for entry in data.get("entries", []):
        gedcomx = (entry.get("content") or {}).get("gedcomx") or {}
        persons = gedcomx.get("persons") or []
        if not persons:
            continue
        by_id = {p.get("id"): p for p in persons if p.get("id")}
        principal = next((p for p in persons if p.get("principal")), persons[0])
        facts = [
            f"{(f.get('type') or '').split('/')[-1]}:{(f.get('date') or {}).get('original', '')}@{(f.get('place') or {}).get('original', '')}"
            for f in principal.get("facts") or []
        ]
        rels: list[str] = []
        for rel in gedcomx.get("relationships") or []:
            rtype = (rel.get("type") or "").split("/")[-1]
            p1 = (rel.get("person1") or {}).get("resourceId")
            p2 = (rel.get("person2") or {}).get("resourceId")
            if principal.get("id") in (p1, p2):
                other = by_id.get(p2 if p1 == principal.get("id") else p1)
                if other:
                    rels.append(f"{rtype}:{_person_name(other)}")
        sds = gedcomx.get("sourceDescriptions") or []
        coll = next(
            (
                (s.get("titles") or [{}])[0].get("value", "")
                for s in sds
                if "collection" in (s.get("resourceType") or "").lower()
                or (s.get("id") or "").startswith("collection")
            ),
            "",
        )
        if not coll and sds:
            coll = (sds[-1].get("titles") or [{}])[0].get("value", "")
        persistent = (principal.get("identifiers") or {}).get("http://gedcomx.org/Persistent") or []
        ark = persistent[0] if persistent else ""
        rows.append({
            "name": _person_name(principal),
            "facts": facts,
            "relationships": rels,
            "collection": coll,
            "ark": ark,
        })
    return rows


def parse_fulltext_results(data: dict[str, Any], query_text: str = "") -> list[dict[str, Any]]:
    """Extract normalized rows with text snippets from full-text search JSON."""
    terms = [t for t in re.split(r"\s+(?:AND|OR|NOT)\s+|\s+", query_text) if t and len(t) > 1]
    pattern = re.compile("|".join(re.escape(t.strip('"')) for t in terms), re.I) if terms else None

    rows: list[dict[str, Any]] = []
    for entry in data.get("entries", []):
        content = entry.get("content") or {}
        text_doc = content.get("textDocument") or ""
        snips: list[str] = []
        if pattern and text_doc:
            for match in pattern.finditer(text_doc):
                snips.append(text_doc[max(0, match.start() - 90) : match.end() + 110].replace("\n", " "))
                if len(snips) >= 2:
                    break
        elif text_doc:
            snips.append(text_doc[:200].replace("\n", " "))

        links = entry.get("links") if isinstance(entry.get("links"), dict) else {}
        link = next(
            (v.get("href") for v in links.values() if isinstance(v, dict) and v.get("href")),
            "",
        )
        ark = content.get("imageArk") or content.get("ark") or entry.get("id") or ""
        rows.append({
            "date": content.get("recordDate") or "",
            "place": content.get("recordPlace") or "",
            "title": content.get("title") or "",
            "ark": ark,
            "link": link,
            "snippets": snips,
        })
    return rows


def _extract_ark_id(ark_or_url: str) -> str:
    match = re.search(r"(3:1:[A-Za-z0-9_-]+)", ark_or_url)
    if match:
        return match.group(1)
    return ark_or_url.strip("/")


def _normalize_film_endpoint(film_or_group: str) -> str:
    cleaned = film_or_group.strip()
    if cleaned.startswith("http://") or cleaned.startswith("https://"):
        parsed = urllib.parse.urlparse(cleaned)
        return parsed.path + (f"?{parsed.query}" if parsed.query else "")
    if cleaned.startswith("/"):
        return cleaned
    if cleaned.isdigit():
        return f"/platform/records/collections/{cleaned}/waypoints"
    return f"/platform/records/waypoints/{cleaned}"


def parse_film_items(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize waypoint/film ``sourceDescriptions`` or ``images`` into a flat list."""
    items: list[dict[str, Any]] = []
    for idx, sd in enumerate(data.get("sourceDescriptions") or [], start=1):
        title = (sd.get("titles") or [{}])[0].get("value", "")
        about = (sd.get("about") or "").replace(BASE_URL, "")
        primary = (sd.get("identifiers") or {}).get("http://gedcomx.org/Primary") or []
        ark = primary[0] if primary else sd.get("id", "")
        items.append({"n": idx, "title": title, "about": about, "ark": ark})
    if not items:
        for idx, img in enumerate(data.get("images") or data.get("entries") or [], start=1):
            ark = img.get("ark") or img.get("id") or ""
            title = img.get("title") or img.get("label") or ""
            items.append({"n": idx, "title": title, "about": img.get("url", ""), "ark": ark})
    return items


# ---------------------------------------------------------------------------
# Family Tree conversion (GedcomX -> radici.research.gedcom_import shape)
# ---------------------------------------------------------------------------

def _split_gedcomx_name(person: dict[str, Any]) -> tuple[str, str]:
    names = person.get("names") or []
    if not names:
        return ("", "")
    forms = names[0].get("nameForms") or []
    if not forms:
        return ("", "")
    form = forms[0]
    given = ""
    surname = ""
    for part in form.get("parts") or []:
        ptype = (part.get("type") or "").split("/")[-1]
        if ptype == "Given" and not given:
            given = part.get("value") or ""
        elif ptype == "Surname" and not surname:
            surname = part.get("value") or ""
    if not given and not surname and form.get("fullText"):
        tokens = str(form["fullText"]).strip().rsplit(" ", 1)
        if len(tokens) == 2:
            given, surname = tokens[0], tokens[1]
        else:
            given = tokens[0]
    return (given, surname)


def _gedcomx_sex(person: dict[str, Any]) -> str:
    gtype = ((person.get("gender") or {}).get("type") or "").split("/")[-1].lower()
    if gtype == "male":
        return "M"
    if gtype == "female":
        return "F"
    return "U"


def _gedcomx_fact_date_place(fact: dict[str, Any]) -> dict[str, str]:
    return {
        "date": (fact.get("date") or {}).get("original") or "",
        "place": (fact.get("place") or {}).get("original") or "",
    }


def convert_tree_to_import(
    data: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Convert FamilySearch GedcomX tree JSON into ``(people, relationships)`` for ``import_records``."""
    people: list[dict[str, Any]] = []
    seen_people: set[str] = set()

    for person in data.get("persons") or []:
        pid = person.get("id")
        if not pid or pid in seen_people:
            continue
        seen_people.add(pid)
        given, surname = _split_gedcomx_name(person)
        birth: dict[str, str] | None = None
        death: dict[str, str] | None = None
        other_events: list[dict[str, str]] = []

        for fact in person.get("facts") or []:
            ftype = (fact.get("type") or "").split("/")[-1].lower()
            dp = _gedcomx_fact_date_place(fact)
            if ftype == "birth" and birth is None:
                birth = dp
            elif ftype == "death" and death is None:
                death = dp
            else:
                other_events.append({"type": ftype, **dp})

        record: dict[str, Any] = {
            "ref": pid,
            "given": given,
            "surname": surname,
            "sex": _gedcomx_sex(person),
            "living": bool(person.get("living", True)),
            "events": other_events,
        }
        if birth is not None:
            record["birth"] = birth
        if death is not None:
            record["death"] = death
        people.append(record)

    relationships: list[dict[str, str]] = []
    seen_rels: set[tuple[str, str, str]] = set()

    def _add_rel(rtype: str, from_ref: str | None, to_ref: str | None) -> None:
        if not from_ref or not to_ref:
            return
        key = (rtype, from_ref, to_ref)
        if key not in seen_rels:
            seen_rels.add(key)
            relationships.append({"type": rtype, "from_ref": from_ref, "to_ref": to_ref})

    for rel in data.get("relationships") or []:
        rtype = (rel.get("type") or "").split("/")[-1].lower()
        p1 = (rel.get("person1") or {}).get("resourceId")
        p2 = (rel.get("person2") or {}).get("resourceId")
        if rtype == "parentchild":
            _add_rel("parent", p1, p2)
        elif rtype == "couple":
            _add_rel("spouse", p1, p2)

    for cpr in data.get("childAndParentsRelationships") or []:
        child = (cpr.get("child") or {}).get("resourceId")
        p1 = (cpr.get("parent1") or {}).get("resourceId")
        p2 = (cpr.get("parent2") or {}).get("resourceId")
        _add_rel("parent", p1, child)
        _add_rel("parent", p2, child)

    return people, relationships


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def _maybe_write_json(path: str | None, data: Any) -> None:
    if not path:
        return
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _session_from_args(args: argparse.Namespace) -> FamilySearchSession:
    return FamilySearchSession(
        port=getattr(args, "port", DEFAULT_PORT),
        delay=getattr(args, "delay", 0.0),
    )


# ---------------------------------------------------------------------------
# CLI subcommands
# ---------------------------------------------------------------------------

def _cmd_login(args: argparse.Namespace) -> int:
    session = _session_from_args(args)
    user = session.login(timeout_seconds=args.timeout)
    name = user.get("displayName") or user.get("contactName") or user.get("id") or "authenticated"
    if getattr(args, "json", False):
        print(json.dumps({"logged_in": True, "user": user}, ensure_ascii=False))
    else:
        print(f"Logged in to FamilySearch as {name}")
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    session = _session_from_args(args)
    running = session.is_browser_running()
    user = session.current_user() if running else None
    payload = {
        "browser_running": running,
        "port": session.port,
        "profile_dir": str(session.profile_dir),
        "logged_in": bool(user),
        "user": user,
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Browser running: {'yes' if running else 'no'} (port {session.port}, profile {session.profile_dir})")
        if user:
            name = user.get("displayName") or user.get("contactName") or user.get("id")
            print(f"Session: logged in ({name})")
        else:
            print("Session: not logged in (run `radici fs login`)")
    return 0 if (running and user) else 1


def _cmd_search(args: argparse.Namespace) -> int:
    session = _session_from_args(args)
    endpoint = build_indexed_search_endpoint(
        surname=args.surname,
        given=args.given,
        birth_place=args.birth_place,
        any_place=args.any_place,
        year_from=args.year_from,
        year_to=args.year_to,
        collection=args.collection,
        count=args.count,
    )
    data = session.get_json(endpoint)
    _maybe_write_json(args.output, data)
    rows = parse_indexed_results(data)
    if args.json:
        print(json.dumps({"results": data.get("results"), "items": rows}, indent=2, ensure_ascii=False))
        return 0
    print(f"Total results: {data.get('results', len(rows))}")
    for row in rows:
        facts = "; ".join(row["facts"])[:140]
        rels = ", ".join(row["relationships"])[:120]
        print(f"- {row['name']} | {facts} | {rels} | {row['collection'][:60]} | {row['ark']}")
    return 0


def _cmd_fulltext(args: argparse.Namespace) -> int:
    session = _session_from_args(args)
    endpoint = build_fulltext_search_endpoint(
        text=args.text,
        place=args.place,
        year_from=args.year_from,
        year_to=args.year_to,
        collection=args.collection,
        count=args.count,
    )
    data = session.get_json(endpoint)
    _maybe_write_json(args.output, data)
    rows = parse_fulltext_results(data, query_text=args.text)
    if args.json:
        print(json.dumps({"results": data.get("results"), "items": rows}, indent=2, ensure_ascii=False))
        return 0
    print(f"Total results: {data.get('results', len(rows))}")
    for row in rows:
        print(f"* {row['date']} | {row['place']} | {row['title'][:70]} | {row['ark']} {row['link']}")
        for snip in row["snippets"]:
            print(f"    \"{snip}\"")
    return 0


def _cmd_film(args: argparse.Namespace) -> int:
    session = _session_from_args(args)
    endpoint = _normalize_film_endpoint(args.film_or_group)
    data = session.get_json(endpoint, accept="application/x-gedcomx-v1+json", use_bearer=True)
    _maybe_write_json(args.output, data)
    items = parse_film_items(data)
    start = (args.from_image - 1) if args.from_image else 0
    end = args.to_image if args.to_image else len(items)
    sliced = items[max(0, start) : end]
    if args.json:
        print(json.dumps({"items": sliced}, indent=2, ensure_ascii=False))
        return 0
    for item in sliced:
        print(f"{item['n']:>4} | {item['title']} | {item['about']} | {item['ark']}")
    return 0


def _cmd_image(args: argparse.Namespace) -> int:
    session = _session_from_args(args)
    target = args.ark_or_url.strip()
    if "/das/v2/" in target and target.endswith("dist.jpg"):
        img_path = urllib.parse.urlparse(target).path
    else:
        ark = _extract_ark_id(target)
        meta = session.get_json(f"/das/v2/{ark}", accept="application/json", use_bearer=False)
        apid = meta.get("apid")
        if not apid:
            raise FamilySearchError(f"No 'apid' found in /das/v2/{ark} response.")
        img_path = f"/service/records/storage/dascloud/das/v2/{apid}/dist.jpg"
    raw = session.get_bytes(img_path)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(raw)
    print(f"Saved {len(raw)} bytes to {out}")
    return 0


def _cmd_person(args: argparse.Namespace) -> int:
    session = _session_from_args(args)
    data = session.get_json(
        f"/platform/tree/persons/{args.pid}",
        accept="application/x-fs-v1+json",
        use_bearer=True,
    )
    _maybe_write_json(args.output, data)
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    persons = data.get("persons") or []
    if not persons:
        print(f"Person {args.pid} not found.")
        return 1
    p = persons[0]
    living = bool(p.get("living", True))
    print(f"{p.get('id', args.pid)}: {_person_name(p)} (sex={_gedcomx_sex(p)}, living={living})")
    for fact in p.get("facts") or []:
        ftype = (fact.get("type") or "").split("/")[-1]
        dp = _gedcomx_fact_date_place(fact)
        print(f"  - {ftype}: {dp['date']} | {dp['place']}")
    sds = data.get("sourceDescriptions") or []
    if sds:
        print(f"Sources ({len(sds)}):")
        for sd in sds:
            title = (sd.get("titles") or [{}])[0].get("value", "")
            print(f"  * {sd.get('id', '')}: {title} {sd.get('about', '')}")
    return 0


def _cmd_tree(args: argparse.Namespace) -> int:
    session = _session_from_args(args)
    ancestry = session.get_json(
        f"/platform/tree/ancestry?person={urllib.parse.quote(args.pid)}&generations={args.generations}",
        accept="application/x-fs-v1+json",
        use_bearer=True,
    )
    combined: dict[str, Any] = {
        "persons": list(ancestry.get("persons") or []),
        "relationships": list(ancestry.get("relationships") or []),
        "childAndParentsRelationships": list(ancestry.get("childAndParentsRelationships") or []),
    }
    if args.descendants > 0:
        desc = session.get_json(
            f"/platform/tree/descendancy?person={urllib.parse.quote(args.pid)}&generations={args.descendants}",
            accept="application/x-fs-v1+json",
            use_bearer=True,
        )
        combined["persons"].extend(desc.get("persons") or [])
        combined["relationships"].extend(desc.get("relationships") or [])
        combined["childAndParentsRelationships"].extend(desc.get("childAndParentsRelationships") or [])

    _maybe_write_json(args.output, combined)
    people, relationships = convert_tree_to_import(combined)

    if args.import_dir:
        from radici.research.gedcom_import import import_records

        import_records(
            args.import_dir,
            people,
            relationships,
            events=(),
            sources=(),
            system="familysearch",
            provenance="tree",
        )

    if args.json:
        print(json.dumps({"people": people, "relationships": relationships}, indent=2, ensure_ascii=False))
        return 0

    print(f"Tree for {args.pid}: {len(people)} people, {len(relationships)} relationships")
    for p in people:
        b = p.get("birth") or {}
        d = p.get("death") or {}
        flag = " [LIVING]" if p.get("living") else ""
        print(f"  {p['ref']}: {p['given']} {p['surname']} ({p['sex']}){flag} | b. {b.get('date', '')} | d. {d.get('date', '')}")
    return 0


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the ``radici fs`` command group."""
    fs_parser = subparsers.add_parser(
        "fs",
        help="query FamilySearch through a dedicated logged-in browser session",
    )
    fs_parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Chrome remote debugging port (default 9333)")
    fs_parser.add_argument("--delay", type=float, default=0.0, help="optional delay in seconds between requests (default 0)")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--port", type=int, default=argparse.SUPPRESS, help="Chrome remote debugging port")
    common.add_argument("--delay", type=float, default=argparse.SUPPRESS, help="optional delay in seconds between requests")

    fs_sub = fs_parser.add_subparsers(dest="fs_command", metavar="<subcommand>")

    p_login = fs_sub.add_parser("login", parents=[common], help="open dedicated browser and wait for sign-in")
    p_login.add_argument("--timeout", type=float, default=600.0, help="login wait timeout in seconds (default 600)")
    p_login.add_argument("--json", action="store_true", help="output JSON")
    p_login.set_defaults(func=_cmd_login)

    p_status = fs_sub.add_parser("status", parents=[common], help="check dedicated browser and login status")
    p_status.add_argument("--json", action="store_true", help="output JSON")
    p_status.set_defaults(func=_cmd_status)

    p_search = fs_sub.add_parser("search", parents=[common], help="search indexed historical records")
    p_search.add_argument("--surname")
    p_search.add_argument("--given")
    p_search.add_argument("--birth-place")
    p_search.add_argument("--any-place")
    p_search.add_argument("--from", dest="year_from", type=int)
    p_search.add_argument("--to", dest="year_to", type=int)
    p_search.add_argument("--collection")
    p_search.add_argument("--count", type=int, default=40)
    p_search.add_argument("--json", action="store_true", help="output JSON")
    p_search.add_argument("-o", "--output", help="save raw JSON response to file")
    p_search.set_defaults(func=_cmd_search)

    p_ft = fs_sub.add_parser("fulltext", parents=[common], help="full-text search in unindexed records")
    p_ft.add_argument("text", help="search query text")
    p_ft.add_argument("--place")
    p_ft.add_argument("--from", dest="year_from", type=int)
    p_ft.add_argument("--to", dest="year_to", type=int)
    p_ft.add_argument("--collection")
    p_ft.add_argument("--count", type=int, default=50)
    p_ft.add_argument("--json", action="store_true", help="output JSON")
    p_ft.add_argument("-o", "--output", help="save raw JSON response to file")
    p_ft.set_defaults(func=_cmd_fulltext)

    p_film = fs_sub.add_parser("film", parents=[common], help="list images or waypoints in a film/group")
    p_film.add_argument("film_or_group", help="collection/film/group ID or waypoint path")
    p_film.add_argument("--from-image", type=int, help="start 1-based image index")
    p_film.add_argument("--to-image", type=int, help="end 1-based image index")
    p_film.add_argument("--list", action="store_true", help="list items")
    p_film.add_argument("--json", action="store_true", help="output JSON")
    p_film.add_argument("-o", "--output", help="save raw JSON response to file")
    p_film.set_defaults(func=_cmd_film)

    p_img = fs_sub.add_parser("image", parents=[common], help="download a full-resolution record image")
    p_img.add_argument("ark_or_url", help="image ARK (e.g. 3:1:...) or URL")
    p_img.add_argument("-o", "--output", required=True, help="output JPEG file path")
    p_img.set_defaults(func=_cmd_image)

    p_person = fs_sub.add_parser("person", parents=[common], help="read a Family Tree person and attached sources")
    p_person.add_argument("pid", help="FamilySearch Tree person ID (e.g. ABCD-123)")
    p_person.add_argument("--json", action="store_true", help="output JSON")
    p_person.add_argument("-o", "--output", help="save raw JSON response to file")
    p_person.set_defaults(func=_cmd_person)

    p_tree = fs_sub.add_parser("tree", parents=[common], help="read ancestry/descendants and optionally import into research")
    p_tree.add_argument("pid", help="root FamilySearch Tree person ID")
    p_tree.add_argument("--generations", type=int, default=4, help="ancestor generations (default 4)")
    p_tree.add_argument("--descendants", type=int, default=0, help="descendant generations (default 0)")
    p_tree.add_argument("--import", dest="import_dir", help="import into a radici research workspace directory")
    p_tree.add_argument("--json", action="store_true", help="output JSON")
    p_tree.add_argument("-o", "--output", help="save raw JSON response to file")
    p_tree.set_defaults(func=_cmd_tree)

    def _fs_help(args: argparse.Namespace) -> int:  # noqa: ARG001
        fs_parser.print_help()
        return 1

    fs_parser.set_defaults(func=_fs_help)
