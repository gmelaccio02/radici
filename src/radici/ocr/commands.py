"""``radici ocr`` and ``radici find-name``: OCR printed lists and search names in the OCR text.

``ocr`` runs the ``tesseract`` binary (no Python OCR dependency) on each page image of a
register folder (``register.json`` + ``images/pNNN.jpg``, as written by ``radici fetch``)
and writes ``ocr/pNNN.txt`` and ``ocr/status.json``. Page numbers are always the *image
position in the register folder* (``pNNN``), never the number printed on the page.

``find-name`` searches the OCR text with accent/case folding and an edit distance, so
OCR errors (``Rossl``, ``R0ssi``) still match, and lists the pages to verify visually.
OCR text is a finding aid only: every hit must be checked on the image.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from ..paths import safe_child

STATUS_SCHEMA = "radici/ocr-status/1"
_PAGE_FILE_RE = re.compile(r"^p(\d+)\.(?:jpe?g|png|tiff?)$", re.I)
_OCR_FILE_RE = re.compile(r"^p(\d+)\.txt$")
Runner = Callable[[list[str]], subprocess.CompletedProcess]


class OcrError(RuntimeError):
    """Raised for unusable register folders or a missing OCR engine."""


# --- register pages -----------------------------------------------------------------


def register_pages(register_dir: str | Path) -> dict[int, Path]:
    """``{page number: image path}`` from ``register.json`` (or ``images/pNNN.*`` when absent)."""
    root = Path(register_dir)
    if not root.is_dir():
        raise OcrError(f"register folder not found: {register_dir}")
    pages: dict[int, Path] = {}
    meta = root / "register.json"
    if meta.is_file():
        data = json.loads(meta.read_text(encoding="utf-8"))
        for page in data.get("pages", []):
            if "file" in page:
                pages[int(page["n"])] = safe_child(root, page["file"])
    else:
        images = root / "images"
        for path in sorted(images.iterdir()) if images.is_dir() else []:
            match = _PAGE_FILE_RE.match(path.name)
            if match and path.is_file():
                pages[int(match.group(1))] = safe_child(root, Path("images") / path.name)
    return dict(sorted(pages.items()))


def all_page_numbers(register_dir: str | Path) -> list[int]:
    """Every page of the register, downloaded or not (from ``register.json`` when present)."""
    meta = Path(register_dir) / "register.json"
    if meta.is_file():
        data = json.loads(meta.read_text(encoding="utf-8"))
        return sorted(int(p["n"]) for p in data.get("pages", []))
    return sorted(register_pages(register_dir))


def parse_page_range(text: str | None, available: list[int]) -> list[int]:
    """``"3-7"``, ``"5"``, ``"1-3,9"`` -> the matching numbers among ``available``."""
    if not text:
        return list(available)
    wanted: set[int] = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        match = re.fullmatch(r"(\d+)\s*(?:-\s*(\d+))?", part)
        if not match:
            raise OcrError(f"invalid page range: {text!r} (use e.g. 3-7 or 1-3,9)")
        start = int(match.group(1))
        stop = int(match.group(2) or start)
        if start > stop:
            raise OcrError(f"invalid page range: {part!r}")
        wanted.update(range(start, stop + 1))
    return [n for n in available if n in wanted]


# --- OCR ----------------------------------------------------------------------------


def find_tesseract(binary: str | None = None) -> str:
    found = shutil.which(binary or "tesseract")
    if not found:
        raise OcrError(
            "tesseract not found. Install it (macOS: `brew install tesseract tesseract-lang`; "
            "Debian/Ubuntu: `apt install tesseract-ocr tesseract-ocr-ita`; Windows: UB Mannheim build) "
            "or pass --tesseract PATH."
        )
    return found


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=600, check=False)  # noqa: S603


def ocr_page(image: Path, lang: str, tesseract: str, psm: int | None = None, runner: Runner | None = None) -> str:
    cmd = [tesseract, str(image), "stdout", "-l", lang]
    if psm is not None:
        cmd += ["--psm", str(psm)]
    result = (runner or _run)(cmd)
    if result.returncode != 0:
        message = (result.stderr or "").strip().splitlines()
        raise OcrError(message[-1] if message else f"tesseract exit code {result.returncode}")
    return result.stdout or ""


def run_ocr(
    register_dir: str | Path,
    lang: str = "ita",
    pages: str | None = None,
    jobs: int = 1,
    force: bool = False,
    psm: int | None = None,
    tesseract: str | None = None,
    runner: Runner | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict:
    """OCR the selected pages; write ``ocr/pNNN.txt`` and ``ocr/status.json``; return the status."""
    say = progress or (lambda message: None)
    runner = runner or _run
    root = Path(register_dir)
    images = register_pages(root)
    if not images:
        raise OcrError(f"no downloaded page images in {register_dir}")
    engine = find_tesseract(tesseract)
    selected = parse_page_range(pages, list(images))
    out = root / "ocr"
    out.mkdir(exist_ok=True)
    status_path = out / "status.json"
    status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.is_file() else {}
    page_status: dict[str, dict] = status.get("pages", {})

    def work(n: int) -> tuple[int, dict]:
        target = out / f"p{n:03d}.txt"
        if target.is_file() and not force and page_status.get(str(n), {}).get("ok"):
            return n, {"ok": True, "file": f"ocr/{target.name}", "skipped": True}
        try:
            text = ocr_page(images[n], lang, engine, psm, runner)
        except (OcrError, OSError, subprocess.SubprocessError) as error:
            return n, {"ok": False, "error": str(error)}
        tmp = target.with_suffix(".txt.tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(target)
        return n, {"ok": True, "file": f"ocr/{target.name}", "chars": len(text)}

    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for n, result in pool.map(work, selected):
            result.pop("skipped", None)
            page_status[str(n)] = result
            say(f"page {n}: {'ok' if result['ok'] else 'FAILED - ' + result['error']}")

    ordered = dict(sorted(page_status.items(), key=lambda item: int(item[0])))
    status = {
        "schema": STATUS_SCHEMA,
        "engine": "tesseract",
        "lang": lang,
        "psm": psm,
        "updated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pages": ordered,
        "failed": [int(n) for n, value in ordered.items() if not value.get("ok")],
    }
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return status


# --- fuzzy name search ----------------------------------------------------------------


def normalize(text: str) -> str:
    """Fold case and accents; keep letters, digits, apostrophes and spaces."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = re.sub(r"[^\w' ]+", " ", text.replace("_", " "))
    return re.sub(r"\s+", " ", text).strip()


def distance(a: str, b: str, limit: int | None = None) -> int:
    """Levenshtein distance; stops early (returning ``limit + 1``) once above ``limit``."""
    if a == b:
        return 0
    if limit is not None and abs(len(a) - len(b)) > limit:
        return limit + 1
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        if limit is not None and min(current) > limit:
            return limit + 1
        previous = current
    return previous[-1]


def _best_window(words: list[str], target: list[str], limit: int) -> tuple[int, int, int] | None:
    """Best ``(distance, start, end)`` of a run of words matching ``target`` (also glued/split)."""
    goal = " ".join(target)
    best: tuple[int, int, int] | None = None
    sizes = {len(target), len(target) + 1, max(len(target) - 1, 1)}
    for size in sorted(sizes):
        for start in range(0, max(len(words) - size + 1, 0)):
            chunk = words[start:start + size]
            for candidate in (" ".join(chunk), "".join(chunk)):
                d = distance(candidate, goal, limit)
                if d <= limit and (best is None or d < best[0]):
                    best = (d, start, start + size)
    return best


def load_variants(given: str) -> list[str]:
    """Normalized forms of ``given`` plus its variants from ``data/name_variants.json``."""
    data_path = Path(__file__).parents[1] / "data" / "name_variants.json"
    wanted = normalize(given)
    forms = {wanted}
    data = json.loads(data_path.read_text(encoding="utf-8"))
    for key, values in data.items():
        group = {normalize(key), *(normalize(v) for v in values)}
        if wanted in group:
            forms |= group
    return sorted(f for f in forms if f)


def find_name(
    register_dir: str | Path,
    surname: str,
    given: str | None = None,
    variants: bool = False,
    max_distance: int = 2,
    given_window: int = 1,
) -> dict:
    """Fuzzy search ``surname`` (and optionally ``given``) in ``ocr/pNNN.txt``.

    A given name is looked for on the same line or up to ``given_window`` lines around it
    (printed lists often wrap). Returns matches plus the pages to verify and the pages with no OCR.
    """
    root = Path(register_dir)
    ocr_dir = root / "ocr"
    target = normalize(surname).split()
    if not target:
        raise OcrError("empty surname")
    given_forms = (load_variants(given) if variants else [normalize(given)]) if given else []
    given_forms = [g.split() for g in given_forms if g]
    status_path = ocr_dir / "status.json"
    failed: set[int] = set()
    if status_path.is_file():
        status = json.loads(status_path.read_text(encoding="utf-8"))
        failed = {int(n) for n, value in status.get("pages", {}).items() if not value.get("ok")}

    texts: dict[int, list[str]] = {}
    if ocr_dir.is_dir():
        for path in sorted(ocr_dir.iterdir()):
            match = _OCR_FILE_RE.match(path.name)
            if match and int(match.group(1)) not in failed:
                texts[int(match.group(1))] = path.read_text(encoding="utf-8", errors="replace").splitlines()

    matches: list[dict] = []
    for page, lines in sorted(texts.items()):
        normalized = [normalize(line).split() for line in lines]
        for index, words in enumerate(normalized):
            hit = _best_window(words, target, max_distance)
            if not hit:
                continue
            entry = {
                "page": page,
                "line": index + 1,
                "text": lines[index].strip(),
                "matched": " ".join(words[hit[1]:hit[2]]),
                "distance": hit[0],
            }
            if given_forms:
                best_given: tuple[int, int, str] | None = None
                low, high = max(0, index - given_window), min(len(normalized), index + given_window + 1)
                for other in range(low, high):
                    other_words = normalized[other]
                    if other == index:  # do not let the surname itself count as the given name
                        other_words = other_words[:hit[1]] + other_words[hit[2]:]
                    for form in given_forms:
                        found = _best_window(other_words, form, max_distance)
                        if found and (best_given is None or (found[0], abs(other - index)) < best_given[:2]):
                            best_given = (found[0], abs(other - index), " ".join(other_words[found[1]:found[2]]))
                if best_given is None:
                    continue
                entry["given_matched"] = best_given[2]
                entry["given_distance"] = best_given[0]
                entry["given_line_offset"] = best_given[1]
                entry["distance"] = hit[0] + best_given[0]
            matches.append(entry)
    matches.sort(key=lambda m: (m["distance"], m["page"], m["line"]))
    all_pages = all_page_numbers(root) if (root / "register.json").is_file() or (root / "images").is_dir() else []
    without = sorted(set(all_pages) - set(texts)) if all_pages else sorted(failed)
    return {
        "query": {"surname": surname, "given": given, "variants": [" ".join(g) for g in given_forms] or None, "max_distance": max_distance},
        "matches": matches,
        "pages_to_verify": sorted({m["page"] for m in matches}),
        "pages_without_ocr": without,
        "note": "page = image position in the register folder (pNNN), not the printed page number; OCR hits must be verified on the image",
    }


def format_find(result: dict) -> str:
    lines = []
    for m in result["matches"]:
        given = f" + {m['given_matched']!r} (d={m['given_distance']})" if "given_matched" in m else ""
        lines.append(f"p{m['page']:03d} line {m['line']}: d={m['distance']} {m['matched']!r}{given} | {m['text']}")
    if not result["matches"]:
        lines.append("no match in the OCR text")
    pages = ", ".join(str(p) for p in result["pages_to_verify"]) or "-"
    lines.append(f"Pages to verify visually (image position): {pages}")
    missing = result["pages_without_ocr"]
    lines.append(f"Pages without OCR (search them by eye or re-run ocr): {', '.join(map(str, missing)) if missing else '-'}")
    return "\n".join(lines)


# --- command line -------------------------------------------------------------------


def _cmd_ocr(args: argparse.Namespace) -> int:
    try:
        status = run_ocr(
            args.register,
            lang=args.lang,
            pages=args.pages,
            jobs=args.jobs,
            force=args.force,
            psm=args.psm,
            tesseract=args.tesseract,
            progress=lambda message: print(message, file=sys.stderr),
        )
    except (OcrError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    ok = sum(1 for value in status["pages"].values() if value.get("ok"))
    print(f"OCR: {ok} pages ok, {len(status['failed'])} failed -> {Path(args.register) / 'ocr'}")
    if status["failed"]:
        print(f"failed pages: {status['failed']}", file=sys.stderr)
        return 1
    return 0


def _cmd_find(args: argparse.Namespace) -> int:
    try:
        result = find_name(
            args.register,
            args.surname,
            given=args.given,
            variants=args.variants,
            max_distance=args.max_distance,
            given_window=args.given_window,
        )
    except (OcrError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=1) if args.json else format_find(result))
    return 0


def register(subparsers) -> None:
    ocr = subparsers.add_parser(
        "ocr",
        help="OCR printed/typed register pages with tesseract (writes ocr/pNNN.txt and ocr/status.json)",
        description="Run the tesseract binary on the page images of a register folder. Pages are numbered by "
        "image position (pNNN), not by the printed page number. Failed pages are recorded in ocr/status.json.",
    )
    ocr.add_argument("register", help="register folder (register.json + images/)")
    ocr.add_argument("--lang", default="ita", help="tesseract language(s), e.g. ita or ita+eng (default ita)")
    ocr.add_argument("--pages", help="page range by image position, e.g. 10-40 or 1-3,9 (default all)")
    ocr.add_argument("--jobs", "-j", type=int, default=1, help="parallel tesseract processes (default 1)")
    ocr.add_argument("--psm", type=int, help="tesseract page segmentation mode (e.g. 4 or 6 for tables)")
    ocr.add_argument("--force", action="store_true", help="redo pages already OCR'd")
    ocr.add_argument("--tesseract", metavar="PATH", help="tesseract executable (default: found on PATH)")
    ocr.set_defaults(func=_cmd_ocr)

    find = subparsers.add_parser(
        "find-name",
        help="fuzzy search a surname (and given name) in the OCR text of a register",
        description="Search ocr/pNNN.txt with accent/case folding and edit distance. Prints page (image position), "
        "line, matched text and distance, then the pages to verify visually and the pages without OCR.",
    )
    find.add_argument("register", help="register folder with ocr/ (see `radici ocr`)")
    find.add_argument("surname", help="surname to search")
    find.add_argument("--given", "-g", help="given name that must appear on the same line (or the next/previous one)")
    find.add_argument("--variants", action="store_true", help="also accept given-name variants from name_variants.json")
    find.add_argument("--max-distance", type=int, default=2, help="maximum edit distance per name (default 2)")
    find.add_argument("--given-window", type=int, default=1, help="lines around the surname searched for the given name (default 1)")
    find.add_argument("--json", action="store_true", help="print JSON")
    find.set_defaults(func=_cmd_find)
