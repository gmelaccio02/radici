from __future__ import annotations

import json
from pathlib import Path

from radici.cli import main
from radici.transcribe.eval import evaluate_register, levenshtein, normalize_text


def _write_page(folder: Path, image: int, blocks: list[dict]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "radici/transcription/1",
        "image": image,
        "pages": [{"side": "single", "kind": "records", "blocks": blocks}],
    }
    (folder / f"p{image:03d}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def test_levenshtein_and_normalization() -> None:
    assert levenshtein("rossi", "rossi") == 0
    assert levenshtein("rossi", "russo") == 2
    assert normalize_text("l\u2019anno   1811\n") == "l'anno 1811"


def test_eval_cer_fields_records_and_uncertainty(tmp_path: Path, capsys) -> None:
    reg = tmp_path / "reg"
    reg.mkdir(parents=True)
    (reg / "register.json").write_text(
        json.dumps({"schema": "radici/register/1", "title": "Eval Test", "pages": [{"n": 1}]}),
        encoding="utf-8",
    )
    gold_dir = reg / "gold"
    pred_dir = reg / "transcriptions"

    _write_page(gold_dir, 1, [
        {
            "kind": "record",
            "number": "1",
            "original": "L'anno 1811 nacque Giovanni Rossi",
            "translation": "In 1811 Giovanni Rossi was born",
            "fields": {"surname": "Rossi", "given_name": "Giovanni", "event_date": "1811-01-01"},
        },
        {
            "kind": "record",
            "number": "2",
            "original": "Atto mancante",
            "fields": {"surname": "Bianchi"},
        },
    ])
    _write_page(pred_dir, 1, [
        {
            "kind": "record",
            "number": "1",
            "original": "L\u2019anno 1811[?] nacque Giovanni Russo[?]",
            "translation": "In 1811 Giovanni Russo was born",
            "fields": {"surname": "Russo", "given_name": "Giovanni", "notes": "extra"},
        },
        {
            "kind": "record",
            "number": "3",
            "original": "Atto in piu",
            "fields": {"surname": "Moretti"},
        },
    ])

    report = evaluate_register(reg, gold_dir)
    assert report["records"] == {"matched": 1, "missing": 1, "extra": 1}
    assert report["cer"]["original"] > 0.0
    assert report["cer"]["translation"] > 0.0
    assert report["fields"]["given_name"]["accuracy"] == 1.0
    assert report["fields"]["surname"]["accuracy"] == 0.0
    assert report["fields"]["event_date"]["missing"] == 1
    assert report["fields"]["notes"]["extra"] == 1

    # Uncertainty: "1811[?]" was correct (marked_correct=1), "Russo[?]" was wrong (marked_wrong=1), no unmarked errors
    unc = report["uncertainty"]
    assert unc["marked_total"] == 2
    assert unc["marked_wrong"] == 1
    assert unc["marked_correct"] == 1
    assert unc["unmarked_errors"] == 0
    assert unc["precision"] == 0.5
    assert unc["recall"] == 1.0

    # CLI JSON and text output
    assert main(["transcribe", "eval", str(reg), "--gold", str(gold_dir), "--json"]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["records"]["matched"] == 1

    assert main(["transcribe", "eval", str(reg), "--gold", str(gold_dir)]) == 0
    out_text = capsys.readouterr().out
    assert "CER original:" in out_text and "Uncertainty [?]:" in out_text


def test_translation_not_scored_when_gold_has_none(tmp_path) -> None:
    import json
    import shutil
    from pathlib import Path

    from radici.transcribe.eval import evaluate_register, render_eval_report

    example = Path(__file__).resolve().parents[1] / "examples" / "carignano-1811"
    register = tmp_path / "reg"
    shutil.copytree(example, register)
    gold = register / "gold_no_translation"
    gold.mkdir()
    for path in (register / "transcriptions").glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        for page in data["pages"]:
            for block in page["blocks"]:
                block.pop("translation", None)
        (gold / path.name).write_text(json.dumps(data), encoding="utf-8")
    report = evaluate_register(register, gold)
    assert report["cer"]["translation_ref_chars"] == 0
    assert report["cer"]["original_edits"] == 0
    assert "not scored" in render_eval_report(report)
