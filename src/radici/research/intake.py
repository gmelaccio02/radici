"""Adaptive pre-search 'grill me' interview and deterministic research planner."""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from importlib.resources import files
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCHEMA = "radici/research/1"
_YEAR_RE = re.compile(r"\b(1[5-9]\d{2}|20[0-2]\d)\b")
_AVAILABILITY_RANK = {"high": 0, "medium": 1, "low": 2}
_MIGRATION_KEYWORDS = (
    "emigr",
    "immigr",
    "migrat",
    "ship",
    "nave",
    "port",
    "porto",
    "ellis",
    "cemla",
    "naturaliz",
    "passport",
    "passaport",
    "abroad",
    "estero",
)
_GENERIC_COUNTRY_NAMES = {
    "italy",
    "italia",
    "france",
    "francia",
    "spain",
    "spagna",
    "españa",
    "germany",
    "germania",
    "uk",
    "united kingdom",
    "ireland",
    "irlanda",
    "usa",
    "us",
    "united states",
    "stati uniti",
    "america",
    "argentina",
    "brazil",
    "brasil",
    "brasile",
    "uruguay",
    "chile",
    "cile",
    "peru",
    "perù",
    "ecuador",
    "mexico",
    "messico",
    "canada",
    "australia",
}


def _load_data_json(filename: str) -> dict[str, Any]:
    raw = files("radici.data").joinpath(filename).read_text(encoding="utf-8")
    return json.loads(raw)


def _intake_path(workspace_dir: str | Path) -> Path:
    return Path(workspace_dir) / "intake.json"


def empty_intake() -> dict[str, Any]:
    """Return a blank intake.json structure conforming to intake.schema.json."""
    return {
        "schema": SCHEMA,
        "status": "in-progress",
        "goal": "",
        "constraints": [],
        "answers": [],
        "known_facts": [],
        "documents_in_hand": [],
        "plan": {"approved": False, "steps": []},
    }


def load_intake(workspace_dir: str | Path) -> dict[str, Any]:
    """Load <dir>/intake.json or return a fresh structure if missing."""
    path = _intake_path(workspace_dir)
    if not path.is_file():
        return empty_intake()
    data = json.loads(path.read_text(encoding="utf-8"))
    base = empty_intake()
    base.update(data)
    if not isinstance(base.get("plan"), dict):
        base["plan"] = {"approved": False, "steps": []}
    return base


def validate_intake(data: dict[str, Any]) -> list[str]:
    """Validate an intake dictionary against intake.schema.json."""
    schema = _load_data_json("intake.schema.json")
    validator = Draft202012Validator(schema)
    return [err.message for err in sorted(validator.iter_errors(data), key=lambda e: list(e.path))]


def save_intake(workspace_dir: str | Path, data: dict[str, Any]) -> Path:
    """Validate and atomically write <dir>/intake.json."""
    errors = validate_intake(data)
    if errors:
        raise ValueError(f"Invalid intake data: {'; '.join(errors)}")
    root = Path(workspace_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = _intake_path(root)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def plan_status(workspace_dir: str | Path) -> str | None:
    """Return a warning message if the workspace intake plan is missing or not approved."""
    path = _intake_path(workspace_dir)
    if not path.is_file():
        return (
            f"WARNING: no intake plan found in {workspace_dir}. "
            f"Run 'radici research intake {workspace_dir} --plan' and '--approve' before searching."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return f"WARNING: unreadable intake.json in {workspace_dir}."
    plan = data.get("plan") or {}
    if not plan.get("approved"):
        return (
            f"WARNING: research plan in {path} is not approved yet. "
            f"Review and run 'radici research intake {workspace_dir} --approve'."
        )
    return None


def _load_workspace_context(workspace_dir: str | Path) -> dict[str, Any]:
    """Read optional research.json, hypotheses.json, and people.json if present."""
    root = Path(workspace_dir)
    ctx: dict[str, Any] = {"places": [], "years": "", "hypotheses": [], "living_people": False, "goal": ""}
    res_path = root / "research.json"
    if res_path.is_file():
        try:
            res = json.loads(res_path.read_text(encoding="utf-8"))
            scope = res.get("scope") or {}
            ctx["places"] = list(scope.get("places") or [])
            ctx["years"] = str(scope.get("years") or "")
            ctx["goal"] = str(res.get("question") or "")
        except (OSError, json.JSONDecodeError):
            pass
    hyp_path = root / "hypotheses.json"
    if hyp_path.is_file():
        try:
            hyp = json.loads(hyp_path.read_text(encoding="utf-8"))
            ctx["hypotheses"] = list(hyp.get("items") or [])
        except (OSError, json.JSONDecodeError):
            pass
    ppl_path = root / "people.json"
    if ppl_path.is_file():
        try:
            ppl = json.loads(ppl_path.read_text(encoding="utf-8"))
            items = ppl.get("items") or []
            ctx["living_people"] = any(bool(p.get("living", True)) for p in items)
            ctx["people_count"] = len(items)
        except (OSError, json.JSONDecodeError):
            pass
    return ctx


def _all_text_corpus(intake: dict[str, Any], ws_ctx: dict[str, Any]) -> str:
    parts: list[str] = [intake.get("goal", ""), ws_ctx.get("goal", ""), ws_ctx.get("years", "")]
    parts.extend(ws_ctx.get("places", []))
    for ans in intake.get("answers", []):
        parts.append(ans.get("answer", ""))
    for fact in intake.get("known_facts", []):
        parts.append(fact.get("statement", ""))
    for doc in intake.get("documents_in_hand", []):
        parts.append(doc.get("description", ""))
        parts.append(doc.get("place", ""))
        parts.append(doc.get("date", ""))
    return " ".join(p for p in parts if p)


def _extract_years(text: str) -> list[int]:
    return sorted({int(m.group(1)) for m in _YEAR_RE.finditer(text)})


def _detect_countries(text: str, guide: dict[str, Any]) -> list[str]:
    lowered = text.lower()
    found: list[str] = []
    for entry in guide.get("entries", []):
        country = entry["country"]
        aliases = entry.get("country_aliases", [])
        for alias in aliases:
            if re.search(rf"\b{re.escape(alias.lower())}\b", lowered):
                if country not in found:
                    found.append(country)
                break
    return found


def _has_exact_place(intake: dict[str, Any], ws_ctx: dict[str, Any]) -> bool:
    """Return True if at least one non-generic town/province/parish was provided."""
    answer_places = [a.get("answer", "") for a in intake.get("answers", []) if a.get("topic") == "places"]
    candidates: list[str] = []
    for raw in [*answer_places, *ws_ctx.get("places", [])]:
        for token in re.split(r"[,;/]|->|→", raw):
            cleaned = token.strip()
            if cleaned:
                candidates.append(cleaned)
    if not candidates:
        return False
    return any(c.lower() not in _GENERIC_COUNTRY_NAMES for c in candidates)


def _detect_signals(intake: dict[str, Any], ws_ctx: dict[str, Any], guide: dict[str, Any]) -> dict[str, Any]:
    corpus = _all_text_corpus(intake, ws_ctx)
    lowered = corpus.lower()
    years = _extract_years(corpus)
    countries = _detect_countries(corpus, guide)
    has_migration = len(countries) >= 2 or any(kw in lowered for kw in _MIGRATION_KEYWORDS)
    has_post_1925 = any(y > 1925 for y in years) or ws_ctx.get("living_people", False) or any(
        kw in lowered for kw in ("living", "vivent", "descendant", "discendent")
    )
    has_pre_civil = any(y < 1875 for y in years) or any(
        kw in lowered for kw in ("parish", "parrocch", "church", "chiesa", "baptism", "battesim")
    )
    return {
        "years": years,
        "countries": countries,
        "has_migration": has_migration,
        "has_post_1925": has_post_1925,
        "has_pre_civil": has_pre_civil,
        "has_exact_place": _has_exact_place(intake, ws_ctx),
    }


def _question_applies(q: dict[str, Any], signals: dict[str, Any]) -> bool:
    cond = q.get("conditions") or {}
    if cond.get("always"):
        return True
    if cond.get("requires_migration") and signals["has_migration"]:
        return True
    if "birth_after" in cond and (signals["has_post_1925"] or not signals["years"]):
        return True
    if cond.get("pre_civil_or_parish") and signals["has_pre_civil"]:
        return True
    return False


def next_question(workspace_dir: str | Path, intake: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Return the single best next question to ask, or None if interview is complete."""
    data = intake if intake is not None else load_intake(workspace_dir)
    ws_ctx = _load_workspace_context(workspace_dir)
    guide = _load_data_json("record_guide.json")
    bank = _load_data_json("intake_questions.json")

    if (data.get("plan") or {}).get("approved"):
        # the interview is over: re-open it only when a discovery changes the plan
        return None

    answered_topics = {a.get("topic") for a in data.get("answers", [])}
    skipped_places = any(
        a.get("topic") == "places" and a.get("answer") == "(skipped)"
        for a in data.get("answers", [])
    )
    if (data.get("goal") or ws_ctx.get("goal")):
        answered_topics.add("goal")
    if data.get("documents_in_hand"):
        answered_topics.add("documents_in_hand")

    signals = _detect_signals(data, ws_ctx, guide)
    # never ask what the workspace or the user already told us
    if ws_ctx.get("people_count") or any(f.get("person") for f in data.get("known_facts", [])):
        answered_topics.add("subject_names")
    if signals["years"]:
        answered_topics.add("approximate_dates")
    if signals["has_exact_place"]:
        answered_topics.add("places")
    if "places" in answered_topics and not signals["has_exact_place"] and not skipped_places:
        answered_topics.remove("places")

    # If goal is known and countries/dates are present without an exact locality, ask 'places' first.
    candidates: list[tuple[int, dict[str, Any]]] = []
    for q in bank.get("questions", []):
        topic = q["topic"]
        if topic in answered_topics:
            continue
        if not _question_applies(q, signals):
            continue
        prio = int(q.get("priority", 99))
        if topic == "places" and "goal" in answered_topics and not signals["has_exact_place"]:
            prio = 0
        if topic == "living_people" and signals["has_post_1925"]:
            prio = 2
        candidates.append((prio, q))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    chosen = dict(candidates[0][1])
    if chosen["topic"] == "places" and signals["countries"] and not signals["has_exact_place"]:
        chosen["gap_note"] = (
            f"Countries detected ({', '.join(signals['countries'])}), "
            "but exact town/province/parish of origin is still missing."
        )
    return chosen


def record_answer(intake: dict[str, Any], topic: str, answer_text: str, question_text: str = "") -> dict[str, Any]:
    """Store or update an answer for a given topic and sync goal if applicable."""
    cleaned = answer_text.strip()
    if not question_text:
        bank = _load_data_json("intake_questions.json")
        for q in bank.get("questions", []):
            if q["topic"] == topic:
                question_text = q["question"]
                break
    entry = {
        "topic": topic,
        "question": question_text or f"Question about {topic}",
        "answer": cleaned,
        "asked_at": date.today().isoformat(),
    }
    answers = [a for a in intake.get("answers", []) if a.get("topic") != topic]
    answers.append(entry)
    intake["answers"] = answers
    if topic == "goal" and cleaned and not intake.get("goal"):
        intake["goal"] = cleaned
    if topic == "time_budget" and cleaned:
        constraints = list(intake.get("constraints") or [])
        if cleaned not in constraints:
            constraints.append(cleaned)
            intake["constraints"] = constraints
    return intake


def _match_guide_entries(
    countries: list[str],
    years: list[int],
    guide: dict[str, Any],
    corpus: str = "",
) -> list[dict[str, Any]]:
    matched: list[dict[str, Any]] = []
    y_min = min(years) if years else None
    y_max = max(years) if years else None
    lowered = corpus.lower()
    north_central_it = any(
        k in lowered
        for k in ("piedmont", "piemonte", "carignano", "torino", "turin", "milano", "lombard", "veneto", "toscana", "tuscany", "roma", "lazio", "genova", "liguria")
    )
    south_it = any(
        k in lowered
        for k in ("sicil", "napoli", "naples", "calabria", "puglia", "campania", "basilicata", "abruzzo", "molise", "palermo", "bari")
    )

    for entry in guide.get("entries", []):
        if countries and entry["country"] not in countries:
            continue
        if entry["id"] == "it-restoration-two-sicilies" and north_central_it and not south_it:
            continue
        if entry["id"] == "it-restoration-parish" and south_it and not north_central_it:
            continue
        period = entry.get("period") or {}
        p_from = int(period.get("from", 0))
        p_to = int(period.get("to", 9999))
        if y_min is not None and y_max is not None:
            # Allow a small buffer around approximate dates (+/- 15 years)
            if p_to < (y_min - 15) or p_from > (y_max + 15):
                continue
        matched.append(entry)

    if not matched:
        matched.append(guide["fallback"])
    return matched


def _match_hypothesis(text: str, hypotheses: list[dict[str, Any]]) -> str | None:
    if not hypotheses:
        return None
    words = {w for w in re.findall(r"[a-zA-Z]{4,}", text.lower())}
    best_id: str | None = None
    best_overlap = 0
    for hyp in hypotheses:
        if hyp.get("status") == "rejected":
            continue
        h_words = {w for w in re.findall(r"[a-zA-Z]{4,}", str(hyp.get("statement", "")).lower())}
        overlap = len(words & h_words)
        if overlap > best_overlap:
            best_overlap = overlap
            best_id = hyp.get("id")
    if best_id:
        return best_id
    for hyp in hypotheses:
        if hyp.get("status") in ("open", "supported"):
            return hyp.get("id")
    return None


def _collect_places(intake: dict[str, Any], ws_ctx: dict[str, Any], countries: list[str]) -> list[str]:
    places: list[str] = []
    for a in intake.get("answers", []):
        if a.get("topic") == "places" and a.get("answer"):
            for part in re.split(r"[,;]|->|→", a["answer"]):
                cleaned = part.strip()
                if cleaned and cleaned not in places:
                    places.append(cleaned)
    for p in ws_ctx.get("places", []):
        if p and p not in places:
            places.append(p)
    if not places:
        places.extend(countries)
    return places


def build_plan(workspace_dir: str | Path, intake: dict[str, Any] | None = None) -> dict[str, Any]:
    """Deterministically build a prioritized, explainable research plan from intake + record_guide."""
    data = intake if intake is not None else load_intake(workspace_dir)
    ws_ctx = _load_workspace_context(workspace_dir)
    guide = _load_data_json("record_guide.json")
    signals = _detect_signals(data, ws_ctx, guide)
    years = signals["years"]
    countries = signals["countries"]
    places = _collect_places(data, ws_ctx, countries)
    hypotheses = ws_ctx.get("hypotheses", [])

    gaps: list[str] = []
    if not signals["has_exact_place"]:
        gaps.append("Missing exact town/province/parish: cannot narrow down the specific local archive (ask 'places').")
    if not years:
        gaps.append("Missing approximate years: cannot separate civil registration from parish periods (ask 'approximate_dates').")
    if not any(a.get("topic") == "subject_names" for a in data.get("answers", [])) and not data.get("known_facts"):
        gaps.append("Missing subject name and surname variants (ask 'subject_names').")

    privacy_warnings: list[str] = []
    if signals["has_post_1925"]:
        privacy_warnings.append(
            "Privacy notice: subject or period after 1925 may involve living persons; "
            "flag living=true in people.json and exclude from public exports."
        )

    steps: list[dict[str, Any]] = []
    step_num = 1

    # Always propose verifying existing unproved user/tree claims first.
    unverified_facts = [
        f for f in data.get("known_facts", []) if f.get("provenance") in ("user", "tree")
    ]
    if unverified_facts:
        fact_preview = "; ".join(f["statement"] for f in unverified_facts[:2])
        steps.append(
            {
                "id": f"T{step_num}",
                "priority": step_num,
                "lead": f"Verify existing user/tree claims first ({fact_preview})",
                "documents_needed": ["Original civil or parish records confirming stated facts"],
                "why": "Claims from family memory or online trees (provenance: user/tree) are clues, never proof, until verified against original records.",
                "where": ["Local civil registry / Portale Antenati / FamilySearch"],
                "years": f"{min(years)}-{max(years)}" if years else "unknown",
                "places": places or ["unspecified"],
                "status": "todo",
            }
        )
        if hypotheses:
            h_id = _match_hypothesis(fact_preview, hypotheses)
            if h_id:
                steps[-1]["hypothesis"] = h_id
        step_num += 1

    corpus = _all_text_corpus(data, ws_ctx)
    entries = _match_guide_entries(countries, years, guide, corpus)
    anchor_year = years[0] if years else None

    # Flatten candidate record types and sort deterministically:
    # 1) reveals parents + origin, 2) reveals parents or origin, 3) proximity to known event year, 4) online availability
    candidates: list[tuple[tuple[int, int, int, int], dict[str, Any], dict[str, Any]]] = []
    for entry in entries:
        period = entry.get("period") or {}
        p_from = int(period.get("from", 0))
        p_to = int(period.get("to", 9999))
        mid_year = (p_from + p_to) // 2
        dist = abs(anchor_year - mid_year) if anchor_year is not None else 0
        if anchor_year is not None and p_from <= anchor_year <= p_to:
            dist = 0
        avail = _AVAILABILITY_RANK.get(entry.get("online_availability", "low"), 2)
        for rec in entry.get("record_types", []):
            rev_p = bool(rec.get("reveals_parents"))
            rev_o = bool(rec.get("reveals_origin"))
            info_score = 0 if (rev_p and rev_o) else (1 if (rev_p or rev_o) else 2)
            # Boost marriage, conscription, and passenger/naturalization when migration is present
            kind = rec.get("kind", "")
            kind_boost = 0
            if signals["has_migration"] and kind in ("passenger_list", "naturalization", "civil_marriage", "military_conscription"):
                kind_boost = -1
                if kind in ("passenger_list", "naturalization") and info_score > 0:
                    info_score = 0
            score = (info_score, kind_boost, dist, avail)
            candidates.append((score, entry, rec))

    candidates.sort(key=lambda item: item[0])

    seen_labels: set[str] = set()
    for _, entry, rec in candidates:
        label = rec["label"]
        if label in seen_labels:
            continue
        seen_labels.add(label)
        p_from = entry["period"]["from"]
        p_to = entry["period"]["to"]
        if years:
            y_lo = max(p_from, min(years) - 5)
            y_hi = min(p_to, max(years) + 5)
            year_span = f"{y_lo}-{y_hi}" if y_lo <= y_hi else f"{p_from}-{p_to}"
        else:
            year_span = f"{p_from}-{p_to}"

        where_list = list(entry.get("repositories", []))
        for cmd in entry.get("radici_commands", []):
            where_list.append(f"Command: {cmd}")

        reveals_text = ", ".join(rec.get("reveals", []))
        why_text = f"Reveals: {reveals_text}. ({entry['period'].get('notes', '')} Confidence: {entry.get('confidence', 'general')}.)"
        step: dict[str, Any] = {
            "id": f"T{step_num}",
            "priority": step_num,
            "lead": f"Search {label} in {entry['country']}",
            "documents_needed": [label],
            "why": why_text.strip(),
            "where": where_list,
            "years": year_span,
            "places": [p for p in places if p] or [entry["country"]],
            "status": "todo",
        }
        h_id = _match_hypothesis(f"{label} {entry['country']} {reveals_text}", hypotheses)
        if h_id:
            step["hypothesis"] = h_id
        steps.append(step)
        step_num += 1
        if len(steps) >= 8:
            break

    data["plan"] = {
        "approved": bool((data.get("plan") or {}).get("approved", False)),
        "gaps": gaps,
        "privacy_warnings": privacy_warnings,
        "steps": steps,
    }
    return data


def _print_show(intake: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(intake, indent=2, ensure_ascii=False))
        return
    print(f"Intake status: {intake.get('status', 'in-progress')}")
    print(f"Goal: {intake.get('goal') or '(not set)'}")
    print(f"Answers ({len(intake.get('answers', []))}):")
    for ans in intake.get("answers", []):
        print(f"  - [{ans['topic']}] {ans['answer']}")
    print(f"Known facts ({len(intake.get('known_facts', []))}):")
    for fact in intake.get("known_facts", []):
        print(f"  - ({fact['provenance']}) {fact['statement']}")
    print(f"Documents in hand ({len(intake.get('documents_in_hand', []))}):")
    for doc in intake.get("documents_in_hand", []):
        print(f"  - [{doc['kind']}] {doc['description']}")
    plan = intake.get("plan") or {}
    print(f"Plan approved: {bool(plan.get('approved'))}")
    for gap in plan.get("gaps", []):
        print(f"  GAP: {gap}")
    for warn in plan.get("privacy_warnings", []):
        print(f"  PRIVACY: {warn}")
    for step in plan.get("steps", []):
        hyp = f" [{step['hypothesis']}]" if step.get("hypothesis") else ""
        print(f"  {step['id']} (P{step['priority']}){hyp}: {step['lead']} | years={step['years']} | where={'; '.join(step['where'])}")


def _interactive_session(workspace_dir: str | Path) -> int:
    intake = load_intake(workspace_dir)
    print("Starting adaptive research intake ('Enter' to skip, 'fine' to finish).")
    while True:
        q = next_question(workspace_dir, intake)
        if not q:
            print("All relevant intake questions have been answered.")
            break
        if q.get("gap_note"):
            print(f"\nNote: {q['gap_note']}")
        print(f"\n[{q['topic']}] {q['question']}")
        print(f"  Why it matters: {q['why']}")
        try:
            reply = input("> ").strip()
        except EOFError:
            break
        if reply.lower() in ("fine", "done", "quit", "exit"):
            break
        if not reply:
            # Mark skipped by recording empty answer so it isn't asked in a loop
            record_answer(intake, q["topic"], "(skipped)", q["question"])
            save_intake(workspace_dir, intake)
            continue
        record_answer(intake, q["topic"], reply, q["question"])
        save_intake(workspace_dir, intake)

    intake = build_plan(workspace_dir, intake)
    save_intake(workspace_dir, intake)
    print("\n--- Proposed Research Plan ---")
    _print_show(intake, as_json=False)
    return 0


def _cmd_intake(args: argparse.Namespace) -> int:
    ws_dir = args.dir
    intake = load_intake(ws_dir)
    mutated = False

    if args.goal:
        intake["goal"] = args.goal.strip()
        mutated = True

    if args.fact:
        intake["known_facts"].append({"statement": args.fact.strip(), "provenance": args.provenance})
        mutated = True

    if args.document:
        kind, desc = args.document
        intake["documents_in_hand"].append({"kind": kind.strip(), "description": desc.strip()})
        mutated = True

    if args.answer:
        topic, text = args.answer
        record_answer(intake, topic.strip(), text)
        mutated = True

    if mutated:
        save_intake(ws_dir, intake)

    if args.next:
        q = next_question(ws_dir, intake)
        if args.json:
            print(json.dumps(q, indent=2, ensure_ascii=False))
        elif q is None:
            print("No further questions; ready to run --plan.")
        else:
            if q.get("gap_note"):
                print(f"GAP: {q['gap_note']}")
            print(f"[{q['topic']}] {q['question']}")
            print(f"Why: {q['why']}")
        return 0

    if args.plan:
        intake = build_plan(ws_dir, intake)
        save_intake(ws_dir, intake)
        _print_show(intake, as_json=args.json)
        return 0

    if args.approve:
        if not (intake.get("plan") or {}).get("steps"):
            intake = build_plan(ws_dir, intake)
        intake["plan"]["approved"] = True
        intake["status"] = "complete"
        save_intake(ws_dir, intake)
        print(f"Approved research plan in {_intake_path(ws_dir)}")
        return 0

    if args.show:
        _print_show(intake, as_json=args.json)
        return 0

    if mutated:
        print(f"Updated {_intake_path(ws_dir)}")
        return 0

    return _interactive_session(ws_dir)


def register_research(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register ``radici research intake`` subcommand."""
    p = sub.add_parser("intake", help="run adaptive pre-search interview and build research plan")
    p.add_argument("dir", help="research workspace directory")
    p.add_argument("--next", action="store_true", help="print the next best question for what is missing")
    p.add_argument("--answer", nargs=2, metavar=("TOPIC", "TEXT"), help="record an answer for TOPIC")
    p.add_argument("--fact", help="add a known fact statement")
    p.add_argument("--provenance", default="user", choices=["user", "tree", "document"], help="provenance for --fact")
    p.add_argument("--document", nargs=2, metavar=("KIND", "DESCRIPTION"), help="record a document in hand")
    p.add_argument("--goal", help="set the research goal")
    p.add_argument("--plan", action="store_true", help="generate and save the prioritized research plan")
    p.add_argument("--approve", action="store_true", help="approve the generated research plan")
    p.add_argument("--show", action="store_true", help="display current intake state and plan")
    p.add_argument("--json", action="store_true", help="output JSON for --next, --plan, or --show")
    p.set_defaults(func=_cmd_intake)
