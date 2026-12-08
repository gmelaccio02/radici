---
{"name":"civil-death-fr-napoleonic","required_fields":["event_type","record_date","event_date","surname","given_name","age"],"original_lang":"fr","event_type":"death","notes":"French Napoleonic civil death registration (1792-1814; in Piedmont 1802/1803-1814, Republican calendar through 1805, Gregorian 1806-1814): extract registration date, death date/time, deceased's full name (maiden name for women), age, birthplace/origin, occupation, residence, spouse (living/deceased), parents (living/deceased), two declarants with stated kinship, and signatures. Do not infer birth date from age."}
---

# French Napoleonic Civil Death (`Acte de décès`)

## Historical and Administrative Context

- **France:** Civil death registration began on 20 September 1792. The French Republican calendar (*an I–XIV*) was used through 10 nivôse an XIV (31 December 1805), followed by the Gregorian calendar from 1 January 1806 (`radici date`). Under Article 78 of the *Code civil* (1804), deaths were declared by two adult male witnesses—ideally the closest relatives or neighbors—who also served as declarants.
- **Piedmont (annexed French *départements*, 1802–1814):** French *état civil* ran from **1802–1803 (an XI)** using the Republican calendar until 31 December 1805 and the Gregorian calendar from 1 January 1806 until the **1814 Restoration**, when vital recording returned to Catholic parish registers.
- **Military and hospital deaths:** Deaths of conscripts in Napoleonic armies or patients in civil/military hospitals were transmitted to the home commune and transcribed verbatim into the death register (*transcription d'acte de décès*), often months or years after the death.

## Typical Formula (Orientation Only—Never Invent)

- **Opening:**
  > *L'an [year], ce jourd'hui [day] de [month] à [hour] heures […], par devant nous maire [ou adjoint] faisant fonction d'officier de l'état civil de la commune de [commune], département du [département], ont comparu [declarant 1, age, occupation, residence, relationship: fils, frère, époux, voisin, fossoyeur] et [declarant 2, age, occupation, residence, relationship]…*
- **Declaration of death:**
  > *…lesquels nous ont déclaré que le [death date] à [hour] heures [du matin / du soir] [hier / avant-hier], est décédé(e) en sa demeure [ou à l'hospice civil / maison n° …] [deceased: full name, occupation], âgé(e) de [years/months/days], né(e) à [birthplace], domicilié(e) en cette commune, fils/fille de [father, feu/vivant] et de [mother, maiden name, feue/vivante], [célibataire / époux(se) de … / veuf(ve) de …].*
- **Closing:**
  > *Et les déclarants ont signé avec nous le présent acte après que lecture leur en a été faite [, ou ont déclaré ne savoir écrire / signer].*

## Fields to Extract

| Schema field | What to read |
| --- | --- |
| `event_type` | `"death"` |
| `record_date` / `record_time` | Registration date (ISO `YYYY-MM-DD`, converted if Republican) and hour |
| `event_date` / `event_time` | Stated death date (ISO `YYYY-MM-DD`; resolve *hier* / *avant-hier* relative to `record_date`) and hour |
| `event_place` | Commune, hamlet, house, or hospital where death occurred |
| `surname` / `given_name` | Deceased's surname (maiden surname for married/widowed women) and given name(s) as written |
| `given_name_normalized` | Localized given name when translating |
| `sex` | `"M"`, `"F"`, or `"U"` |
| `age` | Exact stated age as written (e.g., `"68 ans"`, `"environ 70 ans"`, `"4 mois"`, `"quelques heures"`) |
| `origin` | Stated birthplace (*né à …*, *natif de …*) |
| `residence` | Domicile (*domicilié en cette commune / sur ce territoire*) |
| `father` / `mother` | Parents' names with `feu`/`feue` (deceased) or `inconnu` preserved |
| `spouse` | Marital status and spouse's full name (`époux de …`, `veuve de …`, `célibataire`) |
| `informant` / `witnesses` | Both declarants with ages, occupations, residences, and stated kinship |
| `notes` | Stillbirth (*enfant présenté sans vie*), military/hospital transcription date, or marginal notes |

## Common Abbreviations and Expansions

- `feu` / `feue` / `déf.` = deceased
- `Ve` / `Vve` = *Veuve* (widow); `vf` = *veuf* (widower)
- `Sr` / `Dme` / `Dlle` = *Sieur* / *Dame* / *Demoiselle*
- `cne` / `dépt` / `fbg` = *commune* / *département* / *faubourg*
- `ct` = *courant* (current month); `dte` / `dit` = alias
- `7bre`, `8bre`, `9bre`, `Xbre` = *septembre*, *octobre*, *novembre*, *décembre*
- `N. N.` = unknown name (foundling or unidentified body)

## Reading Traps

- **Secondary information from non-relatives:** When deaths are declared by neighbors (*voisins*), hospital administrators, or municipal clerks, parents' names—especially the mother's maiden name—and the deceased's age or birthplace are often approximate or wrong (*environ soixante ans*, *père et mère inconnus*). Transcribe verbatim and treat as secondary information.
- **Women's maiden vs. married surname:** Margins sometimes index a deceased woman under her husband's surname (*Veuve Rossi*) while the body gives her maiden surname (*Marie Bianchi veuve de Joseph Rossi*). Extract her maiden surname in `surname` and note the margin wording.
- **Stillbirths (*enfant présenté sans vie*):** Under the imperial decree of 4 July 1806, stillborn infants were entered in the death register without stating whether the child lived (*sans qu'il en résulte aucun préjugé sur la question de savoir si l'enfant a eu vie ou non*). Transcribe faithfully.
- **Transcribed military deaths:** Soldiers' deaths from Spain, Germany, Russia, or military hospitals may appear in the register years after the actual death; keep `event_date` (actual death) strictly separate from `record_date` (transcription date in the home commune), and verify whether the original certificate used the Republican calendar.
- **Confusable letters and Frenchified names:** Watch for `u`/`n`/`m`, `e`/`c`, `r`/`v`, `f`/long-`ſ`, medial `j` for `i`, Frenchified given names vs. Italian autograph signatures, and `Surname Given` inversions.
