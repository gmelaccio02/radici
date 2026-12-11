"""CLI commands for ``radici research``."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

from .gedcom import export_gedcom, validate_gedcom
from .model import (
    LogEntry,
    ResearchProject,
    Scope,
    Workspace,
    date_sort_key,
    living_warnings,
    load_workspace,
    relationship_warnings,
    save_workspace,
    validate_workspace,
)
from .report import render_research_report

_IMAGES_RE = re.compile(r"^[0-9]+(-[0-9]+)?$")

_WORKSPACE_README = """# Research Workspace (`radici/research/1`)

This folder holds a genealogical research project in plain JSON files:

- `research.json`: research question, scope (places, years, archives), status, and conclusion.
- `people.json`: persons (`P1`, `P2`, ...). Mark living or post-1925 persons with `"living": true`.
- `sources.json`: every source consulted (`S1`, `S2`, ...) with full citation and kind (`original|derivative|authored`).
- `assertions.json`: atomic claims (`A1`, `A2`, ...) tied to a source, classified by information and evidence.
- `events.json`: dated events (`E1`, `E2`, ...) linking persons (with roles) and supporting assertions.
- `hypotheses.json`: competing hypotheses (`H1`, `H2`, ...) with `for`/`against` assertion IDs and reasoning.
- `log.jsonl`: one JSON object per line (`L1`, `L2`, ...), recording every search including negative results and discarded leads (with `reason`).

Validate after edits with:

```
radici research check .
```
"""


def _split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.dir)
    today = date.today().isoformat()
    ws = Workspace(
        root=target,
        research=ResearchProject(
            title=args.title,
            question=args.question,
            scope=Scope(
                places=_split_csv(args.places),
                years=args.years or "",
                archives=_split_csv(args.archives),
            ),
            status="open",
            conclusion="",
            created=today,
            updated=today,
        ),
    )
    save_workspace(ws, target)
    (target / "README.md").write_text(_WORKSPACE_README, encoding="utf-8")
    print(f"Initialized research workspace in {target}")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    errors = validate_workspace(ws)
    for warn in [*living_warnings(ws), *relationship_warnings(ws)]:
        print(warn, file=sys.stderr)
    _warn_plan(args.dir)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print(
        f"OK: {len(ws.people)} people, {len(ws.sources)} sources, {len(ws.assertions)} assertions, "
        f"{len(ws.events)} events, {len(ws.hypotheses)} hypotheses, {len(ws.log)} log entries"
    )
    from .workspace_tools import format_verification, verification_status

    for line in format_verification(verification_status(ws)):
        print(line)
    return 0


def _warn_plan(directory: str) -> None:
    """Remind the agent that searches should follow an approved intake plan."""
    from .intake import plan_status

    message = plan_status(directory)
    if message:
        print(message, file=sys.stderr)


def _cmd_log(args: argparse.Namespace) -> int:
    _warn_plan(args.dir)
    ws = load_workspace(args.dir)
    if args.result == "discarded" and not (args.reason or "").strip():
        print("ERROR: --reason is required when --result is 'discarded'", file=sys.stderr)
        return 1
    images = (args.images or "").replace(" ", "")
    if images and not _IMAGES_RE.match(images):
        print("ERROR: --images must be a number or a range like 1-40", file=sys.stderr)
        return 1
    if images and "-" in images:
        first, last = (int(x) for x in images.split("-"))
        if last < first:
            print("ERROR: --images range must go from low to high (e.g. 1-40)", file=sys.stderr)
            return 1
    entry = LogEntry(
        id=ws.next_id("L"),
        date=date.today().isoformat(),
        repository=args.repository,
        collection=args.collection or "",
        query=args.query,
        years=args.years or "",
        terms=args.terms or "",
        result=args.result,
        reason=args.reason or "",
        sources=_split_csv(args.sources),
        next_step=args.next_step or "",
        coverage=args.coverage or "",
        images=images,
        completeness=args.completeness or "",
        quality=args.quality or "",
    )
    ws.log.append(entry)
    ws.research.updated = date.today().isoformat()
    save_workspace(ws)
    print(f"Added log entry {entry.id} ({entry.result})")
    return 0


def _cmd_timeline(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    person = ws.person_by_id().get(args.person_id)
    if not person:
        print(f"ERROR: unknown person {args.person_id}", file=sys.stderr)
        return 1
    assertions = ws.assertion_by_id()
    sources = ws.source_by_id()

    rows: list[dict[str, Any]] = []
    for event in ws.events:
        for ep in event.persons:
            if ep.person == person.id:
                src_ids: list[str] = []
                for aid in event.assertions:
                    a = assertions.get(aid)
                    if a and a.source not in src_ids:
                        src_ids.append(a.source)
                rows.append(
                    {
                        "event_id": event.id,
                        "date": event.date,
                        "date_quality": event.date_quality if event.date else "",
                        "type": event.type,
                        "role": ep.role,
                        "place": event.place,
                        "sources": [
                            {
                                "id": sid,
                                "citation": sources[sid].short_citation or sources[sid].citation
                                if sid in sources
                                else sid,
                            }
                            for sid in src_ids
                        ],
                    }
                )
    rows.sort(key=lambda r: date_sort_key(r["date"]))

    if args.json:
        payload = {"person": person.id, "name": person.display_name(), "events": rows}
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print(f"Timeline for {person.id} ({person.display_name()}):")
    if not rows:
        print("  (no events)")
        return 0
    for row in rows:
        qual = f" [{row['date_quality']}]" if row["date"] and row["date_quality"] else ""
        src_text = ", ".join(s["id"] for s in row["sources"]) or "none"
        place = f" — {row['place']}" if row["place"] else ""
        print(f"  {row['date'] or '????'}{qual}  {row['type']} ({row['role']}){place}  [sources: {src_text}]")
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    out_path = Path(args.output) if args.output else Path(args.dir) / "dossier.html"
    render_research_report(args.dir, out_path)
    print(f"Wrote research dossier to {out_path}")
    return 0


def _cmd_export_gedcom(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    ged_text, warnings = export_gedcom(ws)
    for warn in warnings:
        print(f"WARNING: {warn}", file=sys.stderr)
    ged_errors = validate_gedcom(ged_text)
    if ged_errors:
        for err in ged_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(ged_text, encoding="utf-8")
    print(f"Wrote GEDCOM 7.0 to {out_path}")
    return 0


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("research", help="manage genealogical research workspaces")
    sub = parser.add_subparsers(dest="research_command", metavar="<subcommand>")

    p_init = sub.add_parser("init", help="initialize a new research workspace")
    p_init.add_argument("dir", help="workspace directory")
    p_init.add_argument("--title", required=True, help="project title")
    p_init.add_argument("--question", required=True, help="research question")
    p_init.add_argument("--places", help="comma-separated places")
    p_init.add_argument("--years", help="year range, e.g. 1820-1890")
    p_init.add_argument("--archives", help="comma-separated archives")
    p_init.set_defaults(func=_cmd_init)

    p_check = sub.add_parser("check", help="validate workspace schemas and cross-references")
    p_check.add_argument("dir", help="workspace directory")
    p_check.set_defaults(func=_cmd_check)

    p_log = sub.add_parser("log", help="append an entry to log.jsonl")
    p_log.add_argument("dir", help="workspace directory")
    p_log.add_argument("--repository", required=True)
    p_log.add_argument("--query", required=True)
    p_log.add_argument("--result", required=True, choices=["positive", "negative", "partial", "discarded"])
    p_log.add_argument("--reason")
    p_log.add_argument("--collection")
    p_log.add_argument("--years")
    p_log.add_argument("--terms")
    p_log.add_argument("--sources", help="comma-separated source IDs (e.g. S1,S2)")
    p_log.add_argument("--next-step", dest="next_step")
    p_log.add_argument("--coverage", help='free text on what was examined, e.g. "images 1-40 full; 41-60 top half only"')
    p_log.add_argument("--images", help="image range examined, e.g. 1-40")
    p_log.add_argument("--completeness", choices=["full", "partial", "none"], help="how completely the range was read")
    p_log.add_argument("--quality", choices=["good", "faded", "illegible"], help="legibility of the images")
    p_log.set_defaults(func=_cmd_log)

    p_timeline = sub.add_parser("timeline", help="print chronological events for a person")
    p_timeline.add_argument("dir", help="workspace directory")
    p_timeline.add_argument("person_id", help="person ID (e.g. P1)")
    p_timeline.add_argument("--json", action="store_true", help="output JSON")
    p_timeline.set_defaults(func=_cmd_timeline)

    p_report = sub.add_parser("report", help="render a self-contained HTML research dossier")
    p_report.add_argument("dir", help="workspace directory")
    p_report.add_argument("-o", "--output", help="output HTML path (default: <dir>/dossier.html)")
    p_report.set_defaults(func=_cmd_report)

    # v0.3 extensions: each module adds its own research sub-commands
    from . import gedcom_import, intake, kinship, merge, tree, workspace_tools

    for module in (intake, gedcom_import, merge, tree, kinship, workspace_tools):
        module.register_research(sub)

    p_ged = sub.add_parser("export-gedcom", help="export workspace to GEDCOM 7.0")
    p_ged.add_argument("dir", help="workspace directory")
    p_ged.add_argument("-o", "--output", required=True, help="output .ged file path")
    p_ged.set_defaults(func=_cmd_export_gedcom)

    parser.set_defaults(func=lambda a: (parser.print_help(), 1)[1])
