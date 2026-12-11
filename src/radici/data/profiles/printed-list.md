---
{"name":"printed-list","required_fields":["surname","given_name"],"original_lang":"it","event_type":"other","notes":"Typed or printed lists (e.g. 20th-century lists of soldiers, prisoners, casualties, emigrants, voters, deportees, refugees; often hundreds of pages): one record per person row, columns exactly as headed on the page, keep page = image position in the register folder (pNNN), not the printed page number. OCR (radici ocr / find-name) is a finding aid; every extracted row must be checked on the image."}
---

# Typed or Printed Lists (`Elenchi a stampa / dattiloscritti`)

## Context

- Typical sources: official lists of soldiers fallen, missing or taken prisoner; repatriation and refugee lists; lists of internees and deportees; electoral rolls; emigrant and passenger summaries; casualty lists printed in bulletins (e.g. 1915–1918, 1940–1947). They can run to **hundreds of pages** and are usually ordered alphabetically, by unit, by province, or by date of event.
- Because the text is printed or typed, OCR works well enough to **find** a name (`radici ocr <register> --lang ita`, then `radici find-name <register> <surname> --given … --variants`). OCR is never the transcription: read the row on the image.

## Page Numbering

- **`page` is always the image position** in the downloaded register (`images/pNNN.jpg`, `ocr/pNNN.txt`), because that is what the viewer and the citation link use.
- Record the **printed page number** separately (extra field `printed_page`) when visible; front matter, blank pages, and fold-outs make the two differ.

## How to Extract

1. Read the column headings on the page (or the first page of the section) and keep them **verbatim**, in order, as the extra-field names of each row (normalized to snake_case, original heading in `notes` if needed).
2. **One record per person row.** Do not merge rows; do not split one person across two records when a row wraps onto a second line (typed lists often indent the continuation).
3. Keep ditto marks (`"`, `id.`, `idem`) in `original`; expand them in `fields` from the governing row above, including across page breaks.
4. Keep section headers that apply to a group of rows (province, unit, camp, date) as extra fields on every row of that section (`section`).
5. Abbreviated ranks, units, places and dates: transcribe as printed; expand only when certain, otherwise leave as written and add a note.

## Fields to Extract

| Schema field | What to read |
| --- | --- |
| `event_type` | `"other"` unless the list states the event (e.g. `"death"` for a casualty list); put the list type in `notes` |
| `surname` / `given_name` | As printed (surname first in most lists) |
| `father` | *Paternità* column when present (e.g. *di Giovanni*, *fu Pietro*) |
| `event_date` / `event_place` | Date and place columns (birth, death, capture, departure) as headed |
| `printed_page` | Printed page number (extra field) |
| `row_number` | Running number of the row if printed (extra field) |
| `section` | Group header the row belongs to (extra field) |
| column headings | Every other column under its own heading (rank, unit, class/year of birth, comune, province, notes) |
| `notes` | Corrections, handwritten additions, illegible cells, OCR-only readings still to verify |

## Common Abbreviations

- `cl.` = *classe* (birth year); `distr.` = *distretto militare*; `rgt.` / `regg.` = *reggimento*; `btg.` = *battaglione*; `cp.` = *compagnia*
- `sold.` = *soldato*; `cap.le` = *caporale*; `serg.` = *sergente*; `ten.` = *tenente*
- `disp.` = *disperso*; `pr.` / `prig.` = *prigioniero*; `m.` = *morto*; `fer.` = *ferito*
- `prov.` = *provincia*; `fraz.` = *frazione*; `n.` = *nato*

## Reading Traps

- **OCR confusions:** `rn`/`m`, `l`/`1`/`I`, `0`/`O`, `5`/`S`, `e`/`c`, broken accents (*Nicolò* → *Nicolo*, *Nicol6*): this is why `find-name` uses an edit distance. Check every candidate on the image.
- **Two-column pages:** OCR may read across columns and mix rows; verify alignment on the image.
- **Alphabetical lists with late supplements:** addenda (*elenco suppletivo*, *errata-corrige*) at the end of the volume can hold the person you need.
- **Hyphenated or wrapped surnames** at line ends split across lines.
- **Pages without OCR** (failed, blank, or not yet processed) must be searched by eye: `find-name` lists them.
