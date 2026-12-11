from __future__ import annotations

import importlib.util
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_builder():
    spec = importlib.util.spec_from_file_location("build_skill_zip", ROOT / "scripts" / "build_skill_zip.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_bundle_contains_skill_and_vendored_package(tmp_path):
    builder = _load_builder()
    out = tmp_path / "radici-skill.zip"
    names = builder.build(out)
    assert "radici/SKILL.md" in names
    assert "radici/vendor/radici/__main__.py" in names
    assert "radici/vendor/radici/data/research.schema.json" in names
    assert "radici/vendor/VERSION" in names
    assert not any("__pycache__" in n or n.endswith(".pyc") for n in names)
    assert not any(n.startswith("radici/vendor/tests") for n in names)
    with zipfile.ZipFile(out) as bundle:
        assert bundle.read("radici/vendor/VERSION").decode().strip() == builder.package_version()


def test_vendored_cli_runs_from_extracted_bundle(tmp_path):
    builder = _load_builder()
    out = tmp_path / "radici-skill.zip"
    builder.build(out)
    with zipfile.ZipFile(out) as bundle:
        bundle.extractall(tmp_path / "x")
    vendor = tmp_path / "x" / "radici" / "vendor"
    result = subprocess.run(
        [sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(vendor)!r}); "
         "import runpy; sys.argv=['radici','--help']; runpy.run_module('radici', run_name='__main__')"],
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr
    assert "research" in result.stdout
    assert str(vendor) in subprocess.run(
        [sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(vendor)!r}); import radici; print(radici.__file__)"],
        capture_output=True,
        text=True,
    ).stdout
