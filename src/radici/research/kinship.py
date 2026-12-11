"""Kinship computations: relationship/MRCA with Italian civil-law degree, Sosa/Ahnentafel ancestors."""
from __future__ import annotations

import argparse
import html
import json
import sys
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .model import Workspace, date_sort_key, load_workspace
from .tree import STATUS_PROVEN, _collect_links, person_status_label

MAX_GENERATIONS = 40
_APPROX_PREFIXES = ("ABT", "BEF", "AFT", "BET", "CAL")


def parent_map(ws: Workspace, *, proven_only: bool = False) -> dict[str, list[str]]:
    """Return child -> parents using the same links as ``research tree``."""
    _, parents_of, _ = _collect_links(ws, proven_only=proven_only)
    status = {p.id: person_status_label(p, ws) for p in ws.people} if proven_only else {}
    out: dict[str, list[str]] = {}
    for child, parents in parents_of.items():
        kept = [pid for pid, _lbl in parents if not proven_only or status.get(pid) == STATUS_PROVEN]
        if kept:
            out[child] = kept
    return out


def _ancestor_paths(start: str, parents: dict[str, list[str]]) -> dict[str, list[str]]:
    """BFS upward: ancestor id -> shortest path [start, ..., ancestor] (start itself included)."""
    paths: dict[str, list[str]] = {start: [start]}
    queue: deque[str] = deque([start])
    while queue:
        cur = queue.popleft()
        if len(paths[cur]) > MAX_GENERATIONS:
            continue
        for par in parents.get(cur, []):
            if par not in paths:
                paths[par] = [*paths[cur], par]
                queue.append(par)
    return paths


# ---------------------------------------------------------------------------
# Relationship names
# ---------------------------------------------------------------------------


def _gendered(sex: str, male: str, female: str, neutral: str) -> str:
    return male if sex == "M" else female if sex == "F" else neutral


def _ordinal(n: int) -> str:
    words = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth"}
    if n in words:
        return words[n]
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _removed(n: int) -> str:
    if n == 0:
        return ""
    if n == 1:
        return " once removed"
    if n == 2:
        return " twice removed"
    return f" {n} times removed"


def relationship_name(d1: int, d2: int, sex1: str = "U", *, half: bool = False) -> str:
    """English name of what person 1 is to person 2, given generations up to the common ancestor."""
    h = "half-" if half else ""
    if d1 == 0 and d2 == 0:
        return "same person"
    if d1 == 0:
        if d2 == 1:
            return _gendered(sex1, "father", "mother", "parent")
        base = _gendered(sex1, "grandfather", "grandmother", "grandparent")
        return "great-" * (d2 - 2) + base
    if d2 == 0:
        if d1 == 1:
            return _gendered(sex1, "son", "daughter", "child")
        base = _gendered(sex1, "grandson", "granddaughter", "grandchild")
        return "great-" * (d1 - 2) + base
    if d1 == 1 and d2 == 1:
        return h + _gendered(sex1, "brother", "sister", "sibling")
    if d1 == 1:
        return "great-" * (d2 - 2) + h + _gendered(sex1, "uncle", "aunt", "uncle/aunt")
    if d2 == 1:
        return "great-" * (d1 - 2) + h + _gendered(sex1, "nephew", "niece", "nephew/niece")
    degree = min(d1, d2) - 1
    return f"{h}{_ordinal(degree)} cousin{_removed(abs(d1 - d2))}"


def italian_degree(d1: int, d2: int) -> dict[str, Any]:
    """Art. 76 c.c.: count generations up to the common ancestor and down, excluding the ancestor."""
    degree = d1 + d2
    line = "retta" if min(d1, d2) == 0 else "collaterale"
    note = ""
    if degree > 6:
        note = "art. 77 c.c.: la legge non riconosce il vincolo di parentela oltre il sesto grado"
    return {"degree": degree, "line": line, "label": f"parentela in linea {line} di {degree}° grado", "note": note}


def canonical_degree(d1: int, d2: int) -> int:
    """Canon-law (Germanic) computation: generations in the longer line to the common ancestor."""
    return max(d1, d2)


# ---------------------------------------------------------------------------
# MRCA
# ---------------------------------------------------------------------------


@dataclass
class CommonAncestry:
    ancestors: list[str]
    d1: int
    d2: int
    path1: list[str]
    path2: list[str]
    half: bool = False
    half_certain: bool = False
    notes: list[str] = field(default_factory=list)


def find_relationship(ws: Workspace, p1: str, p2: str, *, proven_only: bool = False) -> list[CommonAncestry]:
    """Return closest common ancestor couples (MRCA groups), sorted by closeness."""
    people = ws.person_by_id()
    for pid in (p1, p2):
        if pid not in people:
            raise ValueError(f"Unknown person: {pid}")
    if p1 == p2:
        raise ValueError("P1 and P2 are the same person")
    parents = parent_map(ws, proven_only=proven_only)
    anc1 = _ancestor_paths(p1, parents)
    anc2 = _ancestor_paths(p2, parents)
    common = set(anc1) & set(anc2)
    if not common:
        return []
    ancestors_of = {c: set(_ancestor_paths(c, parents)) - {c} for c in common}
    mrcas = [c for c in common if not any(c in ancestors_of[d] for d in common if d != c)]

    groups: dict[tuple[Any, ...], list[str]] = {}
    for c in mrcas:
        path1, path2 = anc1[c], anc2[c]
        key = (len(path1) - 1, len(path2) - 1, path1[-2] if len(path1) > 1 else None, path2[-2] if len(path2) > 1 else None)
        groups.setdefault(key, []).append(c)

    results: list[CommonAncestry] = []
    for (d1, d2, child1, child2), members in groups.items():
        members.sort()
        first = members[0]
        res = CommonAncestry(ancestors=members, d1=d1, d2=d2, path1=anc1[first], path2=anc2[first])
        if d1 > 0 and d2 > 0 and len(members) == 1:
            res.half = True
            other1 = [p for p in parents.get(child1 or "", []) if p != first]
            other2 = [p for p in parents.get(child2 or "", []) if p != first]
            if other1 and other2:
                res.half_certain = True
            else:
                res.half = False
                res.notes.append(
                    "only one common ancestor is recorded and the other parent is unknown: "
                    "the relationship may be half (one shared parent) or full"
                )
        results.append(res)
    results.sort(key=lambda r: (r.d1 + r.d2, max(r.d1, r.d2), r.ancestors))
    return results


def _person_brief(ws: Workspace, pid: str) -> dict[str, str]:
    person = ws.person_by_id().get(pid)
    return {"id": pid, "name": person.display_name() if person else pid}


def relationship_report(ws: Workspace, p1: str, p2: str, *, proven_only: bool = False) -> dict[str, Any]:
    results = find_relationship(ws, p1, p2, proven_only=proven_only)
    people = ws.person_by_id()
    sex1 = people[p1].sex
    out: dict[str, Any] = {
        "person1": _person_brief(ws, p1),
        "person2": _person_brief(ws, p2),
        "proven_only": proven_only,
        "found": bool(results),
        "common_ancestors": [],
    }
    for res in results:
        name = relationship_name(res.d1, res.d2, sex1, half=res.half)
        out["common_ancestors"].append(
            {
                "ancestors": [_person_brief(ws, a) for a in res.ancestors],
                "generations_from_person1": res.d1,
                "generations_from_person2": res.d2,
                "path_from_person1": [_person_brief(ws, x) for x in res.path1],
                "path_from_person2": [_person_brief(ws, x) for x in res.path2],
                "relationship": name,
                "direct_line": min(res.d1, res.d2) == 0,
                "half": res.half,
                "italian_civil_law": italian_degree(res.d1, res.d2),
                "canonical_degree": canonical_degree(res.d1, res.d2),
                "notes": list(res.notes),
            }
        )
    return out


def _render_relationship_text(rep: dict[str, Any]) -> str:
    p1, p2 = rep["person1"], rep["person2"]
    lines = [f"Relationship between {p1['id']} {p1['name']} and {p2['id']} {p2['name']}"]
    if rep["proven_only"]:
        lines.append("(proven links only)")
    if not rep["found"]:
        lines.append("No common ancestor found in the recorded parent-child links.")
        return "\n".join(lines)
    for idx, item in enumerate(rep["common_ancestors"]):
        head = "Closest common ancestor(s)" if idx == 0 else "Also related through"
        names = " & ".join(f"{a['id']} {a['name']}" for a in item["ancestors"])
        lines.append("")
        lines.append(f"{head}: {names}")
        for label, key in (("from", "path_from_person1"), ("from", "path_from_person2")):
            path = item[key]
            lines.append(f"  Path {label} {path[0]['id']}:")
            for gen, step in enumerate(path):
                lines.append(f"    gen {gen}: {step['id']} {step['name']}")
        lines.append(f"  {p1['id']} is the {item['relationship']} of {p2['id']}")
        it = item["italian_civil_law"]
        lines.append(f"  Codice civile (art. 76): {it['label']}")
        if it["note"]:
            lines.append(f"    {it['note']}")
        lines.append(f"  Canonical degree: {item['canonical_degree']}")
        for note in item["notes"]:
            lines.append(f"  Note: {note}")
    return "\n".join(lines)


def render_relationship_html(rep: dict[str, Any]) -> str:
    """Self-contained two-column diagram from the common ancestors down to each person."""
    e = html.escape
    p1, p2 = rep["person1"], rep["person2"]
    title = f"Relationship: {p1['id']} {p1['name']} – {p2['id']} {p2['name']}"
    blocks: list[str] = []
    if not rep["found"]:
        blocks.append("<p>No common ancestor found in the recorded parent-child links.</p>")
    for item in rep["common_ancestors"]:
        top = " &amp; ".join(f"{e(a['id'])} {e(a['name'])}" for a in item["ancestors"])
        left = list(reversed(item["path_from_person1"][:-1]))
        right = list(reversed(item["path_from_person2"][:-1]))
        rows = max(len(left), len(right))
        # align both columns on generation distance from the common ancestor
        left = left + [None] * (rows - len(left))
        right = right + [None] * (rows - len(right))
        body = []
        for i in range(rows):
            cells = []
            for step in (left[i], right[i]):
                cells.append(
                    f'<td><div class="box">{e(step["id"])}<br>{e(step["name"])}</div></td>' if step else "<td></td>"
                )
            body.append(f"<tr><th>{i + 1}</th>{''.join(cells)}</tr>")
        it = item["italian_civil_law"]
        notes = "".join(f"<li>{e(n)}</li>" for n in [it["note"], *item["notes"]] if n)
        blocks.append(
            f'<section><div class="top box">{top}</div>'
            f"<table><thead><tr><th>gen</th><th>{e(p1['id'])} side</th><th>{e(p2['id'])} side</th></tr></thead>"
            f"<tbody>{''.join(body)}</tbody></table>"
            f"<p><strong>{e(p1['id'])} is the {e(item['relationship'])} of {e(p2['id'])}</strong></p>"
            f"<p>Codice civile (art. 76): {e(it['label'])} · canonical degree {item['canonical_degree']}</p>"
            f"{'<ul>' + notes + '</ul>' if notes else ''}</section>"
        )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{e(title)}</title>
<style>
body {{ font-family: system-ui, -apple-system, sans-serif; margin: 2rem; color: #1a1a1a; background: #fafafa; }}
section {{ background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 1rem; margin-bottom: 1.5rem; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ padding: 0.3rem; text-align: center; vertical-align: top; }}
.box {{ display: inline-block; border: 2px solid #1b5e20; background: #e8f5e9; border-radius: 6px; padding: 0.4rem 0.8rem; }}
.top {{ display: block; width: fit-content; margin: 0 auto 0.6rem; border-color: #0d47a1; background: #e3f2fd; }}
</style>
</head>
<body>
<h1>{e(title)}</h1>
{"".join(blocks)}
</body>
</html>
"""


def _cmd_relationship(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    try:
        rep = relationship_report(ws, args.person1, args.person2, proven_only=args.proven_only)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if args.html:
        out = Path(args.html)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_relationship_html(rep), encoding="utf-8")
        print(f"Wrote relationship diagram to {out}", file=sys.stderr if args.json else sys.stdout)
    if args.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
    else:
        print(_render_relationship_text(rep))
    return 0


# ---------------------------------------------------------------------------
# Sosa / Ahnentafel
# ---------------------------------------------------------------------------


@dataclass
class SosaResult:
    entries: list[dict[str, Any]] = field(default_factory=list)  # one per Sosa number
    notes: list[str] = field(default_factory=list)


def birth_info(ws: Workspace, pid: str) -> tuple[str, bool]:
    """Return (date, approximate) of the earliest birth/baptism where pid is principal."""
    best = ""
    approx = False
    for ev in ws.events:
        if ev.type not in {"birth", "baptism"} or not ev.date:
            continue
        if not any(ep.person == pid and ep.role in {"principal", "child"} for ep in ev.persons):
            continue
        if not best or date_sort_key(ev.date) < date_sort_key(best):
            best = ev.date
            approx = ev.date_quality != "exact" or ev.date.upper().startswith(_APPROX_PREFIXES)
    return best, approx


def sosa_numbers(ws: Workspace, root: str, *, proven_only: bool = False, max_generations: int = MAX_GENERATIONS) -> SosaResult:
    """Assign Sosa numbers: root 1, father 2n, mother 2n+1 (pedigree collapse gives several numbers)."""
    people = ws.person_by_id()
    if root not in people:
        raise ValueError(f"Unknown person: {root}")
    parents = parent_map(ws, proven_only=proven_only)
    res = SosaResult()
    queue: deque[tuple[int, str, tuple[str, ...]]] = deque([(1, root, (root,))])
    while queue:
        n, pid, chain = queue.popleft()
        person = people[pid]
        birth, approx = birth_info(ws, pid)
        res.entries.append(
            {
                "sosa": n,
                "generation": n.bit_length(),
                "id": pid,
                "name": person.display_name(),
                "sex": person.sex,
                "birth": "" if person.living else birth,
                "birth_approximate": approx and not person.living,
            }
        )
        if n.bit_length() >= max_generations:
            continue
        slots: dict[int, str] = {}
        unknown: list[str] = []
        for par in parents.get(pid, []):
            if par in chain:
                res.notes.append(f"cycle ignored: {par} is recorded as ancestor of itself via {pid}")
                continue
            sex = people[par].sex if par in people else "U"
            slot = 2 * n if sex == "M" else 2 * n + 1 if sex == "F" else 0
            if slot and slot not in slots:
                slots[slot] = par
            elif slot:
                res.notes.append(f"{pid} has more than one recorded {'father' if slot % 2 == 0 else 'mother'}: {par} ignored")
            else:
                unknown.append(par)
        for par in unknown:
            free = [s for s in (2 * n, 2 * n + 1) if s not in slots]
            if free:
                slots[free[0]] = par
                res.notes.append(f"{par} has unknown sex: placed at Sosa {free[0]}")
            else:
                res.notes.append(f"{pid} has more than two recorded parents: {par} ignored")
        for slot in sorted(slots):
            queue.append((slot, slots[slot], (*chain, slots[slot])))
    res.entries.sort(key=lambda x: x["sosa"])
    return res


def sosa_by_person(ws: Workspace, root: str, *, proven_only: bool = False) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for entry in sosa_numbers(ws, root, proven_only=proven_only).entries:
        out.setdefault(entry["id"], []).append(entry["sosa"])
    return out


def ancestors_report(ws: Workspace, root: str, *, proven_only: bool = False) -> dict[str, Any]:
    res = sosa_numbers(ws, root, proven_only=proven_only)
    entries = res.entries
    numbers = {e["sosa"] for e in entries}
    missing = []
    for e in entries:
        lacks = []
        if 2 * e["sosa"] not in numbers:
            lacks.append("father")
        if 2 * e["sosa"] + 1 not in numbers:
            lacks.append("mother")
        if lacks:
            missing.append({**e, "missing": lacks})
    deepest = max((e["generation"] for e in entries), default=1)
    dated = [e for e in entries if e["birth"] and e["sosa"] != 1]
    dated.sort(key=lambda e: date_sort_key(e["birth"]))
    earliest = dated[:3]
    return {
        "root": _person_brief(ws, root),
        "proven_only": proven_only,
        "ancestors": entries,
        "furthest": {
            "deepest_generation": deepest,
            "deepest": [e for e in entries if e["generation"] == deepest and e["sosa"] != 1],
            "earliest_born": earliest,
        },
        "missing_parents": missing,
        "notes": res.notes,
    }


def _fmt_entry(e: dict[str, Any]) -> str:
    birth = ""
    if e["birth"]:
        birth = f" b. {'~' if e['birth_approximate'] else ''}{e['birth']}"
    return f"{e['sosa']}. {e['id']} {e['name']}{birth}"


def _cmd_ancestors(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    try:
        rep = ancestors_report(ws, args.person, proven_only=args.proven_only)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return 0
    root = rep["root"]
    print(f"Ancestors of {root['id']} {root['name']} ({len(rep['ancestors']) - 1} ancestor entries)")
    show_list = args.sosa or not (args.furthest or args.missing_parents)
    if show_list:
        if args.sosa:
            for e in rep["ancestors"]:
                print(f"  {_fmt_entry(e)}")
        else:
            gen = 0
            for e in sorted(rep["ancestors"], key=lambda x: (x["generation"], x["sosa"])):
                if e["generation"] != gen:
                    gen = e["generation"]
                    print(f"Generation {gen}:")
                print(f"  {_fmt_entry(e)}")
    if args.furthest:
        fur = rep["furthest"]
        print(f"\nDeepest generation: {fur['deepest_generation']}")
        for e in fur["deepest"]:
            print(f"  {_fmt_entry(e)}")
        print("Earliest-born ancestors (~ = approximate date):")
        if not fur["earliest_born"]:
            print("  (no birth or baptism dates recorded)")
        for e in fur["earliest_born"]:
            print(f"  {_fmt_entry(e)}")
    if args.missing_parents:
        print("\nBlocked lines (parents unknown):")
        if not rep["missing_parents"]:
            print("  (none)")
        for e in rep["missing_parents"]:
            print(f"  {_fmt_entry(e)} — missing {' and '.join(e['missing'])}")
    for note in rep["notes"]:
        print(f"Note: {note}")
    return 0


def register_research(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register ``relationship`` and ``ancestors``."""
    p_rel = sub.add_parser("relationship", help="closest common ancestors, relationship name and degree")
    p_rel.add_argument("dir", help="workspace directory")
    p_rel.add_argument("person1", help="first person ID (e.g. P1)")
    p_rel.add_argument("person2", help="second person ID (e.g. P7)")
    p_rel.add_argument("--proven-only", action="store_true", help="use only proven people and links")
    p_rel.add_argument("--json", action="store_true", help="output JSON")
    p_rel.add_argument("--html", help="write a self-contained HTML diagram")
    p_rel.set_defaults(func=_cmd_relationship)

    p_anc = sub.add_parser("ancestors", help="list ancestors with Sosa/Ahnentafel numbers")
    p_anc.add_argument("dir", help="workspace directory")
    p_anc.add_argument("person", help="root person ID (Sosa 1)")
    p_anc.add_argument("--sosa", action="store_true", help="flat Ahnentafel list ordered by Sosa number")
    p_anc.add_argument("--furthest", action="store_true", help="deepest generation and earliest-born ancestors")
    p_anc.add_argument("--missing-parents", action="store_true", help="ancestors whose father/mother is unknown")
    p_anc.add_argument("--proven-only", action="store_true", help="use only proven people and links")
    p_anc.add_argument("--json", action="store_true", help="output JSON")
    p_anc.set_defaults(func=_cmd_ancestors)
