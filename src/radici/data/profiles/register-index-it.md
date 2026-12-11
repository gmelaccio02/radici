---
{"name":"register-index-it","required_fields":["surname","given_name"],"original_lang":"it","event_type":"other","notes":"Italian civil-status index registers (indice annuale bound in the volume, separate 'indice' register, indici decennali 1866-1875 etc., and Napoleonic/Restoration tables): one entry per line with surname, given name, parents or spouse if present, act number (and part/series), and date. Record the ordering (by surname, by given name, chronological within the initial letter) and the register type (births, marriages, deaths). An index is a finding aid: always go to the act it points to."}
---

# Italian Civil-Status Index Registers (`Indice annuale`, `Indici decennali`, `Tavole`)

## Historical and Administrative Context

- **Annual index (*indice annuale*, *repertorio*, *rubrica*):** compiled at the end of each year for each register (births, marriages, banns, deaths, citizenship). It is either **bound at the end of the volume** or kept as a **separate register** listed on Portale Antenati as e.g. *"Nati, indice"*. A year can therefore have several registers: the acts, their parts (*Parte I/II*, *Serie*), and one or more index registers. Check the full list (`radici antenati registers --place … --year …`) before concluding that an index is missing.
- **Decennial indexes (*indici decennali*):** from 1866 the Kingdom of Italy prescribed ten-year indexes (1866–1875, 1876–1885, …), one per register type or combined. Napoleonic and Restoration offices produced *tavole decennali* (e.g. 1802–1812 in French departments, 1810s–1860s elsewhere). On the portal they are filed under the **first year** of the decade.
- **Ordering:** usually alphabetical **by surname**, but some offices sorted **by given name**, and many annual indexes are only grouped **by initial letter and then chronological** (act order) within the letter. Identify the ordering on each page before searching.

## Typical Layout (Orientation Only—Never Invent)

- Columns (left to right, headings vary): *Numero d'ordine* · *Cognome* · *Nome* · *Paternità* (father; *fu* if dead) · *Maternità* (rarely) · *Coniuge* (marriages/deaths) · *Data dell'atto* or *Data della nascita/morte* · *Numero dell'atto* · *Parte / Serie* · *Osservazioni*.
- Marriage indexes may list **both** spouses (each under their own surname, with cross-reference to the other) or only the husband.
- Women in death indexes may appear under the **maiden surname**, the **married surname**, or both (*… maritata/moglie di …*, *ved. …*).

## Fields to Extract (one record per index line)

| Schema field | What to read |
| --- | --- |
| `event_type` | Type of the indexed register: `"birth"`, `"marriage"`, `"death"`, or `"other"` (banns, citizenship) |
| `surname` / `given_name` | As written in the line |
| `father` / `mother` | Parents if the index gives them (keep *fu*) |
| `spouse` | Spouse if given |
| `act_number` | Act number exactly as written (extra field; keep *bis*, *Parte II*, *Serie B* qualifiers in `part`) |
| `part` | Part/series of the indexed act (extra field) |
| `record_date` / `event_date` | Date given by the index (state which one it is in `notes`) |
| `index_ordering` | `"surname"`, `"given_name"`, or `"chronological_within_letter"` (extra field, per page) |
| `index_scope` | Annual or decennial, and the years covered (extra field) |
| `notes` | Cross-references, corrections, entries added later in another hand |

## Common Abbreviations and Expansions

- `fu` / `q.m` / `q.` (*quondam*) = deceased father; `di` = son/daughter of
- `id.` / `do.` / `"` = ditto (same surname or father as the line above): expand only in `fields`, keep the mark in `original`
- `n.` = *numero* or *nato*; `P. I` / `P. II` = *Parte I / II*; `S. B` = *Serie B*
- `ved.` = widow(er); `mar.ta` = *maritata*; `esp.` = foundling

## Reading Traps

- **Index ≠ act:** indexes contain copying errors (wrong act number, swapped given names, misspelt surnames). Use them only to locate the act; cite the act.
- **Ditto marks across pages:** a `"` at the top of a page refers to the last entry of the previous page.
- **Letter blocks out of order:** late entries are often added at the end of the letter block or at the end of the index, not in alphabetical position.
- **Several index registers for one year:** births may have one index per part, and a separate index register may exist even when the volume has none bound in. Look at all of them.
- **Surname variants:** search the neighbouring letters for variant spellings (C/G, P/B, double consonants, *De/Di/Del* particles filed under D or under the main word).
