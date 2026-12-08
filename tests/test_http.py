"""Tests for radici.http (local 127.0.0.1 server, no external network)."""
from __future__ import annotations

import http.server
import threading
from pathlib import Path

import pytest

from radici.http import Client, HttpError


class _Handler(http.server.BaseHTTPRequestHandler):
    routes: dict[str, list[tuple[int, dict[str, str], bytes]]] = {}
    hits: list[str] = []

    def do_GET(self) -> None:  # noqa: N802
        self.hits.append(self.path)
        queue = self.routes.get(self.path)
        if not queue:
            self.send_response(404)
            self.end_headers()
            return
        status, headers, body = queue.pop(0) if len(queue) > 1 else queue[0]
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


@pytest.fixture()
def local_server():
    _Handler.routes = {}
    _Handler.hits = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    yield f"http://{host}:{port}", _Handler
    server.shutdown()
    server.server_close()


def test_rejects_non_http_schemes() -> None:
    client = Client(min_interval=0.0, retries=1)
    for bad in ("file:///etc/passwd", "ftp://example.test/a", "data:text/plain,hi", "relative/path"):
        with pytest.raises(HttpError, match="unsupported URL scheme"):
            client.get_bytes(bad)


def test_rejects_redirect_to_file_scheme(local_server) -> None:
    base, handler = local_server
    handler.routes["/redir"] = [(302, {"Location": "file:///etc/passwd"}, b"")]
    client = Client(min_interval=0.0, retries=2)
    with pytest.raises(HttpError, match="unsupported URL scheme|not allowed"):
        client.get_bytes(f"{base}/redir")
    assert handler.hits == ["/redir"]


def test_max_bytes_limit_enforced(local_server) -> None:
    base, handler = local_server
    handler.routes["/big"] = [(200, {}, b"x" * 2048)]
    client = Client(min_interval=0.0, retries=2, max_bytes=1024)
    with pytest.raises(HttpError, match="max_bytes"):
        client.get_bytes(f"{base}/big")
    assert handler.hits == ["/big"]


def test_retries_on_429_and_5xx(local_server, monkeypatch) -> None:
    monkeypatch.setattr("radici.http.time.sleep", lambda _: None)
    base, handler = local_server
    handler.routes["/flaky"] = [
        (429, {}, b"slow down"),
        (503, {}, b"unavailable"),
        (200, {}, b"ok-data"),
    ]
    client = Client(min_interval=0.0, retries=3)
    assert client.get_bytes(f"{base}/flaky") == b"ok-data"
    assert len(handler.hits) == 3


def test_atomic_cache_write_and_hit(local_server, tmp_path: Path) -> None:
    base, handler = local_server
    handler.routes["/cached"] = [(200, {}, b"payload-123")]
    cache_dir = tmp_path / "cache"
    client = Client(min_interval=0.0, retries=1, cache_dir=cache_dir)
    assert client.get_bytes(f"{base}/cached") == b"payload-123"
    assert client.get_bytes(f"{base}/cached") == b"payload-123"
    assert handler.hits == ["/cached"]
    files = list(cache_dir.iterdir())
    assert len(files) == 1
    assert not any(f.suffix == ".tmp" for f in files)
