"""Data model, persistence, and validation for a radici research workspace."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from importlib.resources import files
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCHEMA = "radici/research/1"

_ISO_DATE = r"\d{4}(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)?"
_DATE_RE = re.compile(
    rf"^(?:{_ISO_DATE}|(?:ABT|BEF|AFT|CAL)\s+{_ISO_DATE}|BET\s+{_ISO_DATE}\s+AND\s+{_ISO_DATE})$",
    re.IGNORECASE,
)
_FIRST_ISO_RE = re.compile(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?")
_ID_NUM_RE = re.compile(r"^([A-Z]+)(\d+)$")


def _opt_bool(value: Any) -> bool | None:
    """Return a bool for JSON booleans, None when the key is absent or null."""
    if value is None:
        return None
    return bool(value)


@dataclass
class Origin:
    system: str
    ref: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Origin:
        return cls(system=str(data.get("system", "")), ref=str(data.get("ref", "")))

    def to_dict(self) -> dict[str, Any]:
        return {"system": self.system, "ref": self.ref}


@dataclass
class Scope:
    places: list[str] = field(default_factory=list)
    years: str = ""
    archives: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Scope:
        return cls(
            places=list(data.get("places") or []),
            years=str(data.get("years", "")),
            archives=list(data.get("archives") or []),
        )

    def to_dict(self) -> dict[str, Any]:
        return {"places": list(self.places), "years": self.years, "archives": list(self.archives)}


@dataclass
class ResearchProject:
    title: str
    question: str
    scope: Scope = field(default_factory=Scope)
    status: str = "open"
    conclusion: str = ""
    created: str = field(default_factory=lambda: date.today().isoformat())
    updated: str = field(default_factory=lambda: date.today().isoformat())
    notes: str = ""
    schema: str = SCHEMA

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ResearchProject:
        return cls(
            schema=str(data.get("schema", SCHEMA)),
            title=str(data.get("title", "")),
            question=str(data.get("question", "")),
            scope=Scope.from_dict(data.get("scope") or {}),
            status=str(data.get("status", "open")),
            conclusion=str(data.get("conclusion", "")),
            created=str(data.get("created", "")),
            updated=str(data.get("updated", "")),
            notes=str(data.get("notes", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "schema": self.schema,
            "title": self.title,
            "question": self.question,
            "scope": self.scope.to_dict(),
            "status": self.status,
            "conclusion": self.conclusion,
            "created": self.created,
            "updated": self.updated,
        }
        if self.notes:
            out["notes"] = self.notes
        return out


@dataclass
class PersonName:
    given: str = ""
    surname: str = ""
    lang: str = ""
    as_written: str = ""
    source: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PersonName:
        return cls(
            given=str(data.get("given", "")),
            surname=str(data.get("surname", "")),
            lang=str(data.get("lang", "")),
            as_written=str(data.get("as_written", "")),
            source=data.get("source"),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"given": self.given, "surname": self.surname}
        if self.lang:
            out["lang"] = self.lang
        if self.as_written:
            out["as_written"] = self.as_written
        if self.source:
            out["source"] = self.source
        return out


@dataclass
class Person:
    id: str
    names: list[PersonName]
    sex: str = "U"
    living: bool = True
    provenance: str = ""
    origin: Origin | None = None
    origins: list[Origin] = field(default_factory=list)
    notes: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Person:
        raw_origin = data.get("origin")
        raw_origins = data.get("origins")
        return cls(
            id=str(data["id"]),
            names=[PersonName.from_dict(n) for n in data.get("names", [])],
            sex=str(data.get("sex", "U")),
            living=bool(data.get("living", True)),
            provenance=str(data.get("provenance", "")),
            origin=Origin.from_dict(raw_origin) if isinstance(raw_origin, dict) else None,
            origins=[Origin.from_dict(o) for o in raw_origins if isinstance(o, dict)]
            if isinstance(raw_origins, list)
            else [],
            notes=str(data.get("notes", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "names": [n.to_dict() for n in self.names],
            "sex": self.sex,
            "living": self.living,
        }
        if self.provenance:
            out["provenance"] = self.provenance
        if self.origin is not None:
            out["origin"] = self.origin.to_dict()
        if self.origins:
            out["origins"] = [o.to_dict() for o in self.origins]
        if self.notes:
            out["notes"] = self.notes
        return out

    def display_name(self) -> str:
        if self.living:
            return "Living person"
        if not self.names:
            return self.id
        first = self.names[0]
        full = " ".join(part for part in (first.given, first.surname) if part).strip()
        return full or first.as_written or self.id


@dataclass
class Source:
    id: str
    citation: str
    kind: str = "original"
    short_citation: str = ""
    url: str = ""
    register: str = ""
    page: int | str | None = None
    record: str = ""
    repository: str = ""
    accessed: str = ""
    provenance: str = ""
    origin: Origin | None = None
    verified_on_original: bool | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Source:
        raw_origin = data.get("origin")
        return cls(
            id=str(data["id"]),
            citation=str(data.get("citation", "")),
            short_citation=str(data.get("short_citation", "")),
            kind=str(data.get("kind", "original")),
            url=str(data.get("url", "")),
            register=str(data.get("register", "")),
            page=data.get("page"),
            record=str(data.get("record", "")),
            repository=str(data.get("repository", "")),
            accessed=str(data.get("accessed", "")),
            provenance=str(data.get("provenance", "")),
            origin=Origin.from_dict(raw_origin) if isinstance(raw_origin, dict) else None,
            verified_on_original=_opt_bool(data.get("verified_on_original")),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "citation": self.citation,
            "kind": self.kind,
        }
        if self.short_citation:
            out["short_citation"] = self.short_citation
        if self.url:
            out["url"] = self.url
        if self.register:
            out["register"] = self.register
        if self.page is not None:
            out["page"] = self.page
        if self.record:
            out["record"] = self.record
        if self.repository:
            out["repository"] = self.repository
        if self.accessed:
            out["accessed"] = self.accessed
        if self.provenance:
            out["provenance"] = self.provenance
        if self.origin is not None:
            out["origin"] = self.origin.to_dict()
        if self.verified_on_original is not None:
            out["verified_on_original"] = self.verified_on_original
        return out


@dataclass
class Assertion:
    id: str
    source: str
    statement: str
    information: str = "undetermined"
    evidence: str = "indirect"
    person: str | None = None
    field: str = ""
    value: str = ""
    notes: str = ""
    verified_on_original: bool | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Assertion:
        return cls(
            id=str(data["id"]),
            source=str(data["source"]),
            statement=str(data.get("statement", "")),
            person=data.get("person"),
            field=str(data.get("field", "")),
            value=str(data.get("value", "")),
            information=str(data.get("information", "undetermined")),
            evidence=str(data.get("evidence", "indirect")),
            notes=str(data.get("notes", "")),
            verified_on_original=_opt_bool(data.get("verified_on_original")),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "source": self.source,
            "statement": self.statement,
            "information": self.information,
            "evidence": self.evidence,
        }
        if self.person:
            out["person"] = self.person
        if self.field:
            out["field"] = self.field
        if self.value:
            out["value"] = self.value
        if self.notes:
            out["notes"] = self.notes
        if self.verified_on_original is not None:
            out["verified_on_original"] = self.verified_on_original
        return out


@dataclass
class EventPerson:
    person: str
    role: str = "principal"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EventPerson:
        return cls(person=str(data["person"]), role=str(data.get("role", "principal")))

    def to_dict(self) -> dict[str, Any]:
        return {"person": self.person, "role": self.role}


@dataclass
class Event:
    id: str
    type: str
    persons: list[EventPerson] = field(default_factory=list)
    assertions: list[str] = field(default_factory=list)
    date: str = ""
    date_quality: str = "exact"
    place: str = ""
    provenance: str = ""
    origin: Origin | None = None
    origins: list[Origin] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Event:
        raw_origin = data.get("origin")
        raw_origins = data.get("origins")
        return cls(
            id=str(data["id"]),
            type=str(data["type"]),
            date=str(data.get("date", "")),
            date_quality=str(data.get("date_quality", "exact")),
            place=str(data.get("place", "")),
            persons=[EventPerson.from_dict(p) for p in data.get("persons", [])],
            assertions=list(data.get("assertions", [])),
            provenance=str(data.get("provenance", "")),
            origin=Origin.from_dict(raw_origin) if isinstance(raw_origin, dict) else None,
            origins=[Origin.from_dict(o) for o in raw_origins if isinstance(o, dict)]
            if isinstance(raw_origins, list)
            else [],
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "type": self.type,
            "persons": [p.to_dict() for p in self.persons],
            "assertions": list(self.assertions),
        }
        if self.date:
            out["date"] = self.date
            out["date_quality"] = self.date_quality
        if self.place:
            out["place"] = self.place
        if self.provenance:
            out["provenance"] = self.provenance
        if self.origin is not None:
            out["origin"] = self.origin.to_dict()
        if self.origins:
            out["origins"] = [o.to_dict() for o in self.origins]
        return out


@dataclass
class Relationship:
    """Directed or undirected genealogical link between two persons.

    For ``type == "parent"``, ``person1`` is the parent and ``person2`` is the child.
    """

    id: str
    type: str
    person1: str
    person2: str
    status: str = "from_tree"
    provenance: str = ""
    assertions: list[str] = field(default_factory=list)
    origin: Origin | None = None
    origins: list[Origin] = field(default_factory=list)
    notes: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Relationship:
        raw_origin = data.get("origin")
        raw_origins = data.get("origins")
        return cls(
            id=str(data["id"]),
            type=str(data["type"]),
            person1=str(data["person1"]),
            person2=str(data["person2"]),
            status=str(data.get("status", "from_tree")),
            provenance=str(data.get("provenance", "")),
            assertions=list(data.get("assertions", [])),
            origin=Origin.from_dict(raw_origin) if isinstance(raw_origin, dict) else None,
            origins=[Origin.from_dict(o) for o in raw_origins if isinstance(o, dict)]
            if isinstance(raw_origins, list)
            else [],
            notes=str(data.get("notes", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "type": self.type,
            "person1": self.person1,
            "person2": self.person2,
            "status": self.status,
            "assertions": list(self.assertions),
        }
        if self.provenance:
            out["provenance"] = self.provenance
        if self.origin is not None:
            out["origin"] = self.origin.to_dict()
        if self.origins:
            out["origins"] = [o.to_dict() for o in self.origins]
        if self.notes:
            out["notes"] = self.notes
        return out


@dataclass
class Hypothesis:
    id: str
    statement: str
    status: str = "open"
    for_assertions: list[str] = field(default_factory=list)
    against_assertions: list[str] = field(default_factory=list)
    decisive_document: str = ""
    reasoning: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Hypothesis:
        return cls(
            id=str(data["id"]),
            statement=str(data.get("statement", "")),
            status=str(data.get("status", "open")),
            for_assertions=list(data.get("for", [])),
            against_assertions=list(data.get("against", [])),
            decisive_document=str(data.get("decisive_document", "")),
            reasoning=str(data.get("reasoning", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "statement": self.statement,
            "status": self.status,
            "for": list(self.for_assertions),
            "against": list(self.against_assertions),
        }
        if self.decisive_document:
            out["decisive_document"] = self.decisive_document
        if self.reasoning:
            out["reasoning"] = self.reasoning
        return out


@dataclass
class LogEntry:
    id: str
    date: str
    repository: str
    query: str
    result: str
    collection: str = ""
    years: str = ""
    terms: str = ""
    reason: str = ""
    sources: list[str] = field(default_factory=list)
    next_step: str = ""
    coverage: str = ""
    images: str = ""
    completeness: str = ""
    quality: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LogEntry:
        return cls(
            id=str(data["id"]),
            date=str(data.get("date", "")),
            repository=str(data.get("repository", "")),
            collection=str(data.get("collection", "")),
            query=str(data.get("query", "")),
            years=str(data.get("years", "")),
            terms=str(data.get("terms", "")),
            result=str(data.get("result", "")),
            reason=str(data.get("reason", "")),
            sources=list(data.get("sources", [])),
            next_step=str(data.get("next_step", "")),
            coverage=str(data.get("coverage", "")),
            images=str(data.get("images", "")),
            completeness=str(data.get("completeness", "")),
            quality=str(data.get("quality", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "date": self.date,
            "repository": self.repository,
            "query": self.query,
            "result": self.result,
        }
        if self.collection:
            out["collection"] = self.collection
        if self.years:
            out["years"] = self.years
        if self.terms:
            out["terms"] = self.terms
        if self.reason:
            out["reason"] = self.reason
        if self.sources:
            out["sources"] = list(self.sources)
        if self.next_step:
            out["next_step"] = self.next_step
        for key in ("coverage", "images", "completeness", "quality"):
            value = getattr(self, key)
            if value:
                out[key] = value
        return out


@dataclass
class Workspace:
    root: Path
    research: ResearchProject
    people: list[Person] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)
    assertions: list[Assertion] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    relationships: list[Relationship] = field(default_factory=list)
    hypotheses: list[Hypothesis] = field(default_factory=list)
    log: list[LogEntry] = field(default_factory=list)

    def save(self, path: str | Path | None = None) -> None:
        save_workspace(self, path or self.root)

    def next_id(self, prefix: str) -> str:
        return next_id(self, prefix)

    def person_by_id(self) -> dict[str, Person]:
        return {p.id: p for p in self.people}

    def source_by_id(self) -> dict[str, Source]:
        return {s.id: s for s in self.sources}

    def assertion_by_id(self) -> dict[str, Assertion]:
        return {a.id: a for a in self.assertions}

    def relationship_by_id(self) -> dict[str, Relationship]:
        return {r.id: r for r in self.relationships}


def _load_schema() -> dict[str, Any]:
    raw = (files("radici") / "data" / "research.schema.json").read_text(encoding="utf-8")
    return json.loads(raw)


def _validator_for(def_name: str) -> Draft202012Validator:
    schema = _load_schema()
    sub = {"$schema": schema["$schema"], "$defs": schema["$defs"], "$ref": f"#/$defs/{def_name}"}
    return Draft202012Validator(sub)


def is_valid_date(value: str) -> bool:
    """Return True if value is an ISO date (YYYY[-MM[-DD]]) or genealogical date form."""
    if not value:
        return True
    return bool(_DATE_RE.match(value.strip()))


def date_sort_key(value: str | None) -> tuple[int, int, int, str]:
    """Return a chronological sort key for ISO or genealogical date strings."""
    if not value:
        return (9999, 99, 99, "")
    match = _FIRST_ISO_RE.search(value)
    if not match:
        return (9999, 99, 99, value)
    year = int(match.group(1))
    month = int(match.group(2)) if match.group(2) else 0
    day = int(match.group(3)) if match.group(3) else 0
    return (year, month, day, value)


def next_id(ws: Workspace, prefix: str) -> str:
    """Return the next sequential ID for a given prefix (P, S, A, E, R, H, L)."""
    p = prefix.upper()
    collections: dict[str, list[Any]] = {
        "P": ws.people,
        "S": ws.sources,
        "A": ws.assertions,
        "E": ws.events,
        "R": ws.relationships,
        "H": ws.hypotheses,
        "L": ws.log,
    }
    if p not in collections:
        raise ValueError(f"Unknown ID prefix: {prefix!r}")
    max_num = 0
    for item in collections[p]:
        match = _ID_NUM_RE.match(item.id)
        if match and match.group(1) == p:
            max_num = max(max_num, int(match.group(2)))
    return f"{p}{max_num + 1}"


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_workspace(directory: str | Path) -> Workspace:
    """Load a research workspace from a directory."""
    root = Path(directory)
    research = ResearchProject.from_dict(_read_json(root / "research.json"))
    people = [Person.from_dict(x) for x in _read_json(root / "people.json").get("items", [])]
    sources = [Source.from_dict(x) for x in _read_json(root / "sources.json").get("items", [])]
    assertions = [Assertion.from_dict(x) for x in _read_json(root / "assertions.json").get("items", [])]
    events = [Event.from_dict(x) for x in _read_json(root / "events.json").get("items", [])]
    rel_path = root / "relationships.json"
    relationships = (
        [Relationship.from_dict(x) for x in _read_json(rel_path).get("items", [])]
        if rel_path.is_file()
        else []
    )
    hypotheses = [Hypothesis.from_dict(x) for x in _read_json(root / "hypotheses.json").get("items", [])]

    log: list[LogEntry] = []
    log_path = root / "log.jsonl"
    if log_path.is_file():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped:
                log.append(LogEntry.from_dict(json.loads(stripped)))

    return Workspace(
        root=root,
        research=research,
        people=people,
        sources=sources,
        assertions=assertions,
        events=events,
        relationships=relationships,
        hypotheses=hypotheses,
        log=log,
    )


def save_workspace(ws: Workspace, directory: str | Path | None = None) -> None:
    """Save a research workspace to disk."""
    root = Path(directory) if directory is not None else ws.root
    root.mkdir(parents=True, exist_ok=True)
    _write_json(root / "research.json", ws.research.to_dict())
    _write_json(root / "people.json", {"schema": SCHEMA, "items": [p.to_dict() for p in ws.people]})
    _write_json(root / "sources.json", {"schema": SCHEMA, "items": [s.to_dict() for s in ws.sources]})
    _write_json(root / "assertions.json", {"schema": SCHEMA, "items": [a.to_dict() for a in ws.assertions]})
    _write_json(root / "events.json", {"schema": SCHEMA, "items": [e.to_dict() for e in ws.events]})
    _write_json(
        root / "relationships.json",
        {"schema": SCHEMA, "items": [r.to_dict() for r in ws.relationships]},
    )
    _write_json(root / "hypotheses.json", {"schema": SCHEMA, "items": [h.to_dict() for h in ws.hypotheses]})
    log_lines = [json.dumps(entry.to_dict(), ensure_ascii=False) for entry in ws.log]
    (root / "log.jsonl").write_text("\n".join(log_lines) + ("\n" if log_lines else ""), encoding="utf-8")


def living_warnings(ws: Workspace) -> list[str]:
    """Return privacy warnings for living persons present in the workspace."""
    warnings: list[str] = []
    for person in ws.people:
        if person.living:
            warnings.append(f"WARNING: person {person.id} is marked living=true and will be redacted in exports")
    return warnings


def relationship_warnings(ws: Workspace) -> list[str]:
    """Return warnings for relationships marked 'proven' without supporting assertions."""
    warnings: list[str] = []
    for rel in ws.relationships:
        if rel.status == "proven" and not rel.assertions:
            warnings.append(f"WARNING: relationship {rel.id} is marked 'proven' but has no assertions")
    return warnings


def validate_workspace(ws: Workspace) -> list[str]:
    """Validate schema compliance, dates, and cross-references. Returns a list of errors."""
    errors: list[str] = []

    file_checks: list[tuple[str, str, dict[str, Any]]] = [
        ("research.json", "research", ws.research.to_dict()),
        ("people.json", "people_file", {"schema": SCHEMA, "items": [p.to_dict() for p in ws.people]}),
        ("sources.json", "sources_file", {"schema": SCHEMA, "items": [s.to_dict() for s in ws.sources]}),
        ("assertions.json", "assertions_file", {"schema": SCHEMA, "items": [a.to_dict() for a in ws.assertions]}),
        ("events.json", "events_file", {"schema": SCHEMA, "items": [e.to_dict() for e in ws.events]}),
        (
            "relationships.json",
            "relationships_file",
            {"schema": SCHEMA, "items": [r.to_dict() for r in ws.relationships]},
        ),
        ("hypotheses.json", "hypotheses_file", {"schema": SCHEMA, "items": [h.to_dict() for h in ws.hypotheses]}),
    ]
    for filename, def_name, payload in file_checks:
        validator = _validator_for(def_name)
        for err in sorted(validator.iter_errors(payload), key=lambda e: list(e.path)):
            path = ".".join(str(p) for p in err.path)
            loc = f"{filename}:{path}" if path else filename
            errors.append(f"{loc}: {err.message}")

    log_validator = _validator_for("log_entry")
    for idx, entry in enumerate(ws.log, start=1):
        for err in sorted(log_validator.iter_errors(entry.to_dict()), key=lambda e: list(e.path)):
            path = ".".join(str(p) for p in err.path)
            loc = f"log.jsonl:{idx}:{path}" if path else f"log.jsonl:{idx}"
            errors.append(f"{loc}: {err.message}")

    # Duplicate ID checks
    for label, items in (
        ("person", ws.people),
        ("source", ws.sources),
        ("assertion", ws.assertions),
        ("event", ws.events),
        ("relationship", ws.relationships),
        ("hypothesis", ws.hypotheses),
        ("log_entry", ws.log),
    ):
        seen: set[str] = set()
        for item in items:
            if item.id in seen:
                errors.append(f"duplicate {label} id: {item.id}")
            seen.add(item.id)

    person_ids = {p.id for p in ws.people}
    source_ids = {s.id for s in ws.sources}
    assertion_ids = {a.id for a in ws.assertions}

    # Person name source refs
    for person in ws.people:
        for name in person.names:
            if name.source and name.source not in source_ids:
                errors.append(f"person {person.id}: unknown source {name.source}")

    # Assertion cross-references
    for assertion in ws.assertions:
        if assertion.source not in source_ids:
            errors.append(f"assertion {assertion.id}: unknown source {assertion.source}")
        if assertion.person and assertion.person not in person_ids:
            errors.append(f"assertion {assertion.id}: unknown person {assertion.person}")

    # Event cross-references & dates
    for event in ws.events:
        if event.date and not is_valid_date(event.date):
            errors.append(f"event {event.id}: invalid date {event.date!r}")
        for ep in event.persons:
            if ep.person not in person_ids:
                errors.append(f"event {event.id}: unknown person {ep.person}")
        for aid in event.assertions:
            if aid not in assertion_ids:
                errors.append(f"event {event.id}: unknown assertion {aid}")

    # Relationship cross-references
    for rel in ws.relationships:
        if rel.person1 not in person_ids:
            errors.append(f"relationship {rel.id}: unknown person1 {rel.person1}")
        if rel.person2 not in person_ids:
            errors.append(f"relationship {rel.id}: unknown person2 {rel.person2}")
        if rel.person1 == rel.person2:
            errors.append(f"relationship {rel.id}: person1 and person2 cannot be the same ({rel.person1})")
        for aid in rel.assertions:
            if aid not in assertion_ids:
                errors.append(f"relationship {rel.id}: unknown assertion {aid}")

    # Hypothesis cross-references
    for hyp in ws.hypotheses:
        for aid in hyp.for_assertions:
            if aid not in assertion_ids:
                errors.append(f"hypothesis {hyp.id}: unknown 'for' assertion {aid}")
        for aid in hyp.against_assertions:
            if aid not in assertion_ids:
                errors.append(f"hypothesis {hyp.id}: unknown 'against' assertion {aid}")

    # Log entry checks
    for entry in ws.log:
        if entry.date and not is_valid_date(entry.date):
            errors.append(f"log {entry.id}: invalid date {entry.date!r}")
        if entry.result == "discarded" and not entry.reason.strip():
            errors.append(f"log {entry.id}: discarded lead must include a non-empty 'reason'")
        for sid in entry.sources:
            if sid not in source_ids:
                errors.append(f"log {entry.id}: unknown source {sid}")

    return errors
