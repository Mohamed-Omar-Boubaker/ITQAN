from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from ..base.format_adapter import FormatAdapter
from ..base.model_info import ModelFileInfo, ModelFormat, ModelInfo
from .reader import GGUFError, GGUFHeader, read_header
from .types import LLAMA_FTYPES, UNQUANTIZED_TYPES

_SHARD_RE = re.compile(r"^(?P<stem>.+)-(?P<idx>\d{5})-of-(?P<cnt>\d{5})\.gguf$", re.IGNORECASE)


def _shard_name(stem: str, idx: int, cnt: int) -> str:
    return f"{stem}-{idx:05d}-of-{cnt:05d}.gguf"


class GgufAdapter(FormatAdapter):
    format = ModelFormat.GGUF
    display_name = "GGUF"

    def can_handle(self, path: Path) -> bool:
        if path.is_file():
            return path.suffix.lower() == ".gguf"
        return False

    def inspect(self, path: Path) -> ModelInfo:
        info = ModelInfo(format=ModelFormat.GGUF, root_path=str(path), primary_path=str(path), is_directory=False)
        try:
            header = read_header(path)
        except (GGUFError, OSError) as e:
            info.complete = False
            info.add("error", "GGUF_INVALID", f"Not a valid GGUF file: {e}")
            info.total_size_bytes = path.stat().st_size if path.exists() else 0
            return info
        self._fill(info, header, path)
        return info

    # ------------------------------------------------------------------
    def _fill(self, info: ModelInfo, h: GGUFHeader, path: Path) -> None:
        kv = h.kv
        arch = kv.get("general.architecture")
        info.architecture = arch if isinstance(arch, str) else None
        info.name = kv.get("general.name") if isinstance(kv.get("general.name"), str) else path.stem
        info.license = kv.get("general.license") if isinstance(kv.get("general.license"), str) else None
        ctx = kv.get(f"{arch}.context_length") if arch else None
        info.context_length = ctx if isinstance(ctx, int) else None
        info.tokenizer_present = "tokenizer.ggml.tokens" in kv

        # Parameter count from tensor shapes (reliable for a complete file). For a shard it is partial.
        by_type: Counter[str] = Counter()
        params = 0
        for t in h.tensors:
            params += t.n_elements
            by_type[t.type_name] += t.n_elements
        info.parameter_count = params or None
        info.parameter_count_source = "tensor_shapes" if params else "unavailable"
        weight_types = Counter({k: v for k, v in by_type.items()})
        info.precision = weight_types.most_common(1)[0][0] if weight_types else None

        ftype = kv.get("general.file_type")
        quant = LLAMA_FTYPES.get(ftype) if isinstance(ftype, int) else None
        if quant is None and info.precision:
            quant = info.precision
        info.quantization = None if quant in UNQUANTIZED_TYPES else quant
        if quant in UNQUANTIZED_TYPES:
            info.precision = quant

        largest = max((t.n_elements for t in h.tensors), default=0)
        info.metadata = {
            "gguf_version": h.version,
            "tensor_count": h.tensor_count,
            "tensor_type_histogram": dict(by_type),
            "largest_tensor_elements": largest,
            "file_type_id": ftype,
            "vocab_size": (kv.get("tokenizer.ggml.tokens") or {}).get("length") if isinstance(kv.get("tokenizer.ggml.tokens"), dict) else None,
            "kv_keys": sorted(kv.keys())[:200],
            "split_no": kv.get("split.no"),
            "split_count": kv.get("split.count"),
            "has_vision_projector": any("clip" in k or k.startswith("vision") for k in kv),
        }
        if info.metadata["has_vision_projector"] or arch in {"clip", "mmproj"}:
            info.multimodal = True
            info.add("warning", "MULTIMODAL", "Vision/audio components detected; multimodal models are not fully supported.")
        if h.unknown_types:
            info.add("warning", "UNKNOWN_TENSOR_TYPES", f"Unrecognised ggml tensor type ids: {sorted(h.unknown_types)}")
        if h.tensor_count == 0:
            info.add("error", "NO_TENSORS", "GGUF file contains no tensors.")
        if h.truncated:
            info.complete = False
            info.add("error", "TRUNCATED", "File is shorter than the tensor data described in its header (truncated or corrupt).")
        self._shards(info, path, h)

    def _shards(self, info: ModelInfo, path: Path, h: GGUFHeader) -> None:
        m = _SHARD_RE.match(path.name)
        split_count = h.kv.get("split.count")
        count = int(m["cnt"]) if m else (split_count if isinstance(split_count, int) and split_count > 1 else 1)
        if count <= 1:
            info.files = [ModelFileInfo(relative_path=path.name, size_bytes=h.file_size)]
            info.total_size_bytes = h.file_size
            return
        info.shard_count = count
        stem = m["stem"] if m else path.stem
        files, total, missing = [], 0, []
        for i in range(1, count + 1):
            name = _shard_name(stem, i, count)
            p = path.parent / name
            if p.is_file():
                s = p.stat().st_size
                files.append(ModelFileInfo(relative_path=name, size_bytes=s, shard_index=i, shard_count=count))
                total += s
            else:
                missing.append(name)
        info.files, info.total_size_bytes, info.missing_files = files, total, missing
        # Engines must be handed the first shard.
        first = path.parent / _shard_name(stem, 1, count)
        info.primary_path = str(first if first.is_file() else path)
        if missing:
            info.complete = False
            info.add("error", "MISSING_SHARDS", f"{len(missing)} of {count} GGUF shards are missing: {', '.join(missing[:5])}")
        elif not m:
            info.add("warning", "SPLIT_NAME_UNRECOGNISED", "Split GGUF without the standard -00001-of-0000N name; shard files were not verified.")
