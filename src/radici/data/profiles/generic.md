---
{"name":"generic","required_fields":[],"original_lang":"unknown","event_type":"other","notes":"Fallback profile for uncategorized archival pages (censuses, notarial deeds, indexes, correspondence, mixed registers): describe the layout and transcribe only visible evidence. Prefer a record-specific profile when available."}
---

# Generic Archival Transcription

## Historical and Administrative Context

Use this profile only when no record-specific profile matches the archival series (for example, population censuses, *stati di famiglia*, notarial acts, land cadastres, electoral rolls, passport applications, or title/index pages). Always document the archive, jurisdiction, language, and date span in the register metadata and page-level `notes`.

## Typical Formula and Structure (Orientation Only—Never Invent)

- **Narrative documents (notarial acts, petitions, correspondence):** Opening date and place, notary/official and jurisdiction, appearing parties (*comparants* / *comparenti* / *comparecientes*) with parentage and domicile, operative clauses, witness list, and closing signatures or marks.
- **Tabular documents (censuses, indexes, rolls):** Column headers at the top of the spread—transcribe column headers first in a `"text"` block if they are not repeated, then transcribe each row as a `"record"` block preserving exact spelling and column alignment.
- **Non-record pages:** Set page `kind` to `"cover"`, `"title"`, `"blank"`, `"index"`, or `"other"`; never omit blank or cover pages when indexing image numbers.

## Fields to Extract

Populate only fields physically supported by the page:

| Schema field | Guidance |
| --- | --- |
| `event_type` | Choose from `birth`, `baptism`, `marriage`, `death`, `burial`, `census`, `migration`, or `other` |
| `record_date` / `event_date` | ISO `YYYY-MM-DD` when exact and unambiguous, otherwise as written |
| `event_place` | Jurisdiction, parish, street, or vessel |
| `surname` / `given_name` | Exact manuscript spelling; add `given_name_normalized` when translating |
| `age`, `sex`, `father`, `mother`, `spouse`, `residence`, `origin` | Extract only when explicitly written on the page |
| `informant`, `witnesses`, `notes` | Record officials, notaries, witnesses, marginal annotations, and damage notes |

## Common Abbreviations and Conventions

- Preserve all manuscript abbreviations verbatim in `original` (e.g., `D.`, `Sr.`, `fu`, `q.m.`, `id.` / `do.` / *ditto*, `fol.`, `N°`, `et c.` / `&c.`).
- Expand ditto marks (`"`, `id.`, `do.`, `idem`, `come sopra`) only inside `translation` or `fields`—never replace a ditto mark silently in `original`.
- Watch for Latinized month abbreviations (`7bre`/`7bris` = September, `8bre`/`8bris` = October, `9bre`/`9bris` = November, `Xbre`/`10bre`/`10bris` = December).

## Reading Traps

- **Paleographic confusions:** In 17th–19th century European cursive, `u`/`n`/`m`, `e`/`c`, `r`/`v`, `f`/long-`ſ`, `I`/`J`/`T`, `G`/`S`, `B`/`P`/`R`, and `a`/`o` are frequently indistinguishable without checking multiple examples of the same scribe's hand on the same page.
- **Calendar transitions:** Check whether the date falls under the Julian calendar (pre-1582 in Catholic Europe, pre-1752 in Britain/colonies, pre-1918 in Russia) or the French Republican calendar (1792–1805 in France and annexed territories; use `radici date`).
- **Microfilm and digitization artifacts:** Skip modern technical targets (*"Tight Binding"*, *"Start"*, *"Intermittent Blank Pages"*) in record blocks and note physical tears, ink bleed-through, or tight gutters with `[covered]` or `[…]`.
- **Split records:** Keep each visible fragment on its own page with `continues_on_next` / `continues_from_previous` flags; never copy text from an unread page.
