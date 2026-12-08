"""Tests for radici.tiles."""
import argparse

import pytest
from PIL import Image

from radici import tiles


def make_page(path, size=(400, 600)):
    image = Image.new("RGB", size, (200, 190, 170))
    for x in range(0, size[0], 7):
        for y in range(0, size[1], 11):
            image.putpixel((x, y), (20, 20, 20))
    image.save(path, "JPEG", quality=90)


def test_tile_boxes_2x2_overlap():
    boxes = tiles.tile_boxes((1000, 2000), grid=(2, 2), overlap=0.06)
    assert list(boxes) == ["A1", "A2", "B1", "B2"]
    assert boxes["A1"][0] == 0 and boxes["A1"][1] == 0
    assert boxes["A1"][2] == 530  # 500 + 3% of 1000
    assert boxes["A2"][0] == 470
    assert boxes["B2"][2] == 1000 and boxes["B2"][3] == 2000
    assert boxes["A1"][3] == 1060 and boxes["B1"][1] == 940


def test_tile_boxes_margins_and_validation():
    boxes = tiles.tile_boxes((1000, 1000), grid=(1, 1), overlap=0.0, margins=(0.1, 0.2, 0.1, 0.0))
    assert boxes == {"A1": (100, 200, 900, 1000)}
    for bad in ({"margins": (0.6, 0, 0.5, 0)}, {"grid": (0, 2)}, {"overlap": 1.5}):
        with pytest.raises(ValueError):
            tiles.tile_boxes((100, 100), **bad)


def test_make_tiles_names_size_and_mode(tmp_path):
    images = tmp_path / "images"
    images.mkdir()
    make_page(images / "p001.jpg", (4000, 3000))
    make_page(images / "p002.jpg")
    (images / "notes.txt").write_text("ignore me")
    out = tmp_path / "tiles"
    written = tiles.make_tiles(images, out)
    names = sorted(p.name for p in written)
    assert names == [f"p00{n}_{s}.jpg" for n in (1, 2) for s in ("A1", "A2", "B1", "B2")]
    with Image.open(out / "p001_A1.jpg") as tile:
        assert tile.mode == "L"
        assert max(tile.size) <= 1568
    # smaller pages are not upscaled: 400x600 page, A1 is ~212 x 318
    with Image.open(out / "p002_A1.jpg") as tile:
        assert tile.size[0] < 400 and tile.size[1] < 600


def test_make_tiles_custom_grid(tmp_path):
    images = tmp_path / "i"
    images.mkdir()
    make_page(images / "p001.jpg")
    written = tiles.make_tiles(images, tmp_path / "t", grid=(3, 1), overlap=0.0)
    assert sorted(p.name for p in written) == ["p001_A1.jpg", "p001_B1.jpg", "p001_C1.jpg"]
    with pytest.raises(FileNotFoundError):
        tiles.make_tiles(tmp_path / "nope", tmp_path / "t2")


def test_cli_tiles_register_dir(tmp_path):
    parser = argparse.ArgumentParser()
    tiles.register(parser.add_subparsers())
    reg = tmp_path / "reg"
    (reg / "images").mkdir(parents=True)
    make_page(reg / "images" / "p001.jpg")
    args = parser.parse_args(["tiles", str(reg), "--grid", "1x2", "--overlap", "0.1", "--margins", "0.05,0,0.05,0"])
    assert args.grid == (1, 2) and args.margins == (0.05, 0.0, 0.05, 0.0)
    assert args.func(args) == 0
    assert sorted(p.name for p in (reg / "tiles").iterdir()) == ["p001_A1.jpg", "p001_A2.jpg"]


def test_cli_tiles_bad_arguments():
    parser = argparse.ArgumentParser()
    tiles.register(parser.add_subparsers())
    with pytest.raises(SystemExit):
        parser.parse_args(["tiles", "x", "--grid", "two"])
    with pytest.raises(SystemExit):
        parser.parse_args(["tiles", "x", "--margins", "1,2"])
