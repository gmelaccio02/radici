from __future__ import annotations

import base64
import io
import json
import random
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from radici import cli
from radici.http import HttpError
from radici.providers import antenati_browser as ab
from radici.providers.antenati_browser import AntenatiBrowserError, AntenatiBrowserSession, BrowserClient

FIXTURES = Path(__file__).parent / "fixtures"
PORTAL_TAB = {"type": "page", "url": "https://antenati.cultura.gov.it/", "webSocketDebuggerUrl": "ws://fake/1"}


def noisy_jpeg(seed: int = 1) -> bytes:
    rng = random.Random(seed)
    image = Image.new("RGB", (120, 90))
    image.putdata([(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(120 * 90)])
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=95)
    return buffer.getvalue()


class FakeTransport:
    """Fake CDP transport: answers in-page fetches by URL substring, never touches a browser."""

    def __init__(self, routes: dict[str, tuple[int, bytes]], tabs: list[dict[str, Any]] | None = None, running: bool = True):
        self.routes = routes
        self.tabs = [dict(PORTAL_TAB)] if tabs is None else tabs
        self.running = running
        self.expressions: list[str] = []
        self.new_tabs: list[str] = []

    def list_targets(self, port: int) -> list[dict[str, Any]]:  # noqa: ARG002
        if not self.running:
            raise ab.BrowserNotRunningError("not running")
        return self.tabs

    def new_tab(self, port: int, url: str) -> dict[str, Any]:  # noqa: ARG002
        self.new_tabs.append(url)
        tab = {"type": "page", "url": url, "webSocketDebuggerUrl": "ws://fake/new"}
        self.tabs.append(tab)
        return tab

    def evaluate(self, ws_url: str, expression: str, timeout: float = 120.0) -> Any:  # noqa: ARG002
        self.expressions.append(expression)
        for needle, (status, body) in self.routes.items():
            if needle in expression:
                return {"status": status, "body": base64.b64encode(body).decode() if "btoa" in expression else body.decode()}
        return {"status": 404, "body": ""}


def session(transport: FakeTransport, **kwargs) -> AntenatiBrowserSession:
    return AntenatiBrowserSession(transport=transport, sleep_fn=lambda s: None, **kwargs)


def test_default_profile_dir_env(monkeypatch, tmp_path):
    monkeypatch.setenv(ab.PROFILE_ENV, str(tmp_path / "prof"))
    assert ab.default_profile_dir() == tmp_path / "prof"
    monkeypatch.delenv(ab.PROFILE_ENV)
    assert ab.default_profile_dir() == ab.DEFAULT_PROFILE_DIR
    assert ab.DEFAULT_PORT != 9333  # not the FamilySearch browser


def test_request_runs_inside_portal_tab_and_rejects_other_hosts():
    transport = FakeTransport({"search-registry": (200, b"<html>ok</html>")})
    client = BrowserClient(session(transport))
    assert client.get_text("https://antenati.cultura.gov.it/search-registry/?localita=X") == "<html>ok</html>"
    assert "credentials: 'same-origin'" in transport.expressions[0]
    assert "Authorization" not in transport.expressions[0]
    with pytest.raises(HttpError):
        client.get_bytes("https://example.org/evil")
    assert len(transport.expressions) == 1


def test_opens_portal_tab_when_missing():
    transport = FakeTransport({"x": (200, b"y")}, tabs=[{"type": "page", "url": "https://other.example/", "webSocketDebuggerUrl": "ws://o"}])
    session(transport).ensure_tab()
    assert transport.new_tabs == [ab.PORTAL_URL]


def test_challenge_and_403_are_http_errors():
    transport = FakeTransport({"/chal": (200, (FIXTURES / "antenati_registry" / "challenge.html").read_bytes()), "/blocked": (403, b"")})
    client = BrowserClient(session(transport))
    with pytest.raises(HttpError) as first:
        client.get_text("https://antenati.cultura.gov.it/chal")
    assert first.value.status == 403
    with pytest.raises(HttpError) as second:
        client.get_bytes("https://antenati.cultura.gov.it/blocked")
    assert "Cloudflare" in str(second.value)


def test_retries_on_5xx_then_succeeds():
    calls = {"n": 0}

    class Flaky(FakeTransport):
        def evaluate(self, ws_url, expression, timeout=120.0):
            calls["n"] += 1
            return {"status": 503, "body": ""} if calls["n"] < 3 else {"status": 200, "body": "ok"}

    status, body = session(Flaky({}), max_retries=3).request("https://antenati.cultura.gov.it/x")
    assert (status, body) == (200, "ok") and calls["n"] == 3


def test_max_bytes_enforced():
    transport = FakeTransport({"big": (200, b"x" * 5000)})
    with pytest.raises(HttpError):
        BrowserClient(session(transport), max_bytes=1000).get_bytes("https://dam-antenati.cultura.gov.it/big")


def test_ensure_browser_launches_dedicated_profile(tmp_path, monkeypatch):
    transport = FakeTransport({}, running=False)
    launched: list[list[str]] = []

    def launcher(cmd):
        launched.append(cmd)
        transport.running = True

    monkeypatch.setattr(ab, "find_chrome_executable", lambda: "/usr/bin/chrome")
    s = AntenatiBrowserSession(transport=transport, sleep_fn=lambda s: None, launcher=launcher, profile_dir=tmp_path / "p")
    s.ensure_browser()
    assert f"--user-data-dir={tmp_path / 'p'}" in launched[0]
    assert f"--remote-debugging-port={ab.DEFAULT_PORT}" in launched[0]
    assert launched[0][-1] == ab.PORTAL_URL


def test_missing_chrome_is_clear_error(monkeypatch):
    monkeypatch.setattr(ab, "find_chrome_executable", lambda: None)
    with pytest.raises(AntenatiBrowserError):
        session(FakeTransport({}, running=False)).ensure_browser()


def test_fetch_browser_downloads_with_safe_image_handling(tmp_path, monkeypatch):
    manifest = (FIXTURES / "antenati_manifest_v2.json").read_bytes()
    good = noisy_jpeg(1)
    routes = {
        "containers/w9Xx3Py/manifest": (200, manifest),
    }
    data = json.loads(manifest)
    services = [c["images"][0]["resource"]["service"]["@id"] for c in data["sequences"][0]["canvases"]]
    routes[services[0] + "/full/full"] = (200, good)
    routes[services[1] + "/full/full"] = (200, b"<html>not an image</html>" * 1000)  # rejected by Pillow check
    routes[services[2] + "/full/full"] = (200, noisy_jpeg(2))
    transport = FakeTransport(routes)
    monkeypatch.setattr(ab, "AntenatiBrowserSession", lambda **kw: AntenatiBrowserSession(transport=transport, sleep_fn=lambda s: None, **kw))
    monkeypatch.setattr(AntenatiBrowserSession, "ensure_browser", lambda self: None)
    out = tmp_path / "reg"
    code = cli.main(["fetch", "https://dam-antenati.cultura.gov.it/antenati/containers/w9Xx3Py/manifest", "-o", str(out), "--browser"])
    assert code == 1  # page 2 was not a valid image
    record = json.loads((out / "register.json").read_text(encoding="utf-8"))
    assert [("file" in p) for p in record["pages"]] == [True, False, True]
    assert record["provider"] == "antenati"
    assert not list((out / "images").glob(".*tmp"))


def test_fetch_browser_refuses_non_antenati(tmp_path, capsys):
    assert cli.main(["fetch", "https://example.org/manifest.json", "-o", str(tmp_path / "x"), "--browser"]) == 1
    assert "Portale Antenati" in capsys.readouterr().err


def test_fetch_without_browser_flag_is_unchanged(tmp_path, monkeypatch):
    from radici.providers import iiif

    seen = {}
    monkeypatch.setattr(iiif, "fetch_register", lambda *a, **k: seen.setdefault("called", True) and {"title": "t", "pages": []})
    assert cli.main(["fetch", str(FIXTURES / "iiif_v3_manifest.json"), "-o", str(tmp_path / "y")]) == 0
    assert seen["called"]
