"""Duplicate detection and person merging for radici research workspaces."""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections.abc import Collection
from functools import lru_cache
from importlib.resources import files
from typing import Any

from .model import Origin, Person, Relationship, Workspace, load_workspace, save_workspace

_YEAR_RE = re.compile(r"(\d{4})")
_BET_YEAR_RE = re.compile(r"^BET\s+(\d{4})(?:-\d{2}(?:-\d{2})?)?\s+AND\s+(\d{4})", re.IGNORECASE)
_QUAL_YEAR_RE = re.compile(r"^(ABT|BEF|AFT|CAL)\s+(\d{4})", re.IGNORECASE)


def _normalize(text: str) -> str:
    """Lowercase, strip accents, and collapse whitespace."""
    nfd = unicodedata.normalize("NFD", text.strip().lower())
    stripped = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", stripped).strip()


@lru_cache(maxsize=1)
def _load_name_variants() -> dict[str, set[str]]:
    """Build a normalized token -> canonical group keys map from name_variants.json."""
    raw = files("radici.data").joinpath("name_variants.json").read_text(encoding="utf-8")
    data: dict[str, list[str]] = json.loads(raw)
    lookup: dict[str, set[str]] = {}
    for canonical, variants in data.items():
        key = _normalize(canonical)
        for variant in [canonical, *variants]:
            norm = _normalize(variant)
            if norm:
                lookup.setdefault(norm, set()).add(key)
    return lookup


def _given_match_kind(g1: str, g2: str) -> str | None:
    """Return 'exact', 'variant', or None for two normalized given names."""
    if not g1 or not g2:
        return None
    if g1 == g2:
        return "exact"
    variants = _load_name_variants()
    groups1 = variants.get(g1, set())
    groups2 = variants.get(g2, set())
    if groups1 and groups2 and (groups1 & groups2):
        return "variant"
    # Check first token for compound given names (e.g. "giovanni battista" vs "giovanni")
    t1 = g1.split()[0]
    t2 = g2.split()[0]
    if t1 == t2:
        return "variant"
    tg1 = variants.get(t1, set())
    tg2 = variants.get(t2, set())
    if tg1 and tg2 and (tg1 & tg2):
        return "variant"
    return None


def _surname_match_kind(s1: str, s2: str) -> str | None:
    """Return 'exact', 'variant', or None for two normalized surnames."""
    if not s1 or not s2:
        return None
    if s1 == s2:
        return "exact"
    tokens1 = set(s1.split())
    tokens2 = set(s2.split())
    if tokens1 & tokens2:
        return "variant"
    if len(s1) >= 4 and len(s2) >= 4 and (s1 in s2 or s2 in s1):
        return "variant"
    return None


def _names_compatible(p1: Person, p2: Person) -> tuple[bool, bool]:
    """Return (surname_match, given_match) across any name entries of two persons."""
    surname_ok = False
    given_ok = False
    for n1 in p1.names:
        s1 = _normalize(n1.surname)
        g1 = _normalize(n1.given)
        for n2 in p2.names:
            s2 = _normalize(n2.surname)
            g2 = _normalize(n2.given)
            if _surname_match_kind(s1, s2):
                surname_ok = True
            if _given_match_kind(g1, g2):
                given_ok = True
    return surname_ok, given_ok


def _parse_year_constraint(date_str: str) -> tuple[str, int, int] | None:
    """Parse date string into (kind, year1, year2) where kind in exact|abt|bef|aft|bet."""
    text = date_str.strip()
    if not text:
        return None
    m_bet = _BET_YEAR_RE.match(text)
    if m_bet:
        return ("bet", int(m_bet.group(1)), int(m_bet.group(2)))
    m_qual = _QUAL_YEAR_RE.match(text)
    if m_qual:
        qual = m_qual.group(1).upper()
        year = int(m_qual.group(2))
        if qual in ("ABT", "CAL"):
            return ("abt", year, year)
        if qual == "BEF":
            return ("bef", year, year)
        if qual == "AFT":
            return ("aft", year, year)
    m_year = _YEAR_RE.search(text)
    if m_year:
        y = int(m_year.group(1))
        return ("exact", y, y)
    return None


def _birth_dates(ws: Workspace, person_id: str) -> list[str]:
    """Return birth or baptism dates where person_id is principal."""
    dates: list[str] = []
    for ev in ws.events:
        if ev.type not in ("birth", "baptism") or not ev.date:
            continue
        if any(ep.person == person_id and ep.role == "principal" for ep in ev.persons):
            dates.append(ev.date)
    return dates


def _score_birth_dates(dates1: list[str], dates2: list[str]) -> tuple[float, str | None]:
    """Compare birth/baptism dates and return (score_delta, reason)."""
    parsed1 = [p for d in dates1 if (p := _parse_year_constraint(d)) is not None]
    parsed2 = [p for d in dates2 if (p := _parse_year_constraint(d)) is not None]
    if not parsed1 or not parsed2:
        return (0.0, None)

    best_score = -1.0
    best_reason: str | None = None
    for k1, y1a, y1b in parsed1:
        for k2, y2a, y2b in parsed2:
            score = 0.0
            reason: str | None = None
            if k1 in ("exact", "abt") and k2 in ("exact", "abt"):
                diff = abs(y1a - y2a)
                if diff == 0:
                    score = 0.25
                    reason = f"birth year {y1a}"
                elif diff <= 2:
                    score = 0.20
                    reason = f"birth year within +-2 ({y1a} vs {y2a})"
                elif (k1 == "abt" or k2 == "abt") and diff <= 5:
                    score = 0.15
                    reason = f"approximate birth year ({y1a} vs {y2a})"
                elif diff > 10:
                    score = -0.30
            elif k1 == "bef" and k2 in ("exact", "abt"):
                if y2a <= y1a and (y1a - y2a) <= 10:
                    score = 0.15
                    reason = f"birth year {y2a} compatible with BEF {y1a}"
                elif y2a > y1a + 2:
                    score = -0.25
            elif k2 == "bef" and k1 in ("exact", "abt"):
                if y1a <= y2a and (y2a - y1a) <= 10:
                    score = 0.15
                    reason = f"birth year {y1a} compatible with BEF {y2a}"
                elif y1a > y2a + 2:
                    score = -0.25
            elif k1 == "aft" and k2 in ("exact", "abt"):
                if y2a >= y1a and (y2a - y1a) <= 10:
                    score = 0.15
                    reason = f"birth year {y2a} compatible with AFT {y1a}"
                elif y2a < y1a - 2:
                    score = -0.25
            elif k2 == "aft" and k1 in ("exact", "abt"):
                if y1a >= y2a and (y1a - y2a) <= 10:
                    score = 0.15
                    reason = f"birth year {y1a} compatible with AFT {y2a}"
                elif y1a < y2a - 2:
                    score = -0.25
            elif k1 == "bet" and k2 in ("exact", "abt"):
                if y1a - 2 <= y2a <= y1b + 2:
                    score = 0.15
                    reason = f"birth year {y2a} compatible with BET {y1a}-{y1b}"
            elif k2 == "bet" and k1 in ("exact", "abt"):
                if y2a - 2 <= y1a <= y2b + 2:
                    score = 0.15
                    reason = f"birth year {y1a} compatible with BET {y2a}-{y2b}"

            if score > best_score:
                best_score = score
                best_reason = reason

    return (best_score if best_score > -1.0 else 0.0, best_reason)


def _person_places(ws: Workspace, person_id: str) -> list[str]:
    """Return normalized places from events involving person_id."""
    places: list[str] = []
    for ev in ws.events:
        if not ev.place:
            continue
        if any(ep.person == person_id for ep in ev.persons):
            norm = _normalize(ev.place)
            if norm and norm not in places:
                places.append(norm)
    return places


def _places_match(places1: list[str], places2: list[str]) -> str | None:
    """Return a shared/contained place string if any pair of places matches."""
    for p1 in places1:
        for p2 in places2:
            if p1 == p2:
                return p1
            if p1 in p2 or p2 in p1:
                return p1 if len(p1) <= len(p2) else p2
    return None


def _relatives_for(ws: Workspace, person_id: str) -> list[tuple[str, str]]:
    """Return list of (relation_kind, other_person_id) for person_id."""
    rels: list[tuple[str, str]] = []
    for r in ws.relationships:
        if r.type == "parent":
            if r.person2 == person_id:
                rels.append(("parent", r.person1))
            elif r.person1 == person_id:
                rels.append(("child", r.person2))
        elif r.type == "spouse":
            if r.person1 == person_id:
                rels.append(("spouse", r.person2))
            elif r.person2 == person_id:
                rels.append(("spouse", r.person1))
    return rels


def _shared_relatives(
    ws: Workspace,
    p1_id: str,
    p2_id: str,
    people_map: dict[str, Person],
) -> list[str]:
    """Return descriptions of shared parents/spouses/children between two persons."""
    rels1 = _relatives_for(ws, p1_id)
    rels2 = _relatives_for(ws, p2_id)
    shared: list[str] = []
    seen: set[str] = set()
    for kind1, other1_id in rels1:
        other1 = people_map.get(other1_id)
        if not other1:
            continue
        for kind2, other2_id in rels2:
            if kind1 != kind2:
                continue
            other2 = people_map.get(other2_id)
            if not other2:
                continue
            same_person = other1_id == other2_id
            if not same_person:
                s_ok, g_ok = _names_compatible(other1, other2)
                same_person = s_ok and g_ok
            if same_person:
                label = f"shared {kind1} ({other1.display_name()})"
                if label not in seen:
                    seen.add(label)
                    shared.append(label)
    return shared


def _score_pair(
    ws: Workspace,
    p1: Person,
    p2: Person,
    people_map: dict[str, Person],
) -> tuple[float, list[str]]:
    """Compute similarity score in [0.0, 1.0] and human-readable reasons."""
    score = 0.0
    reasons: list[str] = []

    best_surname = ""
    best_given = ""
    for n1 in p1.names:
        s1 = _normalize(n1.surname)
        g1 = _normalize(n1.given)
        for n2 in p2.names:
            s2 = _normalize(n2.surname)
            g2 = _normalize(n2.given)
            s_kind = _surname_match_kind(s1, s2)
            if s_kind == "exact":
                best_surname = "exact"
            elif s_kind == "variant" and best_surname != "exact":
                best_surname = "variant"

            g_kind = _given_match_kind(g1, g2)
            if g_kind == "exact":
                best_given = "exact"
            elif g_kind == "variant" and best_given != "exact":
                best_given = "variant"

    if best_surname == "exact":
        score += 0.30
        reasons.append("same surname")
    elif best_surname == "variant":
        score += 0.20
        reasons.append("similar surname")

    if best_given == "exact":
        score += 0.25
        reasons.append("same given name")
    elif best_given == "variant":
        score += 0.20
        reasons.append("given name variant")

    if p1.sex in ("M", "F") and p2.sex in ("M", "F") and p1.sex != p2.sex:
        score -= 0.50

    b_delta, b_reason = _score_birth_dates(_birth_dates(ws, p1.id), _birth_dates(ws, p2.id))
    score += b_delta
    if b_reason:
        reasons.append(b_reason)

    place = _places_match(_person_places(ws, p1.id), _person_places(ws, p2.id))
    if place:
        score += 0.15
        reasons.append(f"same/contained place ({place})")

    shared_rels = _shared_relatives(ws, p1.id, p2.id, people_map)
    if shared_rels:
        score += min(0.20, 0.15 + 0.05 * (len(shared_rels) - 1))
        reasons.extend(shared_rels)

    clamped = max(0.0, min(1.0, round(score, 3)))
    return clamped, reasons


def find_candidates(
    ws: Workspace,
    people_ids: Collection[str] | None = None,
    *,
    min_score: float = 0.6,
) -> list[dict[str, Any]]:
    """Find likely duplicate person pairs with similarity score and reasons.

    When ``people_ids`` is given, compares each person in ``people_ids`` against
    all other persons in the workspace (useful right after an import). When
    ``people_ids`` is ``None``, compares all pairs in ``ws.people``.
    """
    people_map = ws.person_by_id()
    pairs: list[tuple[Person, Person]] = []

    if people_ids is None:
        for i in range(len(ws.people)):
            for j in range(i + 1, len(ws.people)):
                pairs.append((ws.people[i], ws.people[j]))
    else:
        target = set(people_ids)
        existing = [p for p in ws.people if p.id not in target]
        incoming = [p for p in ws.people if p.id in target]
        for p_existing in existing:
            for p_new in incoming:
                pairs.append((p_existing, p_new))

    candidates: list[dict[str, Any]] = []
    for p1, p2 in pairs:
        score, reasons = _score_pair(ws, p1, p2, people_map)
        if score >= min_score:
            candidates.append(
                {
                    "person1": p1.id,
                    "person2": p2.id,
                    "score": score,
                    "reasons": reasons,
                }
            )

    candidates.sort(key=lambda c: (-c["score"], c["person1"], c["person2"]))
    return candidates


def _effective_provenance(ws: Workspace, person: Person) -> str:
    """Infer 'document' for v0.2 persons without explicit provenance that have source evidence."""
    if person.provenance:
        return person.provenance
    has_doc = (
        any(n.source for n in person.names)
        or any(a.person == person.id for a in ws.assertions)
        or any(e.assertions and any(ep.person == person.id for ep in e.persons) for e in ws.events)
    )
    return "document" if has_doc else ""


def _combine_provenance(prov1: str, prov2: str) -> str:
    """Combine two provenance labels, returning 'mixed' when document meets tree/user."""
    if prov1 == "mixed" or prov2 == "mixed":
        return "mixed"
    if not prov1:
        return prov2
    if not prov2:
        return prov1
    if prov1 == prov2:
        return prov1
    return "mixed"


def _merge_origins(
    origin1: Origin | None,
    origins1: list[Origin],
    origin2: Origin | None,
    origins2: list[Origin],
) -> tuple[Origin | None, list[Origin]]:
    """Combine primary origin and origins lists without duplicates."""
    all_origins: list[Origin] = []
    seen: set[tuple[str, str]] = set()
    for o in [origin1, *origins1, origin2, *origins2]:
        if o is None:
            continue
        key = (o.system, o.ref)
        if key not in seen:
            seen.add(key)
            all_origins.append(Origin(system=o.system, ref=o.ref))

    primary = origin1 or origin2
    if len(all_origins) > 1 or origins1 or origins2:
        return primary, all_origins
    return primary, []


def _rel_key(rel: Relationship) -> tuple[str, str, str]:
    """Canonical key for detecting duplicate relationships."""
    if rel.type == "spouse":
        a, b = sorted((rel.person1, rel.person2))
        return ("spouse", a, b)
    return (rel.type, rel.person1, rel.person2)


def _merge_two_relationships(r_keep: Relationship, r_drop: Relationship) -> None:
    """Merge r_drop's assertions, provenance, origins, status, and notes into r_keep."""
    for aid in r_drop.assertions:
        if aid not in r_keep.assertions:
            r_keep.assertions.append(aid)
    r_keep.provenance = _combine_provenance(r_keep.provenance, r_drop.provenance)
    r_keep.origin, r_keep.origins = _merge_origins(
        r_keep.origin, r_keep.origins, r_drop.origin, r_drop.origins
    )
    if r_drop.status == "proven" and r_keep.assertions:
        r_keep.status = "proven"
    elif r_drop.status == "conflict" and r_keep.status != "proven":
        r_keep.status = "conflict"
    if r_drop.notes and r_drop.notes not in r_keep.notes:
        r_keep.notes = f"{r_keep.notes}\n{r_drop.notes}".strip() if r_keep.notes else r_drop.notes


def merge_people(ws: Workspace, keep_id: str, drop_id: str) -> dict[str, Any]:
    """Merge ``drop_id`` into ``keep_id`` in-place, preserving all data and references."""
    if keep_id == drop_id:
        raise ValueError(f"Cannot merge a person with themselves ({keep_id})")
    people_map = ws.person_by_id()
    keep = people_map.get(keep_id)
    drop = people_map.get(drop_id)
    if keep is None:
        raise ValueError(f"Unknown keep person: {keep_id}")
    if drop is None:
        raise ValueError(f"Unknown drop person: {drop_id}")

    # 1. Merge names without losing variants or sourced entries
    existing_exact = {
        (n.given.strip().lower(), n.surname.strip().lower(), n.lang, n.as_written.strip().lower(), n.source)
        for n in keep.names
    }
    existing_basic = {(n.given.strip().lower(), n.surname.strip().lower()) for n in keep.names}
    for name in drop.names:
        exact_key = (
            name.given.strip().lower(),
            name.surname.strip().lower(),
            name.lang,
            name.as_written.strip().lower(),
            name.source,
        )
        basic_key = (name.given.strip().lower(), name.surname.strip().lower())
        if exact_key in existing_exact:
            continue
        if basic_key in existing_basic and not name.source and not name.lang:
            continue
        keep.names.append(name)
        existing_exact.add(exact_key)
        existing_basic.add(basic_key)

    # 2. Merge scalar attributes
    if keep.sex == "U" and drop.sex in ("M", "F"):
        keep.sex = drop.sex
    keep.living = keep.living and drop.living
    if drop.notes and drop.notes not in keep.notes:
        keep.notes = f"{keep.notes}\n{drop.notes}".strip() if keep.notes else drop.notes

    keep.provenance = _combine_provenance(
        _effective_provenance(ws, keep),
        _effective_provenance(ws, drop),
    )
    keep.origin, keep.origins = _merge_origins(
        keep.origin, keep.origins, drop.origin, drop.origins
    )

    # 3. Re-link events
    events_relinked = 0
    for ev in ws.events:
        changed = False
        new_persons = []
        seen_ep: set[tuple[str, str]] = set()
        for ep in ev.persons:
            pid = keep_id if ep.person == drop_id else ep.person
            if ep.person == drop_id:
                changed = True
            key = (pid, ep.role)
            if key not in seen_ep:
                seen_ep.add(key)
                ep.person = pid
                new_persons.append(ep)
        if changed:
            ev.persons = new_persons
            events_relinked += 1

    # 4. Re-link assertions
    assertions_relinked = 0
    for assertion in ws.assertions:
        if assertion.person == drop_id:
            assertion.person = keep_id
            assertions_relinked += 1

    # 5. Re-link and deduplicate relationships
    relinked_rels: list[Relationship] = []
    for rel in ws.relationships:
        if rel.person1 == drop_id:
            rel.person1 = keep_id
        if rel.person2 == drop_id:
            rel.person2 = keep_id
        if rel.person1 == rel.person2:
            continue
        relinked_rels.append(rel)

    deduped_rels: list[Relationship] = []
    by_key: dict[tuple[str, str, str], Relationship] = {}
    relationships_merged = 0
    for rel in relinked_rels:
        key = _rel_key(rel)
        existing_rel = by_key.get(key)
        if existing_rel is None:
            by_key[key] = rel
            deduped_rels.append(rel)
        else:
            # Prefer keeping the relationship that has assertions or document provenance
            if not existing_rel.assertions and rel.assertions:
                _merge_two_relationships(rel, existing_rel)
                idx = deduped_rels.index(existing_rel)
                deduped_rels[idx] = rel
                by_key[key] = rel
            else:
                _merge_two_relationships(existing_rel, rel)
            relationships_merged += 1
    ws.relationships = deduped_rels

    # 6. Remove dropped person
    ws.people = [p for p in ws.people if p.id != drop_id]

    return {
        "keep_id": keep_id,
        "drop_id": drop_id,
        "provenance": keep.provenance,
        "events_relinked": events_relinked,
        "assertions_relinked": assertions_relinked,
        "relationships_merged": relationships_merged,
    }


def _cmd_duplicates(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    candidates = find_candidates(ws, min_score=args.min_score)
    people_map = ws.person_by_id()
    if args.json:
        payload = [
            {
                **c,
                "person1_name": people_map[c["person1"]].display_name(),
                "person2_name": people_map[c["person2"]].display_name(),
            }
            for c in candidates
        ]
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    if not candidates:
        print(f"No duplicate candidates found (min_score={args.min_score:.2f}).")
        return 0

    print(f"Found {len(candidates)} duplicate candidate(s) (min_score={args.min_score:.2f}):")
    for c in candidates:
        n1 = people_map[c["person1"]].display_name()
        n2 = people_map[c["person2"]].display_name()
        reasons = ", ".join(c["reasons"])
        print(f"  {c['person1']} ({n1}) <-> {c['person2']} ({n2})  [score={c['score']:.2f}]  {reasons}")
    return 0


def _cmd_merge(args: argparse.Namespace) -> int:
    ws = load_workspace(args.dir)
    try:
        summary = merge_people(ws, args.keep, args.drop)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(
            f"[dry-run] Would merge {summary['drop_id']} into {summary['keep_id']} "
            f"(provenance={summary['provenance']}, "
            f"events_relinked={summary['events_relinked']}, "
            f"relationships_merged={summary['relationships_merged']})"
        )
        return 0

    save_workspace(ws)
    print(
        f"Merged {summary['drop_id']} into {summary['keep_id']} "
        f"(provenance={summary['provenance']}, "
        f"events_relinked={summary['events_relinked']}, "
        f"relationships_merged={summary['relationships_merged']})"
    )
    return 0


def register_research(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register ``radici research duplicates`` and ``radici research merge``."""
    p_dup = sub.add_parser("duplicates", help="detect likely duplicate persons in a workspace")
    p_dup.add_argument("dir", help="workspace directory")
    p_dup.add_argument(
        "--min-score",
        type=float,
        default=0.6,
        help="minimum similarity score in [0, 1] (default: 0.6)",
    )
    p_dup.add_argument("--json", action="store_true", help="output JSON")
    p_dup.set_defaults(func=_cmd_duplicates)

    p_merge = sub.add_parser("merge", help="merge a duplicate person (DROP) into KEEP")
    p_merge.add_argument("dir", help="workspace directory")
    p_merge.add_argument("keep", help="person ID to keep (e.g. P1)")
    p_merge.add_argument("drop", help="person ID to merge and remove (e.g. P6)")
    p_merge.add_argument("--dry-run", action="store_true", help="preview merge without saving")
    p_merge.set_defaults(func=_cmd_merge)
