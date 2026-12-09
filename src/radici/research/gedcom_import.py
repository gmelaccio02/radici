"""Pure-Python GEDCOM 5.5.1 / 7.0 importer and record-import API for radici."""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .merge import find_candidates, merge_people
from .model import (
    Event,
    EventPerson,
    Origin,
    Person,
    PersonName,
    Relationship,
    Source,
    is_valid_date,
    load_workspace,
    save_workspace,
)

_MONTH_MAP = {
    "JAN": "01",
    "FEB": "02",
    "MAR": "03",
    "APR": "04",
    "MAY": "05",
    "JUN": "06",
    "JUL": "07",
    "AUG": "08",
    "SEP": "09",
    "OCT": "10",
    "NOV": "11",
    "DEC": "12",
}

_EVENT_TAG_MAP = {
    "BIRT": "birth",
    "CHR": "baptism",
    "MARR": "marriage",
    "DEAT": "death",
    "BURI": "burial",
    "CENS": "census",
    "IMMI": "migration",
    "EMIG": "migration",
    "NATU": "migration",
    "RESI": "residence",
    "OCCU": "other",
}

_QUAL_MAP = {
    "ABT": ("ABT", "about"),
    "EST": ("ABT", "about"),
    "BEF": ("BEF", "before"),
    "AFT": ("AFT", "after"),
    "CAL": ("CAL", "calculated"),
}

_ANSEL_COMBINING = {
    0xE0: "\u0309",  # hook above
    0xE1: "\u0300",  # grave
    0xE2: "\u0301",  # acute
    0xE3: "\u0302",  # circumflex
    0xE4: "\u0303",  # tilde
    0xE5: "\u0304",  # macron
    0xE6: "\u0306",  # breve
    0xE7: "\u0307",  # dot above
    0xE8: "\u0308",  # diaeresis
    0xE9: "\u030C",  # caron
    0xEA: "\u030A",  # ring above
    0xF0: "\u0327",  # cedilla
}

_ANSEL_SINGLE = {
    0xA1: "Ł",
    0xA2: "Ø",
    0xA3: "Đ",
    0xA4: "Þ",
    0xA5: "Æ",
    0xA6: "Œ",
    0xB1: "ł",
    0xB2: "ø",
    0xB3: "đ",
    0xB4: "þ",
    0xB5: "æ",
    0xB6: "œ",
    0xB9: "£",
    0xBA: "ð",
    0xCF: "ß",
}

_GED_LINE_RE = re.compile(r"^\s*(\d+)\s+(?:(@[^@\s]+@)\s+)?([A-Za-z0-9_]+)(?:\s(.*))?$")
_DMY_RE = re.compile(r"^(\d{1,2})\s+([A-Z]{3})\s+(\d{4})$")
_MY_RE = re.compile(r"^([A-Z]{3})\s+(\d{4})$")
_Y_RE = re.compile(r"^(\d{4})$")
_ISO_RE = re.compile(r"^\d{4}(?:-\d{2}(?:-\d{2})?)?$")
_YEAR_RE = re.compile(r"(\d{4})")
_BET_RE = re.compile(r"^BET\s+(.+?)\s+AND\s+(.+)$", re.IGNORECASE)
_QUAL_RE = re.compile(r"^(ABT|EST|BEF|AFT|CAL)\s+(.+)$", re.IGNORECASE)
_NAME_SURNAME_RE = re.compile(r"^(.*?)/([^/]*)/(.*)$")


@dataclass
class _GedcomNode:
    level: int
    xref: str | None
    tag: str
    value: str
    children: list[_GedcomNode] = field(default_factory=list)

    def child(self, tag: str) -> _GedcomNode | None:
        for c in self.children:
            if c.tag == tag:
                return c
        return None

    def child_value(self, tag: str) -> str:
        c = self.child(tag)
        return c.value.strip() if c else ""

    def children_by_tag(self, tag: str) -> list[_GedcomNode]:
        return [c for c in self.children if c.tag == tag]


def _decode_ansel(raw: bytes) -> str:
    """Decode simplified ANSEL bytes (combining diacritics precede base char)."""
    out: list[str] = []
    i = 0
    n = len(raw)
    while i < n:
        b = raw[i]
        if b < 0x80:
            out.append(chr(b))
            i += 1
        elif b in _ANSEL_COMBINING and i + 1 < n:
            base = chr(raw[i + 1]) if raw[i + 1] < 0x80 else _ANSEL_SINGLE.get(raw[i + 1], "")
            out.append(unicodedata.normalize("NFC", base + _ANSEL_COMBINING[b]))
            i += 2
        elif b in _ANSEL_SINGLE:
            out.append(_ANSEL_SINGLE[b])
            i += 1
        else:
            out.append(bytes([b]).decode("latin-1"))
            i += 1
    return "".join(out)


def decode_gedcom_bytes(raw: bytes) -> str:
    """Decode GEDCOM bytes supporting UTF-8 (with BOM), Latin-1, and simplified ANSEL."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig").lstrip("\ufeff")
    try:
        text = raw.decode("utf-8")
        if re.search(r"^\s*1\s+CHAR\s+ANSEL\b", text, re.MULTILINE | re.IGNORECASE):
            return _decode_ansel(raw)
        return text
    except UnicodeDecodeError:
        latin = raw.decode("latin-1")
        if re.search(r"^\s*1\s+CHAR\s+ANSEL\b", latin, re.MULTILINE | re.IGNORECASE):
            return _decode_ansel(raw)
        return latin


def _parse_gedcom_nodes(text: str) -> list[_GedcomNode]:
    roots: list[_GedcomNode] = []
    stack: list[_GedcomNode] = []
    for raw_line in text.splitlines():
        if not raw_line.strip():
            continue
        match = _GED_LINE_RE.match(raw_line)
        if not match:
            continue
        level = int(match.group(1))
        xref = match.group(2)
        tag = match.group(3).upper()
        value = match.group(4) or ""

        if tag == "CONT" and stack:
            stack[-1].value = f"{stack[-1].value}\n{value}"
            continue
        if tag == "CONC" and stack:
            stack[-1].value = f"{stack[-1].value}{value}"
            continue

        node = _GedcomNode(level=level, xref=xref, tag=tag, value=value)
        while stack and stack[-1].level >= level:
            stack.pop()
        if stack:
            stack[-1].children.append(node)
        else:
            roots.append(node)
        stack.append(node)
    return roots


def _parse_single_date(raw: str) -> str:
    text = re.sub(r"\s+", " ", raw.strip().upper())
    if not text:
        return ""
    if _ISO_RE.match(text):
        return text
    m = _DMY_RE.match(text)
    if m:
        day = int(m.group(1))
        month = _MONTH_MAP.get(m.group(2))
        year = m.group(3)
        if month and 1 <= day <= 31:
            return f"{year}-{month}-{day:02d}"
    m = _MY_RE.match(text)
    if m:
        month = _MONTH_MAP.get(m.group(1))
        year = m.group(2)
        if month:
            return f"{year}-{month}"
    m = _Y_RE.match(text)
    if m:
        return m.group(1)
    return ""


def parse_gedcom_date(raw: str) -> tuple[str, str]:
    """Convert a GEDCOM date string into ``(date, date_quality)`` for radici."""
    text = re.sub(r"\s+", " ", raw.strip())
    if not text:
        return ("", "exact")
    bet = _BET_RE.match(text)
    if bet:
        d1 = _parse_single_date(bet.group(1))
        d2 = _parse_single_date(bet.group(2))
        if d1 and d2:
            candidate = f"BET {d1} AND {d2}"
            if is_valid_date(candidate):
                return (candidate, "between")
        return ("", "exact")
    qual = _QUAL_RE.match(text)
    if qual:
        prefix, quality = _QUAL_MAP[qual.group(1).upper()]
        base = _parse_single_date(qual.group(2))
        if base:
            candidate = f"{prefix} {base}"
            if is_valid_date(candidate):
                return (candidate, quality)
        return ("", "exact")
    base = _parse_single_date(text)
    if base and is_valid_date(base):
        return (base, "exact")
    return ("", "exact")


def _extract_year(date_str: str) -> int | None:
    m = _YEAR_RE.search(date_str)
    return int(m.group(1)) if m else None


def _is_living(
    *,
    has_death: bool,
    birth_date: str,
    living_flag: bool | None = None,
) -> bool:
    if living_flag is True:
        return True
    if has_death:
        return False
    if living_flag is False:
        return False
    year = _extract_year(birth_date)
    if year is None:
        return True
    return year > 1925


def _parse_name_node(node: _GedcomNode) -> dict[str, str]:
    raw = node.value.strip()
    given = ""
    surname = ""
    m = _NAME_SURNAME_RE.match(raw)
    if m:
        given = f"{m.group(1).strip()} {m.group(3).strip()}".strip()
        surname = m.group(2).strip()
    else:
        given = raw
    givn = node.child_value("GIVN")
    surn = node.child_value("SURN")
    if givn:
        given = givn
    if surn:
        surname = surn
    as_written = raw.replace("/", "").strip()
    return {"given": given, "surname": surname, "as_written": as_written}


def _resolve_note(node: _GedcomNode, notes_by_xref: dict[str, str]) -> str:
    val = node.value.strip()
    if val.startswith("@") and val.endswith("@"):
        return notes_by_xref.get(val, "")
    return val


def parse_gedcom(text: str) -> dict[str, list[dict[str, Any]]]:
    """Parse GEDCOM 5.5.1 or 7.0 text into normalized records for ``import_records``."""
    roots = _parse_gedcom_nodes(text)
    notes_by_xref: dict[str, str] = {}
    for node in roots:
        if node.tag == "NOTE" and node.xref:
            notes_by_xref[node.xref] = node.value.strip()

    sources: list[dict[str, Any]] = []
    for node in roots:
        if node.tag != "SOUR" or not node.xref:
            continue
        titl = node.child_value("TITL")
        publ = node.child_value("PUBL")
        page = node.child_value("PAGE")
        www = node.child_value("WWW")
        note_parts = [_resolve_note(n, notes_by_xref) for n in node.children_by_tag("NOTE")]
        citation_parts = [p for p in (titl, publ, "; ".join(p for p in note_parts if p)) if p]
        citation = " — ".join(citation_parts) if citation_parts else f"GEDCOM source {node.xref}"
        sources.append(
            {
                "ref": node.xref,
                "citation": citation,
                "short_citation": titl or citation[:80],
                "kind": "derivative",
                "repository": publ,
                "page": page or None,
                "url": www,
            }
        )

    people: list[dict[str, Any]] = []
    for node in roots:
        if node.tag != "INDI" or not node.xref:
            continue
        names = [_parse_name_node(n) for n in node.children_by_tag("NAME")]
        if not names:
            names = [{"given": "", "surname": "", "as_written": node.xref}]

        raw_sex = node.child_value("SEX").upper()
        sex = raw_sex if raw_sex in {"M", "F", "U"} else "U"

        living_flag: bool | None = None
        for tag_name in ("LIVING", "_LIVING"):
            val = node.child_value(tag_name).upper()
            if val in {"Y", "YES", "TRUE", "1"}:
                living_flag = True
        if node.child_value("RESN").lower() == "privacy":
            living_flag = True

        indi_notes = [_resolve_note(n, notes_by_xref) for n in node.children_by_tag("NOTE")]

        birth_info: dict[str, str] | None = None
        death_info: dict[str, str] | None = None
        extra_events: list[dict[str, Any]] = []
        has_death = False

        tag_counts: dict[str, int] = {}
        for child in node.children:
            if child.tag not in _EVENT_TAG_MAP:
                continue
            ev_type = _EVENT_TAG_MAP[child.tag]
            tag_counts[child.tag] = tag_counts.get(child.tag, 0) + 1
            idx = tag_counts[child.tag]
            date_val, date_qual = parse_gedcom_date(child.child_value("DATE"))
            place_val = child.child_value("PLAC")
            if child.tag in {"DEAT", "BURI"}:
                has_death = True
            if child.tag == "BIRT" and birth_info is None:
                birth_info = {"date": date_val, "date_quality": date_qual, "place": place_val}
            elif child.tag == "DEAT" and death_info is None:
                death_info = {"date": date_val, "date_quality": date_qual, "place": place_val}
            else:
                ev_dict: dict[str, Any] = {
                    "ref": f"{node.xref}:{child.tag}:{idx}",
                    "type": ev_type,
                    "date": date_val,
                    "date_quality": date_qual,
                    "place": place_val,
                }
                if child.tag == "OCCU" and child.value.strip():
                    indi_notes.append(f"Occupation: {child.value.strip()}")
                extra_events.append(ev_dict)

        birth_date = birth_info["date"] if birth_info else ""
        living = _is_living(has_death=has_death, birth_date=birth_date, living_flag=living_flag)

        person_rec: dict[str, Any] = {
            "ref": node.xref,
            "given": names[0]["given"],
            "surname": names[0]["surname"],
            "names": names,
            "sex": sex,
            "living": living,
            "events": extra_events,
            "notes": "\n".join(p for p in indi_notes if p),
        }
        if birth_info is not None:
            person_rec["birth"] = birth_info
        if death_info is not None:
            person_rec["death"] = death_info
        people.append(person_rec)

    relationships: list[dict[str, Any]] = []
    fam_events: list[dict[str, Any]] = []
    for node in roots:
        if node.tag != "FAM":
            continue
        fam_ref = node.xref or f"FAM_{len(fam_events) + 1}"
        husb = node.child_value("HUSB")
        wife = node.child_value("WIFE")
        children = [c.value.strip() for c in node.children_by_tag("CHIL") if c.value.strip()]

        if husb and wife:
            relationships.append(
                {
                    "ref": f"spouse:{husb}<->{wife}",
                    "type": "spouse",
                    "from_ref": husb,
                    "to_ref": wife,
                }
            )
        for chil in children:
            if husb:
                relationships.append(
                    {
                        "ref": f"parent:{husb}->{chil}",
                        "type": "parent",
                        "from_ref": husb,
                        "to_ref": chil,
                    }
                )
            if wife:
                relationships.append(
                    {
                        "ref": f"parent:{wife}->{chil}",
                        "type": "parent",
                        "from_ref": wife,
                        "to_ref": chil,
                    }
                )

        for idx, marr in enumerate(node.children_by_tag("MARR"), start=1):
            date_val, date_qual = parse_gedcom_date(marr.child_value("DATE"))
            place_val = marr.child_value("PLAC")
            persons: list[dict[str, str]] = []
            if husb:
                persons.append({"ref": husb, "role": "principal"})
            if wife:
                persons.append({"ref": wife, "role": "spouse"})
            if persons:
                fam_events.append(
                    {
                        "ref": f"{fam_ref}:MARR:{idx}",
                        "type": "marriage",
                        "date": date_val,
                        "date_quality": date_qual,
                        "place": place_val,
                        "persons": persons,
                    }
                )

    return {
        "people": people,
        "relationships": relationships,
        "events": fam_events,
        "sources": sources,
    }


def import_records(
    directory: str | Path,
    people: Sequence[dict[str, Any]],
    relationships: Sequence[dict[str, Any]],
    events: Sequence[dict[str, Any]] = (),
    sources: Sequence[dict[str, Any]] = (),
    system: str = "gedcom",
    provenance: str = "tree",
    auto_merge: bool = False,
) -> dict[str, Any]:
    """Import normalized people, relationships, events, and sources idempotently.

    Existing items with matching ``origin = {system, ref}`` are updated in place
    rather than duplicated. Returns counts of created and updated items, plus
    ``candidates`` (and ``merged`` when ``auto_merge`` is enabled).
    """
    ws = load_workspace(directory)
    pre_existing_ids = {p.id for p in ws.people}
    counts: dict[str, Any] = {
        "people_created": 0,
        "people_updated": 0,
        "relationships_created": 0,
        "relationships_updated": 0,
        "events_created": 0,
        "events_updated": 0,
        "sources_created": 0,
        "sources_updated": 0,
        "candidates": [],
        "merged": [],
    }

    src_by_origin = {
        (s.origin.system, s.origin.ref): s for s in ws.sources if s.origin is not None
    }
    for s_rec in sources:
        ref = str(s_rec["ref"])
        existing_src = src_by_origin.get((system, ref))
        citation = str(s_rec.get("citation") or f"{system} source {ref}")
        short_citation = str(s_rec.get("short_citation") or "")
        kind = str(s_rec.get("kind") or "derivative")
        repository = str(s_rec.get("repository") or "")
        page = s_rec.get("page")
        url = str(s_rec.get("url") or "")
        if existing_src is not None:
            existing_src.citation = citation
            existing_src.short_citation = short_citation
            existing_src.kind = kind
            existing_src.repository = repository
            existing_src.page = page
            existing_src.url = url
            existing_src.provenance = provenance
            counts["sources_updated"] += 1
        else:
            new_src = Source(
                id=ws.next_id("S"),
                citation=citation,
                short_citation=short_citation,
                kind=kind,
                repository=repository,
                page=page,
                url=url,
                provenance=provenance,
                origin=Origin(system=system, ref=ref),
            )
            ws.sources.append(new_src)
            src_by_origin[(system, ref)] = new_src
            counts["sources_created"] += 1

    person_by_origin: dict[tuple[str, str], Person] = {}
    for p in ws.people:
        for o in [p.origin, *p.origins]:
            if o is not None:
                person_by_origin.setdefault((o.system, o.ref), p)
    event_by_origin: dict[tuple[str, str], Event] = {}
    for e in ws.events:
        for o in [e.origin, *e.origins]:
            if o is not None:
                event_by_origin.setdefault((o.system, o.ref), e)

    def _upsert_event(
        ev_ref: str,
        ev_type: str,
        date_val: str,
        date_qual: str,
        place_val: str,
        ev_persons: list[EventPerson],
    ) -> None:
        existing_ev = event_by_origin.get((system, ev_ref))
        if existing_ev is not None:
            existing_ev.type = ev_type
            existing_ev.date = date_val
            existing_ev.date_quality = date_qual
            existing_ev.place = place_val
            existing_ev.persons = ev_persons
            existing_ev.provenance = provenance
            counts["events_updated"] += 1
        else:
            new_ev = Event(
                id=ws.next_id("E"),
                type=ev_type,
                date=date_val,
                date_quality=date_qual,
                place=place_val,
                persons=ev_persons,
                assertions=[],
                provenance=provenance,
                origin=Origin(system=system, ref=ev_ref),
            )
            ws.events.append(new_ev)
            event_by_origin[(system, ev_ref)] = new_ev
            counts["events_created"] += 1

    ref_to_person_id: dict[str, str] = {}
    for p in ws.people:
        for o in [p.origin, *p.origins]:
            if o is not None and o.system == system:
                ref_to_person_id.setdefault(o.ref, p.id)

    for p_rec in people:
        ref = str(p_rec["ref"])
        raw_names = p_rec.get("names")
        if raw_names:
            names = [
                PersonName(
                    given=str(n.get("given", "")),
                    surname=str(n.get("surname", "")),
                    as_written=str(n.get("as_written", "")),
                )
                for n in raw_names
            ]
        else:
            given = str(p_rec.get("given", ""))
            surname = str(p_rec.get("surname", ""))
            names = [PersonName(given=given, surname=surname)]

        sex = str(p_rec.get("sex", "U"))
        if sex not in {"M", "F", "U"}:
            sex = "U"

        birth = p_rec.get("birth")
        death = p_rec.get("death")
        birth_date = str(birth.get("date", "")) if isinstance(birth, dict) else ""
        has_death = isinstance(death, dict) and (bool(death.get("date")) or bool(death.get("place")))
        if "living" in p_rec:
            living = bool(p_rec["living"])
        else:
            living = _is_living(has_death=has_death, birth_date=birth_date)

        notes = str(p_rec.get("notes", ""))
        existing_person = person_by_origin.get((system, ref))
        if existing_person is not None:
            existing_person.names = names
            existing_person.sex = sex
            existing_person.living = living
            existing_person.provenance = provenance
            if notes:
                existing_person.notes = notes
            person_id = existing_person.id
            counts["people_updated"] += 1
        else:
            person_id = ws.next_id("P")
            new_person = Person(
                id=person_id,
                names=names,
                sex=sex,
                living=living,
                provenance=provenance,
                origin=Origin(system=system, ref=ref),
                notes=notes,
            )
            ws.people.append(new_person)
            person_by_origin[(system, ref)] = new_person
            counts["people_created"] += 1

        ref_to_person_id[ref] = person_id

        if isinstance(birth, dict) and (birth.get("date") or birth.get("place")):
            _upsert_event(
                f"{ref}:BIRT",
                "birth",
                str(birth.get("date", "")),
                str(birth.get("date_quality", "exact")),
                str(birth.get("place", "")),
                [EventPerson(person=person_id, role="principal")],
            )
        if isinstance(death, dict) and (death.get("date") or death.get("place")):
            _upsert_event(
                f"{ref}:DEAT",
                "death",
                str(death.get("date", "")),
                str(death.get("date_quality", "exact")),
                str(death.get("place", "")),
                [EventPerson(person=person_id, role="principal")],
            )
        for idx, ev in enumerate(p_rec.get("events") or [], start=1):
            ev_ref = str(ev.get("ref") or f"{ref}:{ev.get('type', 'other')}:{idx}")
            _upsert_event(
                ev_ref,
                str(ev.get("type", "other")),
                str(ev.get("date", "")),
                str(ev.get("date_quality", "exact")),
                str(ev.get("place", "")),
                [EventPerson(person=person_id, role="principal")],
            )

    for ev in events:
        ev_ref = str(ev["ref"])
        ev_persons: list[EventPerson] = []
        for ep in ev.get("persons") or []:
            pid = ref_to_person_id.get(str(ep["ref"]))
            if pid:
                ev_persons.append(EventPerson(person=pid, role=str(ep.get("role", "principal"))))
        if ev_persons:
            _upsert_event(
                ev_ref,
                str(ev.get("type", "other")),
                str(ev.get("date", "")),
                str(ev.get("date_quality", "exact")),
                str(ev.get("place", "")),
                ev_persons,
            )

    rel_by_origin: dict[tuple[str, str], Relationship] = {}
    for r in ws.relationships:
        for o in [r.origin, *r.origins]:
            if o is not None:
                rel_by_origin.setdefault((o.system, o.ref), r)
    rel_status = "from_user" if provenance == "user" else "from_tree"
    for r_rec in relationships:
        rel_type = str(r_rec["type"])
        from_ref = str(r_rec["from_ref"])
        to_ref = str(r_rec["to_ref"])
        p1 = ref_to_person_id.get(from_ref)
        p2 = ref_to_person_id.get(to_ref)
        if not p1 or not p2 or p1 == p2:
            continue
        rel_ref = str(r_rec.get("ref") or f"{rel_type}:{from_ref}->{to_ref}")
        existing_rel = rel_by_origin.get((system, rel_ref))
        if existing_rel is not None:
            existing_rel.type = rel_type
            existing_rel.person1 = p1
            existing_rel.person2 = p2
            if not existing_rel.assertions:
                existing_rel.status = rel_status
                existing_rel.provenance = provenance
            counts["relationships_updated"] += 1
        else:
            new_rel = Relationship(
                id=ws.next_id("R"),
                type=rel_type,
                person1=p1,
                person2=p2,
                status=rel_status,
                provenance=provenance,
                assertions=[],
                origin=Origin(system=system, ref=rel_ref),
                notes=str(r_rec.get("notes", "")),
            )
            ws.relationships.append(new_rel)
            rel_by_origin[(system, rel_ref)] = new_rel
            counts["relationships_created"] += 1

    new_person_ids = [p.id for p in ws.people if p.id not in pre_existing_ids]
    candidates = (
        find_candidates(ws, people_ids=new_person_ids)
        if pre_existing_ids and new_person_ids
        else []
    )
    merged: list[dict[str, Any]] = []
    if auto_merge and candidates:
        dropped_ids: set[str] = set()
        for cand in candidates:
            if cand["score"] < 0.9:
                continue
            keep_id = cand["person1"]
            drop_id = cand["person2"]
            if keep_id in dropped_ids or drop_id in dropped_ids:
                continue
            merge_people(ws, keep_id, drop_id)
            dropped_ids.add(drop_id)
            merged.append({"keep": keep_id, "drop": drop_id, "score": cand["score"]})
        candidates = [
            c
            for c in candidates
            if c["person1"] not in dropped_ids and c["person2"] not in dropped_ids
        ]

    counts["candidates"] = candidates
    counts["merged"] = merged

    save_workspace(ws)
    return counts


def import_gedcom_file(
    directory: str | Path,
    gedcom_path: str | Path,
    *,
    provenance: str = "tree",
    auto_merge: bool = False,
) -> dict[str, Any]:
    """Read a GEDCOM 5.5.1 or 7.0 file and import its records into a workspace."""
    raw = Path(gedcom_path).read_bytes()
    text = decode_gedcom_bytes(raw)
    parsed = parse_gedcom(text)
    return import_records(
        directory,
        people=parsed["people"],
        relationships=parsed["relationships"],
        events=parsed["events"],
        sources=parsed["sources"],
        system="gedcom",
        provenance=provenance,
        auto_merge=auto_merge,
    )


def _cmd_import_gedcom(args: argparse.Namespace) -> int:
    ged_path = Path(args.file)
    if not ged_path.is_file():
        print(f"ERROR: GEDCOM file not found: {ged_path}", file=sys.stderr)
        return 1
    counts = import_gedcom_file(
        args.dir,
        ged_path,
        provenance=args.provenance,
        auto_merge=args.auto_merge,
    )
    print(
        f"Imported GEDCOM into {args.dir} as {args.provenance}: "
        f"{counts['people_created']} people created ({counts['people_updated']} updated), "
        f"{counts['relationships_created']} relationships created ({counts['relationships_updated']} updated), "
        f"{counts['events_created']} events created ({counts['events_updated']} updated), "
        f"{counts['sources_created']} sources created ({counts['sources_updated']} updated)"
    )
    for m in counts["merged"]:
        print(f"Auto-merged {m['drop']} into {m['keep']} (score={m['score']:.2f})")
    if counts["candidates"]:
        print(
            f"{len(counts['candidates'])} possible duplicates: "
            "use radici research duplicates/merge"
        )
    return 0


def register_research(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register ``radici research import-gedcom``."""
    p = sub.add_parser("import-gedcom", help="import a GEDCOM 5.5.1 or 7.0 file as leads")
    p.add_argument("dir", help="workspace directory")
    p.add_argument("file", help="path to .ged file")
    p.add_argument(
        "--as",
        dest="provenance",
        choices=["tree", "user"],
        default="tree",
        help="provenance label for imported leads (default: tree)",
    )
    p.add_argument(
        "--auto-merge",
        action="store_true",
        help="automatically merge high-confidence duplicates (score >= 0.9)",
    )
    p.set_defaults(func=_cmd_import_gedcom)
