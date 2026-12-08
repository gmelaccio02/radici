---
{"name":"civil-death-generic","required_fields":["event_type","record_date","surname","given_name","age"],"original_lang":"unknown","event_type":"death","notes":"Generic civil death registration (19th-20th century, any language): read the stated registration date, death date/time, identity, age, birthplace/origin, parents, spouse, residence, informants and marginal notes. Do not infer a birth date from an age."}
---

# Generic Civil Death Record

## Historical and Administrative Context

Civil death registers exist across modern jurisdictions (Italy nationwide from 1866, earlier in the South from 1809; France from 1792; Spain from 1871; Argentina/Uruguay from the 1870s–1890s; Brazil from 1889; England & Wales from 1837; US states progressively from the late 19th to early 20th century). Use a period-specific profile (such as `civil-death-fr-napoleonic`) when available.

Because a death record is always reported by survivors, officials, hospital staff, or neighbors, it mixes **primary information** (date, time, and place of death) with **secondary information** (the deceased's age, birthplace, and parents' names—all prone to drift or hearsay).

## Typical Formula (Orientation Only—Never Invent)

- **Opening:** Date and hour of registration, civil officer, municipality/district, appearance of one or two declarants (*informants*) with their ages, occupations, residences, and stated relationship to the deceased (or none).
- **Core statement:** Declaration that on `[death date]` at `[time]` in `[house/hospital/place]` died `[surname, given name]`, aged `[years/months/days]`, occupation `[…]`, born in `[birthplace]`, resident of `[residence]`, child of `[father]` and `[mother]` (noting living/deceased), `[unmarried / married to / widow(er) of spouse]`.
- **Closing:** Verification of death (sometimes medical certificate or cause of death), reading aloud (*previa lettura*), signatures of declarants/witnesses and civil officer (or declaration of illiteracy).

## Fields to Extract

| Schema field | What to read |
| --- | --- |
| `event_type` | `"death"` |
| `record_date` | Registration date (ISO `YYYY-MM-DD`) |
| `event_date` / `event_time` | Stated date and hour of death (do not confuse with registration date) |
| `event_place` | Exact place of death (street address, *frazione*, hospital, asylum) |
| `surname` / `given_name` | Deceased's full name as written (note maiden vs. married surname for women) |
| `sex` | `"M"`, `"F"`, or `"U"` |
| `age` | Exact stated age as written (e.g., `"64"`, `"about 70"`, `"3 months"`)—never calculate a birth date in `event_date` |
| `origin` | Stated birthplace or nationality (critical for migrants) |
| `residence` | Usual domicile if different from place of death |
| `father` / `mother` | Parents' names as stated (preserve `fu` / `feu` / `deceased` / `unknown` markers) |
| `spouse` | Living or deceased spouse (`married to …`, `widow of …`) |
| `informant` | Declarants' names, ages, occupations, and relationship to deceased |
| `witnesses` | Witnesses if distinct from informants |
| `notes` | Cause of death (if given), burial place, hospital transfer (*Parte II*), or marginal corrections |

## Common Abbreviations and Expansions

- **Italian:** `fu` = deceased (before parent/spouse name); `di` = living child of; `n.` = *nato/a* (born); `m.` = *morto/a*; `ved.` = *vedovo/a* (widow/er); `cel.` = *celibe* / `nub.` = *nubile*; `anni` / `a.`, `mesi` / `m.`, `giorni` / `g.`; `ign.` = *ignoti* (unknown parents).
- **Spanish / Portuguese:** `q.e.p.d.` / `Q.E.P.D.` = *que en paz descanse*; `f.` / `fall.` = *fallecido/a*; `vdo./vda.` = *viudo/a*; `solt.` = *soltero/a*; `cas.` = *casado/a*; `nat.` = *natural de* (native of); `vec.` = *vecino/a de*; `h.l.` = *hijo/a legítimo/a*.
- **English:** `d.` = died; `ae.` / `aet.` = aged (*aetatis*); `wid.` = widow/widower; `b.` = born; `unk.` = unknown.

## Reading Traps

- **Age rounding and drift:** Elderly people's ages are routinely rounded to multiples of 5 or 10 (`60`, `65`, `70`) or off by 5–10 years when reported by a neighbor or hospital clerk. Always transcribe the stated age verbatim and corroborate birth year elsewhere.
- **Secondary-information errors on parents and birthplace:** Informants frequently misremember a deceased migrant's mother's maiden name, confuse the province with the village of birth, or list a deceased person's married surname instead of maiden surname.
- **Hospital / out-of-town deaths (*Parte II* / *transcriptions*):** Deaths occurring in hospitals or another municipality are often transcribed weeks or months later in a separate register section—watch for a large gap between `event_date` and `record_date`.
- **Stillbirths (*nato morto* / *enfant présenté sans vie*):** Often recorded in death registers rather than birth registers; transcribe exact phrasing and do not invent a live birth.
- **Confusable numerals and script:** `1`/`7`, `3`/`5`/`8`, `4`/`9`, `u`/`n`, `e`/`c`; zoom on ages and dates whenever cramped.
