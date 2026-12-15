from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..core.errors import EngineError
from ..core.path_guard import resolve_within
from ..utils.hashing import sha256_file

MAX_TEXT_DATASET_BYTES = 256 * 1024 * 1024


@dataclass
class TextDataset:
    path: Path
    size_bytes: int
    checksum: str


def load_text_dataset(data_dir: Path, path: str) -> TextDataset:
    p = resolve_within(data_dir, path)
    if not p.is_file():
        raise EngineError("DATASET_NOT_FOUND", "Dataset file does not exist.", details={"path": path}, status=422)
    size = p.stat().st_size
    if size == 0 or size > MAX_TEXT_DATASET_BYTES:
        raise EngineError("DATASET_INVALID", "Dataset must be a non-empty text file under 256 MiB.", status=422)
    with open(p, "rb") as f:
        if b"\x00" in f.read(8192):
            raise EngineError("DATASET_INVALID", "Dataset looks binary, not text.", status=422)
    return TextDataset(p, size, sha256_file(p))
