"""Browser-session mode for Portale Antenati.

Some networks get a Cloudflare challenge (HTTP 403) on direct requests to the portal,
its manifests or its images, while the portal's own viewer works in a normal browser.
This module runs the requests *inside* a page of ``antenati.cultura.gov.it`` opened in a
dedicated Chrome profile (never the user's everyday browser), over the Chrome DevTools
Protocol, exactly like ``radici fs`` does for FamilySearch.

The CDP plumbing (transport, Chrome discovery, in-page ``fetch`` builder) is reused from
:mod:`radici.providers.fs_session`; nothing there is changed.

:class:`BrowserClient` has the same ``get_bytes``/``get_text``/``get_json`` interface as
:class:`radici.http.Client`, so ``fetch_register`` downloads through it with the same
image checks (minimum size, Pillow verification, atomic writes) as a normal fetch.

Only Portale Antenati hosts can be requested through the session.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..http import DEFAULT_MAX_BYTES, HttpError
from . import antenati
from .fs_session import (
    BrowserNotRunningError,
    CDPTransport,
    FamilySearchError,
    WebSocketCDPTransport,
    _build_fetch_js,
    find_chrome_executable,
)

DEFAULT_PORT = 9334  # FamilySearch uses 9333: the two dedicated browsers can run side by side
DEFAULT_PROFILE_DIR = Path.home() / ".radici" / "antenati-browser"
PROFILE_ENV = "RADICI_ANTENATI_PROFILE"
PORTAL_URL = antenati.BASE_URL + "/"
DEFAULT_TIMEOUT = 120.0
_CHALLENGE_MARKERS = ("cf-chl", "Just a moment", "challenge-platform", "cf_chl_opt")


class AntenatiBrowserError(RuntimeError):
    """Raised when the dedicated browser cannot serve a request."""


def default_profile_dir() -> Path:
    """Profile folder of the dedicated browser (``$RADICI_ANTENATI_PROFILE`` overrides it)."""
    env = os.environ.get(PROFILE_ENV)
    return Path(env).expanduser() if env else DEFAULT_PROFILE_DIR


def looks_like_challenge(text: str) -> bool:
    """True when ``text`` looks like a Cloudflare challenge page instead of portal content."""
    head = text[:20000]
    return any(marker in head for marker in _CHALLENGE_MARKERS)


class AntenatiBrowserSession:
    """Dedicated Chrome with a tab on antenati.cultura.gov.it, driven over CDP."""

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

    def ensure_browser(self) -> None:
        """Start the dedicated Chrome on the portal if it is not already listening."""
        if self.is_browser_running():
            return
        exe = find_chrome_executable()
        if not exe:
            raise AntenatiBrowserError("Could not find Chrome or Chromium (or Playwright Chromium).")
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            exe,
            f"--remote-debugging-port={self.port}",
            f"--user-data-dir={self.profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            PORTAL_URL,
        ]
        if self._launcher is not None:
            self._launcher(cmd)
        else:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)  # noqa: S603
        for _ in range(30):
            if self.is_browser_running():
                return
            self._sleep(0.5)
        raise AntenatiBrowserError(f"Launched the browser on port {self.port}, but CDP did not become ready.")

    def _find_portal_tab(self) -> str | None:
        for target in self.transport.list_targets(self.port):
            url = str(target.get("url") or "")
            if target.get("type") == "page" and url.startswith(PORTAL_URL):
                ws_url = target.get("webSocketDebuggerUrl")
                if ws_url:
                    return str(ws_url)
        return None

    def ensure_tab(self) -> str:
        """Debugger URL of a tab on the portal, opening one when needed."""
        ws_url = self._find_portal_tab()
        if ws_url:
            return ws_url
        self.transport.new_tab(self.port, PORTAL_URL)
        for _ in range(40):
            ws_url = self._find_portal_tab()
            if ws_url:
                return ws_url
            self._sleep(0.25)
        raise AntenatiBrowserError("Opened a portal tab, but it never reached antenati.cultura.gov.it.")

    def _respect_delay(self) -> None:
        if self.delay <= 0 or self._last_request_at is None:
            return
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self.delay:
            self._sleep(self.delay - elapsed)

    def request(self, url: str, *, binary: bool = False, timeout: float = DEFAULT_TIMEOUT) -> tuple[int, str]:
        """Run ``fetch(url)`` inside the portal page; retry on 429/5xx. Returns ``(status, body)``.

        ``body`` is base64 when ``binary`` is true.
        """
        if not antenati.is_antenati_url(url):
            raise AntenatiBrowserError(f"only Portale Antenati URLs can go through the browser session: {url}")
        accept = "*/*" if binary else "text/html,application/json;q=0.9,*/*;q=0.8"
        js = _build_fetch_js(url, accept=accept, binary=binary, use_bearer=False)
        ws_url = self.ensure_tab()
        for attempt in range(self.max_retries + 1):
            self._respect_delay()
            self._last_request_at = time.monotonic()
            try:
                res = self.transport.evaluate(ws_url, js, timeout=timeout)
            except FamilySearchError as error:  # evaluation error raised by the shared transport
                if attempt >= self.max_retries:
                    raise AntenatiBrowserError(str(error)) from error
                self._sleep(self.backoff_base * (2**attempt))
                ws_url = self.ensure_tab()
                continue
            if not isinstance(res, dict) or "status" not in res:
                raise AntenatiBrowserError(f"Unexpected CDP response: {res!r}"[:300])
            status = int(res["status"])
            if (status == 429 or 500 <= status < 600) and attempt < self.max_retries:
                self._sleep(self.backoff_base * (2**attempt))
                continue
            return status, str(res.get("body") or "")
        raise AntenatiBrowserError("Request failed after retries.")


class BrowserClient:
    """``radici.http.Client``-compatible client that downloads through the dedicated browser."""

    def __init__(self, session: AntenatiBrowserSession, max_bytes: int = DEFAULT_MAX_BYTES) -> None:
        self.session = session
        self.max_bytes = max_bytes

    @property
    def min_interval(self) -> float:
        return self.session.delay

    @min_interval.setter
    def min_interval(self, value: float) -> None:
        self.session.delay = max(0.0, float(value))

    def get_bytes(self, url: str, use_cache: bool = True, max_bytes: int | None = None) -> bytes:  # noqa: ARG002
        limit = self.max_bytes if max_bytes is None else max_bytes
        try:
            status, body = self.session.request(url, binary=True)
        except (AntenatiBrowserError, BrowserNotRunningError) as error:
            raise HttpError(url, None, str(error)) from error
        if status == 403:
            raise HttpError(url, status, "blocked (Cloudflare?): solve the check in the dedicated browser window and retry")
        if status < 200 or status >= 300:
            raise HttpError(url, status, "request failed inside the browser session")
        if len(body) > (limit * 4) // 3 + 8:
            raise HttpError(url, status, f"response exceeds max_bytes ({limit})")
        data = base64.b64decode(body)
        if len(data) > limit:
            raise HttpError(url, status, f"response exceeds max_bytes ({limit})")
        return data

    def get_text(self, url: str, use_cache: bool = True) -> str:
        text = self.get_bytes(url, use_cache).decode("utf-8", "replace")
        if looks_like_challenge(text):
            raise HttpError(url, 403, "Cloudflare check page: solve it in the dedicated browser window and retry")
        return text

    def get_json(self, url: str, use_cache: bool = True):
        return json.loads(self.get_bytes(url, use_cache))


def session_from_args(args: argparse.Namespace) -> AntenatiBrowserSession:
    return AntenatiBrowserSession(
        port=getattr(args, "port", None) or DEFAULT_PORT,
        profile_dir=getattr(args, "browser_profile", None),
        delay=getattr(args, "delay", 0.0) or 0.0,
    )


def browser_client(args: argparse.Namespace, start: bool = True) -> BrowserClient:
    """Client for ``args`` (``--port``, ``--browser-profile``, ``--delay``); starts Chrome when ``start``."""
    session = session_from_args(args)
    if start:
        session.ensure_browser()
    elif not session.is_browser_running():
        raise AntenatiBrowserError(
            f"dedicated Antenati browser not running on port {session.port}: start it with `radici antenati browser`"
        )
    return BrowserClient(session)


def add_browser_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Chrome remote debugging port of the dedicated browser (default {DEFAULT_PORT})")
    parser.add_argument(
        "--browser-profile",
        metavar="DIR",
        help=f"profile folder of the dedicated browser (default ${PROFILE_ENV} or {DEFAULT_PROFILE_DIR})",
    )


# --- command line -------------------------------------------------------------------


def _cmd_fetch_browser(args: argparse.Namespace, original: Callable[[argparse.Namespace], int]) -> int:
    """``radici fetch --browser``: same as ``fetch`` but every request goes through the dedicated browser."""
    if not getattr(args, "browser", False):
        return original(args)
    from . import iiif

    source = str(args.source)
    if iiif._is_url(source) and not antenati.is_antenati_url(source):
        print("error: --browser only works with Portale Antenati links and manifests", file=sys.stderr)
        return 1
    try:
        client = browser_client(args)
        record = iiif.fetch_register(
            source,
            args.output,
            client,
            pdf=args.pdf,
            first=args.first,
            last=args.last,
            progress=lambda message: print(message, file=sys.stderr),
        )
    except (iiif.IiifError, antenati.AntenatiError, AntenatiBrowserError, HttpError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    wanted = range(args.first or 1, (args.last or len(record["pages"])) + 1)
    missing = [p["n"] for p in record["pages"] if p["n"] in wanted and "file" not in p]
    done = sum(1 for p in record["pages"] if "file" in p)
    print(f"{record['title']}: {done}/{len(record['pages'])} images available (browser session)")
    if missing:
        print(f"missing pages: {missing}", file=sys.stderr)
        return 1
    return 0


def _cmd_browser(args: argparse.Namespace) -> int:
    session = session_from_args(args)
    try:
        session.ensure_browser()
        session.ensure_tab()
    except (AntenatiBrowserError, BrowserNotRunningError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(
        f"Dedicated Antenati browser ready on port {session.port} (profile {session.profile_dir}). "
        "If the portal shows a check, solve it in that window; then use --browser."
    )
    return 0


def extend_fetch(subparsers) -> None:
    """Add ``--browser`` (and its options) to the existing ``fetch`` command."""
    fetch = getattr(subparsers, "choices", {}).get("fetch")
    if fetch is None:
        return
    fetch.add_argument(
        "--browser",
        action="store_true",
        help="Portale Antenati only: download through the dedicated browser session (for Cloudflare 403)",
    )
    add_browser_options(fetch)
    original = fetch.get_default("func")
    fetch.set_defaults(func=lambda args: _cmd_fetch_browser(args, original))


def register_browser_command(antenati_sub) -> None:
    parser = antenati_sub.add_parser(
        "browser",
        help="open the dedicated browser on Portale Antenati (for --browser mode)",
        description="Start (or reuse) a dedicated Chrome profile on antenati.cultura.gov.it, separate from "
        "your everyday browser. Requests made with --browser run inside that page.",
    )
    add_browser_options(parser)
    parser.set_defaults(func=_cmd_browser)
