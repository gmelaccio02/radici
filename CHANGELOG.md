# Changelog

All notable changes to `radici` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.4.0] - 2026-12-11

Lessons from real research sessions: index registers missed, readings not re-checked, findings forgotten between sessions, coverage not recorded, kinship computed by hand.

### Added
- `radici antenati registers` — list every Portale Antenati register of a place and year (volumes, parts, separate and decennial indexes), with a one-year look-back because the portal filters on the first year of multi-year registers; `--count-images`, `--archive`, `--type`, `--json`.
- `radici antenati browser` and `--browser` for `radici fetch` / `antenati registers` — run requests inside a dedicated Chrome profile when direct requests are blocked.
- `radici ocr` (tesseract) and `radici find-name` — OCR printed lists and search surnames fuzzily, with pages to verify by eye and pages without OCR.
- `radici research summary`, `find`, `coverage`, `verify`, `relationship` (common ancestors, cousin degree, Italian civil and canonical degree, `--html` diagram), `ancestors` (`--sosa`, `--furthest`, `--missing-parents`); `research tree --text --sosa`.
- `research log` coverage fields (`--coverage`, `--images`, `--completeness`, `--quality`); optional `verified_on_original` on sources and assertions; `research check` reports records identified vs verified on the original.
- Four transcription profiles: `civil-birth-it-kingdom`, `civil-marriage-two-sicilies`, `register-index-it`, `printed-list` (13 in total).
- `scripts/build_skill_zip.py` — self-contained skill bundle with the CLI vendored, for environments where packages cannot be installed.
- Optional extra `truststore` (system trust store) and a clear TLS error hint.
- Skill: golden rules on missing indexes, re-reading before recording a conflict, age tolerance, re-reading the dossier, never linking acts by name alone; "If the radici CLI is not available"; parents' marriage search strategy; Portale Antenati index anatomy; Arolsen Archives, IMI sources, surname-distribution sites, volunteer transcriptions, browse-only FamilySearch collections, US migration records; Americanized and German name forms; intake questions on autonomy and prior context.

## [0.3.1] - 2026-12-09

### Security
- Require Pillow 13.0 or later, fixing the 43 Pillow advisories (memory corruption, decompression-bomb bypasses and denial of service) reported against the locked 12.3.0.
- Image loading refuses EPS, the only format Pillow decodes through an external program (Ghostscript); every other format Pillow can open stays supported (JPEG, JPEG 2000, TIFF, PNG, WebP, AVIF, GIF, BMP, PSD and more). `radici zoom` now uses the same safe loader.
- CI audits the locked dependencies with `pip-audit`; Dependabot checks uv dependencies and GitHub Actions weekly.

### Changed
- Python 3.11 or later is now required (Pillow 13 dropped Python 3.10, which reached end of life in October 2026).

## [0.3.0] - 2026-12-09

### Added
- `radici research intake` — adaptive pre-search "grill me" interview (`--next`, `--answer`, `--fact`, `--document`, `--goal`, `--plan`, `--approve`, `--show`, `--json`) backed by `intake.json` and `src/radici/data/record_guide.json`.
- `radici research import-gedcom` — import GEDCOM 5.5.1 and 7.0 files into a research workspace as leads (`provenance: tree` or `user`, never proof) with `origin` references and living-person flags.
- `radici research tree` — rebuild ancestor/descendant trees on request (`--root`, `--ancestors`, `--descendants`, `--line paternal|maternal`, `--proven-only`) as ASCII text (`--text`), self-contained HTML (`--html`), GEDCOM 7.0 (`--gedcom`), or a new workspace (`-o`).
- `radici research duplicates` and `radici research merge` — detect and merge likely duplicate persons introduced by tree imports.
- `provenance` (`document|tree|user|mixed`), `origin` references, and `relationships.json` in `radici/research/1` workspaces.
- `radici fs` (`login`, `status`, `search`, `fulltext`, `film`, `image`, `person`, `tree --import`) — query FamilySearch through the user's own logged-in dedicated Chrome profile session.
- `radici fs film` browses a whole digital film from its DGS number or from any image of it, and `--download DIR` saves a range of pages at full resolution (resumable); `radici fs person` lists the sources attached in the Family Tree; `radici fs tree` rebuilds parent and spouse links from pedigree numbers and imports standardized dates.
- `python -m radici` entry point.
- `skills/radici/references/intake.md` guide for conducting pre-search interviews.

### Changed
- Removed mandatory download delays across Portale Antenati, IIIF, and FamilySearch: `--delay` is now optional with default `0`. Safety caps (200 MB per HTTP response, 250 million pixels per image) remain enforced.
- `radici research` commands warn when `intake.json` does not have an approved research plan.
- `radici fs-links` remains available as a URL-only alternative to `radici fs`.
- Updated documentation, skill, and CLI help strings to refer consistently to **Portale Antenati** and added a "Responsible use and disclaimer" section.

## [0.2.0] - 2026-12-08

### Added
- `radici zoom` command to crop and upscale specific regions of a register page into `<register>/zoom/`.
- `radici transcribe eval --gold DIR` to evaluate transcriptions against human-verified gold references (character error rate on `original` and `translation`, per-field accuracy, and `[?]` uncertainty calibration).
- `radici research` workspace commands (`init`, `check`, `log`, `timeline`, `report`, `export-gedcom`) backed by `radici/research/1` (`src/radici/data/research.schema.json`), with GEDCOM 7.0 export excluding living persons, and a synthetic sample workspace in `examples/research-rossi/`.
- `radici date` command to convert dates between the French Republican calendar (an I–XIV) and the Gregorian calendar.
- `radici fs-links --birth-place` option, separated from `--place`.
- Five new bundled transcription profiles (`civil-death-fr-napoleonic`, `civil-marriage-fr-napoleonic`, `military-conscription-it`, `parish-latin-catholic`, `passenger-list`), bringing the total to 9 profiles under `src/radici/data/profiles/`.

### Changed
- `radici transcribe prepare` now generates contiguous batches with optional read-only overlap (`--overlap`), lists available `tiles/` per image, embeds a compact `radici/transcription/1` schema summary and minimal JSON example in `TASK.md`, and wraps archive metadata and profile notes in `<archive-metadata untrusted="true">` delimiters.
- `radici transcribe check` merges `fields` from split-record continuation fragments (`continues_from_previous`) into the opening fragment before validating profile `required_fields`.
- `radici transcribe reconcile` now flags records missing in reading `A` or reading `B`.
- CI workflow hardened with `ruff check src tests`, GitHub Actions pinned by commit SHA, and `contents: read` permissions.

### Security
- `radici.http.Client` restricts requests to `http`/`https` schemes (including after redirects), enforces a 200 MB per-response byte cap, and writes cache files atomically.
- `src/radici/imaging.py` enforces an explicit `MAX_IMAGE_PIXELS` (`250_000_000`) cap when opening images.
- `src/radici/paths.py` (`safe_child`) enforces path containment inside register and workspace folders for `register.json` paths and report links.
- HTML reports embed thumbnails only from validated local image files and allow only relative links.

## [0.1.0] - 2026-12-01

### Added
- Initial release of the `radici` CLI and Agent Skill (`skills/radici/`).
- `radici fetch`, `radici names`, `radici tiles`, `radici transcribe prepare|check|reconcile`, `radici report`, `radici cite`, and `radici fs-links`.
- Initial 4 transcription profiles (`civil-birth-fr-napoleonic`, `civil-death-generic`, `parish-baptism-es`, `generic`) and public sample dataset `examples/carignano-1811/`.
