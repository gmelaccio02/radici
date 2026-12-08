"""Evidence-style citations for archival registers."""
from __future__ import annotations

import argparse
from datetime import date
from typing import Any

from .transcribe.io import load_register


def _metadata(register: dict[str, Any], *names: str) -> str | None:
    metadata = register.get("metadata", {})
    lowered = {str(key).lower(): value for key, value in metadata.items()}
    for name in names:
        value = lowered.get(name.lower())
        if value not in (None, ""):
            return str(value)
    return None


def _register_parts(register: dict[str, Any]) -> tuple[str | None, list[str]]:
    title_parts = [part.strip() for part in str(register.get("title", "")).split(">") if part.strip()]
    archive = title_parts[0] if title_parts else _metadata(register, "archive", "archivio")
    details = title_parts[1:]
    locality = _metadata(register, "locality", "place", "località", "comune")
    year = _metadata(register, "year", "anno")
    record_type = _metadata(register, "record type", "type", "tipologia", "registro")
    for value in (locality, year, record_type):
        if value and value not in details:
            details.append(value)
    return archive, details


def citation(
    register: dict[str, Any],
    page: int,
    record: str | None = None,
    style: str = "evidence",
) -> str:
    """Return a citation for one register page, optionally narrowed to a record."""
    if style not in {"evidence", "short"}:
        raise ValueError("style must be 'evidence' or 'short'")
    archive, details = _register_parts(register)
    page_data = next(
        (item for item in register.get("pages", []) if item.get("n") == page),
        {},
    )
    canvas_id = page_data.get("canvas_id")
    stable_canvas = canvas_id if isinstance(canvas_id, str) and "/ark:/" in canvas_id else None
    source = stable_canvas or register.get("source_url") or register.get("manifest_url")
    item = f"image {page}"
    if record:
        item += f", record {record}"
    if style == "short":
        head = ", ".join(part for part in (archive, " > ".join(details)) if part)
        return "; ".join(part for part in (head, item, str(source) if source else None) if part)
    parts = [part for part in (archive, " > ".join(details)) if part]
    parts.append(item)
    if source:
        parts.append(str(source))
    parts.append(f"accessed {date.today().isoformat()}")
    return "; ".join(parts)


def register_citation(register: dict[str, Any], style: str = "evidence") -> str:
    """Return a citation for the register as a whole, without an image number."""
    if style not in {"evidence", "short"}:
        raise ValueError("style must be 'evidence' or 'short'")
    archive, details = _register_parts(register)
    source = register.get("source_url") or register.get("manifest_url")
    parts = [part for part in (archive, " > ".join(details)) if part]
    if source:
        parts.append(str(source))
    if style == "evidence":
        parts.append(f"accessed {date.today().isoformat()}")
    return "; ".join(parts)


def _command(args: argparse.Namespace) -> int:
    register = load_register(args.register)
    print(citation(register, args.page, args.record, args.style))
    return 0


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("cite", help="print a citation for a register image")
    parser.add_argument("register", help="register folder")
    parser.add_argument("--page", required=True, type=int, help="1-based image number")
    parser.add_argument("--record", help="record number")
    parser.add_argument("--style", choices=("evidence", "short"), default="evidence")
    parser.set_defaults(func=_command)
