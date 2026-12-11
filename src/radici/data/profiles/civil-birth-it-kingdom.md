---
{"name":"civil-birth-it-kingdom","required_fields":["event_type","record_date","event_date","surname","given_name","sex","father","mother"],"original_lang":"it","event_type":"birth","notes":"Kingdom of Italy civil birth act (Stato civile italiano, 1866 onward; Regio Decreto 15 novembre 1865 n. 2602): extract act number, part/series, registration date and hour, declarant (often the father) with age, occupation and residence, birth date, hour, house and street, child's sex and given names, father and mother (maiden surname, age, occupation), the two witnesses, and every marginal annotation (later marriage, death, recognition, legitimation, name change) with its own date and place."}
---

# Kingdom of Italy Civil Birth Act (`Atto di nascita`, 1866+)

## Historical and Administrative Context

- **Stato civile italiano:** introduced across the Kingdom of Italy on **1 January 1866** by the Civil Code of 1865 and the *Regio Decreto 15 novembre 1865, n. 2602*. Venetia and Mantua followed after 1866/1871, Rome after 1870/1871; later territories (Trentino, Venezia Giulia) after 1918–1924.
- **Two identical originals:** one register stays in the *comune*, the duplicate goes to the *Tribunale* and today to the *Archivio di Stato* (the copy on Portale Antenati). Marginal annotations added later are often present **only in the comune's copy**; the archive copy may lack them.
- **Parts and series:** from 1866 the birth register may be split into *Parte I* (ordinary acts) and *Parte II* (transcriptions of acts drawn up elsewhere, e.g. abroad, at sea, or recognitions), sometimes *Serie A/B/C*. Each part has its own act numbering: always record the part.
- **Indexes:** an annual alphabetical index is usually bound at the end of the volume or kept as a separate register; decennial indexes (*indici decennali*) cover 1866–1875, 1876–1885, and so on (see profile `register-index-it`).

## Typical Formula (Orientation Only—Never Invent)

1. Header: *Numero [act no.]*, often with the child's name in the margin.
2. *L'anno milleottocento… addì … del mese di …, a ore … nella Casa comunale.*
3. *Avanti di me … Sindaco / Assessore delegato, Uffiziale dello Stato Civile del Comune di …*
4. *È comparso [declarant], di anni …, [occupation], domiciliato in …,* (usually the father; otherwise the midwife *levatrice*, a relative, or a person who assisted the birth).
5. *il quale mi ha dichiarato che alle ore … del dì … del corrente mese, nella casa posta in [street/frazione] al numero …, da [mother], sua moglie, [occupation], seco lui convivente, è nato un bambino di sesso maschile / femminile che egli mi presenta, e a cui dà il nome di …*
6. Witnesses: *A quanto sopra e a questo atto furono presenti quali testimoni [name], di anni …, [occupation], e [name] …, entrambi residenti in questo comune.*
7. Closing: *Letto il presente atto agli intervenuti, si è sottoscritto …* or a note that the declarant cannot write (*illetterato*).

## Fields to Extract

| Schema field | What to read |
| --- | --- |
| `event_type` | `"birth"` |
| `record_date` | Date the act was drawn up (ISO `YYYY-MM-DD`) |
| `event_date` | Birth date stated in the act (often 1–3 days earlier; may fall in the previous month or year) |
| `event_place` | *Comune*, plus street/house/frazione in `notes` or an extra field |
| `surname` / `given_name` | Child's surname and all given names exactly as written |
| `sex` | `"M"` / `"F"` from *sesso maschile/femminile* |
| `father` | Father's given name and surname, age, occupation, residence (or *padre ignoto* / *non nominato*) |
| `mother` | Mother's given name **and maiden surname**, age, occupation (or *madre ignota*, *donna che non consente di essere nominata*) |
| `declarant` | Who appeared (relationship, age, occupation) (extra field) |
| `witnesses` | Both witnesses with age and occupation (extra field) |
| `act_number` / `part` | Act number and *Parte/Serie* (extra fields) |
| `marginal_notes` | **Every** annotation in the margin, each as its own item: type (marriage, death, recognition, legitimation, rectification, citizenship), date, place, act reference, and the text as written |
| `notes` | Foundlings (*esposto*, given surnames invented by the office), twins, stillbirths (*nato morto*: normally registered among deaths, Parte II) |

## Marginal Annotations (Later Events)

- From the late 19th century and systematically after the *Regio Decreto 9 luglio 1939 n. 1238*, later events are noted in the margin of the birth act: *"Con atto n. … in data … contrasse matrimonio in … con …"*, *"Morto/a in … il …, atto n. …"*.
- They are written in a different hand and ink, sometimes decades later, and may be abbreviated (*c.m.* = *contrasse matrimonio*). Transcribe them separately from the main act and keep their own dates: **never** use an annotation date as the birth date.
- An annotation is a pointer, not proof: the referenced act is the source to obtain next.

## Common Abbreviations and Expansions

- `n.` = *numero* or *nato/a*; `fu` = deceased parent; `di` = son/daughter of (living parent)
- `Uff.le dello S. C.` = *Ufficiale dello Stato Civile*; `Ass.re` = *Assessore*
- `dom.to` / `dom.` = *domiciliato*; `res.te` = *residente*; `cont.no` = *contadino*; `bracc.te` = *bracciante*
- `esp.` / *esposto* / *trovatello* = foundling; `leg.ne` = *legittimazione*; `ric.to` = *riconosciuto*
- Numbers and dates are often written in words (*milleottocentottantadue*): transcribe as written in `original` and normalize in `fields`.

## Reading Traps

- **Birth date ≠ registration date:** the declaration was due within five days; a birth late at night on the last day of December is registered the following year.
- **Parte I vs Parte II numbering:** two acts with the same number can exist in the same year; always record the part.
- **Printed forms (1870s onward):** many acts are printed forms filled in by hand. Read only what was handwritten; struck-through printed words (e.g. *sua moglie*) change the meaning (illegitimate birth).
- **Mother "non maritata":** a struck *sua moglie* or the words *donna non maritata* / *non consenziente* mean the father may be absent or later recognize the child in the margin.
- **Duplicate copy:** if a marginal note is expected but missing, the comune's copy may hold it; say so in `notes` instead of assuming none exists.
