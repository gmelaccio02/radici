"""Filesystem and schema helpers for transcription registers."""
from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

from jsonschema import Draft202012Validator

from ..paths import safe_child


def load_register(directory: str | Path) -> dict:
    """Load a register's ``register.json`` file."""
    return json.loads((Path(directory) / "register.json").read_text(encoding="utf-8"))


def iter_transcriptions(directory: str | Path, sub: str = "transcriptions") -> Iterator[tuple[int, dict]]:
    """Yield JSON transcriptions in deterministic image-number order."""
    root = safe_child(directory, sub)
    if not root.exists():
        return
    for path in sorted(root.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        yield int(data.get("image", 0)), data


def load_schema() -> dict:
    """Return the bundled transcription JSON Schema."""
    path = Path(__file__).parents[1] / "data" / "transcription.schema.json"
    return json.loads(path.read_text(encoding="utf-8"))


def validate(transcription: dict) -> list[str]:
    """Return human-readable schema validation errors, or an empty list."""
    validator = Draft202012Validator(load_schema())
    return [error.message for error in sorted(validator.iter_errors(transcription), key=str)]
