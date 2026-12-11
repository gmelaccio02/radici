"""Polite HTTP client shared by every provider.

Rules every provider must follow:
- standard library only (urllib), no scraping of logged-in sessions;
- only ``http`` and ``https`` URLs (including after redirects);
- a per-response byte cap (``max_bytes``, default 200 MB);
- an optional delay between requests to the same host (``min_interval``, default 0);
- a small number of retries with backoff on network errors and 429/5xx;
- an optional on-disk cache written atomically so repeated runs do not hit the archive again.
"""
from __future__ import annotations

import hashlib
import json
import os
import ssl
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_USER_AGENT = "radici/0.1 (+https://github.com/gmelaccio02/radici)"
DEFAULT_MAX_BYTES = 200 * 1024 * 1024  # 200 MB
_ALLOWED_SCHEMES = {"http", "https"}
_CHUNK_SIZE = 64 * 1024


class HttpError(RuntimeError):
    """Raised when a request fails after all retries or violates safety checks."""

    def __init__(self, url: str, status: int | None, message: str):
        super().__init__(f"{status or 'ERR'} {url}: {message}")
        self.url = url
        self.status = status


def _validate_url(url: str) -> None:
    scheme = urllib.parse.urlsplit(url).scheme.lower()
    if scheme not in _ALLOWED_SCHEMES:
        raise HttpError(url, None, f"unsupported URL scheme: {scheme or '(empty)'}")


_TLS_HINT = (
    "TLS certificate verification failed. The CA bundle of this Python may lack the archive's root "
    "certificate: install the optional extra `pip install 'radici[truststore]'` to use the operating "
    "system's trust store, or point SSL_CERT_FILE to an up-to-date CA bundle."
)


def _ssl_context() -> ssl.SSLContext:
    """Return a verifying TLS context, preferring the OS trust store when `truststore` is installed."""
    try:
        import truststore
    except ImportError:
        return ssl.create_default_context()
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def _read_bounded(resp, url: str, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = resp.read(_CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HttpError(url, getattr(resp, "status", None), f"response exceeds max_bytes ({max_bytes})")
        chunks.append(chunk)
    return b"".join(chunks)


class Client:
    def __init__(
        self,
        headers: dict[str, str] | None = None,
        min_interval: float = 0.0,
        retries: int = 4,
        timeout: float = 60.0,
        cache_dir: str | Path | None = None,
        max_bytes: int = DEFAULT_MAX_BYTES,
    ):
        self.headers = {"User-Agent": DEFAULT_USER_AGENT, **(headers or {})}
        self.min_interval = min_interval
        self.retries = retries
        self.timeout = timeout
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.max_bytes = max_bytes
        self._last: dict[str, float] = {}
        self._opener = urllib.request.build_opener(
            _SafeRedirectHandler(), urllib.request.HTTPSHandler(context=_ssl_context())
        )

    def _wait(self, url: str) -> None:
        host = urllib.parse.urlsplit(url).netloc
        elapsed = time.monotonic() - self._last.get(host, 0.0)
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last[host] = time.monotonic()

    def _cache_path(self, url: str) -> Path | None:
        if not self.cache_dir:
            return None
        return self.cache_dir / hashlib.sha256(url.encode()).hexdigest()[:32]

    def get_bytes(self, url: str, use_cache: bool = True, max_bytes: int | None = None) -> bytes:
        _validate_url(url)
        limit = self.max_bytes if max_bytes is None else max_bytes
        cached = self._cache_path(url) if use_cache else None
        if cached and cached.exists():
            return cached.read_bytes()
        last_error: Exception | None = None
        status: int | None = None
        for attempt in range(self.retries):
            self._wait(url)
            try:
                req = urllib.request.Request(url, headers=self.headers)  # noqa: S310 - scheme validated above
                with self._opener.open(req, timeout=self.timeout) as resp:
                    data = _read_bounded(resp, url, limit)
                if cached:
                    _atomic_write(cached, data)
                return data
            except HttpError:
                raise
            except urllib.error.HTTPError as e:
                status, last_error = e.code, e
                if e.code not in (429, 500, 502, 503, 504):
                    break
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError):
                    raise HttpError(url, None, f"{e.reason}. {_TLS_HINT}") from e
                last_error = e
            if attempt + 1 < self.retries:
                time.sleep(2 * (attempt + 1))
        raise HttpError(url, status, str(last_error))

    def get_text(self, url: str, use_cache: bool = True) -> str:
        return self.get_bytes(url, use_cache).decode("utf-8", "replace")

    def get_json(self, url: str, use_cache: bool = True):
        return json.loads(self.get_bytes(url, use_cache))
