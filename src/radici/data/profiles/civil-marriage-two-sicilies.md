---
{"name":"civil-marriage-two-sicilies","required_fields":["event_type","record_date","surname","given_name","spouse","father","mother"],"original_lang":"it","event_type":"marriage","notes":"Kingdom of the Two Sicilies civil marriage act (Stato civile borbonico, 1809/1820-1865): the 'atto di solenne promessa di celebrare il matrimonio' before the civil officer, followed by the marginal or attached note of the church celebration by the parish priest. Extract act number, date and hour, both spouses with age, birthplace, domicile, occupation, parents (living or 'fu'), consents, banns dates, documents filed (processetto), the four witnesses, and the church celebration (date, parish, priest)."}
---

# Kingdom of the Two Sicilies Civil Marriage (`Atto di solenne promessa di matrimonio`, 1809–1865)

## Historical and Administrative Context

- **Napoleonic origin:** civil registration was introduced in the Kingdom of Naples in **1809** (Murat). After the Restoration the *Leggi civili* of **1819** (in force 1820) kept it for the mainland (*Dominii al di qua del Faro*); Sicily (*al di là del Faro*) followed from **1820**. It lasted until the Italian civil registration of **1866**.
- **Two steps, one marriage:** under the Bourbon laws the civil act is a **solemn promise** (*solenne promessa di celebrare il matrimonio*) made before the *Sindaco* as civil officer. The marriage itself is celebrated **in church** by the parish priest, usually within days; the priest's certificate is then sent back and recorded **in the margin** of the promise act (or on a facing page / annexed sheet). Both steps must be transcribed separately.
- **Supporting papers:** the *processetto matrimoniale* (birth extracts, parents' death extracts, banns notices, consents) is kept in separate *Allegati / Processetti* registers on Portale Antenati: cite the documents listed, they point to the next records to search.
- **Banns:** *notificazioni / pubblicazioni* were posted on two Sundays before the promise; their dates are often quoted in the act.

## Typical Formula (Orientation Only—Never Invent)

1. Header: *Numero d'ordine …* and *Promessa di matrimonio*.
2. *L'anno milleottocento… il dì … del mese di … alle ore …, avanti di noi … Sindaco ed Uffiziale dello Stato Civile del Comune di …, Distretto di …, Provincia di …*
3. *sono comparsi nella Casa Comunale [groom], di anni …, nato in …, di professione …, domiciliato in …, figlio di [father] (vivente / fu) e di [mother] …*
4. *e [bride], di anni …, nata in …, domiciliata in …, figlia di [father] e di [mother] …*
5. *I quali ci han richiesto di ricevere la loro solenne promessa di celebrare avanti la Chiesa il matrimonio … e ci hanno presentato i documenti …* (list: birth extracts, parents' death extracts, consent of the grandfathers when parents are dead, notifications on dates …).
6. Consent of living parents present, or by notarial act.
7. Four witnesses (*testimoni*) with age, occupation, domicile; signatures or *illetterati*.
8. **Margin / annexed note:** *Il Parroco di [parish] … ci ha rimesso il certificato da cui risulta che il matrimonio è stato celebrato nel giorno …* (date of the church marriage, parish name, priest's name), sometimes with the act number of the parish record.

## Fields to Extract

| Schema field | What to read |
| --- | --- |
| `event_type` | `"marriage"` |
| `record_date` | Date of the civil promise (ISO `YYYY-MM-DD`) |
| `event_date` | Date of the **church celebration** from the marginal note (leave empty if the note is missing; never copy the promise date here) |
| `event_place` | *Comune*; the parish of the celebration in an extra field |
| `surname` / `given_name` | Groom (main subject) as written |
| `spouse` | Bride's full maiden name |
| `father` / `mother` | Groom's parents, with *fu* / *vivente* preserved |
| `spouse_father` / `spouse_mother` | Bride's parents (extra fields) |
| `ages` | Age of each spouse as stated (extra field; ages are often approximate) |
| `birthplaces` / `domiciles` | Birthplace and domicile of each spouse (extra fields) |
| `occupation` | Each spouse's occupation (*bracciale*, *massaro*, *filatrice*, *civile* …) (extra field) |
| `banns` | Dates of the two *notificazioni* (extra field) |
| `documents` | Documents presented (they lead to the *processetto*) (extra field) |
| `witnesses` | The four witnesses with age, occupation, domicile (extra field) |
| `church_celebration` | Date, parish, priest's name and any parish act number from the note (extra field) |
| `notes` | Previous marriages (*vedovo/a di …*), dispensations for consanguinity, absence of the church note |

## Common Abbreviations and Expansions

- `fu` = deceased; `vivente` = living; `ved.` = *vedovo/a*; `D.` / `Don` / `D.a` = title for clergy or gentry, not a given name
- `Sindaco ed Uff.le dello Stato Civile`; `Cancelliere` = clerk who signs
- `bracciale` / `bracciante` = day labourer; `massaro` = farm manager; `civile` / `galantuomo` = gentleman of means; `filatrice` = spinner; `contadino` = peasant
- `fede di nascita` / `estratto` = birth extract; `fede di morte` = death extract; `atto di notorietà` = sworn statement replacing a missing record
- Dates and ages are frequently written in words; *milleottocentoventi* etc.

## Reading Traps

- **Promise ≠ marriage:** the civil act is dated before the wedding. The church date comes only from the marginal note; if absent, say so in `notes`.
- **Two-page printed forms:** from the 1820s the acts are printed forms with handwritten insertions spread over two facing pages; keep the margin note of *this* act separate from neighbouring acts' notes.
- **"Fu" in tiny script:** a small *fu* or *del fu* before a parent's name means the parent had died: never drop it.
- **Ages inconsistent with birth extracts:** ages are often stated from memory; report as written.
- **Grandparents' consent:** when parents are dead, consents of grandparents (*avo/ava*) appear: they are valuable extra generations; extract them.
