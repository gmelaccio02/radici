"""Reconcile two independent transcription readings without hiding conflicts."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from .io import iter_transcriptions


def _normal(value: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def _mark(value: object) -> object:
    return f"{value}[?]" if isinstance(value, str) and not value.endswith("[?]") else value


def reconcile(register_dir: str | Path, reading_a: str, reading_b: str, output: str) -> dict:
    """Write reconciled copies and machine/readable disagreement reports."""
    root = Path(register_dir)
    a = dict(iter_transcriptions(root, reading_a))
    b = dict(iter_transcriptions(root, reading_b))
    target = root / output
    target.mkdir(parents=True, exist_ok=True)
    disagreements: list[dict] = []
    metrics: dict[str, Counter] = defaultdict(Counter)
    for image in sorted(set(a) | set(b)):
        if image not in a or image not in b:
            disagreements.append({"image": image, "path": "image", "a": image in a, "b": image in b})
            source = a.get(image, b.get(image))
            (target / f"p{image:03d}.json").write_text(json.dumps(source, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            continue
        result = deepcopy(a[image])
        records_a = list(_record_blocks(result))
        records_b = list(_record_blocks(b[image]))
        for index in range(max(len(records_a), len(records_b))):
            if index >= len(records_b):
                disagreements.append({"image": image, "path": f"records[{index}]", "a": "present", "b": "missing in B"})
                continue
            if index >= len(records_a):
                disagreements.append({"image": image, "path": f"records[{index}]", "a": "missing in A", "b": "present"})
                continue
            block_a = records_a[index]
            block_b = records_b[index]
            for key in ("number", "margin", "original", "translation"):
                if key in block_a or key in block_b:
                    _compare(image, f"records[{index}].{key}", block_a, block_b, key, disagreements, metrics)
            for key in sorted(set(block_a.get("fields", {})) | set(block_b.get("fields", {}))):
                _compare(image, f"records[{index}].fields.{key}", block_a.setdefault("fields", {}), block_b.get("fields", {}), key, disagreements, metrics)
        (target / f"p{image:03d}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    agreement = {field: {"agree": counts["agree"], "total": counts["total"], "rate": counts["agree"] / counts["total"] if counts["total"] else 1.0} for field, counts in sorted(metrics.items())}
    report = {"reading_a": reading_a, "reading_b": reading_b, "disagreements": disagreements, "agreement_by_field": agreement}
    (target / "reconcile_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Reconciliation report", "", f"Disagreements: {len(disagreements)}", "", "## Agreement by field"]
    lines += [f"- `{field}`: {data['agree']}/{data['total']} ({data['rate']:.0%})" for field, data in agreement.items()]
    lines += ["", "## Disagreements"] + [f"- image {item['image']} `{item['path']}`: A={item['a']!r}; B={item['b']!r}" for item in disagreements]
    (target / "reconcile_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def _record_blocks(transcription: dict):
    return [block for page in transcription.get("pages", []) for block in page.get("blocks", []) if block.get("kind") == "record"]


def _compare(image: int, path: str, a: dict, b: dict, key: str, disagreements: list[dict], metrics: dict[str, Counter]) -> None:
    left, right = a.get(key), b.get(key)
    metric = path.rsplit(".", 1)[-1]
    metrics[metric]["total"] += 1
    if _normal(left) == _normal(right):
        metrics[metric]["agree"] += 1
        return
    a[key] = _mark(left)
    disagreements.append({"image": image, "path": path, "a": left, "b": right})
