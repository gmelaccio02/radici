---
{"name":"parish-latin-catholic","required_fields":["event_type","event_date","surname","given_name"],"original_lang":"la","event_type":"other","notes":"Latin Catholic parish registers (Liber Baptizatorum, Liber Matrimoniorum, Liber Mortuorum, 16th-20th century): set fields.event_type per record to baptism, marriage or burial. Preserve Latin abbreviations (bapt., fil. leg., q.m./quondam, obst., patr., coniug., sep., eiusd.) in original; watch for Latinized names (Ioannes Baptista, Aloysius, Jacobus) and declension endings."}
---

# Latin Catholic Parish Registers (`Baptismi`, `Matrimonia`, `Sepulturae`)

## Historical and Administrative Context

- **Canonical mandate:** The Council of Trent (*Tametsi*, 1563) mandated Catholic parish registers of baptisms (*Liber Baptizatorum*) and marriages (*Liber Matrimoniorum*); the *Rituale Romanum* (1614) standardized burials (*Liber Mortuorum / Defunctorum*), confirmations (*Liber Confirmatorum*), and parish censuses (*Status Animarum*).
- **Piedmont and Italy:** Parish registers in Latin are the primary vital record across the Italian states prior to Napoleonic civil registration (1802–1803 in Piedmont; 1806 in Kingdom of Italy; 1809 in Kingdom of Naples), and **returned as the sole civilly recognized vital register during the 1814 Restoration** in Piedmont/Kingdom of Sardinia (with royal duplicates kept by tribunals from 1838), Lombardy-Veneto, the Papal States, and much of central Italy until unified Italian civil registration began on **1 January 1866** (1871 in Veneto/Rome).
- **Wider Europe:** Used across France (pre-16th/17th c. in many dioceses), Austria, Bavaria, Rhineland, Poland, Bohemia, Hungary, Slovenia, Croatia, Ireland, and Belgium (often alongside vernacular Italian/German/Polish margins).

## Typical Formulae (Orientation Only—Never Invent)

### 1. Baptism (`Liber Baptizatorum`)
- **Opening:**
  > *Anno Domini [year], die [day] mensis [month]. Ego [priest, Parochus / Vicarius / Curatus] baptizavi infantem [herì / hodie / die …] natum/natam ex [father, filio quondam …] et [mother, maiden surname] coniugibus [huius paroeciae / de loco …], cui impositum est nomen [given name(s)].*
- **Closing:**
  > *Patrini fuerunt [godfather] et [godmother] [de hac paroecia]. In quorum fidem [priest's signature].*
- **Emergency midwife baptism:** *baptizatus domi ab obstetrice ob periculum mortis, deinde caeremoniae suppletae in ecclesia…*

### 2. Marriage (`Liber Matrimoniorum`)
- **Opening:**
  > *Anno Domini [year], die [day] mensis [month]. Praemissis tribus denuntiationibus [banns] inter Missarum solemnia [vel obtenta dispensatione super …], nulloque detecto canonico impedimento, ego [priest] interrogavi [groom, filium …] et [bride, filiam …], eorumque mutuo consensu habito, per verba de praesenti matrimonio coniunxi…*
- **Closing:**
  > *…praesentibus testibus [witness 1] et [witness 2] [notis].*
- Watch for **consanguinity/affinity dispensations** (*dispensatio super impedimento consanguinitatis in 3° / 4° gradu*)—these prove shared great-grandparents or grandparents!

### 3. Burial / Death (`Liber Mortuorum`)
- **Opening:**
  > *Anno Domini [year], die [day] mensis [month]. [Deceased, filius/filia / uxor / vidua …], aetatis suae annorum [age] circiter, sacramentis [Poenitentiae, Eucharistiae et Extremae Unctionis] munitus/munita [vel improvisa morte praeventus], in communione S. Matris Ecclesiae animam Deo reddidit…*
- **Closing:**
  > *…cuius corpus die [burial day] sepultum est in coemeterio [vel in ecclesia] huius paroeciae.*

## Fields to Extract

Set `fields.event_type` to `"baptism"`, `"marriage"`, or `"burial"` for each record:

| Schema field | What to read |
| --- | --- |
| `event_type` | `"baptism"`, `"marriage"`, or `"burial"` |
| `event_date` | Sacrament/burial date (ISO `YYYY-MM-DD`); record separate birth or death date in `notes` (and `birth_date` / `death_date` if desired) |
| `event_place` | Parish (*paroecia*), hamlet (*locus*, *cantonus*, *frazione*), and diocese if stated |
| `surname` / `given_name` | Exact Latinized/vernacular spelling as written; put vernacular equivalent in `given_name_normalized` |
| `sex` | `"M"`, `"F"`, or `"U"` (from Latin gender endings: `natum`/`natam`, `filius`/`filia`, `sepultus`/`sepulta`) |
| `father` / `mother` | Parents' names (note `quondam` / `q.m.` = deceased; note paternal grandfather when written as `filius q.m. …`) |
| `spouse` | Spouse on marriages and on burials (`uxor`, `maritus`, `vidua`, `viduus`) |
| `age` | Stated age on burials (`annorum …`, `mensium …`, `dierum …`, `circiter` = about) |
| `witnesses` | Godparents (*patrini* / *levantes*) on baptisms; witnesses (*testes*) on marriages |
| `notes` | Birth/death date distinct from sacrament date, midwife (*obstetrix*), legitimacy (*legitimus* / *illegitimus* / *spurius* / *expositus*), dispensations, sacraments received, burial site, marginal notes |

## Common Latin Abbreviations and Expansions

- `bapt.` = *baptizatus/a* / *baptizavi*
- `fil. leg.` / `f. l.` = *filius/filia legitimus/a* (legitimate child)
- `q.m.` / `q.d.` / `qd.` / `quond.` = *quondam* (formerly / deceased—almost always precedes a deceased father's or husband's name)
- `obst.` = *obstetrix* (midwife)
- `patr.` = *patrini* / *patrinus* (godparents / godfather); `matr.` = *matrina* (godmother)
- `coniug.` / `iugal.` / `iug.` = *coniugum* / *iugalium* (married couple)
- `par.` / `paroch.` = *parochus* (parish priest) or *paroecia* (parish)
- `eiusd.` / `ejusd.` = *eiusdem* (of the same month/parish); `die ead.` = *die eadem* (on the same day); `ut s.` = *ut supra* (as above)
- `D.` / `Dom.` / `D.nus` / `D.na` = *Dominus* / *Domina* (title of respect); `Rev.` / `Adm. Rev.` = *Reverendus* / *Admodum Reverendus*
- `sep.` = *sepultus/a* (buried); `ob.` / `def.` = *obiit* / *defunctus/a* (died / deceased)
- `matr. contrax.` = *matrimonium contraxerunt* (contracted marriage)
- `disp.` = *dispensatio*; `consang.` = *consanguinitas*; `aff.` = *affinitas*
- `SS.` / `S.M.E.` = *Sanctissimi* / *Sancta Mater Ecclesia*; `P.E.E.U.` = *Poenitentia, Eucharistia, Extrema Unctio* (Last Rites)
- `N. N.` = *nomen nescio* (unknown name)
- `7bris`, `8bris`, `9bris`, `10bris` / `Xbris` = *Septembris*, *Octobris*, *Novembris*, *Decembris*
- **Common abbreviated Latin given names:** `Io.` / `Jo.` / `Ioan.` = *Ioannes* (*Giovanni*); `Io. Bap.` / `Ioannes Baptista` / `Joannes Baptista` = *Giovanni Battista*; `Ios.` / `Jos.` = *Iosephus* (*Giuseppe*); `Fran.cus` = *Franciscus*; `Ant.us` = *Antonius*; `Dom.cus` = *Dominicus*; `Jac.us` = *Jacobus* (*Giacomo*); `Aloys.` = *Aloysius* (*Luigi*); `Cath.a` = *Catharina*; `Magd.` = *Magdalena*; `M.a` = *Maria*.

## Reading Traps

- **Latin case endings (declensions) on names and surnames:** A man named *Ioannes Baptista Rossi* appears in the genitive/ablative as *Ioannis Baptistae* / *Ioanne Baptista*, and Latinized surnames may take `-us`/`-i`/`-o` or feminine `-a`/`-ae` endings (*de Rossis*, *Biancha* for *Bianchi*, *Ferraria* for *Ferrari*). Transcribe the Latin text verbatim in `original`, and strip grammatical declensions carefully in `fields` only when clear.
- **Latinized vs. vernacular names:** `Aloysius` = *Luigi* (not *Aloisio*), `Jacobus` = *Giacomo* (never *Giacinto*), `Stephanus` = *Stefano*, `Aegidius` = *Egidio*, `Hieronymus` = *Girolamo*, `Blasius` = *Biagio*, `Laurentius` = *Lorenzo*.
- **Baptism/burial date vs. birth/death date:** `herì` = yesterday, `nudiustertius` = the day before yesterday, `pridie` = the day before. Never equate the burial date with the death date or the baptism date with the birth date without checking the text.
- **Surnames omitted in early entries:** In 16th–17th century books, a mother's maiden surname is frequently omitted (*Maria eius uxor*), or a child is identified by patronymic (*filius Ioannis q.m. Petri*). Do not supply an unstated maiden surname.
- **Paleographic traps:** 17th–18th century chancery/italic hands use long-`ſ`, ligatures (`ae`/`æ`, `st`, `ct`, `ss`), suspension strokes over abbreviated words (`q̃` = *quondam*, `p̃` = *prae*/*per*, `m̄` = *mm*/*men*), and `I`/`J` or `U`/`V` interchange (`Ioannes`/`Joannes`, `uiua`/`viva`).
