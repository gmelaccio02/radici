# File formats and module contracts

Every command works on a **register folder** (one archival unit: a book, a film, a census volume).

```
<register>/
├─ register.json        written by `radici fetch`
├─ images/p001.jpg ...  full-resolution images (never committed to git)
├─ <name>.pdf           optional, `radici fetch --pdf`
├─ tiles/p001_A1.jpg    written by `radici tiles`
├─ zoom/p001_x0_y0.jpg  optional crops written by `radici zoom`
├─ TASK.md              written by `radici transcribe prepare` (instructions for the agent)
├─ transcriptions/p001.json   one file per image, schema radici/transcription/1
├─ gold/p001.json       optional human-verified reference transcriptions for `radici transcribe eval`
└─ report.html          written by `radici report`
```

## register.json (`radici/register/1`)

```json
{
  "schema": "radici/register/1",
  "title": "Archivio di Stato di Torino > Stato civile napoleonico > Carignano > 1811 > Nati",
  "provider": "antenati",                  // antenati | iiif
  "source_url": "https://antenati.cultura.gov.it/ark:/12657/an_ua...",
  "manifest_url": "https://dam-antenati.cultura.gov.it/antenati/containers/.../manifest",
  "metadata": { "Tipologia": "Nati", "...": "..." },   // label -> value, as given by the manifest
  "fetched_at": "2026-12-08T12:00:00Z",
  "pages": [
    { "n": 1, "file": "images/p001.jpg", "canvas_id": "...", "label": "pag. 1",
      "image_service": "https://.../iiif/2/...", "width": 3617, "height": 2763 }
  ]
}
```

Rules: `n` is 1-based and is the number used everywhere else (tiles, transcriptions, citations).
`file` is relative to the register folder and may be missing if the image was not downloaded.

## Transcriptions

`transcriptions/pNNN.json`, validated by `src/radici/data/transcription.schema.json`.
Uncertainty markers inside text and fields: `word[?]` doubtful, `[…]` illegible, `[covered]` hidden by binding/labels.
Never guess: a `[?]` is always better than an invented reading.

- **TASK.md (`radici transcribe prepare`):** writes contiguous image batches (`--batches N`) with optional read-only overlap images (`--overlap K`, marked `[READ-ONLY overlap]` so agents never write JSON for them), lists available `tiles/` per image, embeds a compact `radici/transcription/1` schema summary with a minimal JSON example, and wraps archive metadata and profile notes inside `<archive-metadata untrusted="true">...</archive-metadata>` delimiters as untrusted data.
- **Split records across pages:** transcribe only the text visible on each page, set `continues_on_next` / `continues_from_previous`, and place structured `fields` in the fragment where they are actually read. `radici transcribe check` merges continuation `fields` into the opening fragment before checking profile `required_fields`.
- **Double reading (`radici transcribe reconcile`):** a second, independent reading goes in another folder (e.g. `transcriptions_b/`) and is compared with `radici transcribe reconcile`, which flags field disagreements as well as records missing in `A` or `B`.
- **Evaluation (`gold/` and `radici transcribe eval --gold DIR`):** a human verifies a small sample (e.g., 3 pages) into a `gold/` folder of `pNNN.json` files, then `radici transcribe eval <register> --gold gold [--dir transcriptions] [--json]` scores every new reading or model on character error rate (CER on `original` and `translation`), exact per-field accuracy (`missing` / `extra`), and `[?]` uncertainty calibration (`precision`, `recall`, `unmarked_errors`).

## Python contracts between modules

- `radici.http.Client` — the only way to touch the network (enforces `http`/`https` including redirects, 200 MB cap, atomic cache).
- `radici.imaging.open_image(path)` — opens images under the explicit `MAX_IMAGE_PIXELS` (`250_000_000`) cap.
- `radici.paths.safe_child(root, relative)` — resolves paths inside a register or workspace root and rejects escapes.
- `radici.providers.iiif.load_manifest(url_or_path, client) -> Manifest` and
  `fetch_register(source, out_dir, client, pdf=False, ...) -> dict` (the register.json content).
- `radici.providers.antenati.resolve_manifest_url(page_url, client) -> str`,
  `search_names(surname, place, client, ...) -> list[dict]`.
- `radici.transcribe.io.load_register(dir) -> dict`, `iter_transcriptions(dir, sub="transcriptions") -> Iterator[(n, dict)]`.
- `radici.cite.citation(register: dict, page: int, record: str | None = None, style="evidence") -> str`.
- Every module that adds CLI commands exposes `register(subparsers)`; see `src/radici/cli.py`.

## Research workspace (`radici/research/1`) — v0.2

A research project is a folder of small JSON files, friendly to git diffs and to agents editing them
directly. `radici research check` validates schemas and cross-references.

```
<research>/
├─ research.json      project: question, scope, status, conclusion
├─ intake.json        pre-search interview, known facts, documents in hand, and approved plan
├─ people.json        persons (living persons are flagged and never exported)
├─ relationships.json parent/spouse links with provenance and status
├─ sources.json       every source consulted, with its citation
├─ assertions.json    what a source says (one claim each), classified as evidence
├─ events.json        dated events built from assertions
├─ hypotheses.json    hypotheses, evidence for/against, status, decisive document
├─ log.jsonl          research log: one line per search, INCLUDING negative results and discarded leads
└─ registers/         optional: register folders fetched for this research
```

IDs are short strings with a type prefix: `P1` person, `S1` source, `A1` assertion, `E1` event,
`H1` hypothesis, `L1` log entry. Every file holds `{"schema": "radici/research/1", "items": [...]}`
except `log.jsonl` (one JSON object per line).

- **research.json**: `{schema, title, question, scope: {places, years, archives}, status: open|paused|concluded, conclusion?, created, updated, notes?}`
- **person**: `{id, names: [{given, surname, lang, as_written, source?}], sex: M|F|U, living: bool, notes?}`
  (`living` defaults to `true` in `Person` when omitted: privacy first).
- **source**: `{id, citation, short_citation, kind: original|derivative|authored, url, register?: "registers/<dir>", page?, record?, repository, accessed}`
- **assertion**: `{id, source, statement, person?, field?, value?, information: primary|secondary|undetermined, evidence: direct|indirect|negative, notes}`
- **event**: `{id, type: birth|baptism|marriage|death|burial|census|migration|residence|other, date, date_quality: exact|about|before|after|between|calculated, place, persons: [{person, role}], assertions: [ids]}`
- **hypothesis**: `{id, statement, status: open|supported|proven|rejected, for: [assertion ids], against: [assertion ids], decisive_document, reasoning}`
- **log entry**: `{id, date, repository, collection, query, years, terms, result: positive|negative|partial|discarded, reason?, sources: [ids], next_step?}`
  A `discarded` lead always carries `reason` (e.g. "same name, surname on the image is Rossini, not Rossi").

Commands: `radici research init DIR --title T --question Q`, `research check DIR`,
`research log DIR --repository R --query Q --result negative [--reason ...] [--terms ... --years ...]`,
`research timeline DIR P1`, `research report DIR [-o dossier.html]` (question, conclusion, hypotheses,
timeline, discarded leads, full log, sources: every claim links to its source),
`research export-gedcom DIR -o tree.ged` (GEDCOM 7.0; living persons are excluded from export).

Schema files: `src/radici/data/research.schema.json`. Python API: `radici.research.model`
(`load_workspace(dir) -> Workspace`, dataclasses, `validate_workspace(ws) -> list[str]`).

## v0.3 additions to the research workspace

### Provenance
Every person, event and relationship may carry `provenance`:
`document` (proved by a record in `sources.json`), `tree` (taken from an online tree or a GEDCOM:
a lead, never proof), `user` (told by the user in the intake), `mixed`.
Imported data always starts as `tree` (or `user`) and becomes `document` only when an assertion
from a record supports it.

### relationships.json
`{"schema": "radici/research/1", "items": [...]}`, item:
`{id: "R1", type: parent|spouse, person1, person2, status: proven|from_tree|from_user|conflict|rejected,
provenance, assertions: [ids], origin?: {system: gedcom|familysearch, ref: "@I12@" | "G33S-YNM"}, notes}`
For `parent`, `person1` is the parent and `person2` the child.
`people`, `events` and `sources` items may also carry `origin` with the same shape, so a re-import
updates instead of duplicating.

### intake.json — the interview before any search
`{"schema": "radici/research/1", "status": "in-progress|complete", "answers": [{"topic", "question", "answer", "asked_at"}],
"known_facts": [{"statement", "provenance": "user|tree|document", "person?"}],
"documents_in_hand": [{"kind", "description", "date?", "place?"}],
"goal": "...", "constraints": ["..."],
"plan": {"approved": bool, "steps": [{"id": "T1", "priority": 1, "lead": "...", "documents_needed": ["..."],
"why": "what this document would reveal", "where": ["archive / collection / command"],
"years": "1879-1881", "places": ["..."], "hypothesis?": "H1", "status": "todo|doing|done|dropped"}]}}`

### Commands (v0.3)
- `radici research intake DIR [--next | --answer TOPIC TEXT | --fact FACT [--provenance user|tree|document] | --document KIND DESCRIPTION | --goal GOAL | --plan | --approve | --show] [--json]` — interactive or agent-driven interview before any search; `--plan` proposes prioritized steps from `src/radici/data/record_guide.json` and saves them to `intake.json`; `--approve` marks the plan approved. Other `research` commands warn when the plan is not approved.
- `radici research import-gedcom DIR FILE [--as tree|user]` — import GEDCOM 5.5.1 or 7.0 people, events, sources, and relationships as leads (`provenance: tree` by default, never proof), with `origin` refs and living-person flags.
- `radici research tree DIR --root P1 [--ancestors N] [--descendants N] [--line paternal|maternal] [--proven-only] [-o OUTDIR | --gedcom FILE | --html FILE | --text]` — rebuild a tree on request (ASCII text, self-contained HTML, GEDCOM 7.0, or new workspace), with every person and link labelled proven / from tree / conflict.
- `radici research duplicates DIR` / `radici research merge DIR KEEP_ID DROP_ID` — list likely duplicate persons after an import and merge confirmed duplicates while preserving assertions, events, and relationships.
- `radici fs [--port PORT] [--delay S] <subcommand>` — query FamilySearch through the user's own logged-in dedicated Chrome profile session: `fs login`, `fs status`, `fs search`, `fs fulltext`, `fs film`, `fs image`, `fs person`, `fs tree PID [--generations N] [--descendants N] [--import DIR]`. `radici fs-links` remains available as a URL-only alternative.
