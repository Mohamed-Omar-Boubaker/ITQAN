"""Real benchmarks. llama.cpp via `llama-bench`; Ollama via its streaming /api/generate. Nothing is simulated:
metrics a tool cannot report are returned as explicit `unavailable` entries."""
from __future__ import annotations

import json
import os
from typing import Any

from ..adapters.base.model_info import ModelFormat, ModelInfo
from ..core.errors import EngineError
from ..core.hardware import detect_hardware
from ..engines.base.engine import JobContext
from ..engines.base.param_spec import ParamSpec, ParamType, validate_params
from ..engines.llamacpp.detect import LlamaCppToolchain
from ..quantization.pipeline import run_step
from ..utils.fingerprint import config_fingerprint
from .stats import summarize

LLAMACPP_PARAMS = [
    ParamSpec(key="prompt_tokens", label="Prompt tokens", type=ParamType.INTEGER, default=512, minimum=1, maximum=32768, group="workload",
              description="Prompt-processing test size (pp)."),
    ParamSpec(key="gen_tokens", label="Generated tokens", type=ParamType.INTEGER, default=128, minimum=0, maximum=4096, group="workload",
              description="Token-generation test size (tg). 0 skips generation."),
    ParamSpec(key="repetitions", label="Measured repetitions", type=ParamType.INTEGER, default=5, minimum=1, maximum=100, group="runs"),
    ParamSpec(key="threads", label="CPU threads", type=ParamType.INTEGER, minimum=1, maximum=max(1, os.cpu_count() or 1), group="runtime"),
]

OLLAMA_PARAMS = [
    ParamSpec(key="model", label="Ollama model tag", type=ParamType.STRING, required=True, group="source"),
    ParamSpec(key="prompt", label="Prompt", type=ParamType.STRING, default="Explain how a hash table works in three sentences.", group="workload"),
    ParamSpec(key="num_predict", label="Max new tokens", type=ParamType.INTEGER, default=128, minimum=1, maximum=4096, group="workload"),
    ParamSpec(key="num_ctx", label="Context length", type=ParamType.INTEGER, default=2048, minimum=128, maximum=131072, group="workload"),
    ParamSpec(key="seed", label="Random seed", type=ParamType.INTEGER, default=42, minimum=0, maximum=2**31 - 1, group="workload"),
    ParamSpec(key="warmup_runs", label="Warm-up runs", type=ParamType.INTEGER, default=1, minimum=0, maximum=10, group="runs"),
    ParamSpec(key="repetitions", label="Measured repetitions", type=ParamType.INTEGER, default=5, minimum=1, maximum=100, group="runs"),
]


def _check(specs: list[ParamSpec], cfg: dict[str, Any]) -> dict[str, Any]:
    clean, errors = validate_params(specs, cfg)
    if errors:
        raise EngineError("VALIDATION_FAILED", "; ".join(errors), details={"errors": errors}, status=422)
    return clean


def _extract_json_array(lines: list[str]) -> list[dict[str, Any]]:
    text = "\n".join(lines)
    start = next((i for i, ln in enumerate(lines) if ln.strip() == "["), None)
    if start is None:
        raise EngineError("BENCH_OUTPUT_UNPARSEABLE", "llama-bench produced no JSON result.", details={"tail": lines[-20:]}, status=500)
    offset = len("\n".join(lines[:start])) + (1 if start else 0)
    data, _ = json.JSONDecoder().raw_decode(text[offset:])
    if not isinstance(data, list):
        raise EngineError("BENCH_OUTPUT_UNPARSEABLE", "Unexpected llama-bench JSON shape.", status=500)
    return data


def _derived_total(pp: float | None, tg: float | None, p: int, g: int) -> float | None:
    if not pp or not tg or g == 0:
        return None
    return (p + g) / (p / pp + g / tg)


def validate_llamacpp(tc: LlamaCppToolchain, model: ModelInfo, cfg: dict[str, Any]) -> dict[str, Any]:
    if tc.bench is None:
        raise EngineError("TOOL_MISSING", "llama-bench was not found in the configured llama.cpp folder.", status=422)
    if model.format is not ModelFormat.GGUF or not model.complete or model.has_errors:
        raise EngineError("MODEL_NOT_BENCHMARKABLE", "Benchmarking needs a complete, valid GGUF model.", status=422)
    return _check(LLAMACPP_PARAMS, cfg)


def run_llamacpp_bench(ctx: JobContext, tc: LlamaCppToolchain, model: ModelInfo, cfg: dict[str, Any]) -> dict[str, Any]:
    assert tc.bench is not None
    args = [str(tc.bench), "-m", model.primary_path, "-p", str(cfg["prompt_tokens"]), "-n", str(cfg["gen_tokens"]),
            "-r", str(cfg["repetitions"]), "-o", "json"]
    if cfg.get("threads"):
        args += ["-t", str(cfg["threads"])]
    lines: list[str] = []
    res = run_step(ctx, "Benchmark (llama-bench)", args, on_output=lambda ln: lines.append(ln) if len(lines) < 20000 else None)
    rows = _extract_json_array(lines)
    pp = next((r for r in rows if r.get("n_prompt", 0) > 0 and r.get("n_gen", 0) == 0), None)
    tg = next((r for r in rows if r.get("n_gen", 0) > 0 and r.get("n_prompt", 0) == 0), None)

    def samples(r: dict[str, Any] | None) -> list[float]:
        if not r:
            return []
        return [float(x) for x in r.get("samples_ts") or ([r["avg_ts"]] if "avg_ts" in r else [])]

    pp_s, tg_s = summarize(samples(pp)), summarize(samples(tg))
    first = rows[0] if rows else {}
    total = _derived_total(pp_s["mean"], tg_s["mean"], cfg["prompt_tokens"], cfg["gen_tokens"])  # type: ignore[arg-type]
    n_none = "not reported by llama-bench"
    fingerprint_cfg = {"tool": "llama-bench", "version": tc.version, "config": cfg, "model_size": first.get("model_size"),
                       "backends": first.get("backends")}
    return {
        "kind": "benchmark", "tool": "llama-bench", "tool_version": tc.version, "config": cfg,
        "config_fingerprint": config_fingerprint(fingerprint_cfg),
        "model": {"path": model.primary_path, "file_size_bytes": model.total_size_bytes, "parameter_count": first.get("model_n_params"),
                  "quantization": model.quantization, "precision": model.precision},
        "hardware": {"cpu_info": first.get("cpu_info"), "gpu_info": first.get("gpu_info"), "backends": first.get("backends"),
                     "n_threads": first.get("n_threads"), "host": detect_hardware().model_dump()},
        "metrics": {
            "prompt_tokens_per_s": pp_s, "generation_tokens_per_s": tg_s,
            "total_tokens_per_s": {"value": total, "derived": True} if total else None,
            "peak_rss_bytes": res.peak_rss_bytes, "wall_time_s": res.duration_s,
        },
        "unavailable_metrics": {"time_to_first_token": n_none, "load_time": n_none, "gpu_utilization": n_none, "cpu_utilization": n_none},
        "definitions": {
            "prompt_tokens_per_s": "Prompt-processing throughput over the measured repetitions (llama-bench pp test).",
            "generation_tokens_per_s": "Token-generation throughput over the measured repetitions (llama-bench tg test).",
            "total_tokens_per_s": "Derived: (P+G)/(P/pp_mean+G/tg_mean). Not directly measured.",
            "peak_rss_bytes": "Peak resident memory of the whole llama-bench process, including model load.",
            "stats": "n, mean, median, stdev; p95 only with >=20 samples.",
        },
        "raw": rows,
    }


def validate_ollama(cfg: dict[str, Any]) -> dict[str, Any]:
    return _check(OLLAMA_PARAMS, cfg)


def run_ollama_bench(ctx: JobContext, client: Any, cfg: dict[str, Any]) -> dict[str, Any]:
    from ..core.errors import JobCancelled
    opts = {"temperature": 0, "seed": cfg["seed"], "num_predict": cfg["num_predict"], "num_ctx": cfg["num_ctx"]}
    runs: list[dict[str, Any]] = []
    total_runs = cfg["warmup_runs"] + cfg["repetitions"]
    for i in range(total_runs):
        if ctx.cancel_event.is_set():
            raise JobCancelled()
        warm = i < cfg["warmup_runs"]
        ctx.progress(100.0 * i / total_runs, f"{'Warm-up' if warm else 'Measured'} run {i + 1}/{total_runs}")
        r = client.generate_timed(cfg["model"], cfg["prompt"], opts, ctx.cancel_event)
        r["warmup"] = warm
        ctx.log("INFO", f"run {i + 1}: {r}")
        runs.append(r)
    measured = [r for r in runs if not r["warmup"]]

    def rate(count: str, dur: str) -> list[float]:
        return [r[count] / (r[dur] / 1e9) for r in measured if r.get(dur) and r.get(count)]

    load = next((r["load_duration_ns"] for r in runs if r.get("load_duration_ns")), None)
    return {
        "kind": "benchmark", "tool": "ollama-api", "config": cfg, "config_fingerprint": config_fingerprint({"tool": "ollama", "config": cfg}),
        "model": {"tag": cfg["model"]},
        "metrics": {
            "prompt_tokens_per_s": summarize(rate("prompt_eval_count", "prompt_eval_duration_ns")),
            "generation_tokens_per_s": summarize(rate("eval_count", "eval_duration_ns")),
            "time_to_first_token_s": summarize([r["ttft_s"] for r in measured if r.get("ttft_s") is not None]),
            "load_time_s": {"value": load / 1e9} if load else None,
        },
        "unavailable_metrics": {"peak_rss_bytes": "Ollama runs in a separate process; its memory is not measured here.",
                                "gpu_utilization": "not reported by the Ollama API"},
        "caveats": ["Ollama may cache the prompt between runs, which lowers prompt-processing figures; per-run prompt_eval_count is in `raw`."],
        "raw": runs,
    }

