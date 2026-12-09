"""Generic IIIF register download (Presentation API v2 and v3) with Portale Antenati support.

``load_manifest`` reads a manifest (URL or local file) into a :class:`Manifest`;
``fetch_register`` downloads every page image into ``<out_dir>/images/pNNN.jpg``, writes
``register.json`` (``radici/register/1``, see docs/formats.md) and optionally a PDF.
Downloads resume: files already present and larger than ``MIN_VALID_BYTES`` are kept.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from ..http import Client, HttpError
from ..imaging import open_image
from ..paths import safe_child
from . import antenati

MIN_VALID_BYTES = 10_000  # smaller files are treated as failed/partial downloads
SCHEMA = "radici/register/1"
Progress = Callable[[str], None]


class IiifError(RuntimeError):
    """Raised for malformed manifests and unusable sources."""


@dataclass
class Canvas:
    id: str
    label: str
    image_service: str | None  # IIIF Image API base URL (no trailing slash)
    width: int | None = None
    height: int | None = None
    image_url: str | None = None  # direct image URL, used only when there is no image service
    image_api_version: int | None = None  # IIIF Image API major version (2 or 3)


@dataclass
class Manifest:
    title: str
    metadata: dict[str, str]
    canvases: list[Canvas]
    version: int = 2  # IIIF Presentation API major version (2 or 3)
    manifest_url: str = ""


# --- manifest parsing ---------------------------------------------------------------


def _text(value) -> str:
    """Flatten a IIIF label/value (string, list, v2 @value, v3 language map) to a string."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return "; ".join(t for t in (_text(v) for v in value) if t)
    if isinstance(value, dict):
        if "@value" in value:
            return _text(value["@value"])
        if not value:
            return ""
        for lang in ("it", "en", "none"):
            if lang in value:
                return _text(value[lang])
        return _text(next(iter(value.values())))
    return str(value)


def _as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _service_info(service) -> tuple[str | None, int | None]:
    for entry in _as_list(service):
        if isinstance(entry, dict):
            sid = entry.get("@id") or entry.get("id")
            if sid:
                stype = str(entry.get("type") or entry.get("@type") or "")
                context = json.dumps(entry.get("@context", ""))
                profile = entry.get("profile", "")
                profile_text = json.dumps(profile)
                version: int | None = None
                if stype == "ImageService3" or "image/3" in context or "image/3" in profile_text:
                    version = 3
                elif stype == "ImageService2" or "image/2" in context or "image/2" in profile_text:
                    version = 2
                elif profile in ("level0", "level1", "level2"):
                    version = 3
                return str(sid).rstrip("/"), version
    return None, None


def _manifest_version(data: dict) -> int:
    context = json.dumps(data.get("@context", ""))
    if "presentation/3" in context or (data.get("type") == "Manifest" and "items" in data):
        return 3
    if "sequences" in data or data.get("@type") == "sc:Manifest":
        return 2
    raise IiifError("not a IIIF Presentation v2 or v3 manifest")


def _canvas_v2(raw: dict, index: int) -> Canvas:
    images = _as_list(raw.get("images"))
    resource = (images[0].get("resource") if images and isinstance(images[0], dict) else None) or {}
    image_url = resource.get("@id") if isinstance(resource, dict) else None
    service, api_version = _service_info(resource.get("service")) if isinstance(resource, dict) else (None, None)
    return Canvas(
        id=str(raw.get("@id") or ""),
        label=_text(raw.get("label")) or str(index),
        image_service=service,
        width=_int(raw.get("width")) or _int(resource.get("width")),
        height=_int(raw.get("height")) or _int(resource.get("height")),
        image_url=None if service else image_url,
        image_api_version=api_version,
    )


def _canvas_v3(raw: dict, index: int) -> Canvas:
    body: dict = {}
    for page in _as_list(raw.get("items")):
        for annotation in _as_list(page.get("items") if isinstance(page, dict) else None):
            candidate = _as_list(annotation.get("body"))[0] if annotation.get("body") else None
            if isinstance(candidate, dict) and candidate.get("type") == "Choice":
                candidate = _as_list(candidate.get("items"))[0] if candidate.get("items") else None
            if isinstance(candidate, dict):
                body = candidate
                break
        if body:
            break
    service, api_version = _service_info(body.get("service"))
    return Canvas(
        id=str(raw.get("id") or ""),
        label=_text(raw.get("label")) or str(index),
        image_service=service,
        width=_int(raw.get("width")) or _int(body.get("width")),
        height=_int(raw.get("height")) or _int(body.get("height")),
        image_url=None if service else body.get("id"),
        image_api_version=api_version,
    )


def parse_manifest(data: dict, manifest_url: str = "") -> Manifest:
    """Build a Manifest from already-parsed JSON (IIIF Presentation v2 or v3)."""
    version = _manifest_version(data)
    if version == 3:
        raw_canvases = [c for c in _as_list(data.get("items")) if isinstance(c, dict)]
        canvases = [_canvas_v3(c, i) for i, c in enumerate(raw_canvases, 1)]
    else:
        raw_canvases = []
        for sequence in _as_list(data.get("sequences")):
            raw_canvases.extend(c for c in _as_list(sequence.get("canvases")) if isinstance(c, dict))
        canvases = [_canvas_v2(c, i) for i, c in enumerate(raw_canvases, 1)]
    metadata: dict[str, str] = {}
    for item in _as_list(data.get("metadata")):
        if isinstance(item, dict):
            key = _text(item.get("label"))
            if key:
                metadata[key] = _text(item.get("value"))
    return Manifest(
        title=_text(data.get("label")) or "register",
        metadata=metadata,
        canvases=canvases,
        version=version,
        manifest_url=manifest_url or str(data.get("@id") or data.get("id") or ""),
    )


def _is_url(source: str) -> bool:
    return urllib.parse.urlsplit(source).scheme in ("http", "https")


def load_manifest(url_or_path: str | Path, client: Client | None = None) -> Manifest:
    """Load a IIIF manifest (v2 or v3) from a URL (needs ``client``) or a local JSON file."""
    source = str(url_or_path)
    if _is_url(source):
        if client is None:
            raise IiifError("a client is required to load a manifest from a URL")
        return parse_manifest(client.get_json(source), manifest_url=source)
    path = Path(source)
    if not path.is_file():
        raise IiifError(f"manifest not found: {source}")
    return parse_manifest(json.loads(path.read_text(encoding="utf-8")))


# --- download -----------------------------------------------------------------------


def register_name(manifest: Manifest) -> str:
    """A filesystem-friendly folder name built from the manifest title and type."""
    parts = [p.strip() for p in manifest.title.split(">")]
    pieces = [parts[-2] if len(parts) > 1 else "", manifest.metadata.get("Tipologia", ""), parts[-1]]
    name = "_".join(p for p in pieces if p)
    return re.sub(r"[^\w\-]+", "_", name).strip("_") or "register"


def _image_urls(canvas: Canvas, version: int) -> list[str]:
    """Candidate URLs for the full-size image, in the order they should be tried."""
    if not canvas.image_service:
        return [canvas.image_url] if canvas.image_url else []
    api_version = canvas.image_api_version or version
    sizes = ("max",) if api_version == 3 else ("full", "max")
    return [f"{canvas.image_service}/full/{size}/0/default.jpg" for size in sizes]


def _download_page(client, canvas: Canvas, version: int, target: Path) -> bool:
    for url in _image_urls(canvas, version):
        try:
            data = client.get_bytes(url, use_cache=False)
        except HttpError:
            continue
        if len(data) < MIN_VALID_BYTES:
            continue
        fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            with open_image(tmp_path) as image:
                image.verify()
            os.replace(tmp_path, target)
            return True
        except (OSError, ValueError, Image.DecompressionBombError):
            tmp_path.unlink(missing_ok=True)
            continue
    return False


def _actual_size(path: Path) -> tuple[int, int] | None:
    try:
        with open_image(path) as image:
            return image.size
    except Exception:  # noqa: BLE001 - corrupt or non-image file: keep manifest sizes
        return None


def _is_complete(path: Path) -> bool:
    return path.is_file() and path.stat().st_size >= MIN_VALID_BYTES


def fetch_register(
    source: str | Path,
    out_dir: str | Path | None,
    client: Client,
    pdf: bool = False,
    first: int | None = None,
    last: int | None = None,
    progress: Progress | None = None,
) -> dict:
    """Download a register and return the content written to ``register.json``.

    ``source`` is a Portale Antenati page link, a IIIF manifest URL or a local manifest file.
    ``first``/``last`` select an inclusive 1-based page range. ``out_dir`` None means a new
    folder named after the register in the current directory.
    """
    say = progress or (lambda message: None)
    source_text = str(source)
    provider = "iiif"
    manifest_url = source_text
    if _is_url(source_text):
        if antenati.is_antenati_url(source_text):
            provider = "antenati"
            manifest_url = antenati.resolve_manifest_url(source_text, client)
        manifest = load_manifest(manifest_url, client)
    else:
        manifest = load_manifest(source_text, client)
        manifest_url = manifest.manifest_url
        if antenati.is_antenati_url(manifest_url):
            provider = "antenati"

    total = len(manifest.canvases)
    if total == 0:
        raise IiifError("the manifest has no pages")
    start = max(first or 1, 1)
    stop = min(last or total, total)
    if start > stop:
        raise IiifError(f"empty page range {start}-{stop} (the register has {total} pages)")

    out = Path(out_dir) if out_dir else Path(register_name(manifest))
    images = out / "images"
    images.mkdir(parents=True, exist_ok=True)
    say(f"{manifest.title} | {total} pages | downloading {start}-{stop}")

    pages: list[dict] = []
    for n, canvas in enumerate(manifest.canvases, 1):
        relative = f"images/p{n:03d}.jpg"
        path = out / relative
        if start <= n <= stop and not _is_complete(path):
            if _download_page(client, canvas, manifest.version, path):
                say(f"page {n}/{stop} downloaded")
            else:
                say(f"error: page {n} could not be downloaded")
        elif start <= n <= stop:
            say(f"page {n}/{stop} already present")
        page = {
            "n": n,
            "canvas_id": canvas.id,
            "label": canvas.label,
            "image_service": canvas.image_service,
            "width": canvas.width,
            "height": canvas.height,
        }
        if canvas.image_url:
            page["image_url"] = canvas.image_url
        if _is_complete(path):
            page = {"n": n, "file": relative, **{k: v for k, v in page.items() if k != "n"}}
            size = _actual_size(path)
            if size:
                page["width"], page["height"] = size
        pages.append(page)

    record = {
        "schema": SCHEMA,
        "title": manifest.title,
        "provider": provider,
        "source_url": source_text if _is_url(source_text) else manifest_url,
        "manifest_url": manifest_url,
        "metadata": manifest.metadata,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pages": pages,
    }
    (out / "register.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if pdf:
        files = [str(safe_child(out, p["file"])) for p in pages if "file" in p]
        if files:
            import img2pdf

            pdf_path = out / f"{out.resolve().name}.pdf"
            pdf_path.write_bytes(img2pdf.convert(files, title=manifest.title))
            say(f"PDF: {pdf_path}")
    return record


# --- command line -------------------------------------------------------------------


def _client_for(source: str, delay: float) -> Client:
    if antenati.is_antenati_url(source):
        return antenati.make_client(delay)
    return Client(min_interval=delay)


def _cmd_fetch(args: argparse.Namespace) -> int:
    client = _client_for(args.source, args.delay)
    if not _is_url(args.source) and Path(args.source).is_file():
        # a local manifest may still point to Portale Antenati image servers
        try:
            if antenati.is_antenati_url(load_manifest(args.source).manifest_url):
                client = antenati.make_client(args.delay)
        except (IiifError, OSError, ValueError):
            pass
    try:
        record = fetch_register(
            args.source,
            args.output,
            client,
            pdf=args.pdf,
            first=args.first,
            last=args.last,
            progress=lambda message: print(message, file=sys.stderr),
        )
    except (IiifError, antenati.AntenatiError, HttpError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    wanted = range(args.first or 1, (args.last or len(record["pages"])) + 1)
    missing = [p["n"] for p in record["pages"] if p["n"] in wanted and "file" not in p]
    done = sum(1 for p in record["pages"] if "file" in p)
    print(f"{record['title']}: {done}/{len(record['pages'])} images available")
    if missing:
        print(f"missing pages: {missing}", file=sys.stderr)
        return 1
    return 0


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "fetch",
        help="download a register from an IIIF manifest or a Portale Antenati link",
        description="Download the page images of a register (IIIF v2/v3 manifest, local manifest file, "
        "or a Portale Antenati page link) into DIR/images and write DIR/register.json. "
        "Pages already downloaded are skipped, so an interrupted run can be repeated.",
    )
    parser.add_argument("source", help="Portale Antenati page link, IIIF manifest URL, or manifest JSON file")
    parser.add_argument("-o", "--output", required=True, metavar="DIR", help="register folder to create/update")
    parser.add_argument("--pdf", action="store_true", help="also build a PDF from the images (img2pdf)")
    parser.add_argument("--first", type=int, metavar="N", help="first page to download (1-based)")
    parser.add_argument("--last", type=int, metavar="M", help="last page to download (inclusive)")
    parser.add_argument("--delay", type=float, default=0.0, metavar="S", help="optional pause in seconds between requests (default 0)")
    parser.set_defaults(func=_cmd_fetch)
