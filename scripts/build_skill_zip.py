#!/usr/bin/env python3
"""Build an uploadable skill bundle (e.g. for claude.ai) with the radici CLI vendored inside.

The bundle layout is::

    radici/SKILL.md
    radici/references/*.md
    radici/vendor/radici/...        # the Python package (no tests, no caches)
    radici/vendor/VERSION

Inside environments where ``pip``/``uvx`` cannot download packages, the agent can run::

    PYTHONPATH=<skill-dir>/vendor python3 -m radici --help

Only ``pillow`` and ``jsonschema`` are imported at start-up; ``img2pdf`` and
``websocket-client`` are imported lazily by the commands that need them.

Usage: ``python scripts/build_skill_zip.py [-o dist/radici-skill.zip]``
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "radici"
PACKAGE_DIR = ROOT / "src" / "radici"

EXCLUDED_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}
EXCLUDED_NAMES = {".DS_Store"}


def package_version() -> str:
    text = (PACKAGE_DIR / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    if not match:
        raise SystemExit("cannot find __version__ in src/radici/__init__.py")
    return match.group(1)


def check_skill_frontmatter(skill_md: Path) -> None:
    text = skill_md.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        raise SystemExit("SKILL.md has no YAML front matter")
    header = match.group(1)
    if not re.search(r"^name:\s*radici\s*$", header, re.MULTILINE):
        raise SystemExit("SKILL.md front matter must contain 'name: radici'")
    description = re.search(r"^description:\s*(.+)$", header, re.MULTILINE)
    if not description or not description.group(1).strip():
        raise SystemExit("SKILL.md front matter must contain a description")
    if len(description.group(1)) > 1024:
        raise SystemExit("SKILL.md description is longer than 1024 characters")


def iter_files(base: Path):
    for path in sorted(base.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(base)
        if any(part in EXCLUDED_DIRS for part in rel.parts):
            continue
        if path.suffix in EXCLUDED_SUFFIXES or path.name in EXCLUDED_NAMES:
            continue
        yield path, rel


def build(output: Path) -> list[str]:
    skill_md = SKILL_DIR / "SKILL.md"
    check_skill_frontmatter(skill_md)
    version = package_version()
    output.parent.mkdir(parents=True, exist_ok=True)
    names: list[str] = []
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path, rel in iter_files(SKILL_DIR):
            name = f"radici/{rel.as_posix()}"
            bundle.write(path, name)
            names.append(name)
        for path, rel in iter_files(PACKAGE_DIR):
            name = f"radici/vendor/radici/{rel.as_posix()}"
            bundle.write(path, name)
            names.append(name)
        bundle.writestr("radici/vendor/VERSION", version + "\n")
        names.append("radici/vendor/VERSION")
    return names


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "dist" / "radici-skill.zip")
    args = parser.parse_args(argv)
    names = build(args.output)
    print(f"wrote {args.output} ({len(names)} files, radici {package_version()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
