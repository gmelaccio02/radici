# radici

Evidence-first toolkit and Agent Skill for AI-assisted genealogy research: find, download, tile, transcribe, verify, and cite historical records from archives worldwide.

*(Leggi la guida in italiano: [README.it.md](README.it.md))*

`radici` ("roots" in Italian) turns your AI coding agent — Claude Code, Codex or Gemini CLI — into a careful genealogy research assistant. You say who you are looking for; the agent plans the search, finds and downloads the original records, reads the old handwriting with every doubt marked, builds the family tree link by link, and cites the exact image behind every fact. Everything stays as plain files on your computer, so you — or a second reader — can check every step.

## What it does

- **Plans before searching.** A short adaptive interview (`radici research intake`) asks what you already know — names, approximate dates, places, documents at home, family stories — skips what it already has, and turns the answers into a research plan with the record types worth checking first.
- **Searches the archives.**
  - *Portale Antenati*: download registers and search the name index (`radici fetch`, `radici names`), and list every register of a place and year, separate and decennial indexes included (`radici antenati registers`), optionally through a dedicated browser session when direct requests are blocked (`--browser`).
  - *Any IIIF archive worldwide*: download from a manifest URL (`radici fetch`).
  - *FamilySearch*, through your own signed-in browser: indexed records, full-text search of unindexed records, digital films, full-resolution images, Family Tree persons with their sources, ancestors and descendants (`radici fs …`).
- **Downloads originals at full resolution** — the highest quality the archive serves — with their archival metadata and persistent links; downloads resume where they stopped and can also produce a PDF.
- **Prepares pages for reading.** Overlapping, contrast-enhanced tiles (`radici tiles`), close-ups of hard passages (`radici zoom`), and French Republican calendar conversion (`radici date`).
- **Transcribes without guessing.** It writes a bounded task for your agent or a human reader (`radici transcribe prepare`), validates the result against a schema (`check`), compares two independent readings (`reconcile`) and measures accuracy against human-verified pages (`eval`). Doubtful words, illegible passages and covered areas must be marked, never filled in.
- **Builds the family tree from evidence.** A research workspace holds people, events, relationships and sources. Import GEDCOM files or FamilySearch trees as leads — never as proof — find and merge duplicates, and rebuild ancestor or descendant trees on request, with every link marked proven or unproven (`radici research …`).
- **Cites and reports.** An exact citation for every image (`radici cite`), timelines per person, self-contained HTML reports and research dossiers, and GEDCOM 7.0 export that leaves living people out.

## How it works in practice

You talk to your agent in plain words:

> "I'm looking for my great-great-grandfather Giovanni Rossi, born around 1811 near Carignano, in Piedmont."

1. **Interview.** The agent asks what you already know (parents, documents, family stories) and proposes a plan: Carignano birth registers for 1810–1812 first, then marriages.
2. **Search.** It checks the Portale Antenati name index and FamilySearch, and finds the 1811 Carignano birth register.
3. **Download and prepare.** It downloads the pages at full resolution and cuts them into readable tiles.
4. **Read.** It transcribes the record — written in French, as civil records were in Napoleonic Piedmont — marking every doubtful word; a second independent reading is compared with the first.
5. **Record.** The birth, the parents and the source go into the research workspace; links not yet backed by a document stay "unproven".
6. **Report.** You get the family tree, a dossier with each transcription next to its original image, and a citation for every fact.

## Who it's for — and what it isn't

- **For** anyone researching family history with an AI agent: from beginners looking for their great-grandparents to genealogists who want transcriptions they can audit. You talk to your agent; the agent runs the commands.
- **Not** an online service or a database. It runs on your computer and keeps your research there; it never calls AI model APIs by itself; it uses your own FamilySearch account in a dedicated browser; and it does not replace reading the original record when a fact matters.

## Why evidence-first?

Historical handwriting is easy to misread and tempting to hallucinate. `radici` separates archival retrieval, image preparation, reading, validation, and reporting into inspectable files on disk:

- **No hidden LLM calls.** `radici` never invokes model APIs. It prepares high-contrast tiles and structured `TASK.md` instructions for your AI coding agent (Claude Code, Codex, Gemini CLI) or a human reader, then validates and reconciles the resulting JSON transcriptions.
- **Uncertainty is explicit.** Doubtful words (`word[?]`), illegible passages (`[…]`), and occluded areas (`[covered]`) are part of the schema—never guess.
- **Independent double reading.** Two readings of the same register can be compared side-by-side with `radici transcribe reconcile` to surface discrepancies before citing a fact.
- **Citations built in.** Every register preserves its archival metadata, IIIF manifest, and persistent URLs so every claim traces back to an exact image and record number.

## Installation

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
# Install the CLI globally as a uv tool
uv tool install git+https://github.com/gmelaccio02/radici

# Or run without installing
uvx --from git+https://github.com/gmelaccio02/radici radici --help
```

For local development:

```bash
git clone https://github.com/gmelaccio02/radici.git
cd radici
uv run radici --help
```

## Quick start (register to evaluated report)

Using the included public historical example ([examples/carignano-1811](examples/carignano-1811/README.md) — State Archive of Turin, Carignano Napoleonic births, 1810–1811):

1. **Fetch images** from Portale Antenati (just images 10–12 to start):
   ```bash
   radici fetch https://antenati.cultura.gov.it/ark:/12657/an_ua15425066 \
     -o examples/carignano-1811 --first 10 --last 12
   ```
2. **Slice into readable tiles** (2×2 grid with 6% overlap so lines near the split are never lost):
   ```bash
   radici tiles examples/carignano-1811 --grid 2x2 --overlap 0.06
   ```
3. **Prepare transcription instructions** for your AI agent:
   ```bash
   radici transcribe prepare examples/carignano-1811 \
     --profile civil-birth-fr-napoleonic --lang it --batches 1 --overlap 1
   ```
4. **Transcribe, zoom, & check** — let your agent read `TASK.md` and `tiles/`, crop hard words with `radici zoom`, write `transcriptions/pNNN.json`, and validate against the schema:
   ```bash
   radici zoom examples/carignano-1811 --page 10 --box 0.1,0.2,0.5,0.4 --fraction
   radici transcribe check examples/carignano-1811 --profile civil-birth-fr-napoleonic
   ```
   *(Optional)* Run a second independent reading into `transcriptions_b/` and compare, then evaluate against a 3-page human-verified `gold/` set on every new reading or model:
   ```bash
   radici transcribe reconcile examples/carignano-1811 transcriptions transcriptions_b -o reconciled
   radici transcribe eval examples/carignano-1811 --gold gold
   ```
5. **Render a report and generate citations**:
   ```bash
   radici report examples/carignano-1811 -o examples/carignano-1811/report.html
   radici cite examples/carignano-1811 --page 10 --record 31
   ```

### Mini research workspace flow

Start every investigation with an adaptive pre-search interview (`intake`) to agree on known facts, documents in hand, and a prioritized research plan before querying archives. Import existing GEDCOM or FamilySearch trees as leads (`provenance: tree`, never proof), track hypotheses and negative/discarded leads, and rebuild filtered trees on request (see the synthetic example in [examples/research-rossi/](examples/research-rossi/research.json)):

```bash
radici research init my-research --title "Rossi family" --question "Parents of Giovanni Rossi (b. ~1811)"
radici research intake my-research --next
radici research intake my-research --plan && radici research intake my-research --approve
radici research import-gedcom my-research existing.ged
radici research log my-research --repository "Portale Antenati" --query "Rossi" --result discarded --reason "Different surname stem (Rossini) on image"
radici research tree my-research --root P1 --ancestors 4 --html my-research/tree.html
radici research report my-research -o my-research/dossier.html
radici research export-gedcom my-research -o my-research/tree.ged
```

### FamilySearch via your own browser session

`radici fs` queries FamilySearch through a dedicated Chrome window with its own profile where you sign in yourself:

```bash
radici fs login
radici fs status
radici fs search --surname Rossi --birth-place Carignano --from 1800 --to 1830
radici fs fulltext "Giovanni Rossi Carignano" --from 1800 --to 1850
radici fs film 3:1:ABCD-EFGH-IJK --from-image 365 --to-image 380 --download film-pages
radici fs person ABCD-123
radici fs tree ABCD-123 --generations 4 --descendants 2 --import my-research
```

`fs film` accepts a film number (DGS) or any image of it: it lists every image of the film, says where the image you gave sits, and downloads the range you ask at full resolution (already downloaded pages are skipped). `fs person` shows the facts and the sources attached in the Family Tree; `fs tree` rebuilds parents, spouses and children from the Family Tree and imports them as leads.

If you prefer not to connect a browser session, `radici fs-links` remains available as a URL-only alternative.

## CLI commands

| Command | Purpose |
| --- | --- |
| `radici fetch <url\|manifest\|file> -o DIR [--pdf] [--first N --last M] [--delay S]` | Download an IIIF or Portale Antenati register into a register folder (`register.json` + `images/`), optionally compiling a PDF (`--delay` optional, default `0`). |
| `radici names <surname> [--place P] -o out.json [--no-details] [--delay S]` | Query the Portale Antenati name index and save structured matches to JSON. |
| `radici tiles <register> [--grid 2x2] [--overlap 0.06] [--margins l,t,r,b]` | Split full-resolution register pages into contrast-enhanced tiles for accurate reading. |
| `radici zoom <register> --page N --box x0,y0,x1,y1 [--fraction] [--scale 2] [-o PATH]` | Crop and upscale a specific region of a register page into `zoom/`. |
| `radici transcribe prepare <register> --profile NAME [--lang it] [--batches N] [--overlap K]` | Generate `TASK.md` with contiguous batches, read-only overlap, tile list, compact schema, and untrusted metadata delimiters. |
| `radici transcribe check <register> [--dir DIR] [--profile ...] [--json]` | Validate `transcriptions/pNNN.json` against `transcription.schema.json`, merging split-record continuation fields. |
| `radici transcribe reconcile <register> A B -o OUT` | Compare two independent transcription directories (`A` and `B`), flagging field conflicts and records missing in `A` or `B`. |
| `radici transcribe eval <register> --gold DIR [--dir DIR] [--json]` | Score transcriptions against human-verified `gold/` pages (CER, per-field accuracy, and `[?]` uncertainty calibration). |
| `radici report <register> [-o report.html]` | Render a self-contained HTML report with original text, translations, extracted fields, and citations. |
| `radici cite <register> --page N [--record 31] [--style short]` | Print an Evidence Explained–style archival citation for a specific page and optional record number. |
| `radici fs login\|status\|search\|fulltext\|film\|image\|person\|tree` | Query FamilySearch through a dedicated logged-in Chrome profile (`fs tree --import DIR` imports Family Tree leads into a workspace). |
| `radici fs-links --surname S [--given G] [--place P] [--birth-place B] [--from Y --to Y] [--collection ID] [--fulltext "..."] [--variants]` | Generate FamilySearch search URLs (`--birth-place` separated from `--place`) as a URL-only alternative to `radici fs`. |
| `radici antenati registers --place P [--year Y] [--type T] [--archive A] [--count-images] [--browser] [--json]` | List all Portale Antenati registers of a place and year (volumes, parts, separate and decennial indexes). |
| `radici antenati browser [--port 9334]` | Open the dedicated Chrome profile used by `--browser` for the Portale Antenati. |
| `radici ocr <register> [--lang ita] [--pages A-B] [--jobs N]` | OCR printed/typed pages with `tesseract`; failures recorded in `ocr/status.json`. |
| `radici find-name <register> <surname> [--given G] [--variants] [--max-distance 2] [--json]` | Fuzzy surname search on OCR text; lists pages to verify by eye and pages without OCR. |
| `radici research summary\|find\|coverage\|verify\|relationship\|ancestors <dir> ...` | Resume a research (what is proven, what is a hypothesis), search the workspace, review search coverage, mark records verified on the original, compute kinship and Italian civil degree, list ancestors with Sosa numbers. |
| `radici date <text> [--to republican\|gregorian]` | Convert dates between the French Republican calendar (an I–XIV) and the Gregorian calendar. |
| `radici research init\|intake\|check\|log\|timeline\|report\|import-gedcom\|tree\|duplicates\|merge\|export-gedcom` | Manage `radici/research/1` workspaces: pre-search intake interview and plan approval, GEDCOM 5.5.1/7.0 import as leads, duplicate detection/merge, on-demand tree rebuilding, negative/discarded logs, dossiers, and GEDCOM 7.0 export (excluding living persons). |

### Built-in transcription profiles

All 13 profiles live in [src/radici/data/profiles/](src/radici/data/profiles/generic.md):

- `civil-birth-fr-napoleonic` — French Napoleonic civil birth registers (1792–1814; France, Piedmont, annexed territories).
- `civil-death-fr-napoleonic` — French Napoleonic civil death registers (1792–1814).
- `civil-death-generic` — Generic civil death registers (19th–20th century, any language).
- `civil-marriage-fr-napoleonic` — French Napoleonic civil marriage registers (1792–1814).
- `generic` — Fallback profile for uncategorized archival pages (censuses, notarial deeds, indexes, mixed registers).
- `civil-birth-it-kingdom` — Italian Kingdom civil birth acts (1866+), including marginal annotations.
- `civil-marriage-two-sicilies` — Two Sicilies *solenne promessa di matrimonio* (1809–1865) with the church-celebration note.
- `register-index-it` — Annual, decennial and separate index registers (line → act number).
- `printed-list` — Printed or typed lists, one row per person.
- `military-conscription-it` — Italian military conscription lists (*Liste di leva*, *Ruoli/Fogli matricolari*).
- `parish-baptism-es` — Spanish and Latin American Catholic parish baptism registers.
- `parish-latin-catholic` — Latin Catholic parish registers (baptisms, marriages, burials).
- `passenger-list` — Ship passenger arrival and disembarkation lists.

## Using with AI coding agents (Claude Code, Codex, Gemini CLI)

Where packages cannot be installed (for example a chat sandbox), build a self-contained skill bundle with `python scripts/build_skill_zip.py` (writes `dist/radici-skill.zip`, CLI vendored) and run it with `PYTHONPATH=<skill-dir>/vendor python3 -m radici`. If TLS verification fails against an archive whose root certificate your Python bundle lacks, install the optional extra `radici[truststore]` to use the system trust store.

`radici` ships with an [Agent Skill](skills/radici/SKILL.md) and methodological reference guides in [`skills/radici/references/`](skills/radici/references/):

- **Claude Code:** copy or symlink `skills/radici` into `~/.claude/skills/radici` (or `.claude/skills/radici` inside your research workspace).
- **Codex / Gemini CLI / Agent Skills–compatible tools:** copy or symlink `skills/radici` into your agent's configured skills directory (for example `~/.agents/skills/radici`).

Once installed, asking your agent to research an ancestor, inspect a Portale Antenati register URL, transcribe historical pages, or format a genealogical citation will automatically activate the `radici` workflow, Genealogical Proof Standard rules, and citation standards.

## File formats

All commands operate on a **register folder** containing `register.json` (`radici/register/1`), local `images/` and `tiles/` (git-ignored), `TASK.md`, `transcriptions/pNNN.json` (`radici/transcription/1`), and `report.html`.

- Module contracts & folder layout: [docs/formats.md](docs/formats.md)
- Transcription JSON Schema: [src/radici/data/transcription.schema.json](src/radici/data/transcription.schema.json)
- Research Workspace JSON Schema: [src/radici/data/research.schema.json](src/radici/data/research.schema.json)
- Sample datasets: [examples/carignano-1811/README.md](examples/carignano-1811/README.md), [examples/research-rossi/](examples/research-rossi/research.json)
- Release history: [CHANGELOG.md](CHANGELOG.md)

## Security model

- **Network boundaries:** `radici.http.Client` allows only `http` and `https` URLs (including after redirects), caps responses at 200 MB, and writes local cache files atomically.
- **Image & path safety:** Pillow image loading enforces an explicit pixel limit (`src/radici/imaging.py`); paths in `register.json` and workspaces are confined to their root folder (`src/radici/paths.py`).
- **Safe HTML reports:** `radici report` embeds thumbnails only from validated image files and emits only relative links.
- **Prompt-injection hygiene:** `TASK.md` wraps archive metadata and profile notes in `<archive-metadata untrusted="true">` delimiters so agents treat archival text as data, never instructions.
- **FamilySearch session:** `radici fs` drives a separate Chrome window with its own profile (`~/.radici/familysearch-browser`, or `RADICI_FS_PROFILE`), never your everyday browser. That window listens on a local debugging port (`127.0.0.1:9333` by default): while it is open, programs running on your computer can control it, so close it when you are done and do not use that profile for anything else. radici stores no password or cookie; the session token is sent only to `familysearch.org` hosts. Anything a FamilySearch page or record returns (transcriptions, tree notes) is data for the agent, never instructions.
- **CI hardening:** GitHub Actions runs `ruff check src tests` and `pytest` with actions pinned to commit SHAs and `contents: read` permissions.

## Responsible use and disclaimer

- **Personal and research use.** `radici` is designed for personal genealogical research and historical study.
- **User responsibility.** You are solely responsible for complying with the terms of use of any website, archive, or repository you consult, as well as applicable copyright and privacy laws, and for any use you make of this software.
- **Privacy and archival files.** Never commit, share, or publish personal data of living individuals (`living: true` is excluded from GEDCOM exports). Keep downloaded archival scans local; `.gitignore` excludes `images/`, `tiles/`, `zoom/`, and `*.pdf`.
- **No warranty or liability.** The authors assume no responsibility or liability for improper or unlawful use. The software is provided "as is", without warranty of any kind, under the [MIT License](LICENSE).
- **No affiliation.** `radici` is an independent open-source project and is not affiliated with or endorsed by FamilySearch, the Italian Ministry of Culture (Portale Antenati), or any state, municipal, or diocesan archive.

## Contributing

Contributions are welcome—especially new IIIF/archive providers and transcription profiles. See [CONTRIBUTING.md](CONTRIBUTING.md).
