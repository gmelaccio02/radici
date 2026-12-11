from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from radici import cli
from radici.ocr import commands as ocr
from radici.ocr.commands import OcrError, distance, find_name, normalize, parse_page_range, run_ocr

# invented names only
PAGES = {
    1: "ELENCO NOMINATIVO\nPag. 7\n",
    2: "Bertolazzi Anselmo di Pietro, cl. 1921\nBertoluzzo Ermenegildo fu Carlo\n",
    3: "Bért0lazzi\nGiovanni Battista, sold., distr. Asti\nVerdolini Anselmo\n",
}


def make_register(root: Path, n_pages: int = 4, with_json: bool = True) -> Path:
    (root / "images").mkdir(parents=True)
    pages = []
    for n in range(1, n_pages + 1):
        if n == 4:
            pages.append({"n": n})  # not downloaded
            continue
        (root / "images" / f"p{n:03d}.jpg").write_bytes(b"fake")
        pages.append({"n": n, "file": f"images/p{n:03d}.jpg"})
    if with_json:
        (root / "register.json").write_text(json.dumps({"schema": "radici/register/1", "pages": pages}), encoding="utf-8")
    return root


def fake_runner(fail: set[int] | None = None):
    calls: list[list[str]] = []

    def run(cmd):
        calls.append(cmd)
        n = int(Path(cmd[1]).stem[1:])
        if fail and n in fail:
            return subprocess.CompletedProcess(cmd, 1, "", "Error: image unreadable")
        return subprocess.CompletedProcess(cmd, 0, PAGES.get(n, ""), "")

    run.calls = calls
    return run


@pytest.fixture
def tesseract(monkeypatch):
    monkeypatch.setattr(ocr.shutil, "which", lambda name: "/usr/local/bin/tesseract")


def test_normalize_and_distance():
    assert normalize("Bért0lazzi, Ànselmo!") == "bert0lazzi anselmo"
    assert distance("bertolazzi", "bert0lazzi") == 1
    assert distance("abc", "abcdef", limit=1) == 2
    assert distance("kitten", "sitting") == 3


def test_page_range():
    assert parse_page_range("2-3", [1, 2, 3, 4]) == [2, 3]
    assert parse_page_range("1,3-9", [1, 2, 3]) == [1, 3]
    assert parse_page_range(None, [1, 2]) == [1, 2]
    with pytest.raises(OcrError):
        parse_page_range("3-1", [1, 2, 3])
    with pytest.raises(OcrError):
        parse_page_range("a-b", [1])


def test_missing_tesseract_is_clear(tmp_path, monkeypatch):
    monkeypatch.setattr(ocr.shutil, "which", lambda name: None)
    with pytest.raises(OcrError, match="tesseract not found"):
        run_ocr(make_register(tmp_path / "r"))


def test_run_ocr_writes_pages_and_status(tmp_path, tesseract):
    reg = make_register(tmp_path / "r")
    runner = fake_runner(fail={2})
    status = run_ocr(reg, lang="ita", jobs=2, runner=runner, psm=6)
    assert (reg / "ocr" / "p001.txt").read_text(encoding="utf-8").startswith("ELENCO")
    assert not (reg / "ocr" / "p002.txt").exists()
    assert status["failed"] == [2]
    saved = json.loads((reg / "ocr" / "status.json").read_text(encoding="utf-8"))
    assert saved["pages"]["2"]["ok"] is False and "unreadable" in saved["pages"]["2"]["error"]
    assert ["-l", "ita"] == runner.calls[0][3:5] and runner.calls[0][-2:] == ["--psm", "6"]
    # second run: only the failed page is redone
    runner2 = fake_runner()
    status = run_ocr(reg, runner=runner2)
    assert [Path(c[1]).name for c in runner2.calls] == ["p002.jpg"]
    assert status["failed"] == []


def test_run_ocr_page_range(tmp_path, tesseract):
    reg = make_register(tmp_path / "r")
    runner = fake_runner()
    run_ocr(reg, pages="3", runner=runner)
    assert [Path(c[1]).name for c in runner.calls] == ["p003.jpg"]


def test_run_ocr_without_register_json(tmp_path, tesseract):
    reg = make_register(tmp_path / "r", with_json=False)
    status = run_ocr(reg, runner=fake_runner())
    assert sorted(status["pages"]) == ["1", "2", "3"]


def test_register_json_path_escape_rejected(tmp_path, tesseract):
    reg = tmp_path / "r"
    reg.mkdir()
    (reg / "register.json").write_text(json.dumps({"pages": [{"n": 1, "file": "../outside.jpg"}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        run_ocr(reg, runner=fake_runner())


def ocr_register(tmp_path, monkeypatch, fail=None) -> Path:
    monkeypatch.setattr(ocr.shutil, "which", lambda name: "/usr/local/bin/tesseract")
    reg = make_register(tmp_path / "r")
    run_ocr(reg, runner=fake_runner(fail=fail))
    return reg


def test_find_name_fuzzy_with_pages(tmp_path, monkeypatch):
    reg = ocr_register(tmp_path, monkeypatch)
    result = find_name(reg, "Bertolazzi")
    hits = [(m["page"], m["line"], m["distance"]) for m in result["matches"]]
    assert (2, 1, 0) in hits and (3, 1, 1) in hits
    assert (2, 2, 2) in hits  # Bertoluzzo: distance 2
    assert result["pages_to_verify"] == [2, 3]
    assert result["pages_without_ocr"] == [4]
    assert find_name(reg, "Bertolazzi", max_distance=0)["pages_to_verify"] == [2]


def test_find_name_given_and_variants(tmp_path, monkeypatch):
    reg = ocr_register(tmp_path, monkeypatch)
    only = find_name(reg, "Bertolazzi", given="Anselmo", max_distance=1)
    assert [(m["page"], m["line"]) for m in only["matches"]] == [(2, 1)]
    # given name on the following line (wrapped row), found through a variant
    res = find_name(reg, "Bertolazzi", given="Jean Baptiste", variants=True, max_distance=1)
    assert [(m["page"], m["given_line_offset"]) for m in res["matches"]] == [(3, 1)]
    assert "giovanni battista" in res["query"]["variants"]
    assert find_name(reg, "Bertolazzi", given="Jean Baptiste", max_distance=1)["matches"] == []


def test_find_name_failed_pages_listed(tmp_path, monkeypatch):
    reg = ocr_register(tmp_path, monkeypatch, fail={3})
    result = find_name(reg, "Bertolazzi", max_distance=1)
    assert result["pages_to_verify"] == [2]
    assert result["pages_without_ocr"] == [3, 4]


def test_cli_ocr_and_find(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ocr.shutil, "which", lambda name: "/usr/local/bin/tesseract")
    monkeypatch.setattr(ocr, "_run", fake_runner(fail={1}))
    reg = make_register(tmp_path / "r")
    assert cli.main(["ocr", str(reg), "--lang", "ita", "--pages", "1-3", "--jobs", "2"]) == 1  # page 1 failed
    assert "failed pages: [1]" in capsys.readouterr().err
    assert cli.main(["find-name", str(reg), "bertolazzi", "--given", "anselmo", "--max-distance", "1"]) == 0
    out = capsys.readouterr().out
    assert "p002 line 1" in out
    assert "Pages to verify visually (image position): 2" in out
    assert "Pages without OCR (search them by eye or re-run ocr): 1, 4" in out
    assert cli.main(["find-name", str(reg), "Bertolazzi", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["pages_to_verify"] == [2, 3]


def test_cli_ocr_missing_binary(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ocr.shutil, "which", lambda name: None)
    assert cli.main(["ocr", str(make_register(tmp_path / "r"))]) == 1
    assert "tesseract not found" in capsys.readouterr().err
