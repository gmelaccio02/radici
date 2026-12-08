"""Image tiles for reading handwriting.

Register pages are large and densely written; a vision model reads them far better
as a few overlapping, contrast-enhanced crops than as one downscaled page.
``make_tiles`` cuts each page image into a ``rows x cols`` grid, converts it to grayscale,
stretches the contrast and saves JPEGs named ``pNNN_<row letter><column number>``
(``p001_A1``, ``p001_A2``, ``p001_B1`` ...).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from PIL import ImageOps

from .imaging import open_image

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
Margins = tuple[float, float, float, float]


def tile_boxes(
    size: tuple[int, int],
    grid: tuple[int, int] = (2, 2),
    overlap: float = 0.06,
    margins: Margins = (0.0, 0.0, 0.0, 0.0),
) -> dict[str, tuple[int, int, int, int]]:
    """Crop boxes ``(left, top, right, bottom)`` by tile suffix (``A1``, ``A2``, ``B1`` ...).

    ``grid`` is ``(rows, columns)``. ``margins`` are fractions ``(left, top, right, bottom)``
    of the page to ignore (binding, borders). ``overlap`` is the fraction of the usable area
    shared by two adjacent tiles, so a line cut by one tile is whole in the next.
    """
    rows, cols = grid
    if not (1 <= rows <= 26 and cols >= 1):
        raise ValueError("grid must have 1-26 rows and at least 1 column")
    left_m, top_m, right_m, bottom_m = margins
    if min(margins) < 0 or left_m + right_m >= 1 or top_m + bottom_m >= 1:
        raise ValueError("margins must be fractions in [0, 1) that leave some page area")
    if not 0 <= overlap < 1:
        raise ValueError("overlap must be in [0, 1)")
    width, height = size
    x0, x1 = width * left_m, width * (1 - right_m)
    y0, y1 = height * top_m, height * (1 - bottom_m)
    cell_w, cell_h = (x1 - x0) / cols, (y1 - y0) / rows
    pad_x, pad_y = (x1 - x0) * overlap / 2, (y1 - y0) * overlap / 2
    boxes: dict[str, tuple[int, int, int, int]] = {}
    for row in range(rows):
        for col in range(cols):
            left = max(x0, x0 + col * cell_w - pad_x)
            right = min(x1, x0 + (col + 1) * cell_w + pad_x)
            top = max(y0, y0 + row * cell_h - pad_y)
            bottom = min(y1, y0 + (row + 1) * cell_h + pad_y)
            boxes[f"{chr(ord('A') + row)}{col + 1}"] = (round(left), round(top), round(right), round(bottom))
    return boxes


def make_tiles(
    images_dir: str | Path,
    out_dir: str | Path,
    grid: tuple[int, int] = (2, 2),
    overlap: float = 0.06,
    margins: Margins = (0.0, 0.0, 0.0, 0.0),
    max_size: int = 1568,
    quality: int = 88,
) -> list[Path]:
    """Cut every image in ``images_dir`` into tiles written to ``out_dir``; return the new paths.

    Tiles are grayscale, auto-contrasted and shrunk so the longest side is at most ``max_size``.
    """
    source = Path(images_dir)
    if not source.is_dir():
        raise FileNotFoundError(f"images folder not found: {source}")
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for path in sorted(source.iterdir()):
        if path.suffix.lower() not in IMAGE_SUFFIXES or not path.is_file():
            continue
        with open_image(path) as opened:
            page = ImageOps.grayscale(opened)
        for suffix, box in tile_boxes(page.size, grid, overlap, margins).items():
            tile = ImageOps.autocontrast(page.crop(box), cutoff=1)
            tile.thumbnail((max_size, max_size))
            out_path = target / f"{path.stem}_{suffix}.jpg"
            tile.save(out_path, quality=quality)
            written.append(out_path)
    return written


# --- command line -------------------------------------------------------------------


def _grid(text: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)[xX](\d+)", text.strip())
    if not match or int(match.group(1)) < 1 or int(match.group(2)) < 1:
        raise argparse.ArgumentTypeError("grid must look like ROWSxCOLUMNS, e.g. 2x2")
    return int(match.group(1)), int(match.group(2))


def _margins(text: str) -> Margins:
    try:
        values = tuple(float(part) for part in text.split(","))
    except ValueError:
        values = ()
    if len(values) != 4:
        raise argparse.ArgumentTypeError("margins must be four fractions: left,top,right,bottom")
    return values  # type: ignore[return-value]


def _cmd_tiles(args: argparse.Namespace) -> int:
    folder = Path(args.folder)
    images = folder / "images" if (folder / "images").is_dir() else folder
    out = Path(args.output) if args.output else images.parent / "tiles"
    try:
        written = make_tiles(images, out, grid=args.grid, overlap=args.overlap, margins=args.margins)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"{len(written)} tiles written to {out}")
    return 0 if written else 1


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "tiles",
        help="cut page images into overlapping, contrast-enhanced tiles for reading",
        description="Cut each page image into a grid of overlapping tiles (grayscale, auto-contrast). "
        "Tiles are named pNNN_<row letter><column number>, e.g. p001_A1, p001_A2, p001_B1.",
    )
    parser.add_argument("folder", help="register folder (uses its images/ subfolder) or a folder of images")
    parser.add_argument("-o", "--output", metavar="DIR", help="tiles folder (default: tiles/ next to the images folder)")
    parser.add_argument("--grid", type=_grid, default=(2, 2), metavar="RxC", help="rows x columns (default 2x2)")
    parser.add_argument("--overlap", type=float, default=0.06, help="overlap between adjacent tiles, fraction (default 0.06)")
    parser.add_argument(
        "--margins",
        type=_margins,
        default=(0.0, 0.0, 0.0, 0.0),
        metavar="l,t,r,b",
        help="fractions of the page to ignore: left,top,right,bottom (default 0,0,0,0)",
    )
    parser.set_defaults(func=_cmd_tiles)
