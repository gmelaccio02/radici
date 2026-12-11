"""Profile loading for transcription guidance and checks."""
from __future__ import annotations

import json
from pathlib import Path


def profile_path(name_or_file: str) -> Path:
    candidate = Path(name_or_file)
    if candidate.is_file():
        return candidate
    return Path(__file__).parents[1] / "data" / "profiles" / f"{name_or_file}.md"


def load_profile(name_or_file: str) -> dict:
    """Load JSON front matter from a bundled or user-provided Markdown profile."""
    path = profile_path(name_or_file)
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"Profile {path} has no front matter")
    _, front_matter, _ = text.split("---", 2)
    profile = json.loads(front_matter.strip())
    profile["path"] = str(path)
    return profile


def list_profiles() -> list[str]:
    """Names of the bundled profiles, sorted."""
    folder = Path(__file__).parents[1] / "data" / "profiles"
    return sorted(path.stem for path in folder.glob("*.md"))
