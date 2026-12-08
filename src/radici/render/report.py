"""Render a self-contained HTML report for a transcribed archival register."""
from __future__ import annotations

import argparse
import base64
import html
import io
import re
import urllib.parse
from pathlib import Path
from typing import Any

from PIL import Image

from ..cite import citation, register_citation
from ..imaging import open_image
from ..paths import safe_child
from ..transcribe.io import iter_transcriptions, load_register

_UNCERTAIN = re.compile(r"(\[\?\]|\[…\]|\[covered\])")
_THUMB_MAX_SIZE = 1200


def _escape(value: Any) -> str:
    return html.escape(str(value), quote=True).replace("\n", "<br>\n")


def _marked(value: Any) -> str:
    escaped = _escape(value)
    return _UNCERTAIN.sub(r'<mark class="uncertain">\1</mark>', escaped)


def _safe_image_ref(root: Path, raw_file: Any) -> tuple[Path | None, str | None]:
    if not isinstance(raw_file, str) or not raw_file.strip():
        return None, None
    if urllib.parse.urlsplit(raw_file).scheme or ":" in raw_file:
        return None, None
    try:
        resolved = safe_child(root, raw_file)
    except ValueError:
        return None, None
    rel_href = resolved.relative_to(root.resolve()).as_posix()
    return resolved, rel_href


def _image_data(path: Path | None) -> str | None:
    if path is None or not path.is_file():
        return None
    try:
        with open_image(path) as image:
            image.thumbnail((_THUMB_MAX_SIZE, _THUMB_MAX_SIZE))
            if image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            buf = io.BytesIO()
            image.save(buf, format="JPEG", quality=85)
    except (OSError, ValueError, Image.DecompressionBombError):
        return None
    return f"data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"


def _field_rows(fields: dict[str, Any]) -> str:
    rows = []
    for key, value in fields.items():
        if value in (None, "", []):
            continue
        if isinstance(value, list):
            value = "; ".join(str(item) for item in value)
        rows.append(f"<tr><th>{_escape(key.replace('_', ' '))}</th><td>{_marked(value)}</td></tr>")
    return "".join(rows)


def _record_html(register: dict[str, Any], image_number: int, block: dict[str, Any]) -> str:
    number = block.get("number")
    heading = f"Record {_escape(number)}" if number else "Text"
    if number and block.get("continues_from_previous"):
        heading += " (continued)"
    margin = block.get("margin")
    fields = block.get("fields") or {}
    original = _marked(block.get("original", ""))
    translation = _marked(block.get("translation", "")) if block.get("translation") else "—"
    parts = [f'<article class="record" data-search="{_escape(" ".join(map(str, [margin or "", fields, block.get("original", ""), block.get("translation", "")]))) .lower()}">']
    parts.append(f"<h3>{heading}</h3>")
    if margin:
        parts.append(f'<p class="margin">{_marked(margin)}</p>')
    parts.append('<div class="columns"><section><h4>Original</h4>')
    parts.append(f"<p>{original}</p></section><section><h4>Translation</h4><p>{translation}</p></section></div>")
    rows = _field_rows(fields)
    if rows:
        parts.append(f"<table>{rows}</table>")
    uncertain = block.get("uncertain") or []
    if uncertain:
        parts.append(f'<p class="uncertainties"><strong>Uncertainties:</strong> {_marked("; ".join(uncertain))}</p>')
    parts.append(f'<p class="citation">{_escape(citation(register, image_number, str(number) if number else None))}</p>')
    parts.append("</article>")
    return "".join(parts)


def render_report(
    register_dir: str | Path,
    out: str | Path | None = None,
    transcriptions: str = "transcriptions",
    thumbs: bool = True,
) -> str:
    """Write and return one self-contained report HTML document for a register folder."""
    root = Path(register_dir)
    register = load_register(root)
    pages = {int(page["n"]): page for page in register.get("pages", [])}
    index: list[tuple[str, str, int, str]] = []
    content: list[str] = []
    for image_number, transcription in iter_transcriptions(root, sub=transcriptions):
        page = pages.get(image_number, {})
        image_file, rel_href = _safe_image_ref(root, page.get("file"))
        source = _escape(rel_href) if rel_href else ""
        thumbnail = _image_data(image_file) if thumbs else None
        content.append(f'<section class="page" id="page-{image_number}"><header><h2>Image {image_number}</h2>')
        if thumbnail and source:
            content.append(f'<a href="{source}"><img class="thumbnail" src="{thumbnail}" alt="Image {image_number} thumbnail"></a>')
        elif thumbnail:
            content.append(f'<img class="thumbnail" src="{thumbnail}" alt="Image {image_number} thumbnail">')
        elif source:
            content.append(f'<a class="image-link" href="{source}">Open image</a>')
        content.append(f'<p class="citation">{_escape(citation(register, image_number))}</p></header>')
        for page_content in transcription.get("pages", []):
            for block in page_content.get("blocks", []):
                if block.get("kind") == "record" and not block.get("continues_from_previous", False):
                    fields = block.get("fields") or {}
                    index.append((str(fields.get("surname", "")), str(fields.get("given_name", block.get("margin", ""))), image_number, str(block.get("number", ""))))
                content.append(_record_html(register, image_number, block))
        content.append("</section>")
    index_rows = "".join(
        f'<tr data-search="{_escape((surname + " " + given).lower())}"><td>{_marked(surname)}</td><td>{_marked(given)}</td><td><a href="#page-{image}">{image}</a></td><td>{_escape(number)}</td></tr>'
        for surname, given, image, number in index
    )
    title = _escape(register.get("title", "Register report"))
    header_citation = _escape(register_citation(register))
    report = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><style>
:root{{--paper:#f6f1e7;--paper2:#fffdf8;--ink:#2b2622;--muted:#7a6f62;--line:#ddd2bf;--accent:#8a3b1f;--dark:#1b1916;--warn:#fff0c2}}*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}header.top{{background:var(--dark);color:#efe6d6;padding:24px max(20px,calc((100% - 1100px)/2));border-bottom:3px solid var(--accent)}}h1,h2,h3{{font-family:Georgia,serif}}h1{{margin:0;font-size:28px}}main{{max-width:1100px;margin:auto;padding:24px}}input{{width:100%;padding:10px;border:1px solid var(--line);border-radius:6px;font:inherit}}table{{border-collapse:collapse;width:100%;margin:12px 0;background:var(--paper2)}}th,td{{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}.page{{border-top:2px solid var(--accent);margin-top:34px;padding-top:16px}}.page>header{{display:grid;grid-template-columns:1fr auto;gap:0 20px;align-items:start}}.page>header h2{{margin:0}}.citation{{color:var(--muted);font-size:12px;grid-column:1/-1}}.thumbnail{{max-width:210px;max-height:160px;border:1px solid var(--line)}}.record{{background:var(--paper2);border:1px solid var(--line);border-left:4px solid var(--accent);padding:16px;margin:16px 0;border-radius:6px}}.record h3,.record h4{{margin:0 0 8px}}.columns{{display:grid;grid-template-columns:1fr 1fr;gap:20px}}.columns p{{white-space:normal;margin:0}}.margin{{font-weight:600}}.uncertain{{background:var(--warn);color:#705000;padding:0 2px}}.uncertainties{{color:#705000}}@media(max-width:650px){{.columns{{grid-template-columns:1fr}}.page>header{{display:block}}.thumbnail{{margin-top:10px}}}}
</style></head><body><header class="top"><h1>{title}</h1><p>{header_citation}</p></header><main>
<section><h2>Record index</h2><input id="filter" type="search" placeholder="Filter by name" aria-label="Filter records"><table id="index"><thead><tr><th>Surname</th><th>Given name</th><th>Image</th><th>Record</th></tr></thead><tbody>{index_rows}</tbody></table></section>{''.join(content)}
</main><script>const input=document.getElementById('filter');input.addEventListener('input',()=>{{const q=input.value.toLowerCase().trim();document.querySelectorAll('#index tbody tr, article.record').forEach(el=>el.hidden=!el.dataset.search.includes(q));}});</script></body></html>'''
    output = Path(out) if out else root / "report.html"
    output.write_text(report, encoding="utf-8")
    return report


def _command(args: argparse.Namespace) -> int:
    render_report(args.register, args.output, thumbs=not args.no_thumbs)
    return 0


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("report", help="render a self-contained transcription report")
    parser.add_argument("register", help="register folder")
    parser.add_argument("-o", "--output")
    parser.add_argument("--no-thumbs", action="store_true")
    parser.set_defaults(func=_command)
