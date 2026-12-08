---
{"name":"parish-baptism-es","required_fields":["event_type","event_date","surname","given_name","father","mother"],"original_lang":"es","event_type":"baptism","notes":"Spanish and Latin-American Catholic parish baptism registers (16th-20th century): preserve abbreviations (D., Dª, q.e.p.d., presb., h.l., h.n., p.d.) in the original; distinguish baptism date from birth date; record grandparents, godparents, legitimacy status, origin and marginal marriage/legitimation notes when visible."}
---

# Spanish and Latin-American Catholic Parish Baptism (`Partida de Bautismo`)

## Historical and Administrative Context

- **Spain:** Parish registers (*libros sacramentales*) were mandated by the Council of Trent (1563) and served as the primary vital record until the nationwide civil registry (*Registro Civil*) began on **1 January 1871**.
- **Hispanic America (Argentina, Uruguay, Peru, Chile, Colombia, Mexico, etc.):** Catholic parish books (*bautismos, matrimonios, defunciones*) are the primary vital source from the colonial period until civil registration was introduced regionally (e.g., Uruguay 1879, Buenos Aires city 1886, Argentine provinces late 1880s–1890s, Peru/Ecuador late 19th–early 20th century).
- **Migration value:** In late 19th- and early 20th-century River Plate and Andean parishes, baptisms of European immigrants' children frequently state the parents' nationality (*naturales de Italia / del Piamonte / de Génova*), sometimes even the exact Italian or Spanish province/village, and list compatriot godparents (crucial FAN clues).

## Typical Formula (Orientation Only—Never Invent)

- **Margin:** Entry number, child's given name(s) and surname(s), sometimes legitimacy (`h.l.` / `h.n.`) or later marginal notes (marriage, confirmation, legitimation by subsequent marriage).
- **Opening:**
  > *En [day] de [month] de [year], yo el infrascrito Cura Párroco [o Teniente Cura / Presbítero con licencia] de esta Iglesia Parroquial de [parish name], bauticé solemnemente [y puse óleo y crisma] a [child's given name(s)], que nació el día [birth day/month/year] [o de edad de … días/meses]…*
- **Parentage & grandparents:**
  > *…hijo/a legítimo/a [o natural] de [father, origin/nationality, residence] y de [mother, maiden surname, origin/nationality]; abuelos paternos [paternal grandparents], abuelos maternos [maternal grandparents].*
- **Godparents & closing:**
  > *Fueron padrinos [godfather] y [godmother], a quienes advertí el parentesco espiritual y obligaciones; y para que conste lo firmé. [Priest's signature].*

## Fields to Extract

| Schema field | What to read |
| --- | --- |
| `event_type` | `"baptism"` |
| `event_date` | Baptism date (ISO `YYYY-MM-DD`); if a separate birth date is stated, record it in `birth_date` (extra field) and `notes` |
| `record_date` | Same as baptism date unless inscribed later |
| `event_place` | Parish, town/city, and diocese/province if stated |
| `surname` | Child's surname(s) as written (note paternal + maternal surname convention) |
| `given_name` / `given_name_normalized` | Exact Spanish spelling / normalized form |
| `sex` | `"M"`, `"F"`, or `"U"` (from *hijo/hija*, *niño/niña*, *párvulo/párvula*) |
| `father` / `mother` | Full names as written; include stated origin/nationality in `origin` or `notes` |
| `witnesses` | Godparents (*padrinos*) and any baptismal witnesses |
| `notes` | Birth date (or age at baptism), legitimacy (`hijo legítimo`, `hijo natural`, `expósito`), grandparents (*abuelos paternos/maternos*), and any marginal annotations |

## Common Abbreviations and Expansions

- `D.` / `Dn.` = *Don*; `Dª` / `Dña.` = *Doña*
- `presb.` / `Pbro.` = *presbítero* (priest); `Cura pco.` / `C.P.` = *Cura párroco*; `Tte. Cura` = *Teniente Cura*
- `h.l.` = *hijo/a legítimo/a*; `h.n.` = *hijo/a natural* (parents unmarried at baptism); `p.d.` = *padres desconocidos* (unknown parents)
- `q.e.p.d.` / `Q.E.P.D.` / `dif.` = *que en paz descanse* / *difunto/a* (deceased)
- `nat.` = *natural de* (native of); `vec.` = *vecino/a de* (resident of); `dom.` = *domiciliado/a*
- `N.S.` / `Ntra. Sra.` = *Nuestra Señora*; `Sta.` / `Sto.` = *Santa* / *Santo*; `Igla.` = *Iglesia*; `Parr.` = *Parroquia*
- `f.` / `fol.` = *folio*; `vta.` / `v.` = *vuelta* (verso, back of leaf); `nro.` / `n°` = *número*
- `7bre`, `8bre`, `9bre`, `Xbre` / `10bre` = *septiembre*, *octobre*/*octubre*, *noviembre*, *diciembre*
- `Bta.` / `Baut.` = *Bautista*; `Fco.` = *Francisco*; `Antº` = *Antonio*; `Jph.` / `Josef` = *José*; `Mª` = *María*; `Manl.` = *Manuel*; `Jua.` = *Juana*

## Reading Traps

- **Baptism date vs. birth date:** Children—especially in rural or immigrant families—were sometimes baptized weeks, months, or even years after birth. Never copy the baptism date into `birth_date`; record both explicitly.
- **Double surnames and married women's names:** Spanish records routinely use two surnames (*paternal + maternal*), and mothers are recorded under their **maiden surname** (occasionally with *de [husband's surname]* in 19th-century Argentina/Uruguay). Do not strip the maternal surname or treat `de` as a nobiliary particle without evidence.
- **Phonetic Hispanicization of immigrant surnames:** Clerks wrote Italian, French, or German surnames phonetically (`v`↔`b`, `gn`→`ñ`, `gl`→`ll`, `z`/`s`/`c`, single consonants for Italian doubles, dropped or shifted final vowels). Transcribe exactly as written and note likely standard forms only in `uncertain` or `notes`.
- **Marginal legitimations and marriage notes:** Always check the margin! A later marginal note (*"Legitimado por subsiguiente matrimonio el…"* or *"Contrajo matrimonio con… en…"*) often reveals the parents' marriage date/parish or the child's adult spouse.
- **Confusable letters:** Spanish 18th–19th century cursive mixes `b`/`v`, `c`/`z`/`s`, `g`/`j`, `y`/`i`, `x`/`j` (*Xavier*, *Jph.*), `ll`/`tt`, and loops in `d`/`q`. Watch for *Josef* (archaic spelling of *José*) and *Bautista* standing alone for *Juan Bautista*.
