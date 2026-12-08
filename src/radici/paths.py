"""Path containment helpers for register and workspace folders."""
from __future__ import annotations

from pathlib import Path


def safe_child(root: str | Path, relative: str | Path) -> Path:
    """Resolve ``relative`` inside ``root`` and reject escapes.

    Rejects empty paths, absolute paths, ``..`` segments, and symlinks whose
    resolved target lies outside ``root``.
    """
    rel_text = str(relative).strip()
    if not rel_text:
        raise ValueError("relative path must not be empty")
    rel = Path(rel_text)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"path escapes root: {relative!r}")
    root_resolved = Path(root).resolve()
    candidate = (root_resolved / rel).resolve()
    if not candidate.is_relative_to(root_resolved):
        raise ValueError(f"path escapes root: {relative!r}")
    return candidate
