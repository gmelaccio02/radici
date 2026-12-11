# Archival Transcription Rules

These rules ensure faithful, schema-valid transcriptions (`radici/transcription/1`) that separate what the ink actually says from interpretation or translation.

## 1. Image Preparation: Tiles and Zoom Crops

- **Read tiles, not shrunk full-page images.** Generate contrast-enhanced grayscale tiles with `radici tiles <register> --grid 2x2 --overlap 0.06` (typically 4 tiles per two-page spread: left top/bottom, right top/bottom).
- **Avoid duplicating overlap lines.** Adjacent vertical tiles overlap by ~6% so lines along the cut are not sliced in half; read the overlap carefully and transcribe each line only once.
- **Ignore archival microfilm labels.** Skip English/Italian technical banners placed on microfilm frames (e.g., *"Tight Binding"*, *"Intermittent Blank Pages"*, *"Target"*, reel numbers). Note physical damage or page numbers in the page-level `notes` field instead.
- **Crop and zoom on hard words.** Whenever a surname, date, occupation, or signature is faded or cramped, crop and upscale the exact region from full-resolution `images/pNNN.jpg` into `<register>/zoom/` using `radici zoom` and inspect the crop before deciding:
  ```bash
  radici zoom <register> --page 10 --box x0,y0,x1,y1 [--fraction] [--scale 2]
  ```

## 2. Formulas Guide Reading—Never Invent

Civil and parish registers follow repetitive legal or ecclesiastical formulas. Use the profile's formula (`TASK.md`) to recognize archaic phrasing and locate variable fields, **never** to fill in words you did not verify on the image:

- Verify recurring witnesses, officials, and places on **every single record**—they do change.
- Watch for non-standard entries: foundlings (*esposti*), twins, declarations by midwives or neighbors, unknown fathers, marginal annotations (legitimations, marriages, deaths), strike-outs, and clerk corrections (*"approuvé … mots rayés"*). Transcribe them faithfully.

## 3. Uncertainty Markers

Never guess silently. An explicit `[?]` is always superior to a plausible hallucination:

- `word[?]` — doubtful reading of a word, name, or number (use in `original`, `translation`, and structured `fields`).
- `[…]` — one illegible word; `[… N illegible lines]` — extended illegible passage.
- `[covered]` — text hidden by binding, tape, labels, or torn paper.
- `[mayor's signature]` (or localized equivalent) — unreadable official signature when the role is clear from context.
- Populate each block's `uncertain` array with concise notes on every doubtful reading (e.g., `["surname Payetti[?] (margin may read Payretto/Peyretti)", "mother's surname Mejnardi[?]"]`); use `[]` when there are no doubts.

## 4. Faithful Original Text vs. Translation

- **Original text (`original`, `original_lang`):**
  - Transcribe faithfully in the source language (`fr`, `it`, `es`, `la`, etc.).
  - Keep **names and surnames spelled exactly as written** in the manuscript—do not modernize or translate them in `original`.
  - Normalize clerical word-joining, accents, apostrophes, and proper-noun capitalization where standard for the language (e.g., French `cejourdhui` → `ce jourd'hui`), while preserving actual spelling variants.
  - Keep spelled-out numbers written as words in `original` (dates convert to `YYYY-MM-DD` inside `fields.record_date` / `fields.event_date`).
- **Translation (`translation`, `translation_lang`, optional):**
  - Provide an integral, faithful translation in clear formal register matching an official record.
  - Render given names in the translation language with the **original manuscript spelling in parentheses on first occurrence** in each record—for example: `Giuseppe Antonio Maria (Joseph Antoine Marie)`—then use only the translated given name thereafter in that record.
  - Keep surnames exactly as written; translate occupations consistently (e.g., `cultivateur` = cultivator/farmer, `journalier` = day laborer, `tisserand` = weaver) and localize standard administrative toponyms (`Carignan` → `Carignano`).
  - Carry all `[?]`, `[…]`, and `[covered]` markers into the translation as well.

## 5. Page Layout, Split Records, and Non-Record Pages

- **Sides:** Use `"left"` and `"right"` for two-page spreads, or `"single"` for single-page scans. Order `blocks` top-to-bottom in reading order.
- **Split records** across two sides or consecutive images:
  - Set `"continues_on_next": true` on the opening block and `"continues_from_previous": true` on the continuation block.
  - Transcribe **only** the text physically visible on each page.
  - Place each structured `fields` key in the exact fragment where it is physically read (e.g., opening details on the first fragment, closing `witnesses` or signatures on the continuation fragment). `radici transcribe check` merges continuation `fields` into the opening fragment before validating profile `required_fields`.
- **Non-record pages:** Set page `kind` to `"cover"`, `"title"`, `"blank"`, `"index"`, or `"other"` with empty `blocks` or a `"text"` block for visible headings/inscriptions.
- **Duplicate scans:** If an image duplicates an earlier scan, set top-level `"duplicate_of": <page_n>` and leave `pages` empty (`[]`).

## 6. Contiguous Batches, Double Reading, and Gold Evaluation

- **Contiguous batches and read-only overlap:** When splitting a large register with `radici transcribe prepare <register> --profile NAME --batches N --overlap 1`, `TASK.md` assigns contiguous image batches and marks adjacent boundary images as `[READ-ONLY overlap]` for split-record context. Each worker writes **only** its assigned `transcriptions/pNNN.json` files (never JSON for read-only overlap images) and `zoom/` crops, never edits shared files, and validates before finishing:
  ```bash
  radici transcribe check <register> --profile <NAME>
  ```
- **Independent double reading:** For critical records or whole volumes, run a second independent reader using a **different model** (or human) into a separate directory such as `transcriptions_b/` without showing it the first reading, then compare:
  ```bash
  radici transcribe reconcile <register> transcriptions transcriptions_b -o reconciled
  ```
  `reconcile` flags both field conflicts and records missing in `A` or `B`. Resolve every discrepancy—especially on surnames, dates, and parental links—by re-inspecting `radici zoom` crops of the original scan.
- **Gold evaluation (`radici transcribe eval`):** Have a human verify a small sample (e.g., 3 representative pages) into `<register>/gold/pNNN.json`, then run `eval` on every new reading or model to track character error rate (CER), per-field accuracy, and `[?]` uncertainty calibration:
  ```bash
  radici transcribe eval <register> --gold gold [--dir transcriptions] [--json]
  ```

## 7. Printed Lists (OCR Workflow)

For long printed or typed lists (e.g. returnee lists, published rolls) that are image-only:

1. **OCR** the pages (ask the user before running OCR or sending images to an external service).
2. **Search the OCR text with variants** of the target name (see [name-variants.md](name-variants.md)), including OCR confusions (`rn`/`m`, `li`/`h`, `c`/`e`).
3. **Verify every hit by eye** on the page image; OCR text is never evidence by itself.
4. **Declare coverage precisely:** pages fully read, pages partly legible, pages where OCR failed (and whether they were read by eye). Page numbers are positions in the file unless stated otherwise.
5. **Expect duplicates within the same source** (the same person listed at two centres or in two sections); merge only after matching birth date and place.
