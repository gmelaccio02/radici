# Pre-Search Intake ("Grill Me") Guide

Before launching any archive search, browser lookup, or download, conduct a structured, adaptive intake interview and obtain explicit user approval on the resulting research plan.

## 1. Objective

The intake phase exists to:
- Clarify the exact research question, scope, and stopping criteria.
- Separate verified documents in hand (`provenance: document`) from family memory (`user`) and online tree clues (`tree`).
- Identify critical gaps (such as missing town/parish of origin or missing approximate years) before touching an archive.
- Produce a deterministic, prioritized, and explainable plan (`T1`, `T2`, ...) stored in `intake.json`.

## 2. Rules for the Agent

1. **Ask one question at a time.** Never dump a 10-question form on the user. Use `radici research intake DIR --next --json` to pick the highest-priority missing topic, and ask it in the user's own language.
2. **Adapt to each answer.** Record every response with `radici research intake DIR --answer TOPIC "..."` (and `--fact` / `--document` / `--goal` as needed). Re-run `--next` after each answer so migration, privacy (post-1925), or pre-civil parish questions trigger only when relevant.
3. **Never ask what you can deduce or check locally.** If the user already gave a GEDCOM, `research.json`, or a document, extract places, dates, and facts from them first.
4. **Summarize before planning.** Before generating the plan, give the user a short summary of what is known, what is unverified (`user`/`tree`), and which gaps remain.
5. **Propose the plan and require approval.** Run `radici research intake DIR --plan`, present the prioritized steps (`T1`, `T2`, ...), explain *why* each document is needed and *where* it is held, and ask the user to confirm. Only then run `radici research intake DIR --approve`.
6. **Never search blindly.** If `plan_status(dir)` warns that the plan is unapproved, complete and approve the intake first.
7. **Revise the plan when new evidence emerges.** Whenever a decisive discovery changes the locality, period, or hypothesis, update `intake.json` and re-run `--plan` before pivoting.

---

## 3. Short Interview Examples

### Example 1 — Emigrant to America (Rossi)

- **User:** "I want to find where my great-grandfather Carlo Rossi came from. He emigrated from Italy to Argentina around 1880."
- **Agent (`--goal` set; `--next` asks `places`):** "Do you know the exact town, province, or region in Italy where Carlo Rossi was born, or only 'Italy' so far?"
- **User:** "Only Italy, maybe Piedmont. His daughter Rosa Rossi was born in Buenos Aires in 1888."
- **Agent (`--answer places`, `--fact`, `--next` asks `subject_names`):** "Any known spelling variants, middle names, or his wife's maiden surname?"
- **User:** "Wife was Lucia Moretti."
- **Agent (summary + `--plan`):** Summarizes that Piedmont/Italy and ~1880 are known, exact *comune* is still a gap, and proposes:
  - `T1`: Check Buenos Aires marriage/birth acts (Registro Civil / Catholic parish) for Carlo Rossi & Lucia Moretti (often list Italian province/town and parents).
  - `T2`: Search Buenos Aires port arrival lists (CEMLA / AGN, ~1878–1885) and check FAN companions.
  - `T3`: Once the *comune* is narrowed, check Italian *liste di leva* (Archivio di Stato) and unified civil registers.
- **User:** "Looks good, proceed." -> Agent runs `--approve`.

### Example 2 — Napoleonic Era Ancestor in France / Piedmont

- **User:** "I am looking for the parents of Jean-Baptiste Moretti, married in Carignano (Piedmont) in 1811."
- **Agent (`--next` skips `emigration` and `living_people`, asks `documents_in_hand`):** "Do you already have the 1811 marriage act image or transcription?"
- **User:** "Yes, I have the 1811 Napoleonic civil marriage act from Portale Antenati."
- **Agent (`--document`, `--next` asks `already_searched`):** "Have you already checked the 1802–1814 Napoleonic death/birth indexes or pre-1802 Carignano parish registers?"
- **User:** "Not yet."
- **Agent (summary + `--plan`):** Proposes checking the 1811 marriage *allegati* / witness details, converting any French Republican calendar dates (`radici date`), and searching pre-1802 Catholic parish registers in Carignano (via BeWeB / Diocesan Archive). User approves.

### Example 3 — Tracing Descendants with Privacy Constraints

- **User:** "I need to trace the children of Giulia Bianchi, born in Milan in 1950."
- **Agent (detects post-1925 birth, `--next` triggers `living_people`):** "Because Giulia Bianchi was born in 1950, she and her children are likely living. What is your relationship to them, and are there privacy restrictions on storing or exporting their data?"
- **User:** "She is my aunt; please keep all living persons private and do not export them."
- **Agent (summary + `--plan`):** Adds a privacy warning (`living=true` in `people.json`, excluded from `export-gedcom` and public reports), proposes checking only authorized family/public civil extracts in Milan, and asks for approval before any lookup.

---

## 4. Working Agreement and Fallback Plan

Two questions settle how the research will run; ask them before `--plan` (topics `autonomy` and `prior_context`):

- **Autonomy:** "Should I ask you at every step, or proceed and update you at milestones?" Record the answer and respect it—still stop for decisions that change the plan or touch living people.
- **Prior context:** "Should I use only what you tell me here, or may I also use memory and earlier conversations?" Never import facts from other sessions without this consent; when allowed, cite them as `provenance: user`.

Every plan should also state a **fallback for each main step**: what to try if the primary path fails (e.g. index missing → browse act by act; civil register lost → parish register or tribunal copy; name search empty → browse-only collection; download blocked → browser viewer).
