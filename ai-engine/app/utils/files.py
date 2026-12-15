from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

from ..core.errors import EngineError


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def atomic_publish(src: Path, dst: Path, *, overwrite: bool = False, tag: str = "x") -> Path:
    """Move a finished, validated file into its final place so it appears all at once.

    The file is first copied/moved next to the destination under a hidden partial name (handles
    cross-device moves) and then renamed, which is atomic within a directory.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and not overwrite:
        raise EngineError("OUTPUT_EXISTS", "Output file already exists and overwrite is disabled.",
                          details={"path": str(dst)}, status=409)
    partial = dst.with_name(f".{dst.name}.partial-{tag}")
    try:
        try:
            os.replace(src, partial)
        except OSError:
            shutil.copy2(src, partial)
            src.unlink(missing_ok=True)
        if dst.exists() and not overwrite:  # lost a race
            raise EngineError("OUTPUT_EXISTS", "Output file already exists and overwrite is disabled.",
                              details={"path": str(dst)}, status=409)
        os.replace(partial, dst)
    finally:
        partial.unlink(missing_ok=True)
    return dst


def free_bytes(path: Path) -> int:
    p = path
    while not p.exists() and p != p.parent:
        p = p.parent
    return shutil.disk_usage(p).free
