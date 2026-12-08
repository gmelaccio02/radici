---
{"name":"passenger-list","required_fields":["event_type","event_date","surname","given_name"],"original_lang":"unknown","event_type":"migration","notes":"Ship passenger arrival and disembarkation lists (Buenos Aires Libros de entradas, Ellis Island/NARA manifests, Brazilian Hospedaria/port books, European departure rolls): tabular records with frequent clerical surname distortion, missing villages of origin, age rounding and crossed-out non-sailors. Inspect both pages of two-page manifests and transcribe traveling companions together."}
---

# Ship Passenger Arrival / Disembarkation List

## Historical and Administrative Context

- **Major archival series:**
  - **Argentina (Port of Buenos Aires):** *Libros de entradas de pasajeros de ultramar* (1882–1960s, partially indexed by CEMLA and digitized in unindexed volumes). Earlier lists (1880s–1890s) are sparse, often giving only nationality (*Italiano*), age, sex, marital status, occupation, and literacy without exact village of origin.
  - **United States (Ellis Island / Castle Garden / NARA):** Pre-1893 manifests are brief; from **1893** onward they add last residence, destination, and relative/friend joined; from **1906–1907** onward two-page manifests add **exact birthplace (town & country)**, nearest relative left behind in the home country (with exact address!), and physical description.
  - **Brazil (Ports of Santos, Rio de Janeiro, etc.):** *Arquivo Nacional* arrival registers and *Hospedaria dos Imigrantes* (São Paulo) entry ledgers often group families together and list province/nationality, ship, and destination *fazenda*.
  - **European departure ports:** Hamburg (*Passagierlisten*, 1850–1934), Bremen (mostly destroyed), Le Havre, Genoa, Naples, and Trieste lists complement arrival records.
- **Evidentiary limits:** Passenger lists are **compiled by shipping clerks** (usually at the port of embarkation, annotated at arrival). They are strong evidence of a voyage date and traveling group, but **never standalone proof of identity** unless corroborated by exact village, relatives, age, and post-arrival records.

## Typical Structure (Tabular—Orientation Only, Never Invent)

- **Manifest header:** Ship name (*S.S.* / *Vapor* / *Piroscafo*), master/captain, port of departure and sailing date, port of arrival and arrival date, sheet/list number, class (*1ª/2ª/3ª classe*, *steerage*).
- **Typical columns (varies by country and year):**
  - Line number
  - Surname and given name(s)
  - Age (years, months for infants) and sex
  - Marital status (`S`/`M`/`W` or `Soltero`/`Casado`/`Viudo` or `C`/`S`/`V`)
  - Occupation (*jornalero*, *agricultor*, *contadino*, *laborer*, *bracciante*)
  - Literacy (can read/write)
  - Nationality / race / last permanent residence / **exact birthplace** (when present)
  - Traveling companions (family brackets or consecutive lines from the same town)
  - Destination, relative/contact joined in destination country, nearest relative in home country (later US lists)
  - Annotations (detained, hospital, deported, naturalized later—e.g. US Certificate of Arrival verification stamps like `2-143521 5/14/36`)

## Fields to Extract

| Schema field | What to read |
| --- | --- |
| `event_type` | `"migration"` |
| `event_date` | Date of arrival (or departure, if a departure list) in ISO `YYYY-MM-DD` |
| `event_place` | Port of arrival (e.g., `"Buenos Aires"`, `"New York"`, `"Santos"`) |
| `surname` / `given_name` | Exact manuscript spelling as written—preserve clerical distortions verbatim |
| `sex` | `"M"`, `"F"`, or `"U"` |
| `age` | Stated age verbatim (do not compute birth year in `event_date`) |
| `origin` | Nationality, province, last residence, and exact village of birth if stated |
| `residence` | Intended destination city/address if stated |
| `vessel` | Ship name (extra field, e.g., `"S.S. Umberto I"`) |
| `departure_port` | Port of embarkation and sailing date if stated (extra field) |
| `occupation` | Stated occupation verbatim (extra field) |
| `marital_status` | Stated marital status verbatim (extra field) |
| `line_number` | Manifest list/sheet and line number (extra field) |
| `notes` | Traveling companions (same bracket or neighboring lines from same village), nearest relative in home country, destination contact, strike-outs ("did not sail"), detention/naturalization stamps |

## Common Abbreviations and Symbols

- **Spanish / Italian / Portuguese lists:** `S.` / `Solt.` = *soltero* (single); `C.` / `Cas.` = *casado* (married); `V.` / `Vdo.` = *viudo* (widowed); `Ital.` = *Italiano*; `Agric.` / `Jorn.` / `Bracc.` = *agricultor* / *jornalero* / *bracciante*; `S.P.` = *sin profesión*; `S.` / `N.` = *sí/no* (literate); `id.` / `"` = ditto.
- **US / English lists:** `S`/`M`/`W`/`D` = single/married/widowed/divorced; `Lab.` = laborer; `H.W.` / `Dom.` = housewife / domestic; `Bro.` / `Fath.` / `Moth.` / `Husb.` / `Cous.` = brother/father/mother/husband/cousin; `LPC` = likely to become a public charge (detention code); `BSI` = Board of Special Inquiry; `C/A` = Certificate of Arrival.

## Reading Traps

- **Heavily deformed surnames:** Shipping clerks wrote dictated foreign names phonetically in their own language (`Mejnardi` -> *Mainarde* / *Maynardi*; `Chiesa` -> *Quesa* / *Kiesa*; `Guglielmo` -> *Guillermo* / *Guglielmi*). Never silently "correct" `original` or `surname`; keep exact ink spelling and record suspected standard form in `notes` or `uncertain`.
- **Two-page manifests (especially US 1906+):** Essential columns (birthplace, destination contact, physical description) live on the **second page** of the spread, matched by line number. Never transcribe only page 1.
- **Crossed-out lines ("Did not sail"):** A horizontal line drawn through a passenger's row usually means the person **missed the ship or cancelled**—check the margin/end of manifest before concluding they arrived on that voyage.
- **Women's maiden vs. married surnames:** Italian, French, and Spanish steamship clerks normally listed married women under their **maiden surname** even when traveling directly beneath their husband or children—do not mistake a wife for an unrelated companion.
- **Omitted compound names and initials:** Clerks frequently shortened `Giovanni Battista` to `G. B.`, `Gio. Batta`, or simply `Bautista`, and grouped children under ditto marks.
- **Chain-migration context (FAN):** Always scan 5–10 lines above and below the target passenger—villagers, cousins, and future witnesses often booked tickets together and appear consecutively on the same sheet.
- **Coverage gaps in indexes:** Arrival databases (such as CEMLA or early Ellis Island indexes) have missing volumes, damaged pages, and severe indexing errors. Absence from an index is **not** negative evidence that an ancestor did not arrive at that port.
