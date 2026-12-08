---
{"name":"civil-marriage-fr-napoleonic","required_fields":["event_type","record_date","event_date","surname","given_name","spouse"],"original_lang":"fr","event_type":"marriage","notes":"French Napoleonic civil marriage registration (1792-1814; in Piedmont 1802/1803-1814, Republican calendar through 1805, Gregorian 1806-1814): extract both spouses' birth dates/places, ages, occupations, residences, parents (living/deceased and consent), prior spouses, banns dates, marriage contract or child legitimations, four witnesses and signatures."}
---

# French Napoleonic Civil Marriage (`Acte de mariage`)

## Historical and Administrative Context

- **France:** Mandatory civil marriage before the municipal officer (*maire* / *officier de l'état civil*) began on 20 September 1792 under the *Code civil* (1804) rules requiring proof of identity, parental consent (or death acts of deceased parents/grandparents), two Sunday banns (*publications*), and four adult witnesses. French Republican dates apply through 10 nivôse an XIV (31 December 1805); Gregorian dates resume on 1 January 1806 (`radici date`).
- **Piedmont (annexed French *départements*, 1802–1814):** French *état civil* operated from **1802–1803 (an XI)** with the Republican calendar through 1805, and the Gregorian calendar from 1806 until the **1814 Restoration**, when the Kingdom of Sardinia restored exclusive jurisdiction to Catholic parish registers.
- **Genealogical value:** Napoleonic marriage acts are among the richest records in European genealogy because they routinely summarize enclosed supporting documents (*pièces annexées*): exact birth/baptism dates and communes of both spouses, death dates and places of deceased parents or former spouses, and legitimation of children born prior to marriage.

## Typical Formula (Orientation Only—Never Invent)

- **Opening:**
  > *L'an [year], ce jourd'hui [day] de [month] à [hour] heures […], par devant nous maire [ou adjoint] de la commune de [commune], département du [département], faisant fonction d'officier de l'état civil, ont comparu [groom: full name, occupation, age, exact birth date/place or baptism parish, residence], fils majeur/mineur de [groom's father, occupation, residence or feu/décédé on date] et de [groom's mother, maiden name, residence or feue/décédée] [ci-présents et consentants / consentant par acte authentique devant notaire…], d'une part;*
- **Bride:**
  > *et [bride: full maiden name, occupation, age, exact birth date/place, residence], fille majeure/mineure de [bride's father] et de [bride's mother] [veuve de … décédé le …], d'autre part.*
- **Banns, reading of Code civil, & declaration:**
  > *Lesquels nous ont requis de procéder à la célébration du mariage projeté entre eux, dont les publications ont été faites devant la principale porte de notre maison commune les dimanches [date 1] et [date 2]… Aucune opposition ne nous ayant été signifiée… après lecture faite des actes ci-dessus mentionnés et du chapitre VI du titre du Code civil intitulé Du Mariage… nous avons prononcé au nom de la loi que [groom] et [bride] sont unis par le mariage.*
- **Legitimation clause (when present):**
  > *Et à l'instant lesdits époux ont déclaré reconnaître et légitimer l'enfant né le [date] inscrit sous le nom de [child's name]…*
- **Closing:**
  > *De tout quoi nous avons dressé acte en présence des sieurs [4 witnesses: names, ages, occupations, residences, and stated kinship: frère, oncle, beau-frère, ami, voisin], lesquels après lecture faite ont signé avec nous [et les époux / déclarant ne savoir écrire].*

## Fields to Extract

| Schema field | What to read |
| --- | --- |
| `event_type` | `"marriage"` |
| `record_date` / `event_date` | Marriage celebration date (ISO `YYYY-MM-DD`, converted if Republican) |
| `event_place` | Commune and *département* |
| `surname` / `given_name` | Groom's surname and given name(s) as written (plus `given_name_normalized` if translating) |
| `spouse` | Bride's full maiden name as written |
| `father` / `mother` | Groom's parents (note living/deceased and death dates if cited) |
| `bride_father` / `bride_mother` | Bride's parents (extra fields allowed by schema) |
| `groom_birth` / `bride_birth` | Stated birth/baptism dates and places (extra fields) |
| `age` / `bride_age` | Stated ages of groom and bride |
| `origin` / `residence` | Birthplaces and domiciles of both spouses |
| `witnesses` | All four witnesses with ages, occupations, residences, and stated relationship |
| `notes` | Banns dates, former spouses (with death dates), parental consent acts, notary/marriage contract, legitimized children, literacy/signatures |

## Common Abbreviations and Expansions

- `feu` / `feue` / `déf.` = deceased (*défunt/e*)
- `Ve` / `Vve` = *Veuve* (widow); `vf` = *veuf* (widower)
- `maj.` / `min.` = *majeur(e)* / *mineur(e)* (legal majority for marriage was 25 for men, 21 for women under the 1804 *Code civil*)
- `Sr` / `Dme` / `Dlle` = *Sieur* / *Dame* / *Demoiselle*
- `cne` / `dépt` / `arrondt` = *commune* / *département* / *arrondissement*
- `dte` / `dit` = alias / family nickname
- `7bre`, `8bre`, `9bre`, `Xbre` = *septembre*, *octobre*, *novembre*, *décembre*

## Reading Traps

- **Multi-page acts:** Napoleonic marriage acts are long and frequently span two or three pages—use `continues_on_next` / `continues_from_previous` and never drop the witness list or legitimation clause on the continuation page.
- **Dates inside the body vs. marriage date:** A single marriage act can mention six or more dates (the celebration date, two banns dates, two birth dates, and several parents'/spouses' death dates). Distinguish them carefully and check whether older referenced dates (e.g., a parent's death in *an XI*) are still in the Republican calendar even inside an 1811 Gregorian marriage act.
- **Frenchified Italian names and inverted order:** Both spouses' and parents' given names are rendered in French in the body while signatures preserve Italian forms; check margins and signatures for surname/given-name inversions.
- **Stated relationship of witnesses:** Do not skip phrases like *frère de l'époux*, *oncle maternel*, *beau-frère*, or *voisin*—they establish FAN and family links.
- **Confusable letters:** `u`/`n`/`m`, `e`/`c`, `r`/`v`, `f`/long-`ſ`, medial `j` for `i`, `B`/`P`/`R`, `G`/`S`, `I`/`J`/`T`.
