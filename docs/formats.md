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

## v0.4 additions: resuming sessions, coverage, kinship, verification

All new fields are optional: workspaces written by earlier versions load and pass `research check` unchanged.

### New optional fields
- **log entry**: `coverage?` (free text, e.g. `"images 1-40 full; 41-60 top half only"`), `images?` (`"40"` or `"1-40"`),
  `completeness?: full|partial|none`, `quality?: good|faded|illegible`.
- **source** and **assertion**: `verified_on_original?: bool`, true when the claim was read on the original image
  (not only on an index, transcription or tree). An assertion without its own flag inherits the flag of its source;
  an explicit `false` on the assertion overrides the source.

### Commands (v0.4)
- `radici research log DIR ... [--coverage TEXT] [--images A-B] [--completeness full|partial|none] [--quality good|faded|illegible]`
- `radici research coverage DIR [--json]` — what was examined per repository / collection, with result, images,
  completeness and quality; entries with partial/none completeness, faded/illegible images, partial or discarded
  results, or no coverage recorded are marked `!` and listed under "To revisit".
- `radici research find DIR "TEXT" [--json]` — case- and accent-insensitive search (every word must match) across
  persons (names, alternative names, as written, notes), events, assertions, sources, hypotheses, relationship notes,
  log entries (query, terms, reason, coverage, next step) and research.json. Living persons are matched but shown
  as "Living person" without their text.
- `radici research summary DIR [--last N] [--json]` — read at the start of every resumed session: proven claims
  (assertions whose source has `document` or no provenance, hypotheses with status `proven`), proven links,
  hypotheses (assertions from tree/user/mixed sources, open or supported hypotheses), unproven links, open plan
  steps from `intake.json` and `next_step` values from the log, search counts by result, negative searches by
  repository, the last N log entries (default 5) and the verification status.
- `radici research verify DIR ID [ID ...] [--undo]` — set (or clear) `verified_on_original` on assertions (`A1`)
  or sources (`S1`). `research check` and `research summary` print "N records identified, M verified on original"
  and list the assertions still to verify with their basis (derivative source, tree, original not yet checked).
- `radici research relationship DIR P1 P2 [--proven-only] [--json] [--html FILE]` — closest common ancestor
  couple(s) (MRCA) over the same parent-child links as `research tree`, path generation by generation from each
  side, English relationship name (sibling, uncle/aunt, nephew/niece, Nth cousin K times removed, direct ancestor
  or descendant; `half-` when only one parent is shared and both other parents are known, a note when the other
  parent is unknown), Italian civil-law degree (art. 76 c.c.: generations up to and down from the common ancestor,
  ancestor excluded; note beyond the 6th degree, art. 77) and canonical degree (longer line). Several groups of
  common ancestors (e.g. double cousins, pedigree collapse) are all listed, closest first. `--html` writes a
  self-contained two-column diagram (no external assets, all text escaped).
- `radici research ancestors DIR P1 [--sosa] [--furthest] [--missing-parents] [--proven-only] [--json]` —
  Sosa/Ahnentafel numbering (root 1, father 2n, mother 2n+1; generation = bit length, root = 1). A parent of
  unknown sex fills the free slot (with a note); pedigree collapse gives a person several numbers. Default output
  is grouped by generation; `--sosa` prints a flat list by number; `--furthest` reports the deepest generation and
  the three earliest-born ancestors (`~` = approximate date); `--missing-parents` lists blocked lines.
- `radici research tree DIR --root P1 --text --sosa` — prefixes ancestor lines with their Sosa number(s) (`#4`).
