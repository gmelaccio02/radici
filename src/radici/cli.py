"""Command line entry point: ``radici <command> ...``.

Each feature module exposes ``register(subparsers)``, which adds its own
sub-command(s) and sets ``func`` (a callable taking the parsed args and
returning an exit code). Keep this file free of feature logic.
"""
from __future__ import annotations

import argparse
import importlib
import sys

from . import __version__

# module path -> registers these commands
COMMAND_MODULES = [
    "radici.providers.iiif",            # fetch
    "radici.providers.antenati",        # names, antenati registers|browser, fetch --browser
    "radici.tiles",                     # tiles
    "radici.zoom",                      # zoom
    "radici.transcribe.commands",       # transcribe prepare|check|reconcile|eval
    "radici.render.report",             # report
    "radici.cite",                      # cite
    "radici.providers.familysearch",    # fs-links
    "radici.providers.fs_session",      # fs login|status|search|fulltext|film|image|person|tree
    "radici.ocr.commands",              # ocr, find-name
    "radici.calendar",                  # date (French republican calendar, ...)
    "radici.research.commands",         # research init|intake|check|log|timeline|report|import-gedcom|tree|export-gedcom
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="radici",
        description="AI-assisted genealogy research: find, download, transcribe and cite historical records.",
    )
    parser.add_argument("--version", action="version", version=f"radici {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    for name in COMMAND_MODULES:
        importlib.import_module(name).register(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    return int(args.func(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
