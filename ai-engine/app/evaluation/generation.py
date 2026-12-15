"""Paired, local generation evaluation using the installed llama.cpp HTTP server."""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import socket
import subprocess
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path
from statistics import fmean, median, stdev
from typing import Any

import httpx
import psutil

from ..adapters.base.model_info import ModelFormat, ModelInfo
from ..core.errors import EngineError, JobCancelled
from ..core.hardware import detect_hardware
from ..core.path_guard import resolve_within
from ..core.settings import Settings
from ..engines.base.engine import JobContext
from ..utils.fingerprint import config_fingerprint
from ..utils.hashing import sha256_file
from .datasets import MAX_TEXT_DATASET_BYTES
from .metrics import choice_accuracy, exact_match, json_valid, token_f1

MAX_EXAMPLES = 2_000
MAX_MODELS = 4
MAX_GENERATIONS = 5_000
MAX_PROMPT_CHARS = 100_000
TASKS = {"exact_match", "choice_accuracy", "token_f1", "json_valid", "human_review"}
SCORED = {"exact_match", "choice_accuracy", "token_f1", "json_valid"}


def load_generation_dataset(data_dir: Path, path: str, limit: int | None, seed: int = 0) -> tuple[Path, str, list[dict[str, Any]], int]:
    target = resolve_within(data_dir, path)
    if not target.is_file():
        raise EngineError("DATASET_NOT_FOUND", "Evaluation dataset does not exist.", details={"path": path}, status=422)
    size = target.stat().st_size
    if size <= 0 or size > MAX_TEXT_DATASET_BYTES:
        raise EngineError("DATASET_INVALID", "JSONL dataset must be non-empty and smaller than 256 MiB.", status=422)
    digest = sha256_file(target)
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    rng = random.Random(seed)
    total = 0
    try:
        with target.open("r", encoding="utf-8") as stream:
            for line_number, raw in enumerate(stream, 1):
                if not raw.strip():
                    continue
                row = json.loads(raw)
                if not isinstance(row, dict):
                    raise ValueError(f"Line {line_number} must contain a JSON object.")
                key = str(row.get("id") or line_number)
                prompt, task = row.get("prompt"), row.get("task_type")
                if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT_CHARS:
                    raise ValueError(f"Line {line_number} needs a non-empty prompt under {MAX_PROMPT_CHARS} characters.")
                if task not in TASKS:
                    raise ValueError(f"Line {line_number} task_type must be one of {', '.join(sorted(TASKS))}.")
                if key in seen:
                    raise ValueError(f"Duplicate sample id '{key}'.")
                seen.add(key)
                reference = row.get("reference")
                if task in {"exact_match", "choice_accuracy", "token_f1"} and not isinstance(reference, str):
                    raise ValueError(f"Line {line_number} task '{task}' requires a string reference.")
                if task == "choice_accuracy" and reference.strip().upper() not in {"A", "B", "C", "D"}:
                    raise ValueError(f"Line {line_number} task 'choice_accuracy' reference must be A, B, C, or D.")
                required = row.get("required_keys", [])
                if task == "json_valid" and (not isinstance(required, list) or not all(isinstance(x, str) for x in required)):
                    raise ValueError(f"Line {line_number} required_keys must be a list of strings.")
                normalized = {"id": key, "prompt": prompt, "task_type": task, "reference": reference, "required_keys": required}
                total += 1
                if limit is None:
                    if total > MAX_EXAMPLES:
                        raise EngineError("DATASET_TOO_LARGE", f"Evaluation is limited to {MAX_EXAMPLES} samples per job; set max_examples explicitly.", status=422)
                    rows.append(normalized)
                elif len(rows) < limit:
                    rows.append(normalized)
                else:
                    selected = rng.randrange(total)
                    if selected < limit:
                        rows[selected] = normalized
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise EngineError("DATASET_INVALID", f"Evaluation JSONL is invalid: {exc}", status=422) from exc
    if not rows:
        raise EngineError("DATASET_INVALID", "Evaluation dataset contains no samples.", status=422)
    return target, digest, rows, total


def validate_generation(settings: Settings, server: Path | None, models: list[ModelInfo], config: dict[str, Any]) -> dict[str, Any]:
    if server is None:
        raise EngineError("TOOL_MISSING", "llama-server was not found in the configured llama.cpp folder.", status=422)
    if not 2 <= len(models) <= MAX_MODELS:
        raise EngineError("MODEL_COUNT_INVALID", f"Select a baseline and 1–{MAX_MODELS - 1} comparison models.", status=422)
    if any(m.format is not ModelFormat.GGUF or not m.complete or m.has_errors for m in models):
        raise EngineError("MODEL_NOT_EVALUABLE", "Generation evaluation requires complete, valid GGUF artifacts.", status=422)
    required = {"dataset_path", "context_length", "max_new_tokens", "repetitions", "seed", "temperature", "top_p", "top_k", "threads", "save_samples"}
    unknown = set(config) - required - {"max_examples"}
    if unknown:
        raise EngineError("VALIDATION_FAILED", f"Unsupported evaluation setting(s): {', '.join(sorted(unknown))}.", status=422)
    ds_path = config.get("dataset_path")
    if not isinstance(ds_path, str) or not ds_path.strip():
        raise EngineError("VALIDATION_FAILED", "dataset_path is required.", status=422)
    def integer(name: str, low: int, high: int, default: int | None = None) -> int:
        value = config.get(name, default)
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise EngineError("VALIDATION_FAILED", f"{name} must be an integer from {low} to {high}.", status=422)
        return value
    context = integer("context_length", 128, 131_072)
    max_new = integer("max_new_tokens", 1, 4096)
    repetitions = integer("repetitions", 1, 10)
    seed = integer("seed", 0, 2**31 - 1)
    threads = integer("threads", 1, max(1, os.cpu_count() or 1))
    top_k = integer("top_k", 0, 1000, 40)
    top_p = config.get("top_p", 0.95)
    temperature = config.get("temperature", 0.0)
    if isinstance(top_p, bool) or not isinstance(top_p, (int, float)) or not 0 < top_p <= 1:
        raise EngineError("VALIDATION_FAILED", "top_p must be greater than 0 and at most 1.", status=422)
    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) or not 0 <= temperature <= 2:
        raise EngineError("VALIDATION_FAILED", "temperature must be between 0 and 2.", status=422)
    max_examples = config.get("max_examples")
    if max_examples is not None and (isinstance(max_examples, bool) or not isinstance(max_examples, int) or not 1 <= max_examples <= MAX_EXAMPLES):
        raise EngineError("VALIDATION_FAILED", f"max_examples must be from 1 to {MAX_EXAMPLES}.", status=422)
    save = config.get("save_samples", False)
    if not isinstance(save, bool):
        raise EngineError("VALIDATION_FAILED", "save_samples must be a boolean.", status=422)
    clean = {"dataset_path": str(ds_path), "context_length": context, "max_new_tokens": max_new, "repetitions": repetitions,
             "seed": seed, "temperature": float(temperature), "top_p": float(top_p), "top_k": top_k,
             "threads": threads, "save_samples": save}
    if max_examples is not None:
        clean["max_examples"] = max_examples
    return clean


def _summarize(values: list[float], seed: int) -> dict[str, Any]:
    if not values:
        return {"n": 0, "mean": None, "median": None, "stdev": None, "p95": None,
                "ci95": None, "min": None, "max": None}
    result: dict[str, Any] = {"n": len(values), "mean": fmean(values), "median": median(values),
                              "stdev": stdev(values) if len(values) >= 2 else None,
                              "p95": sorted(values)[math.ceil(0.95 * len(values)) - 1],
                              "ci95": None, "min": min(values), "max": max(values)}
    if len(values) >= 2:
        rng = random.Random(seed)
        means = sorted(fmean(rng.choices(values, k=len(values))) for _ in range(1000))
        result["ci95"] = [means[24], means[974]]
    return result


def _score(row: dict[str, Any], output: str) -> tuple[str, float | None]:
    task = row["task_type"]
    if task == "exact_match":
        return task, exact_match(output, row["reference"])
    if task == "choice_accuracy":
        return task, choice_accuracy(output, row["reference"])
    if task == "token_f1":
        return task, token_f1(output, row["reference"])
    if task == "json_valid":
        return task, float(json_valid(output, row["required_keys"]))
    return task, None


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _Server:
    def __init__(self, ctx: JobContext, server: Path, model: ModelInfo, config: dict[str, Any], log_path: Path):
        self.ctx, self.server, self.model, self.config, self.log_path = ctx, server, model, config, log_path
        self.process: subprocess.Popen | None = None
        self.client: httpx.Client | None = None
        self.stop_monitor = threading.Event()
        self.peak_rss = 0
        self.monitor: threading.Thread | None = None
        self.port = _free_port()

    def __enter__(self) -> _Server:
        args = [str(self.server), "-m", self.model.primary_path, "--host", "127.0.0.1", "--port", str(self.port),
                "-c", str(self.config["context_length"]), "-t", str(self.config["threads"])]
        creationflags = 0
        if sys.platform == "win32":
            creationflags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_file = self.log_path.open("w", encoding="utf-8")
        self.ctx.log("INFO", f"Starting local llama-server for artifact {self.model.primary_path} on loopback port {self.port}.")
        self.process = subprocess.Popen(args, shell=False, stdin=subprocess.DEVNULL, stdout=self.log_file,
                                        stderr=subprocess.STDOUT, cwd=str(Path(self.model.primary_path).parent),
                                        creationflags=creationflags)
        self.client = httpx.Client(base_url=f"http://127.0.0.1:{self.port}", timeout=httpx.Timeout(600, connect=2))
        self.monitor = threading.Thread(target=self._monitor_resources, daemon=True)
        self.monitor.start()
        try:
            deadline = time.monotonic() + min(600, self.ctx.timeout_s)
            while time.monotonic() < deadline:
                self._check_cancel()
                if self.process.poll() is not None:
                    raise EngineError("INFERENCE_SERVER_FAILED", f"llama-server exited during model load. See job log. Exit code: {self.process.returncode}.", status=422)
                try:
                    response = self.client.get("/health", timeout=2)
                    if response.status_code == 200:
                        return self
                except httpx.HTTPError:
                    pass
                self.ctx.progress(None, "Loading comparison model")
                time.sleep(0.25)
            raise EngineError("INFERENCE_SERVER_TIMEOUT", "llama-server did not become healthy within 10 minutes.", status=504)
        except BaseException:
            self.__exit__(*sys.exc_info())
            raise

    def _monitor_resources(self) -> None:
        while not self.stop_monitor.wait(0.25):
            if self.process is None or self.process.poll() is not None:
                continue
            try:
                p = psutil.Process(self.process.pid)
                rss = p.memory_info().rss + sum(c.memory_info().rss for c in p.children(recursive=True))
                self.peak_rss = max(self.peak_rss, rss)
            except psutil.Error:
                continue

    def _check_cancel(self) -> None:
        if self.ctx.cancel_event.is_set():
            raise JobCancelled()

    def generate(self, prompt: str, seed: int) -> dict[str, Any]:
        self._check_cancel()
        assert self.client is not None
        body = {"prompt": prompt, "n_predict": self.config["max_new_tokens"], "temperature": self.config["temperature"],
                "top_p": self.config["top_p"], "top_k": self.config["top_k"], "seed": seed, "stream": True, "cache_prompt": False}
        start = time.perf_counter()
        first = None
        pieces: list[str] = []
        final: dict[str, Any] = {}
        try:
            with self.client.stream("POST", "/completion", json=body) as response:
                if response.status_code >= 400:
                    raise EngineError("INFERENCE_REQUEST_FAILED", f"llama-server rejected a generation request (HTTP {response.status_code}).", status=502)
                for line in response.iter_lines():
                    self._check_cancel()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data or data == "[DONE]":
                        continue
                    try:
                        item = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    text = item.get("content")
                    if isinstance(text, str) and text:
                        if first is None:
                            first = time.perf_counter()
                        pieces.append(text)
                    if item.get("stop") is True or item.get("timings"):
                        final = item
        except httpx.HTTPError as exc:
            raise EngineError("INFERENCE_REQUEST_FAILED", f"Could not complete the local generation request: {type(exc).__name__}.", status=502) from exc
        end = time.perf_counter()
        timings = final.get("timings", {})
        generated = "".join(pieces)
        predicted = int(timings.get("predicted_n", final.get("tokens_predicted", 0)) or 0)
        prompt_tokens = int(timings.get("prompt_n", final.get("tokens_evaluated", 0)) or 0)
        pred_ms = timings.get("predicted_ms")
        prompt_ms = timings.get("prompt_ms")
        return {"output": generated, "latency_s": end - start,
                "ttft_s": (first - start) if first is not None else None,
                "prompt_tokens_per_s": (1000 * prompt_tokens / prompt_ms) if prompt_ms and prompt_tokens else None,
                "generation_tokens_per_s": (1000 * predicted / pred_ms) if pred_ms and predicted else None,
                "generated_tokens": predicted, "prompt_tokens": prompt_tokens}

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop_monitor.set()
        if self.monitor:
            self.monitor.join(timeout=1)
        if self.client:
            self.client.close()
        if self.process and self.process.poll() is None:
            try:
                parent = psutil.Process(self.process.pid)
                processes = parent.children(recursive=True) + [parent]
                for proc in processes:
                    try:
                        proc.terminate()
                    except psutil.NoSuchProcess:
                        pass
                _, alive = psutil.wait_procs(processes, timeout=5)
                for proc in alive:
                    try:
                        proc.kill()
                    except psutil.NoSuchProcess:
                        pass
            except psutil.Error:
                self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.log_file.close()


def run_generation_evaluation(ctx: JobContext, settings: Settings, server: Path, version: str | None,
                              models: list[tuple[str, str, ModelInfo, str]], config: dict[str, Any]) -> dict[str, Any]:
    dataset, dataset_hash, rows, total_dataset_examples = load_generation_dataset(
        settings.data_dir, config["dataset_path"], config.get("max_examples"), config["seed"])
    generations = len(rows) * config["repetitions"] * len(models)
    if generations > MAX_GENERATIONS:
        raise EngineError("EVALUATION_TOO_LARGE", f"This run would generate {generations} outputs; limit is {MAX_GENERATIONS}.", status=422)
    started = time.perf_counter()
    score_values: dict[str, dict[str, dict[str, list[float]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    paired: dict[str, dict[str, dict[tuple[str, int], float]]] = defaultdict(lambda: defaultdict(dict))
    performance: dict[str, dict[str, dict[str, list[float]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    peaks: dict[str, int] = {}
    sample_records: list[dict[str, Any]] = []
    total_steps = generations
    completed = 0
    try:
        for model_index, (model_id, display_name, model, _checksum) in enumerate(models):
            ctx.progress(100.0 * completed / total_steps, f"Loading model {model_index + 1}/{len(models)}")
            with _Server(ctx, server, model, config, ctx.workspace / f"llama-server-{model_index}.log") as runtime:
                for row in rows:
                    for repetition in range(config["repetitions"]):
                        if ctx.cancel_event.is_set():
                            raise JobCancelled()
                        sample_seed = (config["seed"] + (int(hashlib.sha256(row["id"].encode()).hexdigest()[:8], 16) % 1_000_003) + repetition) % (2**31 - 1)
                        result = runtime.generate(row["prompt"], sample_seed)
                        task, value = _score(row, result["output"])
                        record = {"sample_id": row["id"], "repetition": repetition, "task_type": task, "score": value,
                                  "latency_s": result["latency_s"], "ttft_s": result["ttft_s"],
                                  "prompt_tokens_per_s": result["prompt_tokens_per_s"],
                                  "generation_tokens_per_s": result["generation_tokens_per_s"],
                                  "generated_tokens": result["generated_tokens"]}
                        if value is not None:
                            score_values[model_id][task][row["id"]].append(value)
                            paired[model_id][task][(row["id"], repetition)] = value
                        for key in ("latency_s", "ttft_s", "prompt_tokens_per_s", "generation_tokens_per_s"):
                            metric_value = result.get(key)
                            if isinstance(metric_value, (int, float)) and math.isfinite(metric_value):
                                performance[model_id][key][row["id"]].append(float(metric_value))
                        if config["save_samples"]:
                            sample_records.append({"model_id": model_id, **record, "prompt": row["prompt"], "reference": row.get("reference"), "output": result["output"]})
                        completed += 1
                        ctx.progress(100.0 * completed / total_steps, f"Evaluated sample {completed}/{total_steps}")
                        ctx.log("INFO", "EVAL_SAMPLE " + json.dumps({"model_id": model_id, "display_name": display_name,
                                                                     **record}, separators=(",", ":")))
            peaks[model_id] = runtime.peak_rss
    except OSError as exc:
        raise EngineError("INFERENCE_SERVER_START_FAILED", f"Could not start llama-server: {exc}", status=422) from exc

    baseline_id = models[0][0]
    summaries: dict[str, Any] = {}
    for model_id, display_name, model, checksum in models:
        task_results = {}
        for task in sorted({row["task_type"] for row in rows}):
            grouped = score_values[model_id].get(task, {})
            vals = [fmean(samples) for _, samples in sorted(grouped.items())]
            task_results[task] = {"score": _summarize(vals, config["seed"]), "n_generations": sum(map(len, grouped.values())), "definition": {
                "exact_match": "Normalized exact string match; lowercasing, punctuation removal, and whitespace normalization.",
                "choice_accuracy": "Multiple-choice accuracy. Uses the final explicit Answer/Final answer/Option marker when present; otherwise uses an A-D letter at the start of the response. Explanatory text after the choice is ignored.",
                "token_f1": "Unigram token overlap F1; no semantic similarity is inferred.",
                "json_valid": "Whether the output parses to an object and contains every required key.",
                "human_review": "Not automatically scored; review saved samples if opted in."}[task]}
        performance_results = {name: {**_summarize([fmean(samples) for _, samples in sorted(grouped.items())], config["seed"] + i + 101),
                                      "n_generations": sum(map(len, grouped.values()))}
                               for i, (name, grouped) in enumerate(performance[model_id].items())}
        deltas = {}
        if model_id != baseline_id:
            for task, values in paired[model_id].items():
                base_values = paired[baseline_id].get(task, {})
                model_groups: dict[str, list[float]] = defaultdict(list)
                base_groups: dict[str, list[float]] = defaultdict(list)
                for (sid, _rep), value in values.items():
                    model_groups[sid].append(value)
                for (sid, _rep), value in base_values.items():
                    base_groups[sid].append(value)
                common = sorted(set(model_groups) & set(base_groups))
                diffs = [fmean(model_groups[sid]) - fmean(base_groups[sid]) for sid in common]
                if diffs:
                    deltas[task] = {"vs_baseline": _summarize(diffs, config["seed"] + 401), "n_paired": len(diffs),
                                    "direction": "candidate minus baseline; positive is higher for bounded quality scores"}
        summaries[model_id] = {"display_name": display_name, "architecture": model.architecture, "quantization": model.quantization,
                               "checksum_sha256": checksum,
                               "file_size_bytes": model.total_size_bytes, "peak_rss_bytes": peaks.get(model_id),
                               "tasks": task_results, "performance": performance_results, "paired_deltas": deltas,
                               "n_samples": len(rows), "repetitions": config["repetitions"]}
    samples_path = None
    samples_checksum = None
    if config["save_samples"]:
        output = settings.jobs_dir / ctx.job_id / "evaluation-samples.jsonl"
        temp = output.with_suffix(".jsonl.partial")
        temp.parent.mkdir(parents=True, exist_ok=True)
        with temp.open("w", encoding="utf-8", newline="\n") as stream:
            for record in sample_records:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        temp.replace(output)
        samples_path, samples_checksum = str(output), sha256_file(output)
    compare = {"dataset_sha256": dataset_hash, "sample_ids": [row["id"] for row in rows],
               "models": [{"artifact_id": model_id, "checksum_sha256": checksum, "architecture": model.architecture,
                           "quantization": model.quantization, "file_size_bytes": model.total_size_bytes}
                          for model_id, _name, model, checksum in models],
               "repetitions": config["repetitions"],
               "seed": config["seed"], "temperature": config["temperature"], "top_p": config["top_p"], "top_k": config["top_k"],
               "max_new_tokens": config["max_new_tokens"], "context_length": config["context_length"],
               "tool_version": version}
    return {"kind": "generation_evaluation", "metric_suite": sorted({row["task_type"] for row in rows}),
            "dataset": {"path": str(dataset), "sha256": dataset_hash, "n_samples": len(rows),
                        "total_examples": total_dataset_examples, "sampling": "all" if len(rows) == total_dataset_examples else "deterministic reservoir sample"},
            "baseline_model_id": baseline_id, "config": config, "comparability": compare,
            "config_fingerprint": config_fingerprint(compare), "models": summaries,
            "hardware": detect_hardware().model_dump(), "tool": "llama-server", "tool_version": compare["tool_version"],
            "elapsed_s": time.perf_counter() - started,
            "bootstrap": {"method": "nonparametric percentile bootstrap of the mean", "resamples": 1000, "ci": 0.95,
                          "paired_delta": "paired by sample id and repetition; candidate minus baseline"},
            "unavailable_metrics": {"gpu_utilization": "not sampled by this engine build"},
            "samples_file": samples_path, "samples_sha256": samples_checksum,
            "privacy": "Prompts and generations are not included in job results or logs; sample export is written only when opted in."}
