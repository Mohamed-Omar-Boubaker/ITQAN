"""Importance-matrix generation with `llama-imatrix`. The result is a calibration file (GGUF container tagged
general.type=imatrix), not a model, so it is a standalone job rather than a model-format operation."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from ...adapters.base.model_info import ModelFormat, ModelInfo
from ...adapters.gguf.reader import GGUFError, read_header
from ...core.errors import EngineError
from ...core.path_guard import resolve_within, sanitize_filename
from ...core.process_runner import run_capture
from ...core.settings import Settings
from ...evaluation.datasets import TextDataset, load_text_dataset
from ...quantization.pipeline import run_step
from ...utils.files import atomic_publish, free_bytes
from ...utils.fingerprint import config_fingerprint
from ...utils.hashing import sha256_file
from ..base.engine import JobContext
from ..base.operation import OutputTarget
from ..base.param_spec import ParamSpec, ParamType, validate_params
from .detect import LlamaCppToolchain

IMATRIX_PARAMS = [
    ParamSpec(key="dataset_path", label="Calibration text", type=ParamType.PATH, required=True, group="dataset",
              description="Plain text representative of how the model will be used (inside the data directory)."),
    ParamSpec(key="context_length", label="Context length", type=ParamType.INTEGER, default=512, minimum=8, maximum=131072, group="workload"),
    ParamSpec(key="max_chunks", label="Max chunks", type=ParamType.INTEGER, minimum=1, maximum=100000, group="workload"),
    ParamSpec(key="threads", label="CPU threads", type=ParamType.INTEGER, minimum=1, maximum=256, group="runtime"),
    ParamSpec(key="process_output", label="Include the output tensor", type=ParamType.BOOLEAN, default=False, advanced=True, group="advanced"),
]


def validate_imatrix(settings: Settings, tc: LlamaCppToolchain, model: ModelInfo, cfg: dict[str, Any], output: OutputTarget
                     ) -> tuple[dict[str, Any], TextDataset, Path]:
    if tc.imatrix is None:
        raise EngineError("TOOL_MISSING", "llama-imatrix was not found in the configured llama.cpp folder.", status=422)
    if model.format is not ModelFormat.GGUF or not model.complete or model.has_errors:
        raise EngineError("MODEL_NOT_SUPPORTED", "An importance matrix needs a complete, valid GGUF model (preferably F16/BF16/F32).", status=422)
    clean, errors = validate_params(IMATRIX_PARAMS, cfg)
    if model.context_length and clean.get("context_length", 0) > model.context_length:
        errors.append(f"Context length {clean['context_length']} exceeds the model's trained context ({model.context_length}).")
    if clean.get("process_output"):
        _, help_text = run_capture([str(tc.imatrix), "--help"], timeout_s=20)
        if "--process-output" not in help_text:
            errors.append("The installed llama-imatrix does not support --process-output.")
    final = None
    try:
        out_dir = resolve_within(settings.data_dir, output.dir)
        final = out_dir / sanitize_filename(output.filename, required_suffix=".imatrix")
        if final.exists() and not output.overwrite:
            errors.append(f"Output file already exists: {final.name}. Overwrite is disabled.")
        if free_bytes(out_dir) < 256 * 1024 * 1024:
            errors.append("Less than 256 MiB free in the output directory.")
    except EngineError as e:
        errors.append(e.message)
    if errors or final is None:
        raise EngineError("VALIDATION_FAILED", "; ".join(errors), details={"errors": errors}, status=422)
    ds = load_text_dataset(settings.data_dir, clean["dataset_path"])
    clean["dataset_path"] = str(ds.path)
    return clean, ds, final


def run_imatrix(ctx: JobContext, tc: LlamaCppToolchain, model: ModelInfo, cfg: dict[str, Any], ds: TextDataset,
                output: OutputTarget, final: Path) -> dict[str, Any]:
    assert tc.imatrix is not None
    staging = ctx.workspace / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    out_file = staging / final.name
    args = [str(tc.imatrix), "-m", model.primary_path, "-f", cfg["dataset_path"], "-o", str(out_file), "-c", str(cfg["context_length"]),
            "--output-format", "gguf"]
    if cfg.get("max_chunks"):
        args += ["--chunks", str(cfg["max_chunks"])]
    if cfg.get("threads"):
        args += ["-t", str(cfg["threads"])]
    if cfg.get("process_output"):
        args.append("--process-output")
    try:
        res = run_step(ctx, "Compute importance matrix", args)
        if not out_file.is_file():
            raise EngineError("OUTPUT_MISSING", "llama-imatrix finished but wrote no file.", status=500)
        try:
            h = read_header(out_file)
        except (GGUFError, OSError) as e:
            raise EngineError("OUTPUT_INVALID", f"Importance matrix is not a valid GGUF container: {e}", status=500) from e
        if h.kv.get("general.type") != "imatrix" or h.tensor_count == 0:
            raise EngineError("OUTPUT_INVALID", "Produced file is not a populated importance matrix.", status=500)
        checksum = sha256_file(out_file)
        atomic_publish(out_file, final, overwrite=output.overwrite, tag=ctx.job_id[:8])
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    comparability = {"dataset_sha256": ds.checksum, "context_length": cfg["context_length"], "max_chunks": cfg.get("max_chunks"),
                     "model_name": model.name, "tool_version": tc.version}
    return {"kind": "imatrix", "path": str(final), "checksum_sha256": checksum, "size_bytes": final.stat().st_size,
            "chunk_count": h.kv.get("imatrix.chunk_count"), "chunk_size": h.kv.get("imatrix.chunk_size"), "tensor_entries": h.tensor_count,
            "config": cfg, "config_fingerprint": config_fingerprint(comparability), "comparability": comparability,
            "source_model": {"path": model.primary_path, "quantization": model.quantization, "precision": model.precision},
            "peak_rss_bytes": res.peak_rss_bytes,
            "note": "Computed with this model's weights; use it only when quantizing this model (or a conversion of the same checkpoint)."}
