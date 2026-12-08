"""Validation and sequence checks for transcription folders."""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from .io import iter_transcriptions, validate
from .profiles import load_profile


def _records(items: list[tuple[int, dict]]):
    for image, transcription in items:
        for page_index, page in enumerate(transcription.get("pages", [])):
            for block_index, block in enumerate(page.get("blocks", [])):
                if block.get("kind") == "record":
                    yield image, page_index, block_index, block


def check_register(register_dir: str | Path, sub: str = "transcriptions", profile_name: str | None = None) -> dict:
    """Return a serializable validation report; errors make the CLI fail."""
    items = list(iter_transcriptions(register_dir, sub))
    errors: list[str] = []
    warnings: list[str] = []
    uncertain = 0
    for image, transcription in items:
        errors.extend(f"image {image}: {message}" for message in validate(transcription))
    profile = load_profile(profile_name) if profile_name else None
    numbered: list[tuple[int, int]] = []
    fragments = list(_records(items))
    transcribed_images = {image for image, _ in items}
    # fields of a record split across pages: merge the opening fragment with its continuations
    merged_fields: dict[int, dict] = {}
    opening: int | None = None
    for position, (_, _, _, block) in enumerate(fragments):
        if block.get("continues_from_previous") and opening is not None:
            target = merged_fields[opening]
            for key, value in block.get("fields", {}).items():
                if value and not target.get(key):
                    target[key] = value
        else:
            opening = position
            merged_fields[position] = dict(block.get("fields", {}))
        if not block.get("continues_on_next"):
            opening = None
    for position, (image, _, _, block) in enumerate(fragments):
        marker_count = sum(block.get(key, "").count(token) for key in ("original", "translation", "margin") for token in ("[?]", "[…]", "[covered]"))
        marker_count += sum(str(value).count(token) for value in block.get("fields", {}).values() for token in ("[?]", "[…]", "[covered]"))
        uncertain += marker_count + len(block.get("uncertain", []))
        if profile and not block.get("continues_from_previous", False):
            for field in profile.get("required_fields", []):
                if not merged_fields.get(position, {}).get(field):
                    errors.append(f"image {image} record {block.get('number', '?')}: missing required field {field}")
        match = re.match(r"\s*(\d+)", str(block.get("number", "")))
        if match and not block.get("continues_from_previous", False):
            numbered.append((int(match.group(1)), image))
        if block.get("continues_on_next"):
            # the continuation is the next fragment in reading order: the next page of the
            # same image (left -> right) or the first fragment of the following image
            following = fragments[position + 1] if position + 1 < len(fragments) else None
            next_image = image + 1
            if following is not None and following[0] in (image, next_image):
                if not following[3].get("continues_from_previous"):
                    errors.append(f"image {image} record {block.get('number', '?')}: continuation has no following fragment")
            elif next_image not in transcribed_images:
                warnings.append(
                    f"image {image} record {block.get('number', '?')}: continuation has no following fragment yet; image {next_image} is not transcribed"
                )
            else:
                errors.append(f"image {image} record {block.get('number', '?')}: continuation has no following fragment")
        if block.get("continues_from_previous") and (position == 0 or not fragments[position - 1][3].get("continues_on_next")):
            errors.append(f"image {image} record {block.get('number', '?')}: continuation lacks preceding fragment")
    values = [number for number, _ in numbered]
    duplicates = sorted(number for number, count in Counter(values).items() if count > 1)
    gaps = [number for number in range(min(values), max(values) + 1) if number not in values] if values else []
    jumps = [(left, right, image_left, image_right) for (left, image_left), (right, image_right) in zip(numbered, numbered[1:], strict=False) if right != left + 1]
    if duplicates:
        errors.append(f"duplicate record numbers: {duplicates}")
    if gaps:
        errors.append(f"missing record numbers: {gaps}")
    return {"transcriptions": len(items), "records": len(fragments), "range": [min(values), max(values)] if values else [], "gaps": gaps, "duplicates": duplicates, "jumps": jumps, "uncertainties": uncertain, "errors": errors, "warnings": warnings}


def render_report(report: dict) -> str:
    """Render the compact human CLI report."""
    return "\n".join([
        f"Transcriptions: {report['transcriptions']} | records: {report['records']} | range: {report['range'] or '-'}",
        f"Gaps: {report['gaps']} | duplicates: {report['duplicates']} | uncertainties: {report['uncertainties']}",
        f"Sequence jumps: {report['jumps']}",
        *(f"WARNING: {warning}" for warning in report["warnings"]),
        *(f"ERROR: {error}" for error in report["errors"]),
    ])
