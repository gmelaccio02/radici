# Contributing to radici

Thank you for your interest in improving `radici`. This project is an evidence-first genealogy toolkit written in Python (>=3.10) with minimal dependencies and strict respect for archives and privacy.

## Development setup

```bash
git clone https://github.com/gmelaccio02/radici.git
cd radici
uv sync --extra dev
uv run --extra dev pytest
```

### Coding conventions

- **Language:** English for all code, docstrings, comments, CLI messages, and tests.
- **Style:** Python 3.10+, 4-space indentation, `snake_case`, type hints (`from __future__ import annotations`).
- **Dependencies:** Standard library plus the runtime dependencies declared in `pyproject.toml` (`pillow`, `img2pdf`, `jsonschema`). Avoid adding new dependencies unless strictly necessary.
- **Networking:** All HTTP requests must go through `radici.http.Client` so polite rate-limiting, retries, user-agent headers, and optional local caching are applied consistently.
- **CLI registration:** Every feature module exposes `register(subparsers)` and sets `func(args) -> int` (see [src/radici/cli.py](src/radici/cli.py) and [docs/formats.md](docs/formats.md)).

## Adding an archive provider

1. **Check the archive's Terms of Use first.** Only implement automated downloads for public, unauthenticated endpoints (such as public IIIF Presentation/Image APIs or open archival indexes). Never implement scraping of login-walled portals or sites whose terms forbid automated access—for those, build a manual URL helper like `radici fs-links`.
2. **Create a module** under `src/radici/providers/<name>.py`.
3. **Follow the shared contracts** documented in [docs/formats.md](docs/formats.md):
   - Produce `register.json` conforming to `radici/register/1` with 1-based `pages[].n`, `provider`, `source_url`, `manifest_url`, and archival `metadata`.
   - Use `radici.http.Client` exclusively (never raw `urllib` or third-party HTTP libraries).
4. **Register CLI commands** by implementing `register(subparsers)` and adding the module path to `COMMAND_MODULES` in `src/radici/cli.py`.
5. **Document the archive** in [skills/radici/references/archives.md](skills/radici/references/archives.md) and update [README.md](README.md).
6. **Add offline unit tests** with saved fixture payloads in `tests/fixtures/`.

## Adding a transcription profile

Profiles are Markdown files with JSON front matter under `src/radici/data/profiles/<name>.md`. They guide `radici transcribe prepare` (generating `TASK.md`) and `radici transcribe check` (validating required `fields` and conventions).

1. **Review existing profiles** under `src/radici/data/profiles/` (`civil-birth-fr-napoleonic`, `civil-death-fr-napoleonic`, `civil-death-generic`, `civil-marriage-fr-napoleonic`, `generic`, `military-conscription-it`, `parish-baptism-es`, `parish-latin-catholic`, `passenger-list`) to match the naming (`<record-family>-<event>-<lang/region>`).
2. **Use the Markdown + JSON front matter format:**
   - Start with `---`, a single JSON object containing `name`, `required_fields`, `original_lang`, `event_type`, and `notes`, and a closing `---`.
   - Follow with Markdown sections for historical context, typical formula (orientation only—never invent), fields to extract, common abbreviations, and reading traps.
3. **Keep every output valid** against [src/radici/data/transcription.schema.json](src/radici/data/transcription.schema.json). Prefer standard `fields` keys (`event_type`, `record_date`, `event_date`, `surname`, `given_name`, `father`, `mother`, etc.) before introducing profile-specific extra keys.
4. **Include formula guidance, not assumptions:** show a typical record formula to help readers parse archaic phrasing while explicitly warning against filling unseen values.
5. **Add offline tests** checking profile loading, `prepare` output, and `check` pass/fail cases.

## Testing, linting, and security checks (offline only)

- **No live network calls in tests.** Tests must pass completely offline using fake/stub `Client` instances and static JSON/HTML/image fixtures under `tests/fixtures/`.
- **Security tests:** keep offline tests covering HTTP scheme/redirect validation and 200 MB size caps, Pillow `MAX_IMAGE_PIXELS` limits (`src/radici/imaging.py`), path containment (`src/radici/paths.py`), HTML report thumbnail/relative-link checks, and untrusted metadata delimiters in `TASK.md`.
- **Linting with Ruff:** run Ruff before opening a pull request:
  ```bash
  uv run --extra dev ruff check src tests
  ```
- Validate any sample transcription JSONs against `src/radici/data/transcription.schema.json`:
  ```bash
  uv run --with jsonschema python -c "
  import json, pathlib, jsonschema
  schema = json.loads(pathlib.Path('src/radici/data/transcription.schema.json').read_text())
  for p in sorted(pathlib.Path('examples/carignano-1811/transcriptions').glob('*.json')):
      jsonschema.validate(json.loads(p.read_text()), schema)
  print('OK')
  "
  ```
- Run the full suite before opening a pull request:
  ```bash
  uv run --extra dev pytest
  ```

## Privacy and archival data rules

- **Zero personal data of living people.** Never commit names, dates, places, or records relating to living individuals or private family research—even in tests, fixtures, examples, or commit messages.
- **Historical or synthetic examples only.** Use either synthetic data or public historical records older than 100 years (such as 19th-century civil registers).
- **No archival images in git.** Never commit downloaded register scans, tiles, zoom crops, or PDFs. Keep only lightweight metadata (`register.json`) and text/JSON transcriptions when licensed and public.
- **No personal paths.** Never hardcode local home directory paths in code, tests, or documentation.

## Troubleshooting

- **`ModuleNotFoundError: No module named 'radici'` with `uv run` on macOS + Python 3.13.**
  Python 3.13 ignores `.pth` files that carry the macOS "hidden" flag, and some backup or sync
  tools set that flag on files inside `.venv`. Clear it and retry:
  `chflags -R nohidden .venv`. Installing as a tool (`uv tool install .`) avoids the problem.
