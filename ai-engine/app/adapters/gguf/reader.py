"""Streaming GGUF header reader. Reads key/values and tensor descriptors only — never tensor data."""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO

from .types import GGML_TYPES

MAGIC = b"GGUF"
_SCALARS = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}
_ARRAY, _STRING = 9, 8
MAX_STRING = 64 * 1024 * 1024
MAX_KV = 1_000_000
MAX_TENSORS = 10_000_000
MAX_ARRAY = 100_000_000
SMALL_ARRAY = 32


class GGUFError(ValueError):
    pass


@dataclass
class TensorInfo:
    name: str
    dims: tuple[int, ...]
    type_id: int
    offset: int

    @property
    def type_name(self) -> str:
        return GGML_TYPES.get(self.type_id, (f"UNKNOWN_{self.type_id}", 0, 0))[0]

    @property
    def n_elements(self) -> int:
        return math.prod(self.dims) if self.dims else 1

    @property
    def n_bytes(self) -> int | None:
        spec = GGML_TYPES.get(self.type_id)
        if not spec:
            return None
        _, block, size = spec
        return (self.n_elements // block) * size if self.n_elements % block == 0 else None


@dataclass
class GGUFHeader:
    version: int
    tensor_count: int
    kv: dict[str, Any]
    tensors: list[TensorInfo]
    data_offset: int
    file_size: int
    unknown_types: set[int] = field(default_factory=set)

    @property
    def truncated(self) -> bool:
        """True when the file is shorter than the tensor data the header describes."""
        end = 0
        for t in self.tensors:
            n = t.n_bytes
            if n is None:
                continue
            end = max(end, t.offset + n)
        return self.data_offset + end > self.file_size


class _R:
    def __init__(self, f: BinaryIO, size: int):
        self.f, self.size = f, size

    def read(self, n: int) -> bytes:
        if n < 0 or self.f.tell() + n > self.size:
            raise GGUFError("Unexpected end of file while reading GGUF header")
        b = self.f.read(n)
        if len(b) != n:
            raise GGUFError("Unexpected end of file while reading GGUF header")
        return b

    def unpack(self, fmt: str) -> Any:
        return struct.unpack(fmt, self.read(struct.calcsize(fmt)))[0]

    def string(self) -> str:
        n = self.unpack("<Q")
        if n > MAX_STRING:
            raise GGUFError(f"Implausible string length {n}")
        return self.read(n).decode("utf-8", errors="replace")

    def skip_string(self) -> None:
        n = self.unpack("<Q")
        if n > MAX_STRING or self.f.tell() + n > self.size:
            raise GGUFError(f"Implausible string length {n}")
        self.f.seek(n, 1)


def _read_value(r: _R, vtype: int) -> Any:
    if vtype in _SCALARS:
        return r.unpack(_SCALARS[vtype])
    if vtype == _STRING:
        return r.string()
    if vtype == _ARRAY:
        etype = r.unpack("<I")
        n = r.unpack("<Q")
        if n > MAX_ARRAY:
            raise GGUFError(f"Implausible array length {n}")
        if etype in _SCALARS:
            width = struct.calcsize(_SCALARS[etype])
            if n <= SMALL_ARRAY:
                return [r.unpack(_SCALARS[etype]) for _ in range(n)]
            r.f.seek(width * n, 1)
            if r.f.tell() > r.size:
                raise GGUFError("Array extends past end of file")
        elif etype == _STRING:
            for _ in range(n):
                r.skip_string()
        else:
            raise GGUFError(f"Unsupported array element type {etype}")
        return {"__array__": True, "length": n, "element_type": etype}
    raise GGUFError(f"Unsupported GGUF value type {vtype}")


def read_header(path: Path) -> GGUFHeader:
    size = path.stat().st_size
    with open(path, "rb") as f:
        r = _R(f, size)
        if r.read(4) != MAGIC:
            raise GGUFError("Not a GGUF file (bad magic)")
        version = r.unpack("<I")
        if version not in (2, 3):
            raise GGUFError(f"Unsupported GGUF version {version}")
        tensor_count, kv_count = r.unpack("<Q"), r.unpack("<Q")
        if tensor_count > MAX_TENSORS or kv_count > MAX_KV:
            raise GGUFError("Implausible tensor or key/value count")
        kv: dict[str, Any] = {}
        for _ in range(kv_count):
            key = r.string()
            kv[key] = _read_value(r, r.unpack("<I"))
        tensors: list[TensorInfo] = []
        unknown: set[int] = set()
        for _ in range(tensor_count):
            name = r.string()
            n_dims = r.unpack("<I")
            if n_dims > 8:
                raise GGUFError(f"Implausible tensor rank {n_dims}")
            dims = tuple(r.unpack("<Q") for _ in range(n_dims))
            ttype, offset = r.unpack("<I"), r.unpack("<Q")
            if ttype not in GGML_TYPES:
                unknown.add(ttype)
            tensors.append(TensorInfo(name, dims, ttype, offset))
        align = kv.get("general.alignment", 32)
        align = align if isinstance(align, int) and align > 0 else 32
        pos = f.tell()
        data_offset = (pos + align - 1) // align * align
    return GGUFHeader(version, tensor_count, kv, tensors, data_offset, size, unknown)
