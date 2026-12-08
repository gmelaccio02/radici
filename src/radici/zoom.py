"""Crop and enhance a region of a register image for closer inspection."""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageOps

from .transcribe.io import load_register

MAX_IMAGE_PIXELS = 250_000_000


def _parse_box(raw: str) -> tuple[float, float, float, float]:
    parts = [part.strip() for part in raw.split(",")]
    if len(parts) != 4:
        raise ValueError(f"Expected 4 comma-separated coordinates x0,y0,x1,y1, got: {raw!r}")
    try:
        x0, y0, x1, y1 = (float(part) for part in parts)
    except ValueError as exc:
        raise ValueError(f"Box coordinates must be numbers: {raw!r}") from exc
    if x0 >= x1 or y0 >= y1:
        raise ValueError(f"Invalid box ({x0},{y0},{x1},{y1}): require x0 < x1 and y0 < y1")
    return x0, y0, x1, y1


def _resolve_page_image(register_dir: Path, register: dict, page_num: int) -> Path:
    if page_num < 1:
        raise ValueError(f"Page number must be >= 1, got {page_num}")
    pages = register.get("pages", [])
    entry = next((page for page in pages if page.get("n") == page_num), None)
    if entry is None and page_num <= len(pages):
        entry = pages[page_num - 1]
    if entry is None:
        raise ValueError(f"Page {page_num} not found in register.json")
    rel_file = entry.get("file")
    if not rel_file:
        raise ValueError(f"Page {page_num} has no image file in register.json")
    root_resolved = register_dir.resolve()
    candidate = (root_resolved / rel_file).resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"Image path escapes register directory: {rel_file!r}") from exc
    if not candidate.is_file():
        raise FileNotFoundError(f"Image file not found: {candidate}")
    return candidate


def zoom_page(
    register_dir: str | Path,
    page: int,
    box: str | tuple[float, float, float, float],
    *,
    fraction: bool = False,
    output: str | Path | None = None,
    scale: float = 2.0,
) -> Path:
    """Crop a region from a register page, apply grayscale + autocontrast, and save it."""
    if scale <= 0:
        raise ValueError(f"Scale must be positive, got {scale}")
    root = Path(register_dir)
    register = load_register(root)
    image_path = _resolve_page_image(root, register, page)
    coords = _parse_box(box) if isinstance(box, str) else box
    x0, y0, x1, y1 = coords
    if x0 >= x1 or y0 >= y1:
        raise ValueError(f"Invalid box ({x0},{y0},{x1},{y1}): require x0 < x1 and y0 < y1")

    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    with Image.open(image_path) as img:
        width, height = img.size
        if fraction:
            if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
                raise ValueError(f"Fraction box must be within [0, 1]: {coords}")
            px0 = int(round(x0 * width))
            py0 = int(round(y0 * height))
            px1 = int(round(x1 * width))
            py1 = int(round(y1 * height))
        else:
            px0 = int(round(x0))
            py0 = int(round(y0))
            px1 = int(round(x1))
            py1 = int(round(y1))

        px0 = max(0, min(px0, width - 1))
        py0 = max(0, min(py0, height - 1))
        px1 = max(px0 + 1, min(px1, width))
        py1 = max(py0 + 1, min(py1, height))

        cropped = img.crop((px0, py0, px1, py1))
        enhanced = ImageOps.autocontrast(ImageOps.grayscale(cropped))
        if scale != 1.0:
            new_w = max(1, int(round(enhanced.width * scale)))
            new_h = max(1, int(round(enhanced.height * scale)))
            enhanced = enhanced.resize((new_w, new_h), Image.Resampling.LANCZOS)

        destination = Path(output) if output else root / "zoom" / f"p{page:03d}_{px0}_{py0}.jpg"
        destination.parent.mkdir(parents=True, exist_ok=True)
        enhanced.save(destination, format="JPEG", quality=92)
    return destination


def _command(args: argparse.Namespace) -> int:
    out = zoom_page(
        args.register,
        args.page,
        args.box,
        fraction=args.fraction,
        output=args.output,
        scale=args.scale,
    )
    print(out)
    return 0


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register ``radici zoom``."""
    parser = subparsers.add_parser("zoom", help="crop and enhance a region of a register page")
    parser.add_argument("register", help="register folder")
    parser.add_argument("--page", type=int, required=True, help="1-based page number")
    parser.add_argument("--box", required=True, help="crop box as x0,y0,x1,y1")
    parser.add_argument("--fraction", action="store_true", help="interpret box coordinates as 0-1 fractions")
    parser.add_argument("-o", "--output", help="output image path (default: <register>/zoom/pNNN_x0_y0.jpg)")
    parser.add_argument("--scale", type=float, default=2.0, help="upscale factor (default: 2.0)")
    parser.set_defaults(func=_command)
