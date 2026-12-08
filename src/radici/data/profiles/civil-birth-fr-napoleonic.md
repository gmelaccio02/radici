---
{"name":"civil-birth-fr-napoleonic","required_fields":["event_type","record_date","event_date","surname","given_name","sex","father","mother"],"original_lang":"fr","event_type":"birth","notes":"French Napoleonic civil birth registration (1792-1814; in Piedmont 1802/1803-1814, Republican calendar through 1805, Gregorian 1806-1814): read dates, ages, occupations, residences, declarant and witnesses from the image. Formulae guide orientation only; foundlings, unknown fathers, twins, amendments and marginal notes must be transcribed as written."}
---

# French Napoleonic Civil Birth (`Acte de naissance`)

## Historical and Administrative Context

- **France:** Civil registration (*état civil*) replaced parish registers on 20 September 1792. The French Republican calendar (*an I–XIV*) was used until 10 nivôse an XIV (31 December 1805); the Gregorian calendar resumed on 1 January 1806. Convert Republican dates with `radici date`.
- **Piedmont (Subalpine Republic / annexed French *départements* of Pô, Doire, Marengo, Sesia, Stura, Tanaro):** French *état civil* began in **1802–1803 (an XI)** using the Republican calendar through 31 December 1805, then the Gregorian calendar from 1 January 1806 until the **1814 Restoration**, when the Kingdom of Sardinia abolished civil registration and returned vital recording to Catholic parish registers (with royal parish duplicates from 1838 until unified Italian civil registration in 1866).
- **Other Napoleonic territories:** Belgium, Rhineland, Savoy, Nice, Liguria, Parma, Tuscany, and Rome kept French-language registers under annexation; the Napoleonic Kingdom of Italy (1806–1815) and Kingdom of Naples (1809+) used the same *Code Napoléon* structure in Italian.

## Typical Formula (Orientation Only—Never Invent)

- **Opening:**
  > *L'an [year in words], ce jourd'hui [day] de [month] à [hour] heures [du matin / après midi / du soir], par devant nous [maire / adjoint] soussigné faisant fonction d'officier de l'état civil de la commune de [commune], département du [département], est comparu [declarant, age, occupation, residence]…*
- **Presentation & parentage:**
  > *…lequel nous a présenté un enfant de sexe [masculin / féminin] né le [birth day and hour] de lui déclarant et de [mother's maiden name] son épouse [domiciliée en cette commune / sur ce territoire], et auquel enfant il a dit de vouloir donner les prénoms de [given names].*
- **Closing:**
  > *Ces présentations et déclarations faites en présence des sieurs [witness 1, occupation, age] et [witness 2, occupation, age], qui ont signé avec nous [et le comparant] après lecture [, le comparant ayant dit de ne pas savoir écrire / signer].*
- **Non-standard entries to watch for:** Foundlings (*enfant trouvé / exposé*, deposited at the hospice *tour*, declared by a midwife *sage-femme*, surname often `N. N.`, birth date not stated -> record `event_date: "[not stated]"`), natural children (*enfant naturel*, father unknown *père inconnu*), twins (usually two consecutive acts specifying order of birth), midwife/neighbor declarations when the father is absent or deceased, and marginal legitimations or corrections.

## Fields to Extract

| Schema field | What to read |
| --- | --- |
| `event_type` | `"birth"` |
| `record_date` / `record_time` | Registration date (ISO `YYYY-MM-DD`, converted if Republican) and stated hour |
| `event_date` / `event_time` | Birth date (ISO `YYYY-MM-DD`, or `"[not stated]"` for foundlings) and hour |
| `event_place` | Commune/parish/hamlet (*hameau*, *territoire*) |
| `surname` | Child's surname as written (or `"N. N. (esposto)"` for unnamed foundlings) |
| `given_name` / `given_name_normalized` | French manuscript spelling / localized equivalent |
| `sex` | `"M"`, `"F"`, or `"U"` |
| `father` / `father_age` / `father_occupation` | Father's full name as written, stated age, and occupation |
| `mother` | Mother's full maiden name as written (note `son épouse` vs unmarried) |
| `residence` | Stated domicile (*en cette commune*, *sur ce territoire*, street/hamlet) |
| `informant` | Father, midwife (*sage-femme*), physician, neighbor, or hospice officer |
| `witnesses` | Both witnesses with occupations and ages—verify on every single act |
| `signatures` | Exact spelling of every autograph signature (often in Italian even when the body is in French) |

## Common Abbreviations and Expansions

- `N°` = *numéro* (record number)
- `Sr` / `Srs` = *Sieur* / *Sieurs* (Mr.)
- `Dme` / `Dlle` = *Dame* / *Demoiselle*
- `Ve` / `Vve` = *Veuve* (widow)
- `cne` = *commune*; `dépt` = *département*; `arrondt` = *arrondissement*
- `fbg` = *faubourg* (suburb/quarter); `dom.` = *domicilié(e)*
- `ct` / `cour.` = *courant* (of the current month)
- `7bre`, `8bre`, `9bre`, `Xbre` / `10bre` = *septembre*, *octobre*, *novembre*, *décembre*
- `dte` / `dit` = *dite* / *dit* (alias / family nickname)
- `N. N.` = *nomen nescio* (surname unknown, common on foundlings)
- `L. S.` = *locus sigilli* (seal)

## Reading Traps

- **Frenchified Italian names:** Clerks translated Italian given names into French (*Giovanni Battista* -> *Jean Baptiste*, *Giacinta* -> *Hyacinthe*, *Carlotta* -> *Charlotte*) while the father's autograph signature at the bottom often preserves the Italian spelling (*Nicola Gio Batta*, *Capello Giovanni*).
- **Inverted name order:** Clerks frequently switch between `Given Surname` (*Joseph Strumia*) and `Surname Given` (*Nicola Jean Baptiste*, *Canavesio Jean Baptiste*), especially in margins and openings. Check margins and signatures to avoid swapping first-name-like surnames (`Nicola`, `Martino`, `Bruno`).
- **Confusable letters in early 19th-century French cursive:** `u`/`n`/`m`, `e`/`c`, `r`/`v`, `f`/long-`ſ`, medial `j` written for `i` (`Mejnardi` / `Meinardi`), `y` for `i` (`Payetti`), `B`/`P`/`R`, `G`/`S`, `I`/`J`/`T`.
- **Same-day vs. prior-day births:** Distinguish `record_date` (*ce jourd'hui*) from `event_date` (*né le …* or *né hier* = day before `record_date`, *avant-hier* = two days before).
- **Recurring municipal witnesses:** Town hall clerks and bailiffs (*secrétaire de la mairie*, *huissier*) appear repeatedly, but verify names and ages on every act—substitutes occur without warning.
- **Strike-outs and interlineations:** Look for overwritten words (e.g., *du matin* written over *soir*) and closing approvals (*approuvé … mots rayés nuls*); mark uncertain corrections with `[?]`.
