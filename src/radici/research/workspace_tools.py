"""Session-resume helpers: coverage table, full-text find, summary, and original-image verification."""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from .model import Assertion, LogEntry, Workspace, load_workspace, save_workspace
from .tree import STATUS_PROVEN, relationship_status_label

# ---------------------------------------------------------------------------
# Verification on the original image (B5)
# ---------------------------------------------------------------------------


@dataclass
class VerificationStatus:
    total: int = 0
    verified: list[str] = field(default_factory=list)
    to_verify: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "records": self.total,
            "verified_on_original": len(self.verified),
            "verified": list(self.verified),
            "to_verify": list(self.to_verify),
        }


def assertion_verified(assertion: Assertion, ws: Workspace) -> bool:
    """An assertion is verified if flagged itself, or (unflagged) its source is flagged verified."""
    if assertion.verified_on_original is not None:
        return assertion.verified_on_original
    source = ws.source_by_id().get(assertion.source)
    return bool(source and source.verified_on_original)


def _basis(assertion: Assertion, ws: Workspace) -> str:
    source = ws.source_by_id().get(assertion.source)
    if source is None:
        return "unknown source"
    if source.provenance in {"tree", "user"}:
        return f"from {source.provenance}"
    if source.kind != "original":
        return f"{source.kind} source (index/transcription)"
    return "original source, image not yet checked"


def verification_status(ws: Workspace) -> VerificationStatus:
    status = VerificationStatus(total=len(ws.assertions))
    for a in ws.assertions:
        if assertion_verified(a, ws):
            status.verified.append(a.id)
        else:
            status.to_verify.append(
                {"id": a.id, "source": a.source, "basis": _basis(a, ws), "statement": a.statement}
            )
    return status


def format_verification(status: VerificationStatus) -> list[str]:
    if not status.total:
        return []
    lines = [f"{status.total} records identified, {len(status.verified)} verified on original"]
    if status.to_verify:
        lines.append("Still to verify on the original image:")
        for item in status.to_verify:
            lines.append(f"  {item['id']} [{item['source']}, {item['basis']}] {item['statement']}")
    return lines


def _cmd_verify(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    sources = ws.source_by_id()
    assertions = ws.assertion_by_id()
    value: bool | None = None if args.undo else True
    changed: list[str] = []
    for item_id in args.ids:
        target = assertions.get(item_id) or sources.get(item_id)
        if target is None:
            print(f"ERROR: unknown assertion or source {item_id}", file=sys.stderr)
            return 1
        target.verified_on_original = value
        changed.append(item_id)
    ws.research.updated = date.today().isoformat()
    save_workspace(ws)
    verb = "Cleared verification flag on" if args.undo else "Marked as verified on the original image:"
    print(f"{verb} {', '.join(changed)}")
    for line in format_verification(verification_status(ws))[:1]:
        print(line)
    return 0


# ---------------------------------------------------------------------------
# Coverage (B1)
# ---------------------------------------------------------------------------

_WEAK_COMPLETENESS = {"partial", "none"}
_WEAK_QUALITY = {"faded", "illegible"}
_WEAK_RESULTS = {"partial", "discarded"}


def _coverage_flags(entry: LogEntry) -> list[str]:
    flags: list[str] = []
    if entry.completeness in _WEAK_COMPLETENESS:
        flags.append(f"completeness {entry.completeness}")
    if entry.quality in _WEAK_QUALITY:
        flags.append(f"quality {entry.quality}")
    if entry.result in _WEAK_RESULTS:
        flags.append(f"result {entry.result}")
    if not (entry.coverage or entry.images or entry.completeness):
        flags.append("coverage not recorded")
    return flags


def coverage_table(ws: Workspace) -> list[dict[str, Any]]:
    """Group log entries by repository and collection, keeping log order."""
    groups: dict[tuple[str, str], list[LogEntry]] = {}
    for entry in ws.log:
        groups.setdefault((entry.repository, entry.collection), []).append(entry)
    out: list[dict[str, Any]] = []
    for (repo, coll), entries in groups.items():
        rows = []
        for e in entries:
            rows.append(
                {
                    "id": e.id,
                    "date": e.date,
                    "query": e.query,
                    "years": e.years,
                    "images": e.images,
                    "completeness": e.completeness,
                    "quality": e.quality,
                    "coverage": e.coverage,
                    "result": e.result,
                    "flags": _coverage_flags(e),
                }
            )
        out.append({"repository": repo, "collection": coll, "entries": rows})
    return out


def _cmd_coverage(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    table = coverage_table(ws)
    if args.json:
        print(json.dumps({"coverage": table}, indent=2, ensure_ascii=False))
        return 0
    if not table:
        print("No searches logged yet.")
        return 0
    gaps: list[str] = []
    for group in table:
        coll = f" / {group['collection']}" if group["collection"] else ""
        print(f"{group['repository']}{coll}")
        for row in group["entries"]:
            mark = "!" if row["flags"] else " "
            parts = [row["result"]]
            if row["years"]:
                parts.append(f"years {row['years']}")
            if row["images"]:
                parts.append(f"images {row['images']}")
            if row["completeness"]:
                parts.append(row["completeness"])
            if row["quality"]:
                parts.append(row["quality"])
            print(f" {mark} {row['id']} {row['date']}  {row['query']}  [{', '.join(parts)}]")
            if row["coverage"]:
                print(f"      coverage: {row['coverage']}")
            if row["flags"]:
                gaps.append(f"{row['id']} ({group['repository']}{coll}): {'; '.join(row['flags'])}")
    if gaps:
        print("\nTo revisit (!):")
        for gap in gaps:
            print(f"  {gap}")
    return 0


# ---------------------------------------------------------------------------
# Find (B2)
# ---------------------------------------------------------------------------


def normalize(text: str) -> str:
    """Casefold and strip accents so 'Nicolò' matches 'nicolo'."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def _fields_for(ws: Workspace) -> list[tuple[str, str, str, list[tuple[str, str]]]]:
    """Return (type, id, label, [(field, text)]) for every searchable item."""
    people = ws.person_by_id()
    items: list[tuple[str, str, str, list[tuple[str, str]]]] = []
    for p in ws.people:
        fields: list[tuple[str, str]] = []
        for idx, n in enumerate(p.names):
            key = "name" if idx == 0 else "alt name"
            fields.append((key, " ".join(x for x in (n.given, n.surname) if x)))
            if n.as_written:
                fields.append((f"{key} as written", n.as_written))
        fields.append(("notes", p.notes))
        items.append(("person", p.id, p.display_name(), fields))
    for e in ws.events:
        names = " ".join(
            people[ep.person].display_name() for ep in e.persons if ep.person in people
        )
        items.append(
            ("event", e.id, f"{e.type} {e.date}".strip(), [("type", e.type), ("date", e.date), ("place", e.place), ("persons", names)])
        )
    for a in ws.assertions:
        items.append(
            ("assertion", a.id, a.statement, [("statement", a.statement), ("field", a.field), ("value", a.value), ("notes", a.notes)])
        )
    for s in ws.sources:
        items.append(
            (
                "source",
                s.id,
                s.short_citation or s.citation,
                [
                    ("citation", s.citation),
                    ("short citation", s.short_citation),
                    ("repository", s.repository),
                    ("register", s.register),
                    ("record", s.record),
                    ("url", s.url),
                ],
            )
        )
    for h in ws.hypotheses:
        items.append(("hypothesis", h.id, h.statement, [("statement", h.statement), ("reasoning", h.reasoning)]))
    for r in ws.relationships:
        items.append(("relationship", r.id, f"{r.type} {r.person1}->{r.person2}", [("notes", r.notes)]))
    for entry in ws.log:
        items.append(
            (
                "log",
                entry.id,
                f"{entry.repository}: {entry.query} ({entry.result})",
                [
                    ("repository", entry.repository),
                    ("collection", entry.collection),
                    ("query", entry.query),
                    ("terms", entry.terms),
                    ("years", entry.years),
                    ("reason", entry.reason),
                    ("coverage", entry.coverage),
                    ("next step", entry.next_step),
                ],
            )
        )
    rp = ws.research
    items.append(
        (
            "research",
            "research.json",
            rp.title,
            [("title", rp.title), ("question", rp.question), ("conclusion", rp.conclusion), ("notes", rp.notes)],
        )
    )
    return items


def find(ws: Workspace, query: str) -> list[dict[str, Any]]:
    """Return items whose fields together contain every word of ``query`` (case/accent-insensitive)."""
    tokens = [t for t in normalize(query).split() if t]
    if not tokens:
        return []
    living = {p.id for p in ws.people if p.living}
    hits: list[dict[str, Any]] = []
    for kind, item_id, label, fields in _fields_for(ws):
        texts = [(name, text) for name, text in fields if text]
        joined = normalize(" ".join(text for _, text in texts))
        if not all(t in joined for t in tokens):
            continue
        matched = [name for name, text in texts if any(t in normalize(text) for t in tokens)]
        redacted = kind == "person" and item_id in living
        hits.append(
            {
                "type": kind,
                "id": item_id,
                "label": label,
                "fields": matched,
                "text": "" if redacted else "; ".join(text for name, text in texts if name in matched),
            }
        )
    return hits


def _cmd_find(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    hits = find(ws, args.text)
    if args.json:
        print(json.dumps({"query": args.text, "hits": hits}, indent=2, ensure_ascii=False))
        return 0
    if not hits:
        print(f"No matches for {args.text!r}.")
        return 0
    print(f"{len(hits)} match(es) for {args.text!r}:")
    for hit in hits:
        text = f" — {hit['text']}" if hit["text"] and hit["text"] != hit["label"] else ""
        print(f"  [{hit['type']}] {hit['id']} {hit['label']} ({', '.join(hit['fields'])}){text}")
    return 0


# ---------------------------------------------------------------------------
# Summary (B2)
# ---------------------------------------------------------------------------


def _intake_steps(ws: Workspace) -> list[dict[str, Any]]:
    path = ws.root / "intake.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    steps = ((data.get("plan") or {}).get("steps")) or []
    return [s for s in steps if isinstance(s, dict) and s.get("status", "todo") in {"todo", "doing"}]


def build_summary(ws: Workspace, *, last: int = 5) -> dict[str, Any]:
    sources = ws.source_by_id()
    proven: list[dict[str, str]] = []
    hypotheses: list[dict[str, str]] = []
    for a in ws.assertions:
        src = sources.get(a.source)
        prov = src.provenance if src else ""
        item = {"id": a.id, "source": a.source, "statement": a.statement}
        if src is not None and prov in {"", "document"}:
            proven.append(item)
        else:
            hypotheses.append({**item, "basis": f"source provenance {prov or 'unknown'}"})

    people = ws.person_by_id()

    def _name(pid: str) -> str:
        return people[pid].display_name() if pid in people else pid

    rel_proven: list[dict[str, str]] = []
    rel_unproven: list[dict[str, str]] = []
    for r in ws.relationships:
        if r.status == "rejected":
            continue
        label = relationship_status_label(r)
        item = {
            "id": r.id,
            "statement": f"{_name(r.person1)} ({r.person1}) {r.type} of {_name(r.person2)} ({r.person2})"
            if r.type == "parent"
            else f"{_name(r.person1)} ({r.person1}) spouse of {_name(r.person2)} ({r.person2})",
            "status": label,
        }
        (rel_proven if label == STATUS_PROVEN else rel_unproven).append(item)

    for h in ws.hypotheses:
        item = {"id": h.id, "statement": h.statement, "status": h.status}
        if h.status == "proven":
            proven.append({**item, "source": h.decisive_document})
        elif h.status in {"open", "supported"}:
            hypotheses.append({**item, "basis": f"hypothesis {h.status}"})

    next_steps: list[str] = []
    for entry in reversed(ws.log):
        if entry.next_step and entry.next_step not in next_steps:
            next_steps.append(entry.next_step)
    plan_steps = [
        {"id": str(s.get("id", "")), "lead": str(s.get("lead", "")), "status": str(s.get("status", "todo"))}
        for s in _intake_steps(ws)
    ]

    results = Counter(e.result for e in ws.log)
    negative_by_repo = Counter(e.repository for e in ws.log if e.result == "negative")
    recent = [e.to_dict() for e in ws.log[-last:]] if last > 0 else []

    return {
        "title": ws.research.title,
        "question": ws.research.question,
        "status": ws.research.status,
        "conclusion": ws.research.conclusion,
        "proven": proven,
        "proven_relationships": rel_proven,
        "hypotheses": hypotheses,
        "unproven_relationships": rel_unproven,
        "open_questions": {"next_steps": next_steps, "plan_steps": plan_steps},
        "log_counts": dict(results),
        "negative_searches": len([e for e in ws.log if e.result == "negative"]),
        "negative_by_repository": dict(negative_by_repo),
        "recent_log": recent,
        "verification": verification_status(ws).to_dict(),
    }


def _cmd_summary(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    data = build_summary(ws, last=args.last)
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    print(f"# {data['title']} [{data['status']}]")
    print(f"Question: {data['question']}")
    if data["conclusion"]:
        print(f"Conclusion: {data['conclusion']}")

    def _section(title: str, items: list[dict[str, str]], extra: str = "") -> None:
        print(f"\n{title} ({len(items)}):")
        if not items:
            print("  (none)")
        for it in items:
            tail = f" [{it[extra]}]" if extra and it.get(extra) else ""
            src = f" <{it['source']}>" if it.get("source") else ""
            print(f"  {it['id']}{src} {it['statement']}{tail}")

    _section("PROVEN (document-backed)", data["proven"])
    _section("Proven links", data["proven_relationships"])
    _section("HYPOTHESES (tree/user or not yet proven)", data["hypotheses"], "basis")
    _section("Unproven links", data["unproven_relationships"], "status")

    oq = data["open_questions"]
    print("\nOpen questions / next steps:")
    if not oq["next_steps"] and not oq["plan_steps"]:
        print("  (none recorded)")
    for step in oq["plan_steps"]:
        print(f"  plan {step['id']} [{step['status']}] {step['lead']}")
    for step in oq["next_steps"]:
        print(f"  next: {step}")

    counts = ", ".join(f"{k} {v}" for k, v in sorted(data["log_counts"].items())) or "none"
    print(f"\nSearches logged: {counts}")
    if data["negative_by_repository"]:
        neg = ", ".join(f"{k} {v}" for k, v in sorted(data["negative_by_repository"].items()))
        print(f"Negative searches by repository: {neg}")

    print(f"\nLast {len(data['recent_log'])} log entries:")
    if not data["recent_log"]:
        print("  (none)")
    for e in data["recent_log"]:
        cov = f" — coverage: {e['coverage']}" if e.get("coverage") else ""
        print(f"  {e['id']} {e['date']} {e['repository']}: {e['query']} ({e['result']}){cov}")

    ver = verification_status(ws)
    lines = format_verification(ver)
    if lines:
        print()
        for line in lines:
            print(line)
    return 0


def register_research(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register ``coverage``, ``find``, ``summary`` and ``verify``."""
    p_cov = sub.add_parser("coverage", help="show what was examined per repository/collection")
    p_cov.add_argument("dir", help="workspace directory")
    p_cov.add_argument("--json", action="store_true", help="output JSON")
    p_cov.set_defaults(func=_cmd_coverage)

    p_find = sub.add_parser("find", help="search persons, events, sources, assertions, log and notes")
    p_find.add_argument("dir", help="workspace directory")
    p_find.add_argument("text", help="text to find (case and accent insensitive; all words must match)")
    p_find.add_argument("--json", action="store_true", help="output JSON")
    p_find.set_defaults(func=_cmd_find)

    p_sum = sub.add_parser("summary", help="what is proven, what is hypothesis, next steps (read on resume)")
    p_sum.add_argument("dir", help="workspace directory")
    p_sum.add_argument("--last", type=int, default=5, help="number of recent log entries to show (default 5)")
    p_sum.add_argument("--json", action="store_true", help="output JSON")
    p_sum.set_defaults(func=_cmd_summary)

    p_ver = sub.add_parser("verify", help="mark assertions or sources as verified on the original image")
    p_ver.add_argument("dir", help="workspace directory")
    p_ver.add_argument("ids", nargs="+", help="assertion (A1) or source (S1) IDs")
    p_ver.add_argument("--undo", action="store_true", help="clear the verification flag instead")
    p_ver.set_defaults(func=_cmd_verify)
