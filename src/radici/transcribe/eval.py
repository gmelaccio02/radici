"""Evaluate agent transcriptions against human-verified gold transcriptions."""
from __future__ import annotations

import difflib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .io import iter_transcriptions

_APOSTROPHE_RE = re.compile(r"[\u2018\u2019\u02bc\u2032`]")
_WHITESPACE_RE = re.compile(r"\s+")
_UNCERTAIN_MARKER = "[?]"


def normalize_text(text: str) -> str:
    """Normalize typographic apostrophes and collapse whitespace."""
    cleaned = _APOSTROPHE_RE.sub("'", text)
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def strip_doubt(text: str) -> str:
    """Remove the ``[?]`` doubt marker: accuracy scores the reading, calibration scores the doubt."""
    return normalize_text(text.replace(_UNCERTAIN_MARKER, ""))


def normalize_field(value: object) -> str:
    """Normalize a structured field value for exact comparison (doubt markers ignored)."""
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(strip_doubt(str(item)).casefold() for item in value)
    return strip_doubt(str(value)).casefold()


def levenshtein(source: str, target: str) -> int:
    """Compute Levenshtein edit distance using two rows in pure Python."""
    if source == target:
        return 0
    if len(source) < len(target):
        source, target = target, source
    if not target:
        return len(source)
    prev = list(range(len(target) + 1))
    for i, sc in enumerate(source, 1):
        curr = [i] + [0] * len(target)
        for j, tc in enumerate(target, 1):
            cost = 0 if sc == tc else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]


def _load_gold(register_dir: Path, gold_dir: str | Path) -> dict[int, dict]:
    candidate = Path(gold_dir)
    if candidate.is_dir():
        result: dict[int, dict] = {}
        for path in sorted(candidate.glob("p*.json")):
            stem = path.stem[1:]
            if stem.isdigit():
                result[int(stem)] = json.loads(path.read_text(encoding="utf-8"))
        return result
    return dict(iter_transcriptions(register_dir, str(gold_dir)))


def _record_blocks(transcription: dict) -> list[dict]:
    return [
        block
        for page in transcription.get("pages", [])
        for block in page.get("blocks", [])
        if block.get("kind") == "record"
    ]


def _match_records(gold_blocks: list[dict], pred_blocks: list[dict]) -> tuple[list[tuple[dict, dict]], int, int]:
    """Pair gold and predicted record blocks by record number, or position if unnumbered."""
    matched: list[tuple[dict, dict]] = []
    used_pred: set[int] = set()
    missing = 0
    unnumbered_gold: list[dict] = []

    pred_by_num: dict[str, list[int]] = defaultdict(list)
    for idx, block in enumerate(pred_blocks):
        num = str(block.get("number", "")).strip()
        if num:
            pred_by_num[num].append(idx)

    for g_block in gold_blocks:
        num = str(g_block.get("number", "")).strip()
        if num:
            if pred_by_num.get(num):
                p_idx = pred_by_num[num].pop(0)
                used_pred.add(p_idx)
                matched.append((g_block, pred_blocks[p_idx]))
            else:
                missing += 1
        else:
            unnumbered_gold.append(g_block)

    unnumbered_pred = [
        block for idx, block in enumerate(pred_blocks)
        if idx not in used_pred and not str(block.get("number", "")).strip()
    ]
    pair_count = min(len(unnumbered_gold), len(unnumbered_pred))
    for i in range(pair_count):
        matched.append((unnumbered_gold[i], unnumbered_pred[i]))

    missing += len(unnumbered_gold) - pair_count
    extra = (len(pred_blocks) - len(used_pred)) - pair_count
    return matched, missing, extra


def _tokenize_pred(text: str) -> tuple[list[str], list[bool]]:
    words: list[str] = []
    marked: list[bool] = []
    for token in normalize_text(text).split():
        is_marked = _UNCERTAIN_MARKER in token
        clean = token.replace(_UNCERTAIN_MARKER, "")
        words.append(clean.casefold())
        marked.append(is_marked)
    return words, marked


def _tokenize_gold(text: str) -> list[str]:
    return [token.replace(_UNCERTAIN_MARKER, "").casefold() for token in normalize_text(text).split()]


def evaluate_register(
    register_dir: str | Path,
    gold_dir: str | Path,
    sub: str = "transcriptions",
) -> dict:
    """Compare predicted transcriptions against gold references."""
    root = Path(register_dir)
    pred = dict(iter_transcriptions(root, sub))
    gold = _load_gold(root, gold_dir)

    records_matched = 0
    records_missing = 0
    records_extra = 0

    orig_edits = 0
    orig_ref_chars = 0
    trans_edits = 0
    trans_ref_chars = 0

    field_stats: dict[str, Counter] = defaultdict(Counter)

    marked_wrong = 0
    marked_correct = 0
    unmarked_errors = 0

    for image in sorted(set(gold) | set(pred)):
        g_blocks = _record_blocks(gold[image]) if image in gold else []
        p_blocks = _record_blocks(pred[image]) if image in pred else []
        pairs, missing, extra = _match_records(g_blocks, p_blocks)
        records_matched += len(pairs)
        records_missing += missing
        records_extra += extra

        for g_block, p_block in pairs:
            g_orig = strip_doubt(str(g_block.get("original", "")))
            p_orig = strip_doubt(str(p_block.get("original", "")))
            orig_edits += levenshtein(g_orig, p_orig)
            orig_ref_chars += len(g_orig)

            # a gold file may verify only the original text: then the translation is not scored
            if "translation" in g_block:
                g_trans = strip_doubt(str(g_block.get("translation", "")))
                p_trans = strip_doubt(str(p_block.get("translation", "")))
                trans_edits += levenshtein(g_trans, p_trans)
                trans_ref_chars += len(g_trans)

            g_fields = g_block.get("fields") or {}
            p_fields = p_block.get("fields") or {}
            for key in sorted(set(g_fields) | set(p_fields)):
                stats = field_stats[key]
                stats["total"] += 1
                in_g = key in g_fields
                in_p = key in p_fields
                if in_g and not in_p:
                    stats["missing"] += 1
                elif in_p and not in_g:
                    stats["extra"] += 1
                elif normalize_field(g_fields[key]) == normalize_field(p_fields[key]):
                    stats["exact"] += 1

            g_words = _tokenize_gold(str(g_block.get("original", "")))
            p_words, p_marked = _tokenize_pred(str(p_block.get("original", "")))
            matcher = difflib.SequenceMatcher(None, g_words, p_words)
            for tag, i1, i2, j1, j2 in matcher.get_opcodes():
                if tag == "equal":
                    for j in range(j1, j2):
                        if p_marked[j]:
                            marked_correct += 1
                elif tag in ("replace", "insert"):
                    for j in range(j1, j2):
                        if p_marked[j]:
                            marked_wrong += 1
                        else:
                            unmarked_errors += 1
                elif tag == "delete":
                    unmarked_errors += i2 - i1

    def _cer(edits: int, ref_chars: int) -> float:
        if ref_chars == 0:
            return 0.0 if edits == 0 else 1.0
        return edits / ref_chars

    fields_report = {
        key: {
            "exact": counts["exact"],
            "total": counts["total"],
            "missing": counts["missing"],
            "extra": counts["extra"],
            "accuracy": counts["exact"] / counts["total"] if counts["total"] else 1.0,
        }
        for key, counts in sorted(field_stats.items())
    }

    marked_total = marked_wrong + marked_correct
    total_word_errors = marked_wrong + unmarked_errors
    uncertainty = {
        "marked_total": marked_total,
        "marked_wrong": marked_wrong,
        "marked_correct": marked_correct,
        "unmarked_errors": unmarked_errors,
        "precision": marked_wrong / marked_total if marked_total else None,
        "recall": marked_wrong / total_word_errors if total_word_errors else 1.0,
    }

    return {
        "register": str(root),
        "dir": sub,
        "gold": str(gold_dir),
        "records": {
            "matched": records_matched,
            "missing": records_missing,
            "extra": records_extra,
        },
        "cer": {
            "original": _cer(orig_edits, orig_ref_chars),
            "original_edits": orig_edits,
            "original_ref_chars": orig_ref_chars,
            "translation": _cer(trans_edits, trans_ref_chars),
            "translation_edits": trans_edits,
            "translation_ref_chars": trans_ref_chars,
        },
        "fields": fields_report,
        "uncertainty": uncertainty,
    }


def render_eval_report(report: dict) -> str:
    """Format an evaluation report as readable plain text."""
    rec = report["records"]
    cer = report["cer"]
    unc = report["uncertainty"]
    lines = [
        f"Eval: {report['dir']} vs gold ({report['gold']})",
        f"Records: matched={rec['matched']}, missing={rec['missing']}, extra={rec['extra']}",
        f"CER original: {cer['original']:.2%} ({cer['original_edits']}/{cer['original_ref_chars']})",
    ]
    if cer["translation_ref_chars"]:
        lines.append(f"CER translation: {cer['translation']:.2%} ({cer['translation_edits']}/{cer['translation_ref_chars']})")
    else:
        lines.append("CER translation: not scored (gold has no translations)")
    if report["fields"]:
        lines.append("Fields:")
        for key, data in report["fields"].items():
            lines.append(
                f"  - {key}: {data['exact']}/{data['total']} ({data['accuracy']:.0%})"
                f" [missing={data['missing']}, extra={data['extra']}]"
            )
    prec = f"{unc['precision']:.0%}" if unc["precision"] is not None else "n/a"
    lines.append(
        f"Uncertainty [?]: marked={unc['marked_total']} (wrong={unc['marked_wrong']}, "
        f"correct={unc['marked_correct']}), unmarked_errors={unc['unmarked_errors']}, "
        f"precision={prec}, recall={unc['recall']:.0%}"
    )
    lines.append(
        "  (precision = share of [?] marks that were real errors; recall = share of real errors that carried [?]."
        " Low precision with high recall means a cautious reader: it doubts correct words but flags its mistakes.)"
    )
    return "\n".join(lines)
