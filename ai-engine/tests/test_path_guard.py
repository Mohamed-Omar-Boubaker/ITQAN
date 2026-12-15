from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app.core.errors import EngineError
from app.core.path_guard import resolve_within, sanitize_filename


def test_inside_ok(data_dir: Path):
    (data_dir / "a").mkdir()
    assert resolve_within(data_dir, "a") == (data_dir / "a").resolve()


@pytest.mark.parametrize("bad", ["../outside", "a/../../outside", "/etc/passwd", "C:/Windows/system.ini"])
def test_traversal_and_absolute_rejected(data_dir: Path, bad: str):
    if bad.startswith("C:") and sys.platform != "win32":
        pytest.skip("drive paths are only absolute on Windows")
    with pytest.raises(EngineError) as e:
        resolve_within(data_dir, bad)
    assert e.value.code == "PATH_OUTSIDE_DATA_ROOT"


@pytest.mark.skipif(sys.platform == "win32", reason="symlink creation needs privileges on Windows")
def test_symlink_escape_rejected(data_dir: Path, tmp_path: Path):
    outside = tmp_path / "secret"
    outside.mkdir()
    (data_dir / "link").symlink_to(outside)
    with pytest.raises(EngineError):
        resolve_within(data_dir, "link")


@pytest.mark.parametrize("name", ["", "..", "a/b.gguf", "a\\b.gguf", "con.gguf", "x.gguf.", "bad|name.gguf", "a" * 300 + ".gguf"])
def test_bad_filenames(name: str):
    with pytest.raises(EngineError):
        sanitize_filename(name, required_suffix=".gguf")


def test_suffix_required():
    with pytest.raises(EngineError):
        sanitize_filename("model.bin", required_suffix=".gguf")
    assert sanitize_filename("model-Q4_K_M.gguf", required_suffix=".gguf")
