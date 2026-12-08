"""Render a self-contained HTML dossier for a radici research workspace."""
from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from .model import Assertion, Source, Workspace, date_sort_key, load_workspace


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True).replace("\n", "<br>\n")


def _source_link(source_id: str, sources: dict[str, Source]) -> str:
    src = sources.get(source_id)
    label = src.short_citation if (src and src.short_citation) else source_id
    return f'<a class="src-ref" href="#source-{_esc(source_id)}">[{_esc(source_id)}: {_esc(label)}]</a>'


def _assertion_item(aid: str, assertions: dict[str, Assertion], sources: dict[str, Source]) -> str:
    a = assertions.get(aid)
    if not a:
        return f"<li><code>{_esc(aid)}</code> (missing assertion)</li>"
    meta = f"{a.information} / {a.evidence}"
    return (
        f'<li><span class="badge">{_esc(a.id)}</span> '
        f"{_esc(a.statement)} "
        f'<span class="meta">({_esc(meta)})</span> '
        f"{_source_link(a.source, sources)}</li>"
    )


def render_research_report(workspace_dir: str | Path, out: str | Path | None = None) -> str:
    """Write and return one self-contained HTML dossier for a research workspace."""
    ws: Workspace = load_workspace(workspace_dir)
    sources = ws.source_by_id()
    assertions = ws.assertion_by_id()

    # Hypotheses section
    hyp_blocks: list[str] = []
    for h in ws.hypotheses:
        for_items = "".join(_assertion_item(aid, assertions, sources) for aid in h.for_assertions)
        against_items = "".join(_assertion_item(aid, assertions, sources) for aid in h.against_assertions)
        decisive = (
            f"<p><strong>Decisive document:</strong> {_esc(h.decisive_document)}</p>"
            if h.decisive_document
            else ""
        )
        reasoning = f"<p><strong>Reasoning:</strong> {_esc(h.reasoning)}</p>" if h.reasoning else ""
        hyp_blocks.append(
            f'<article class="card status-{_esc(h.status)}">'
            f'<h3>{_esc(h.id)} <span class="pill">{_esc(h.status)}</span></h3>'
            f"<p>{_esc(h.statement)}</p>"
            f'<div class="columns">'
            f"<div><h4>Evidence for</h4><ul>{for_items or '<li>None</li>'}</ul></div>"
            f"<div><h4>Evidence against</h4><ul>{against_items or '<li>None</li>'}</ul></div>"
            f"</div>{decisive}{reasoning}</article>"
        )
    hyp_html = "".join(hyp_blocks) or "<p>No hypotheses recorded.</p>"

    # People and timelines
    people_blocks: list[str] = []
    for person in ws.people:
        if person.living:
            people_blocks.append(
                f'<article class="card" id="person-{_esc(person.id)}">'
                f"<h3>{_esc(person.id)} — Living person</h3>"
                f'<p class="muted">Details omitted for privacy.</p></article>'
            )
            continue

        person_events = [
            (event, ep.role)
            for event in ws.events
            for ep in event.persons
            if ep.person == person.id
        ]
        person_events.sort(key=lambda pair: date_sort_key(pair[0].date))

        rows: list[str] = []
        for event, role in person_events:
            date_str = event.date or "—"
            if event.date and event.date_quality and event.date_quality != "exact":
                date_str = f"{event.date} ({event.date_quality})"
            src_links: list[str] = []
            for aid in event.assertions:
                a = assertions.get(aid)
                if a:
                    src_links.append(_source_link(a.source, sources))
            rows.append(
                f"<tr><td>{_esc(date_str)}</td><td>{_esc(event.type)}</td>"
                f"<td>{_esc(role)}</td><td>{_esc(event.place or '—')}</td>"
                f"<td>{' '.join(src_links) or '—'}</td></tr>"
            )
        timeline_html = (
            "<table><thead><tr><th>Date</th><th>Event</th><th>Role</th><th>Place</th><th>Sources</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>"
            if rows
            else '<p class="muted">No dated events recorded.</p>'
        )
        notes = f"<p>{_esc(person.notes)}</p>" if person.notes else ""
        people_blocks.append(
            f'<article class="card" id="person-{_esc(person.id)}">'
            f"<h3>{_esc(person.id)} — {_esc(person.display_name())} ({_esc(person.sex)})</h3>"
            f"{notes}{timeline_html}</article>"
        )
    people_html = "".join(people_blocks) or "<p>No persons recorded.</p>"

    # Discarded leads
    discarded_rows = [
        f"<tr><td>{_esc(e.id)}</td><td>{_esc(e.date)}</td><td>{_esc(e.repository)}</td>"
        f"<td>{_esc(e.query)}</td><td>{_esc(e.reason)}</td></tr>"
        for e in ws.log
        if e.result == "discarded"
    ]
    discarded_html = (
        "<table><thead><tr><th>ID</th><th>Date</th><th>Repository</th><th>Query</th><th>Reason</th></tr></thead>"
        f"<tbody>{''.join(discarded_rows)}</tbody></table>"
        if discarded_rows
        else "<p>No discarded leads recorded.</p>"
    )

    # Full research log
    log_rows = []
    for e in ws.log:
        src_refs = " ".join(_source_link(sid, sources) for sid in e.sources)
        details = e.reason or e.next_step or ""
        log_rows.append(
            f"<tr><td>{_esc(e.id)}</td><td>{_esc(e.date)}</td><td>{_esc(e.repository)}</td>"
            f"<td>{_esc(e.query)}</td><td><span class=\"pill\">{_esc(e.result)}</span></td>"
            f"<td>{_esc(details)}</td><td>{src_refs or '—'}</td></tr>"
        )
    log_html = (
        "<table><thead><tr><th>ID</th><th>Date</th><th>Repository</th><th>Query</th>"
        "<th>Result</th><th>Reason / Next step</th><th>Sources</th></tr></thead>"
        f"<tbody>{''.join(log_rows)}</tbody></table>"
        if log_rows
        else "<p>No log entries recorded.</p>"
    )

    # Sources section
    source_items = []
    for s in ws.sources:
        url_part = (
            f' <span class="meta">URL: <code>{_esc(s.url)}</code></span>' if s.url else ""
        )
        repo_part = f" — {_esc(s.repository)}" if s.repository else ""
        source_items.append(
            f'<li id="source-{_esc(s.id)}"><strong>{_esc(s.id)}</strong> '
            f'<span class="pill">{_esc(s.kind)}</span> '
            f"{_esc(s.citation)}{repo_part}{url_part}</li>"
        )
    sources_html = f"<ol class=\"sources\">{''.join(source_items)}</ol>" if source_items else "<p>No sources recorded.</p>"

    r = ws.research
    scope_parts = []
    if r.scope.places:
        scope_parts.append(f"Places: {', '.join(r.scope.places)}")
    if r.scope.years:
        scope_parts.append(f"Years: {r.scope.years}")
    if r.scope.archives:
        scope_parts.append(f"Archives: {', '.join(r.scope.archives)}")
    scope_text = " | ".join(scope_parts)

    conclusion_html = (
        f"<p><strong>Conclusion:</strong> {_esc(r.conclusion)}</p>"
        if r.conclusion
        else '<p class="muted">No conclusion recorded yet.</p>'
    )
    notes_html = f'<p class="muted">{_esc(r.notes)}</p>' if r.notes else ""

    document = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(r.title)}</title><style>
:root{{--paper:#f6f1e7;--paper2:#fffdf8;--ink:#2b2622;--muted:#7a6f62;--line:#ddd2bf;--accent:#8a3b1f;--dark:#1b1916;--warn:#fff0c2}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
header.top{{background:var(--dark);color:#efe6d6;padding:24px max(20px,calc((100% - 1100px)/2));border-bottom:3px solid var(--accent)}}
h1,h2,h3,h4{{font-family:Georgia,serif}}h1{{margin:0 0 8px;font-size:28px}}
main{{max-width:1100px;margin:auto;padding:24px}}
section{{margin-top:28px}}
.card{{background:var(--paper2);border:1px solid var(--line);border-left:4px solid var(--accent);padding:16px;margin:14px 0;border-radius:6px}}
.card h3,.card h4{{margin:0 0 8px}}
.columns{{display:grid;grid-template-columns:1fr 1fr;gap:20px}}
table{{border-collapse:collapse;width:100%;margin:12px 0;background:var(--paper2)}}
th,td{{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}
.pill{{display:inline-block;padding:1px 7px;border-radius:10px;font-size:12px;background:var(--paper);border:1px solid var(--line);color:var(--ink)}}
.badge{{font-weight:600;color:var(--accent)}}
.meta,.muted{{color:var(--muted);font-size:13px}}
.src-ref{{color:var(--accent);text-decoration:none;font-size:13px}}
.src-ref:hover{{text-decoration:underline}}
.sources li{{margin:8px 0}}
@media(max-width:650px){{.columns{{grid-template-columns:1fr}}}}
</style></head><body>
<header class="top"><h1>{_esc(r.title)}</h1><p>{_esc(r.question)}</p><p class="meta">Status: {_esc(r.status)}{(' — ' + _esc(scope_text)) if scope_text else ''}</p></header>
<main>
<section id="summary"><h2>Status &amp; Conclusion</h2><div class="card"><p><strong>Status:</strong> <span class="pill">{_esc(r.status)}</span></p>{conclusion_html}{notes_html}</div></section>
<section id="hypotheses"><h2>Hypotheses</h2>{hyp_html}</section>
<section id="people"><h2>People &amp; Timelines</h2>{people_html}</section>
<section id="discarded"><h2>Discarded Leads</h2>{discarded_html}</section>
<section id="log"><h2>Research Log</h2>{log_html}</section>
<section id="sources"><h2>Sources</h2>{sources_html}</section>
</main></body></html>'''

    output = Path(out) if out else ws.root / "dossier.html"
    output.write_text(document, encoding="utf-8")
    return document
