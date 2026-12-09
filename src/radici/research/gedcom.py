"""Pure-Python GEDCOM 7.0 exporter and validator for a radici research workspace."""
from __future__ import annotations

import re
from datetime import date
from typing import Any

from .model import Assertion, Event, Person, Source, Workspace

_MONTHS = {
    1: "JAN",
    2: "FEB",
    3: "MAR",
    4: "APR",
    5: "MAY",
    6: "JUN",
    7: "JUL",
    8: "AUG",
    9: "SEP",
    10: "OCT",
    11: "NOV",
    12: "DEC",
}

_EVENT_TAG = {
    "birth": "BIRT",
    "baptism": "CHR",
    "death": "DEAT",
    "burial": "BURI",
    "census": "CENS",
    "migration": "IMMI",
    "residence": "RESI",
    "other": "EVEN",
}

_ISO_PARTS_RE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")
_QUAL_PREFIX_RE = re.compile(r"^(ABT|BEF|AFT|CAL)\s+(.+)$", re.IGNORECASE)
_BET_RE = re.compile(r"^BET\s+(.+?)\s+AND\s+(.+)$", re.IGNORECASE)
_GED_LINE_RE = re.compile(r"^(\d+)\s+(?:(@[^@\s]+@)\s+)?([A-Z0-9_]+)(?:\s(.*))?$")
_XREF_PTR_RE = re.compile(r"^@[^@\s]+@$")


def _iso_to_gedcom_date(raw: str) -> str:
    text = raw.strip()
    match = _ISO_PARTS_RE.match(text)
    if not match:
        return text.upper()
    year = match.group(1)
    month = int(match.group(2)) if match.group(2) else None
    day = int(match.group(3)) if match.group(3) else None
    if month and day:
        return f"{day} {_MONTHS[month]} {year}"
    if month:
        return f"{_MONTHS[month]} {year}"
    return year


def format_gedcom_date(value: str, quality: str = "exact") -> str:
    """Convert an ISO or genealogical date string into a GEDCOM 7.0 DATE value."""
    text = value.strip()
    if not text:
        return ""
    bet = _BET_RE.match(text)
    if bet:
        return f"BET {_iso_to_gedcom_date(bet.group(1))} AND {_iso_to_gedcom_date(bet.group(2))}"
    qual = _QUAL_PREFIX_RE.match(text)
    if qual:
        return f"{qual.group(1).upper()} {_iso_to_gedcom_date(qual.group(2))}"
    base = _iso_to_gedcom_date(text)
    prefix = {
        "about": "ABT",
        "before": "BEF",
        "after": "AFT",
        "calculated": "CAL",
    }.get(quality, "")
    return f"{prefix} {base}" if prefix else base


def _emit_multiline(lines: list[str], level: int, tag: str, text: str) -> None:
    parts = text.splitlines() or [""]
    lines.append(f"{level} {tag} {parts[0]}".rstrip())
    for cont in parts[1:]:
        lines.append(f"{level + 1} CONT {cont}".rstrip())


def _emit_event_sources(
    lines: list[str],
    level: int,
    event: Event,
    assertions_by_id: dict[str, Assertion],
    sources_by_id: dict[str, Source],
) -> None:
    seen: set[tuple[str, str]] = set()
    for aid in event.assertions:
        assertion = assertions_by_id.get(aid)
        if not assertion:
            continue
        src = sources_by_id.get(assertion.source)
        if not src:
            continue
        key = (src.id, assertion.id)
        if key in seen:
            continue
        seen.add(key)
        lines.append(f"{level} SOUR @{src.id}@")
        page_parts = []
        if src.page is not None:
            page_parts.append(f"p. {src.page}")
        if src.record:
            page_parts.append(f"record {src.record}")
        if page_parts:
            lines.append(f"{level + 1} PAGE {', '.join(page_parts)}")
        if assertion.statement:
            lines.append(f"{level + 1} DATA")
            _emit_multiline(lines, level + 2, "TEXT", assertion.statement)


def _format_name(person: Person) -> list[str]:
    names: list[str] = []
    for n in person.names:
        given = n.given.strip()
        surname = n.surname.strip()
        if surname:
            formatted = f"{given} /{surname}/".strip()
        elif given:
            formatted = given
        elif n.as_written:
            formatted = n.as_written.strip()
        else:
            formatted = person.id
        names.append(formatted)
    return names or [person.id]


def _assign_spouses(
    partners: list[str],
    people_by_id: dict[str, Person],
) -> tuple[str | None, str | None]:
    husb: str | None = None
    wife: str | None = None
    for pid in partners:
        sex = people_by_id[pid].sex
        if sex == "M" and husb is None:
            husb = pid
        elif sex == "F" and wife is None:
            wife = pid
        elif husb is None:
            husb = pid
        elif wife is None:
            wife = pid
    return husb, wife


def _build_families(
    ws: Workspace,
    included_ids: set[str],
    people_by_id: dict[str, Person],
) -> list[dict[str, Any]]:
    families: dict[tuple[str | None, str | None], dict[str, Any]] = {}

    def get_family(husb: str | None, wife: str | None) -> dict[str, Any]:
        key = (husb, wife)
        if key not in families:
            families[key] = {
                "husb": husb,
                "wife": wife,
                "children": [],
                "marriages": [],
                "relationships": [],
            }
        return families[key]

    for event in ws.events:
        if event.type == "marriage":
            partners = [ep.person for ep in event.persons if ep.role in {"principal", "spouse"} and ep.person in included_ids]
            if not partners:
                continue
            husb, wife = _assign_spouses(partners, people_by_id)
            fam = get_family(husb, wife)
            fam["marriages"].append(event)

    for rel in ws.relationships:
        if rel.status == "rejected":
            continue
        if rel.type == "spouse" and rel.person1 in included_ids and rel.person2 in included_ids:
            husb, wife = _assign_spouses([rel.person1, rel.person2], people_by_id)
            fam = get_family(husb, wife)
            if rel not in fam["relationships"]:
                fam["relationships"].append(rel)

    for event in ws.events:
        if event.type == "marriage":
            continue
        fathers = [ep.person for ep in event.persons if ep.role == "father" and ep.person in included_ids]
        mothers = [ep.person for ep in event.persons if ep.role == "mother" and ep.person in included_ids]
        children = [ep.person for ep in event.persons if ep.role == "child" and ep.person in included_ids]
        if event.type in {"birth", "baptism"}:
            children.extend(
                ep.person for ep in event.persons if ep.role == "principal" and ep.person in included_ids
            )
        if (fathers or mothers) and children:
            husb = fathers[0] if fathers else None
            wife = mothers[0] if mothers else None
            fam = get_family(husb, wife)
            for cid in children:
                if cid not in fam["children"]:
                    fam["children"].append(cid)

    parents_by_child: dict[str, list[Any]] = {}
    for rel in ws.relationships:
        if rel.status == "rejected":
            continue
        if rel.type == "parent" and rel.person1 in included_ids and rel.person2 in included_ids:
            parents_by_child.setdefault(rel.person2, []).append(rel)

    for cid, rels in parents_by_child.items():
        parent_ids = [r.person1 for r in rels]
        if len(parent_ids) >= 2:
            husb, wife = _assign_spouses(parent_ids[:2], people_by_id)
            fam = get_family(husb, wife)
        else:
            pid = parent_ids[0]
            # Reuse an existing family for this single parent if one already exists
            existing = next(
                (
                    f
                    for f in families.values()
                    if (f["husb"] == pid or f["wife"] == pid)
                ),
                None,
            )
            if existing is not None:
                fam = existing
            elif people_by_id[pid].sex == "F":
                fam = get_family(None, pid)
            else:
                fam = get_family(pid, None)
        if cid not in fam["children"]:
            fam["children"].append(cid)
        for r in rels:
            if r not in fam["relationships"]:
                fam["relationships"].append(r)

    result: list[dict[str, Any]] = []
    for idx, fam in enumerate(families.values(), start=1):
        fam["id"] = f"F{idx}"
        result.append(fam)
    return result


def export_gedcom(ws: Workspace, *, include_living_placeholder: bool = False) -> tuple[str, list[str]]:
    """Export a research workspace to GEDCOM 7.0 text. Returns (gedcom_text, warnings)."""
    warnings: list[str] = []
    people_by_id = ws.person_by_id()
    sources_by_id = ws.source_by_id()
    assertions_by_id = ws.assertion_by_id()

    non_living_ids: set[str] = set()
    for person in ws.people:
        if person.living:
            warnings.append(f"Living person {person.id} redacted from GEDCOM export")
        else:
            non_living_ids.add(person.id)

    families = _build_families(ws, non_living_ids, people_by_id)
    fams_by_spouse: dict[str, list[str]] = {}
    famc_by_child: dict[str, list[str]] = {}
    for fam in families:
        fid = fam["id"]
        for spouse_id in (fam["husb"], fam["wife"]):
            if spouse_id:
                fams_by_spouse.setdefault(spouse_id, []).append(fid)
        for child_id in fam["children"]:
            famc_by_child.setdefault(child_id, []).append(fid)

    today = date.today()
    ged_today = f"{today.day} {_MONTHS[today.month]} {today.year}"
    lines: list[str] = [
        "0 HEAD",
        "1 GEDC",
        "2 VERS 7.0",
        "1 SOUR radici",
        "2 NAME radici",
        f"1 DATE {ged_today}",
    ]

    for person in ws.people:
        if person.living:
            if include_living_placeholder:
                lines.append(f"0 @{person.id}@ INDI")
                lines.append("1 NAME Living")
            continue

        lines.append(f"0 @{person.id}@ INDI")
        for formatted_name in _format_name(person):
            lines.append(f"1 NAME {formatted_name}")
        if person.sex in {"M", "F", "U"}:
            lines.append(f"1 SEX {person.sex}")

        for event in ws.events:
            if event.type == "marriage":
                continue
            roles = {ep.role for ep in event.persons if ep.person == person.id}
            if "principal" not in roles:
                continue
            tag = _EVENT_TAG.get(event.type, "EVEN")
            lines.append(f"1 {tag}")
            if event.date:
                lines.append(f"2 DATE {format_gedcom_date(event.date, event.date_quality)}")
            if event.place:
                lines.append(f"2 PLAC {event.place}")
            _emit_event_sources(lines, 2, event, assertions_by_id, sources_by_id)

        for fid in famc_by_child.get(person.id, []):
            lines.append(f"1 FAMC @{fid}@")
        for fid in fams_by_spouse.get(person.id, []):
            lines.append(f"1 FAMS @{fid}@")

        if person.notes:
            _emit_multiline(lines, 1, "NOTE", person.notes)

    for fam in families:
        lines.append(f"0 @{fam['id']}@ FAM")
        if fam["husb"]:
            lines.append(f"1 HUSB @{fam['husb']}@")
        if fam["wife"]:
            lines.append(f"1 WIFE @{fam['wife']}@")
        for cid in fam["children"]:
            lines.append(f"1 CHIL @{cid}@")
        for event in fam["marriages"]:
            lines.append("1 MARR")
            if event.date:
                lines.append(f"2 DATE {format_gedcom_date(event.date, event.date_quality)}")
            if event.place:
                lines.append(f"2 PLAC {event.place}")
            _emit_event_sources(lines, 2, event, assertions_by_id, sources_by_id)
        for rel in fam.get("relationships", []):
            _emit_multiline(lines, 1, "NOTE", f"Relationship {rel.id} ({rel.type}): {rel.status}")

    for src in ws.sources:
        lines.append(f"0 @{src.id}@ SOUR")
        _emit_multiline(lines, 1, "TITL", src.citation)
        if src.url:
            lines.append(f"1 WWW {src.url}")
        if src.repository:
            _emit_multiline(lines, 1, "NOTE", f"Repository: {src.repository}")

    lines.append("0 TRLR")
    return "\n".join(lines) + "\n", warnings


def validate_gedcom(text: str) -> list[str]:
    """Validate GEDCOM 7.0 line syntax, level hierarchy, unique xrefs, and pointer resolution."""
    errors: list[str] = []
    raw_lines = [line for line in text.splitlines() if line.strip()]
    if not raw_lines:
        return ["empty GEDCOM document"]

    defined_xrefs: set[str] = set()
    referenced_xrefs: list[tuple[int, str]] = []
    prev_level = -1

    for idx, line in enumerate(raw_lines, start=1):
        match = _GED_LINE_RE.match(line)
        if not match:
            errors.append(f"line {idx}: invalid GEDCOM syntax: {line!r}")
            continue
        level = int(match.group(1))
        xref = match.group(2)
        tag = match.group(3)
        value = (match.group(4) or "").strip()

        if idx == 1 and not (level == 0 and tag == "HEAD"):
            errors.append("line 1: GEDCOM must start with '0 HEAD'")
        if level > prev_level + 1:
            errors.append(f"line {idx}: level jump from {prev_level} to {level}")
        prev_level = level

        if xref:
            if level != 0:
                errors.append(f"line {idx}: xref {xref} allowed only at level 0")
            if xref in defined_xrefs:
                errors.append(f"line {idx}: duplicate xref {xref}")
            defined_xrefs.add(xref)

        if value and _XREF_PTR_RE.match(value):
            referenced_xrefs.append((idx, value))

    if raw_lines[-1].strip() != "0 TRLR":
        errors.append("last line: GEDCOM must end with '0 TRLR'")

    for idx, ptr in referenced_xrefs:
        if ptr not in defined_xrefs:
            errors.append(f"line {idx}: unresolved xref pointer {ptr}")

    return errors
