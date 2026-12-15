"""Perplexity via llama.cpp's `llama-perplexity`. Valid only for base-style text and only comparable between
models with the same vocabulary, dataset, context length and chunk count (see `comparability`)."""
from __future__ import annotations

import re
from typing import Any

from ..adapters.base.model_info import ModelFormat, ModelInfo
from ..core.errors import EngineError
from ..core.settings import Settings
from ..engines.base.engine import JobContext
from ..engines.base.param_spec import ParamSpec, ParamType, validate_params
from ..engines.llamacpp.detect import LlamaCppToolchain
from ..quantization.pipeline import run_step
from ..utils.fingerprint import config_fingerprint
from .datasets import TextDataset, load_text_dataset

PERPLEXITY_PARAMS = [
    ParamSpec(key="dataset_path", label="Text dataset", type=ParamType.PATH, required=True, group="dataset",
              description="Plain-text file inside the LLMForge data directory."),
    ParamSpec(key="context_length", label="Context length", type=ParamType.INTEGER, default=512, minimum=8, maximum=131072, group="workload"),
    ParamSpec(key="max_chunks", label="Max chunks", type=ParamType.INTEGER, minimum=1, maximum=100000, group="workload",
              description="Limit evaluated chunks for speed; leave empty for the whole dataset."),
    ParamSpec(key="threads", label="CPU threads", type=ParamType.INTEGER, minimum=1, maximum=256, group="runtime"),
]
_FINAL = re.compile(r"Final estimate:\s*PPL\s*=\s*([0-9.]+)\s*\+/-\s*([0-9.]+)")
_TOTAL = re.compile(r"calculating perplexity over (\d+) chunks")
_CHUNK = re.compile(r"\[(\d+)\]([0-9.]+),")


def validate_perplexity(settings: Settings, tc: LlamaCppToolchain, model: ModelInfo, cfg: dict[str, Any]) -> tuple[dict[str, Any], TextDataset]:
    if tc.perplexity is None:
        raise EngineError("TOOL_MISSING", "llama-perplexity was not found in the configured llama.cpp folder.", status=422)
    if model.format is not ModelFormat.GGUF or not model.complete or model.has_errors:
        raise EngineError("MODEL_NOT_EVALUABLE", "Perplexity needs a complete, valid GGUF model.", status=422)
    clean, errors = validate_params(PERPLEXITY_PARAMS, cfg)
    if model.context_length and clean.get("context_length", 0) > model.context_length:
        errors.append(f"Context length {clean['context_length']} exceeds the model's trained context ({model.context_length}).")
    if errors:
        raise EngineError("VALIDATION_FAILED", "; ".join(errors), details={"errors": errors}, status=422)
    ds = load_text_dataset(settings.data_dir, clean["dataset_path"])
    clean["dataset_path"] = str(ds.path)
    return clean, ds


def run_perplexity(ctx: JobContext, tc: LlamaCppToolchain, model: ModelInfo, cfg: dict[str, Any], ds: TextDataset) -> dict[str, Any]:
    assert tc.perplexity is not None
    args = [str(tc.perplexity), "-m", model.primary_path, "-f", cfg["dataset_path"], "-c", str(cfg["context_length"])]
    if cfg.get("max_chunks"):
        args += ["--chunks", str(cfg["max_chunks"])]
    if cfg.get("threads"):
        args += ["-t", str(cfg["threads"])]
    state: dict[str, Any] = {"total": 0, "chunks": []}
    final: list[tuple[float, float]] = []

    def on_out(line: str) -> None:
        if m := _TOTAL.search(line):
            state["total"] = int(m.group(1))
        for c in _CHUNK.finditer(line):
            state["chunks"].append(float(c.group(2)))
            if state["total"]:
                ctx.progress(min(99.0, 100.0 * int(c.group(1)) / state["total"]), "Computing perplexity")
        if m := _FINAL.search(line):
            final.append((float(m.group(1)), float(m.group(2))))

    res = run_step(ctx, "Perplexity (llama-perplexity)", args, on_output=on_out)
    if not final:
        raise EngineError("EVAL_OUTPUT_UNPARSEABLE", "llama-perplexity finished without a final PPL estimate.", details={"tail": res.tail[-15:]}, status=500)
    ppl, err = final[-1]
    comparability = {"dataset_sha256": ds.checksum, "context_length": cfg["context_length"], "max_chunks": cfg.get("max_chunks"),
                     "vocab_size": (model.metadata or {}).get("vocab_size"), "tool_version": tc.version}
    return {
        "kind": "evaluation", "metric": "perplexity", "tool": "llama-perplexity", "tool_version": tc.version, "config": cfg,
        "config_fingerprint": config_fingerprint(comparability), "comparability": comparability,
        "metrics": {"perplexity": ppl, "perplexity_stderr": err, "chunks_evaluated": len(state["chunks"]), "running_estimate": state["chunks"]},
        "model": {"path": model.primary_path, "quantization": model.quantization, "precision": model.precision, "file_size_bytes": model.total_size_bytes},
        "definitions": {"perplexity": "exp(mean negative log-likelihood per token) over the dataset chunks; lower is better. "
                                      "Only comparable between runs with equal `comparability` (same tokenizer vocabulary, dataset, context, chunks)."},
        "peak_rss_bytes": res.peak_rss_bytes,
    }
