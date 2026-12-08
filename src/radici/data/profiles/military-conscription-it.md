---
{"name":"military-conscription-it","required_fields":["event_type","surname","given_name","event_date","father","mother"],"original_lang":"it","event_type":"other","notes":"Italian military conscription lists (Liste di leva and Ruoli/Fogli matricolari, Kingdom of Sardinia and Kingdom of Italy, 19th-20th century): tabular registers organized by birth-year classe di leva. Extract classe, numero d'estrazione, surname, given name, father (note fu if deceased), mother's maiden name, exact birth date and comune, residence, occupation, literacy, physical description, conscription outcome (abile/rivedibile/riformato/renitente) and emigration notes."}
---

# Italian Military Conscription Lists (`Liste di leva` & `Fogli matricolari`)

## Historical and Administrative Context

- **Kingdom of Sardinia (Piedmont, Liguria, Sardinia, Savoy, Nice):** Compulsory conscription (*leva militare*) was reorganized under the Restoration and codified by the **La Marmora Law of 20 March 1854**, later extended across unified Italy.
- **Kingdom of Italy (1861 onward):** Every male citizen was enrolled by birth year (*classe di leva*, e.g., *Classe 1865*) in his *comune* and *mandamento* / *circondario* and examined around age 19–20 (earlier in wartime).
- **Two complementary series (held in provincial *Archivi di Stato*):**
  1. **`Liste di leva` (Conscription lists):** Include **all** young men of a birth cohort—even those exempted, rejected for health, deceased before age 20, or declared *renitente* (draft evader / emigrant who never reported).
  2. **`Ruoli` / `Fogli matricolari` (Service rolls):** Exist only for men actually inducted into military service; they record unit assignments, campaigns, promotions, wounds, discharges, and occasionally later transfers or emigration authorizations.
- **Genealogical value:** Often a **decisive document** bridging Italy and the diaspora: it states exact birth date and *comune*, both parents' full names (including mother's maiden surname), physical description, literacy, and marginal annotations such as *"renitente — emigrato in America / Argentina / Brasile"* or consular medical exam notes.

## Typical Structure (Tabular—Orientation Only, Never Invent)

- **Volume header:** *Provincia di […], Circondario di […], Mandamento di […], Comune di […], Lista di leva della Classe [birth year]*.
- **Standard columns (left to right across a two-page spread):**
  1. *Numero d'ordine* / *Numero d'estrazione* (ballot/draft number)
  2. *Cognome e nome dell'iscritto* (surname and given name)
  3. *Paternità e maternità* (father's given name — `di` living, `fu` deceased — and mother's full maiden name)
  4. *Data e luogo di nascita* (exact day, month, year, and *comune/frazione*)
  5. *Domicilio* (current residence; sometimes foreign city/country if emigrated!)
  6. *Professione / Arte o mestiere* (occupation)
  7. *Istruzione* (literacy: *sa leggere e scrivere* / *illetterato* / *analfabeta*)
  8. *Connotati / Segni particolari* (height *statura* in meters/cm, chest circumference *torace*, hair, eyebrows, eyes, forehead, nose, mouth, chin, face, complexion, distinguishing marks/scars)
  9. *Decisione del Consiglio di leva* (outcome, category `1ª`, `2ª`, `3ª`, date of session, deferrals, exemptions, *renitenza*, remarks)

## Fields to Extract

| Schema field | What to read |
| --- | --- |
| `event_type` | `"other"` (set `record_subtype: "military_conscription"` in extra fields if helpful) |
| `event_date` | Exact birth date stated in the roll (ISO `YYYY-MM-DD`) |
| `record_date` | Conscription session / decision date (ISO `YYYY-MM-DD`, if stated) |
| `event_place` | Birth *comune* and *provincia/circondario* |
| `surname` / `given_name` | Conscript's surname and given name(s) as written |
| `sex` | `"M"` |
| `father` / `mother` | Father's name (preserving `di` vs. `fu`) and mother's full maiden name |
| `residence` | Stated domicile at conscription (including foreign residence if noted) |
| `origin` | Birth *comune* / *frazione* |
| `classe_leva` | Birth-year cohort (e.g., `"1868"`) (extra field) |
| `extraction_number` | *Numero d'estrazione* / *numero d'ordine* (extra field) |
| `occupation` | Stated trade (*contadino*, *bracciante*, *muratore*, *calzolaio*, *falegname*) (extra field) |
| `literacy` | *sa leggere e scrivere* / *analfabeta* (extra field) |
| `height` | *Statura* as written (e.g., `"1.64 m"`) (extra field) |
| `outcome` | Council decision (*abile*, *rivedibile*, *riformato*, *renitente*, *cancellato per morte*, *3ª categoria*) (extra field) |
| `notes` | Physical marks, family exemption reasons (*figlio unico di padre sessagenario*, *fratello già sotto le armi*), emigration/consular annotations, later amnesty notes |

## Common Abbreviations and Expansions

- `di` = living child of; `fu` = child of deceased (father or mother)
- `n.` = *nato*; `m.` / `morto` = deceased before conscription
- `1ª Cat.` / `2ª Cat.` / `3ª Cat.` = First category (active service), Second category (reserve), Third category (territorial militia / family exemption)
- `ab.` = *abile* (fit for service); `riv.` = *rivedibile* (deferred to next year for medical/height review); `rif.` = *riformato* (medically exempt); `ren.` = *renitente* (failed to report—frequently an emigrant!)
- `art.` = *articolo* (article of the conscription law justifying exemption or medical discharge)
- `m.` / `cm.` = meters / centimeters (*statura*, *torace*)
- `s. l. e s.` = *sa leggere e scrivere*; `analf.` / `ill.` = *analfabeta* / *illetterato*
- `R. C.` / `R. Console` = *Regio Console* (Italian Consul abroad—often examined emigrants overseas)
- `id.` / `do.` / `"` = ditto (same as row above)

## Reading Traps

- **Two-page spread alignment:** A conscript's row runs across the **left and right pages** of an open double-page spread. Always align rows by *numero d'ordine* / *numero d'estrazione* so you never merge one man's identity on the left with another man's outcome on the right.
- **Ditto marks (`"`, `id.`):** Columns for birth *comune*, domicile, or occupation rely heavily on ditto marks. Keep `original` faithful and verify the governing line above (including across page turns) before expanding into `fields`.
- **`fu` vs. `di`:** A tiny `fu` before the father's name proves the father had died before the conscription session—never drop it or confuse it with a surname particle.
- **Multi-year deferrals and later margin updates:** A young man declared *rivedibile* or *renitente* in his cohort's list often has updated annotations penned years later (or is carried forward into the next *classe*'s list), including consular amnesty or overseas death notices. Read the full remarks column carefully.
- **Confusable numerals and script:** Height (`1,57` vs `1,67`), birth day/month digits (`1`/`7`, `3`/`5`, `4`/`9`), and tightly written cursive surnames in narrow columns require zoomed crops.
