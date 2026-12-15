"""Probe a Hugging Face-style model directory (config.json + weights) without loading weights."""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..base.model_info import ModelFileInfo, ModelFormat, ModelInfo
from ..safetensors.reader import SafetensorsError, read_header

_TOKENIZER_FILES = ("tokenizer.json", "tokenizer.model", "vocab.json", "tokenizer_config.json", "spiece.model")
_SHARD_RE = re.compile(r"-(\d{5})-of-(\d{5})\.(safetensors|bin)$")
_MULTIMODAL_KEYS = ("vision_config", "audio_config", "image_token_id", "vision_tower", "mm_projector_type")


@dataclass
class HFProbe:
    root: Path
    config: dict[str, Any] | None
    safetensors: list[Path]
    bins: list[Path]
    onnx: list[Path]
    index_files: set[str] | None          # shard names referenced by *.index.json
    quant_method: str | None
    tokenizer_present: bool
    adapter_only: bool
    detected: ModelFormat
    notes: list[str] = field(default_factory=list)


def _load_json(p: Path) -> dict[str, Any] | None:
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def probe_directory(root: Path) -> HFProbe:
    names = {p.name for p in root.iterdir()} if root.is_dir() else set()
    config = _load_json(root / "config.json") if "config.json" in names else None
    st = sorted(p for p in root.glob("*.safetensors") if p.is_file())
    bins = sorted(p for p in root.glob("*.bin") if p.is_file() and not p.name.startswith("training_args"))
    onnx = sorted(p for p in root.glob("*.onnx") if p.is_file())

    index_files: set[str] | None = None
    for idx_name in ("model.safetensors.index.json", "pytorch_model.bin.index.json"):
        if idx_name in names:
            idx = _load_json(root / idx_name)
            if idx and isinstance(idx.get("weight_map"), dict):
                index_files = set(idx["weight_map"].values())
                break

    qm = None
    qc = (config or {}).get("quantization_config")
    if isinstance(qc, dict) and isinstance(qc.get("quant_method"), str):
        qm = qc["quant_method"].lower()
    elif "quantize_config.json" in names:
        qm = "gptq"
    elif "quant_config.json" in names:
        qm = "awq"
    elif "measurement.json" in names:
        qm = "exl2"

    adapter_only = "adapter_config.json" in names and not (st or bins)
    tokenizer_present = any(n in names for n in _TOKENIZER_FILES)

    if qm in ("gptq", "awq", "exl2"):
        detected = ModelFormat[qm.upper()]
    elif onnx and not st:
        detected = ModelFormat.ONNX
    elif st or adapter_only:
        detected = ModelFormat.SAFETENSORS
    elif bins:
        detected = ModelFormat.PYTORCH_BIN
    else:
        detected = ModelFormat.UNKNOWN
    return HFProbe(root, config, st, bins, onnx, index_files, qm, tokenizer_present, adapter_only, detected)


def is_multimodal(config: dict[str, Any] | None) -> bool:
    if not config:
        return False
    if any(k in config for k in _MULTIMODAL_KEYS):
        return True
    archs = config.get("architectures") or []
    return any(("Vision" in a or "VL" in a or "Llava" in a or "ConditionalGeneration" in a) for a in archs if isinstance(a, str))


def build_model_info(probe: HFProbe, fmt: ModelFormat) -> ModelInfo:
    """Shared construction of ModelInfo for directory-based formats."""
    info = ModelInfo(format=fmt, root_path=str(probe.root), primary_path=str(probe.root), is_directory=True)
    cfg = probe.config or {}
    archs = cfg.get("architectures")
    info.architecture = archs[0] if isinstance(archs, list) and archs and isinstance(archs[0], str) else None
    info.model_type = cfg.get("model_type") if isinstance(cfg.get("model_type"), str) else None
    info.name = probe.root.name
    info.config_present = probe.config is not None
    info.tokenizer_present = probe.tokenizer_present
    info.adapter_only = probe.adapter_only
    info.multimodal = is_multimodal(probe.config)
    mpe = cfg.get("max_position_embeddings")
    info.context_length = mpe if isinstance(mpe, int) else None
    info.license = None

    weights = probe.safetensors or probe.bins or probe.onnx
    files: list[ModelFileInfo] = []
    for p in weights:
        m = _SHARD_RE.search(p.name)
        files.append(ModelFileInfo(relative_path=p.name, size_bytes=p.stat().st_size,
                                   shard_index=int(m[1]) if m else None, shard_count=int(m[2]) if m else None))
    info.files = files
    info.total_size_bytes = sum(f.size_bytes for f in files)
    info.shard_count = max(len(files), 1)

    # ---- completeness ----
    present = {p.name for p in weights}
    expected: set[str] = set(probe.index_files or [])
    if not expected:
        counts = {f.shard_count for f in files if f.shard_count}
        if len(counts) == 1:
            (cnt,) = counts
            stem_pat = _SHARD_RE.sub("", files[0].relative_path) if files else ""
            ext = Path(files[0].relative_path).suffix
            expected = {f"{stem_pat}-{i:05d}-of-{cnt:05d}{ext}" for i in range(1, cnt + 1)}
    info.missing_files = sorted(expected - present)
    if info.missing_files:
        info.complete = False
        info.add("error", "MISSING_SHARDS", f"{len(info.missing_files)} weight shard(s) missing: {', '.join(info.missing_files[:5])}")
    if probe.index_files:
        info.shard_count = max(info.shard_count, len(probe.index_files))

    if probe.config is None:
        info.add("error" if not probe.onnx else "warning", "CONFIG_MISSING", "config.json is missing or unreadable.")
    if not probe.tokenizer_present:
        info.add("warning", "TOKENIZER_MISSING", "No tokenizer files found; conversion and inference will usually fail.")
    if probe.adapter_only:
        info.add("warning", "ADAPTER_ONLY", "Directory holds an adapter (adapter_config.json) without base weights; it cannot be converted or quantized on its own.")
    if info.multimodal:
        info.add("warning", "MULTIMODAL", "Vision/audio components detected; multimodal models are not fully supported (heuristic detection).")

    # ---- tensor-level facts (safetensors headers only) ----
    dtype_counts: Counter[str] = Counter()
    params = 0
    for p in probe.safetensors:
        try:
            h = read_header(p)
        except (SafetensorsError, OSError) as e:
            info.complete = False
            info.add("error", "SAFETENSORS_INVALID", f"{p.name}: {e}")
            continue
        if h.truncated:
            info.complete = False
            info.add("error", "TRUNCATED", f"{p.name} is shorter than its header declares (truncated or corrupt).")
        for dt, n in h.element_counts_by_dtype().items():
            dtype_counts[dt] += n
            params += n
    packed = fmt in (ModelFormat.GPTQ, ModelFormat.AWQ, ModelFormat.EXL2)
    if probe.safetensors and not packed and not info.has_errors:
        info.parameter_count, info.parameter_count_source = params or None, "tensor_shapes"
    elif packed:
        info.add("info", "PARAM_COUNT_UNAVAILABLE", "Parameter count is not derivable from packed quantized tensors.")
    if dtype_counts and not packed:
        info.precision = dtype_counts.most_common(1)[0][0]
    if packed:
        info.quantization = probe.quant_method.upper() if probe.quant_method else fmt.value
        qc = cfg.get("quantization_config") or {}
        info.metadata["quantization_config"] = {k: qc[k] for k in ("bits", "group_size", "desc_act", "sym", "zero_point", "version") if k in qc}
    info.metadata["dtype_element_counts"] = dict(dtype_counts)
    info.metadata["torch_dtype"] = cfg.get("torch_dtype")
    info.metadata["num_hidden_layers"] = cfg.get("num_hidden_layers")
    return info


__all__ = ["HFProbe", "build_model_info", "is_multimodal", "math", "probe_directory"]
