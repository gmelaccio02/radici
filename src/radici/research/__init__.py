"""Genealogical research workspace (`radici/research/1`)."""
from __future__ import annotations

from .gedcom import export_gedcom, validate_gedcom
from .model import (
    SCHEMA,
    Assertion,
    Event,
    EventPerson,
    Hypothesis,
    LogEntry,
    Person,
    PersonName,
    ResearchProject,
    Scope,
    Source,
    Workspace,
    load_workspace,
    next_id,
    save_workspace,
    validate_workspace,
)
from .report import render_research_report

__all__ = [
    "SCHEMA",
    "Assertion",
    "Event",
    "EventPerson",
    "Hypothesis",
    "LogEntry",
    "Person",
    "PersonName",
    "ResearchProject",
    "Scope",
    "Source",
    "Workspace",
    "export_gedcom",
    "load_workspace",
    "next_id",
    "render_research_report",
    "save_workspace",
    "validate_gedcom",
    "validate_workspace",
]
