"""Reconstruct ancestor/descendant trees with provenance status from a radici workspace."""
from __future__ import annotations

import argparse
import html
import sys
from collections import deque
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .gedcom import export_gedcom, validate_gedcom
from .model import (
    Event,
    Person,
    Relationship,
    ResearchProject,
    Scope,
    Workspace,
    load_workspace,
    save_workspace,
)

STATUS_PROVEN = "proven"
STATUS_FROM_TREE = "from tree"
STATUS_FROM_USER = "from user"
STATUS_CONFLICT = "conflict"

_STATUS_COLORS = {
    STATUS_PROVEN: ("#1b5e20", "#e8f5e9"),
    STATUS_FROM_TREE: ("#b26a00", "#fff8e1"),
    STATUS_FROM_USER: ("#0d47a1", "#e3f2fd"),
    STATUS_CONFLICT: ("#b71c1c", "#ffebee"),
}


def relationship_status_label(rel: Relationship) -> str:
    """Return display status label for a relationship."""
    if rel.status == "conflict":
        return STATUS_CONFLICT
    if rel.status == "proven" or rel.assertions or rel.provenance == "document":
        return STATUS_PROVEN
    if rel.status == "from_user" or rel.provenance == "user":
        return STATUS_FROM_USER
    return STATUS_FROM_TREE


def person_status_label(person: Person, ws: Workspace) -> str:
    """Return display status label for a person."""
    if person.provenance == "document":
        return STATUS_PROVEN
    if person.provenance == "user":
        return STATUS_FROM_USER
    if person.provenance == "tree":
        return STATUS_FROM_TREE
    if person.provenance == "mixed":
        return STATUS_CONFLICT
    # Fallback for v0.2 workspaces without explicit provenance
    for a in ws.assertions:
        if a.person == person.id:
            return STATUS_PROVEN
    for ev in ws.events:
        if ev.assertions and any(ep.person == person.id for ep in ev.persons):
            return STATUS_PROVEN
    return STATUS_FROM_TREE


def _person_dates_summary(person: Person, ws: Workspace) -> str:
    if person.living:
        return ""
    birth = ""
    death = ""
    for ev in ws.events:
        if not any(ep.person == person.id and ep.role == "principal" for ep in ev.persons):
            continue
        if ev.type in {"birth", "baptism"} and not birth and ev.date:
            birth = ev.date
        elif ev.type == "death" and not death and ev.date:
            death = ev.date
    if birth or death:
        return f" ({birth or '?'} - {death or '?'})"
    return ""


def _person_label(person: Person, ws: Workspace) -> str:
    if person.living:
        return "Living person"
    return f"{person.display_name()}{_person_dates_summary(person, ws)}"


@dataclass
class TreeSelection:
    root_id: str
    people_ids: set[str] = field(default_factory=set)
    relationships: list[Relationship] = field(default_factory=list)
    parents_of: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    children_of: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    person_status: dict[str, str] = field(default_factory=dict)
    ancestors_depth: int | None = None
    descendants_depth: int | None = None


def _collect_links(ws: Workspace, *, proven_only: bool) -> tuple[list[Relationship], dict[str, list[tuple[str, str]]], dict[str, list[tuple[str, str]]]]:
    """Collect active parent->child links from relationships.json (and events fallback)."""
    parents_of: dict[str, list[tuple[str, str]]] = {}
    children_of: dict[str, list[tuple[str, str]]] = {}
    active_rels: list[Relationship] = []
    seen_parent_pairs: set[tuple[str, str]] = set()

    for rel in ws.relationships:
        if rel.status == "rejected":
            continue
        label = relationship_status_label(rel)
        if proven_only and label != STATUS_PROVEN:
            continue
        active_rels.append(rel)
        if rel.type == "parent":
            pair = (rel.person1, rel.person2)
            if pair not in seen_parent_pairs:
                seen_parent_pairs.add(pair)
                parents_of.setdefault(rel.person2, []).append((rel.person1, label))
                children_of.setdefault(rel.person1, []).append((rel.person2, label))

    # Fallback: infer parent->child from birth/baptism events if not already in relationships
    for ev in ws.events:
        if ev.type not in {"birth", "baptism"}:
            continue
        ev_label = STATUS_PROVEN if ev.assertions or ev.provenance == "document" else STATUS_FROM_TREE
        if proven_only and ev_label != STATUS_PROVEN:
            continue
        fathers = [ep.person for ep in ev.persons if ep.role == "father"]
        mothers = [ep.person for ep in ev.persons if ep.role == "mother"]
        children = [ep.person for ep in ev.persons if ep.role in {"principal", "child"}]
        for cid in children:
            for pid in fathers + mothers:
                pair = (pid, cid)
                if pair not in seen_parent_pairs and pid != cid:
                    seen_parent_pairs.add(pair)
                    parents_of.setdefault(cid, []).append((pid, ev_label))
                    children_of.setdefault(pid, []).append((cid, ev_label))

    return active_rels, parents_of, children_of


def select_tree(
    ws: Workspace,
    root_id: str,
    *,
    ancestors: int | None = None,
    descendants: int | None = None,
    line: str | None = None,
    proven_only: bool = False,
) -> TreeSelection:
    """Select an ancestor/descendant subset rooted at ``root_id``."""
    people_by_id = ws.person_by_id()
    if root_id not in people_by_id:
        raise ValueError(f"Unknown root person: {root_id}")

    if ancestors is None and descendants is None:
        anc_limit: int | None = None
        desc_limit: int | None = None
    elif ancestors is not None and descendants is None:
        anc_limit = ancestors
        desc_limit = 0
    elif descendants is not None and ancestors is None:
        anc_limit = 0
        desc_limit = descendants
    else:
        anc_limit = ancestors
        desc_limit = descendants

    person_status = {p.id: person_status_label(p, ws) for p in ws.people}
    active_rels, parents_of, children_of = _collect_links(ws, proven_only=proven_only)

    selected_ids: set[str] = set()
    if not proven_only or person_status.get(root_id) == STATUS_PROVEN:
        selected_ids.add(root_id)

    # BFS upward for ancestors
    if anc_limit is None or anc_limit > 0:
        queue: deque[tuple[str, int]] = deque([(root_id, 0)])
        visited_anc: set[str] = {root_id}
        while queue:
            curr, depth = queue.popleft()
            if anc_limit is not None and depth >= anc_limit:
                continue
            for parent_id, _label in parents_of.get(curr, []):
                if proven_only and person_status.get(parent_id) != STATUS_PROVEN:
                    continue
                if depth == 0 and line == "paternal" and people_by_id[parent_id].sex != "M":
                    continue
                if depth == 0 and line == "maternal" and people_by_id[parent_id].sex != "F":
                    continue
                selected_ids.add(parent_id)
                if parent_id not in visited_anc:
                    visited_anc.add(parent_id)
                    queue.append((parent_id, depth + 1))

    # BFS downward for descendants
    if desc_limit is None or desc_limit > 0:
        queue_d: deque[tuple[str, int]] = deque([(root_id, 0)])
        visited_desc: set[str] = {root_id}
        while queue_d:
            curr, depth = queue_d.popleft()
            if desc_limit is not None and depth >= desc_limit:
                continue
            for child_id, _label in children_of.get(curr, []):
                if proven_only and person_status.get(child_id) != STATUS_PROVEN:
                    continue
                selected_ids.add(child_id)
                if child_id not in visited_desc:
                    visited_desc.add(child_id)
                    queue_d.append((child_id, depth + 1))

    kept_rels = [
        r for r in active_rels if r.person1 in selected_ids and r.person2 in selected_ids
    ]

    return TreeSelection(
        root_id=root_id,
        people_ids=selected_ids,
        relationships=kept_rels,
        parents_of=parents_of,
        children_of=children_of,
        person_status=person_status,
        ancestors_depth=anc_limit,
        descendants_depth=desc_limit,
    )


def build_subset_workspace(ws: Workspace, sel: TreeSelection, out_dir: Path) -> Workspace:
    """Create a self-contained Workspace containing only the selected subset."""
    kept_people = [p for p in ws.people if p.id in sel.people_ids]
    kept_events: list[Event] = []
    for ev in ws.events:
        kept_ep = [ep for ep in ev.persons if ep.person in sel.people_ids]
        if kept_ep:
            kept_events.append(
                Event(
                    id=ev.id,
                    type=ev.type,
                    persons=kept_ep,
                    assertions=list(ev.assertions),
                    date=ev.date,
                    date_quality=ev.date_quality,
                    place=ev.place,
                    provenance=ev.provenance,
                    origin=ev.origin,
                )
            )

    referenced_assertions: set[str] = set()
    for ev in kept_events:
        referenced_assertions.update(ev.assertions)
    for rel in sel.relationships:
        referenced_assertions.update(rel.assertions)
    for a in ws.assertions:
        if a.person in sel.people_ids:
            referenced_assertions.add(a.id)

    kept_assertions = [a for a in ws.assertions if a.id in referenced_assertions]
    referenced_sources: set[str] = {a.source for a in kept_assertions}
    for p in kept_people:
        for n in p.names:
            if n.source:
                referenced_sources.add(n.source)
    kept_sources = [s for s in ws.sources if s.id in referenced_sources]

    today = date.today().isoformat()
    research = ResearchProject(
        title=f"{ws.research.title} (tree subset: {sel.root_id})",
        question=ws.research.question,
        scope=Scope(
            places=list(ws.research.scope.places),
            years=ws.research.scope.years,
            archives=list(ws.research.scope.archives),
        ),
        status=ws.research.status,
        conclusion=ws.research.conclusion,
        created=ws.research.created or today,
        updated=today,
        notes=ws.research.notes,
    )
    return Workspace(
        root=out_dir,
        research=research,
        people=kept_people,
        sources=kept_sources,
        assertions=kept_assertions,
        events=kept_events,
        relationships=list(sel.relationships),
        hypotheses=[],
        log=[],
    )


def render_tree_text(ws: Workspace, sel: TreeSelection, sosa: dict[str, list[int]] | None = None) -> str:
    """Render an ASCII tree for ancestors and descendants of ``sel.root_id``.

    With ``sosa`` (person id -> Sosa numbers), ancestor lines are prefixed with ``#n``.
    """
    people_by_id = ws.person_by_id()
    lines: list[str] = []

    if sel.root_id not in sel.people_ids:
        return "(no matching people in selection)"

    root_person = people_by_id[sel.root_id]
    root_status = sel.person_status.get(sel.root_id, STATUS_FROM_TREE)
    lines.append(f"Root: {sel.root_id} {_person_label(root_person, ws)} [{root_status}]")

    def _walk_anc(pid: str, prefix: str, depth: int, seen: set[str]) -> None:
        if sel.ancestors_depth is not None and depth >= sel.ancestors_depth:
            return
        parents = [
            (par_id, rel_lbl)
            for par_id, rel_lbl in sel.parents_of.get(pid, [])
            if par_id in sel.people_ids
        ]
        for idx, (par_id, rel_lbl) in enumerate(parents):
            is_last = idx == len(parents) - 1
            branch = "`-- " if is_last else "|-- "
            next_prefix = prefix + ("    " if is_last else "|   ")
            par = people_by_id[par_id]
            p_status = sel.person_status.get(par_id, STATUS_FROM_TREE)
            num = f"#{'/'.join(str(n) for n in sosa[par_id])} " if sosa and par_id in sosa else ""
            lines.append(
                f"{prefix}{branch}^ {num}{par_id} {_person_label(par, ws)} [person: {p_status}, link: {rel_lbl}]"
            )
            if par_id not in seen:
                _walk_anc(par_id, next_prefix, depth + 1, seen | {par_id})

    def _walk_desc(pid: str, prefix: str, depth: int, seen: set[str]) -> None:
        if sel.descendants_depth is not None and depth >= sel.descendants_depth:
            return
        children = [
            (ch_id, rel_lbl)
            for ch_id, rel_lbl in sel.children_of.get(pid, [])
            if ch_id in sel.people_ids
        ]
        for idx, (ch_id, rel_lbl) in enumerate(children):
            is_last = idx == len(children) - 1
            branch = "`-- " if is_last else "|-- "
            next_prefix = prefix + ("    " if is_last else "|   ")
            ch = people_by_id[ch_id]
            p_status = sel.person_status.get(ch_id, STATUS_FROM_TREE)
            lines.append(
                f"{prefix}{branch}v {ch_id} {_person_label(ch, ws)} [person: {p_status}, link: {rel_lbl}]"
            )
            if ch_id not in seen:
                _walk_desc(ch_id, next_prefix, depth + 1, seen | {ch_id})

    if sel.ancestors_depth is None or sel.ancestors_depth > 0:
        lines.append("Ancestors:")
        before = len(lines)
        _walk_anc(sel.root_id, "  ", 0, {sel.root_id})
        if len(lines) == before:
            lines.append("  (none)")

    if sel.descendants_depth is None or sel.descendants_depth > 0:
        lines.append("Descendants:")
        before = len(lines)
        _walk_desc(sel.root_id, "  ", 0, {sel.root_id})
        if len(lines) == before:
            lines.append("  (none)")

    return "\n".join(lines)


def render_tree_html(ws: Workspace, sel: TreeSelection) -> str:
    """Render a self-contained HTML tree with SVG ancestor diagram and descendant list."""
    people_by_id = ws.person_by_id()
    title = html.escape(ws.research.title or "Family Tree")

    # Build ancestor levels for SVG diagram (level 0 = root, level 1 = parents, ...)
    levels: list[list[tuple[str, str | None, str]]] = []
    if sel.root_id in sel.people_ids:
        levels.append([(sel.root_id, None, sel.person_status.get(sel.root_id, STATUS_FROM_TREE))])
        seen_svg: set[str] = {sel.root_id}
        depth = 0
        while sel.ancestors_depth is None or depth < sel.ancestors_depth:
            next_lvl: list[tuple[str, str | None, str]] = []
            for child_id, _, _ in levels[-1]:
                for par_id, rel_lbl in sel.parents_of.get(child_id, []):
                    if par_id in sel.people_ids and par_id not in seen_svg:
                        seen_svg.add(par_id)
                        next_lvl.append((par_id, child_id, rel_lbl))
            if not next_lvl:
                break
            levels.append(next_lvl)
            depth += 1

    box_w, box_h = 190, 56
    gap_x, gap_y = 24, 48
    max_cols = max((len(lvl) for lvl in levels), default=1)
    svg_w = max(480, max_cols * (box_w + gap_x) + 40)
    svg_h = max(140, len(levels) * (box_h + gap_y) + 40)

    coords: dict[str, tuple[float, float]] = {}
    svg_edges: list[str] = []
    svg_nodes: list[str] = []

    for lvl_idx, lvl in enumerate(levels):
        # Display oldest generation at top, root at bottom
        y = 20 + (len(levels) - 1 - lvl_idx) * (box_h + gap_y)
        total_w = len(lvl) * box_w + max(0, len(lvl) - 1) * gap_x
        start_x = (svg_w - total_w) / 2
        for i, (pid, child_id, link_lbl) in enumerate(lvl):
            x = start_x + i * (box_w + gap_x)
            coords[pid] = (x, y)
            person = people_by_id[pid]
            p_status = sel.person_status.get(pid, STATUS_FROM_TREE)
            fg, bg = _STATUS_COLORS.get(p_status, ("#333333", "#f5f5f5"))
            label = html.escape(_person_label(person, ws))
            if len(label) > 26:
                label = label[:23] + "..."
            sub_txt = html.escape(f"{pid} · {p_status}")
            svg_nodes.append(
                f'<g><rect x="{x:.1f}" y="{y:.1f}" width="{box_w}" height="{box_h}" rx="6" '
                f'fill="{bg}" stroke="{fg}" stroke-width="2"/>'
                f'<text x="{x + 10:.1f}" y="{y + 22:.1f}" font-size="13" font-weight="600" fill="#111">{label}</text>'
                f'<text x="{x + 10:.1f}" y="{y + 42:.1f}" font-size="11" fill="{fg}">{sub_txt}</text></g>'
            )
            if child_id and child_id in coords:
                cx, cy = coords[child_id]
                x1, y1 = x + box_w / 2, y + box_h
                x2, y2 = cx + box_w / 2, cy
                l_fg, _ = _STATUS_COLORS.get(link_lbl, ("#666", "#fff"))
                dash = ' stroke-dasharray="5,4"' if link_lbl != STATUS_PROVEN else ""
                svg_edges.append(
                    f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                    f'stroke="{l_fg}" stroke-width="2"{dash}/>'
                )

    def _desc_html(pid: str, depth: int, seen: set[str]) -> str:
        person = people_by_id[pid]
        p_status = sel.person_status.get(pid, STATUS_FROM_TREE)
        fg, bg = _STATUS_COLORS.get(p_status, ("#333333", "#f5f5f5"))
        badge = f'<span class="badge" style="color:{fg};background:{bg};border-color:{fg}">{html.escape(p_status)}</span>'
        item = f"<li><strong>{html.escape(pid)}</strong> {html.escape(_person_label(person, ws))} {badge}"
        if sel.descendants_depth is not None and depth >= sel.descendants_depth:
            return item + "</li>"
        children = [
            (ch_id, rel_lbl)
            for ch_id, rel_lbl in sel.children_of.get(pid, [])
            if ch_id in sel.people_ids and ch_id not in seen
        ]
        if children:
            sub_items = []
            for ch_id, rel_lbl in children:
                l_fg, l_bg = _STATUS_COLORS.get(rel_lbl, ("#333", "#f5f5f5"))
                link_badge = (
                    f'<span class="badge" style="color:{l_fg};background:{l_bg};border-color:{l_fg}">'
                    f"link: {html.escape(rel_lbl)}</span>"
                )
                sub_items.append(
                    _desc_html(ch_id, depth + 1, seen | {ch_id}).replace("</li>", f" {link_badge}</li>", 1)
                    if "<ul>" not in _desc_html(ch_id, depth + 1, seen | {ch_id})
                    else _desc_html(ch_id, depth + 1, seen | {ch_id})
                )
            item += "<ul>" + "".join(sub_items) + "</ul>"
        return item + "</li>"

    desc_html = (
        f"<ul>{_desc_html(sel.root_id, 0, {sel.root_id})}</ul>"
        if sel.root_id in sel.people_ids
        else "<p>(no matching people)</p>"
    )

    legend_items = "".join(
        f'<span class="badge" style="color:{fg};background:{bg};border-color:{fg}">{html.escape(lbl)}</span>'
        for lbl, (fg, bg) in _STATUS_COLORS.items()
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title} — Tree</title>
<style>
body {{ font-family: system-ui, -apple-system, sans-serif; margin: 2rem; color: #1a1a1a; background: #fafafa; }}
h1, h2 {{ margin-bottom: 0.5rem; }}
.legend {{ display: flex; gap: 0.6rem; flex-wrap: wrap; margin: 1rem 0; }}
.badge {{ display: inline-block; padding: 0.15rem 0.5rem; border-radius: 4px; border: 1px solid; font-size: 0.8rem; font-weight: 600; }}
.card {{ background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 1rem; margin-bottom: 1.5rem; overflow-x: auto; }}
ul {{ line-height: 1.8; }}
</style>
</head>
<body>
<h1>{title}</h1>
<p>Root person: <strong>{html.escape(sel.root_id)}</strong></p>
<div class="legend">{legend_items}</div>
<div class="card">
<h2>Ancestors</h2>
<svg width="{svg_w}" height="{svg_h}" viewBox="0 0 {svg_w} {svg_h}" xmlns="http://www.w3.org/2000/svg">
{"".join(svg_edges)}
{"".join(svg_nodes)}
</svg>
</div>
<div class="card">
<h2>Descendants</h2>
{desc_html}
</div>
</body>
</html>
"""


def _cmd_tree(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    try:
        sel = select_tree(
            ws,
            args.root,
            ancestors=args.ancestors,
            descendants=args.descendants,
            line=args.line,
            proven_only=args.proven_only,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    did_output = False
    if args.outdir:
        out_dir = Path(args.outdir)
        sub_ws = build_subset_workspace(ws, sel, out_dir)
        save_workspace(sub_ws, out_dir)
        print(f"Wrote subset workspace ({len(sub_ws.people)} people) to {out_dir}")
        did_output = True

    if args.gedcom:
        sub_ws = build_subset_workspace(ws, sel, ws.root)
        ged_text, warnings = export_gedcom(sub_ws)
        for w in warnings:
            print(f"WARNING: {w}", file=sys.stderr)
        ged_errors = validate_gedcom(ged_text)
        if ged_errors:
            for err in ged_errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        ged_path = Path(args.gedcom)
        ged_path.parent.mkdir(parents=True, exist_ok=True)
        ged_path.write_text(ged_text, encoding="utf-8")
        print(f"Wrote GEDCOM 7.0 subset to {ged_path}")
        did_output = True

    if args.html:
        html_path = Path(args.html)
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(render_tree_html(ws, sel), encoding="utf-8")
        print(f"Wrote HTML tree to {html_path}")
        did_output = True

    if args.text or not did_output:
        sosa = None
        if args.sosa:
            from .kinship import sosa_by_person

            sosa = sosa_by_person(ws, args.root, proven_only=args.proven_only)
        print(render_tree_text(ws, sel, sosa))

    return 0


def register_research(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register ``radici research tree``."""
    p = sub.add_parser("tree", help="rebuild an ancestor/descendant tree on request")
    p.add_argument("dir", help="workspace directory")
    p.add_argument("--root", required=True, help="root person ID (e.g. P1)")
    p.add_argument("--ancestors", type=int, default=None, help="max ancestor generations")
    p.add_argument("--descendants", type=int, default=None, help="max descendant generations")
    p.add_argument("--line", choices=["paternal", "maternal"], help="restrict ancestor line")
    p.add_argument("--proven-only", action="store_true", help="include only proven people and links")
    p.add_argument("-o", "--outdir", help="write subset into a new workspace directory")
    p.add_argument("--gedcom", help="export subset to a GEDCOM 7.0 file")
    p.add_argument("--html", help="render self-contained HTML tree")
    p.add_argument("--text", action="store_true", help="print ASCII tree to stdout")
    p.add_argument("--sosa", action="store_true", help="prefix ancestors with Sosa/Ahnentafel numbers in text output")
    p.set_defaults(func=_cmd_tree)
