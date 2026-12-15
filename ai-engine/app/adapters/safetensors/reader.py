"""Safetensors header reader: 8-byte little-endian length + JSON header. No tensor data is read."""
from __future__ import annotations

import json
import math
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAX_HEADER = 256 * 1024 * 1024
DTYPE_BYTES = {"F64": 8, "F32": 4, "F16": 2, "BF16": 2, "I64": 8, "I32": 4, "I16": 2, "I8": 1,
               "U64": 8, "U32": 4, "U16": 2, "U8": 1, "BOOL": 1, "F8_E4M3": 1, "F8_E5M2": 1}


class SafetensorsError(ValueError):
    pass


@dataclass
class SafetensorsHeader:
    tensors: dict[str, dict[str, Any]]   # name -> {dtype, shape, data_offsets}
    metadata: dict[str, str]
    data_start: int
    file_size: int

    @property
    def truncated(self) -> bool:
        end = max((t["data_offsets"][1] for t in self.tensors.values()), default=0)
        return self.data_start + end > self.file_size

    def element_counts_by_dtype(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for t in self.tensors.values():
            out[t["dtype"]] = out.get(t["dtype"], 0) + math.prod(t["shape"])
        return out


def read_header(path: Path) -> SafetensorsHeader:
    size = path.stat().st_size
    with open(path, "rb") as f:
        raw = f.read(8)
        if len(raw) != 8:
            raise SafetensorsError("File too small to be safetensors")
        (n,) = struct.unpack("<Q", raw)
        if n == 0 or n > MAX_HEADER or 8 + n > size:
            raise SafetensorsError("Invalid safetensors header length")
        try:
            header = json.loads(f.read(n))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise SafetensorsError(f"Invalid safetensors JSON header: {e}") from e
    if not isinstance(header, dict):
        raise SafetensorsError("Safetensors header is not an object")
    meta = header.pop("__metadata__", {}) or {}
    for name, t in header.items():
        if not (isinstance(t, dict) and {"dtype", "shape", "data_offsets"} <= t.keys()):
            raise SafetensorsError(f"Malformed tensor entry: {name}")
    return SafetensorsHeader(header, {str(k): str(v) for k, v in meta.items()}, 8 + n, size)
