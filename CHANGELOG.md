# Changelog

All notable changes to `radici` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
