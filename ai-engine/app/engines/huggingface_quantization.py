"""CPU-capable GPTQ and AWQ quantization through the isolated GPTQModel runtime."""
from __future__ import annotations

import hashlib
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from ..adapters.base.model_info import ModelFormat
from ..adapters.base.registry import default_adapter_registry
from ..core.errors import EngineError, JobCancelled
from ..core.hardware import HardwareInfo, detect_hardware
from ..core.path_guard import resolve_within, sanitize_filename
from ..core.settings import Settings, get_settings
from ..utils.files import free_bytes
from ..engines.base.engine import Engine, EngineStatus, ExecutionResult, JobContext
from ..engines.base.operation import (CompatibilityEntry, CompatibilityStatus, ExecutionPlan, ExecutionStep,
                                      OperationDescriptor, OperationKind, OutputTarget, ResourceEstimate,
                                      ValidationResult)
from ..engines.base.param_spec import ParamOption, ParamSpec, ParamType, validate_params


class HuggingFaceQuantizationEngine(Engine):
    needs_cuda = False
    input_formats = (ModelFormat.SAFETENSORS,)
    implemented = True
    tool_id = "gptqmodel"
    _cache_lock = threading.Lock()
    _status_cache: tuple[float, bool, str | None] = (0.0, False, None)

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @property
    def python(self) -> Path:
        suffix = "Scripts/python.exe" if os.name == "nt" else "bin/python"
        return self.settings.data_dir / "tools" / "gptqmodel-env" / suffix

    def operations(self) -> list[OperationDescriptor]:
        return [OperationDescriptor(id=self.operation_id, kind=OperationKind.QUANTIZE, engine_id=self.id,
            label=self.operation_label, description=self.operation_description,
            input_formats=[ModelFormat.SAFETENSORS], output_format=self.output_format,
            params=[
                ParamSpec(key="calibration_path", label="Calibration text file", type=ParamType.PATH, required=True,
                    description="Relative to the local ITQAN data folder. Accepts .txt, .json or .jsonl with representative text samples."),
                ParamSpec(key="bits", label="Weight bits", type=ParamType.ENUM, required=True, default="4",
                    options=[ParamOption(value=v, label=f"{v}-bit") for v in ("2", "3", "4", "8")], group="quantization"),
                ParamSpec(key="group_size", label="Group size", type=ParamType.ENUM, required=True, default="128",
                    options=[ParamOption(value=v, label=v) for v in ("32", "64", "128")], group="quantization"),
                ParamSpec(key="calibration_examples", label="Calibration samples", type=ParamType.INTEGER, required=True,
                    default=64, minimum=2, maximum=1024, group="calibration"),
                ParamSpec(key="context_length", label="Maximum calibration tokens", type=ParamType.INTEGER, required=True,
                    default=512, minimum=128, maximum=2048, group="calibration"),
            ])]

    def _tool_ready(self) -> tuple[bool, str | None]:
        exe = self.python
        env_dir = exe.parent.parent if os.name == "nt" else exe.parent.parent
        pkg = env_dir / "Lib" / "site-packages" / "gptqmodel" if os.name == "nt" else env_dir / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages" / "gptqmodel"
        if not exe.is_file() or not pkg.exists():
            return False, None
        now = time.monotonic()
        with self._cache_lock:
            when, ready, version = self._status_cache
            if now - when < 20:
                return ready, version
            try:
                result = subprocess.run([str(exe), "-c", "import importlib.metadata as m; print(m.version('gptqmodel'))"],
                                        capture_output=True, text=True, timeout=10, check=False)
                ready = result.returncode == 0
                version = result.stdout.strip() if ready else None
            except (OSError, subprocess.SubprocessError):
                ready, version = False, None
            self._status_cache = (now, ready, version)
            return ready, version

    def status(self) -> EngineStatus:
        ready, version = self._tool_ready()
        problems = [] if ready else ["GPTQModel CPU runtime is not installed. Open Settings and choose Install CPU quantization tools."]
        return EngineStatus(id=self.id, name=self.display_name, installed=ready, version=version,
                            implemented=True, problems=problems,
                            details={"required_modules": ["gptqmodel", "torch"], "needs_cuda": False,
                                     "execution_device": "CPU", "tool_runtime": str(self.python),
                                     "shared_tool": self.tool_id})

    def evaluate(self, model, hw: HardwareInfo) -> list[CompatibilityEntry]:
        op = self.operations()[0]
        reasons: list[str] = []
        warnings: list[str] = []
        if model.format not in self.input_formats:
            reasons.append("Input must be a full-precision Hugging Face Safetensors model directory.")
        if not model.is_directory or model.adapter_only:
            reasons.append("A full Hugging Face model folder is required; a lone weight file or adapter is not enough.")
        if not model.complete or model.has_errors:
            reasons.append("The model is incomplete or failed inspection.")
        if model.config_present is not True or model.tokenizer_present is not True:
            reasons.append("The model folder must include config.json and tokenizer files.")
        if model.multimodal:
            reasons.append("Multimodal model architectures are not supported by this local CPU workflow.")
        ready, _ = self._tool_ready()
        if not ready:
            reasons.append("GPTQModel CPU runtime is not installed. Install it from Settings.")
        if model.total_size_bytes and model.total_size_bytes > hw.ram_available_bytes * 0.75:
            warnings.append("The checkpoint is larger than 75% of currently available RAM; CPU quantization may run out of memory or take a long time.")
        if not reasons and not warnings:
            warnings.append("CPU quantization is supported; it can take a long time and requires representative calibration text.")
        status = CompatibilityStatus.UNAVAILABLE if reasons else CompatibilityStatus.AVAILABLE_WITH_WARNINGS
        return [CompatibilityEntry(engine_id=self.id, engine_name=self.display_name, operation=op,
                                   status=status, reasons=reasons, warnings=warnings if not reasons else [])]

    def _read_calibration(self, path: Path, maximum: int) -> list[str]:
        try:
            raw = path.read_text(encoding="utf-8-sig")
            if path.suffix.lower() in {".json", ".jsonl"}:
                parsed = [json.loads(line) for line in raw.splitlines() if line.strip()] if path.suffix.lower() == ".jsonl" else json.loads(raw)
                values: list[str] = []
                def collect(value):
                    if isinstance(value, str):
                        if len(value.strip()) >= 20: values.append(value.strip())
                    elif isinstance(value, dict):
                        for key in ("text", "content", "prompt", "input", "instruction"):
                            if isinstance(value.get(key), str):
                                collect(value[key]); return
                        for item in value.values(): collect(item)
                    elif isinstance(value, list):
                        for item in value: collect(item)
                collect(parsed)
            else:
                paragraphs = [part.strip() for part in raw.split("\n\n") if len(part.strip()) >= 20]
                values = paragraphs if len(paragraphs) > 1 else [part.strip() for part in raw.splitlines() if len(part.strip()) >= 20]
        except (OSError, UnicodeError, ValueError, TypeError) as exc:
            raise EngineError("CALIBRATION_INVALID", f"Could not read calibration text: {exc}", status=422) from exc
        # Stable de-duplication bounds CPU time and avoids repeated rows overweighting calibration.
        return list(dict.fromkeys(values))[:maximum]

    def validate(self, operation_id, model, config, output, hw: HardwareInfo) -> ValidationResult:
        errors: list[str] = []
        if operation_id != self.operation_id:
            errors.append(f"Unknown operation '{operation_id}' for engine {self.id}.")
        entry = self.evaluate(model, hw)[0]
        errors.extend(entry.reasons)
        clean, param_errors = validate_params(self.operations()[0].params, config)
        errors.extend(param_errors)
        source = final = dataset = None
        try:
            source = resolve_within(self.settings.data_dir, model.primary_path)
            if not source.is_dir(): errors.append("Source must be a model directory.")
            dataset = resolve_within(self.settings.data_dir, clean.get("calibration_path", ""))
            if not dataset.is_file(): errors.append("Calibration text file was not found inside the ITQAN data folder.")
            elif dataset.suffix.lower() not in {".txt", ".json", ".jsonl"}:
                errors.append("Calibration file must be .txt, .json, or .jsonl.")
            elif dataset.stat().st_size > 256 * 1024 * 1024:
                errors.append("Calibration file is over the 256 MiB safety limit.")
            elif not param_errors:
                samples = self._read_calibration(dataset, clean["calibration_examples"])
                if len(samples) < 2:
                    errors.append("Calibration file needs at least two text samples (each at least 20 characters).")
            out_dir = resolve_within(self.settings.data_dir, output.dir)
            name = sanitize_filename(output.filename)
            final = out_dir / name
            if final == source or source in final.parents:
                errors.append("Output cannot overwrite or be nested inside the source model.")
            if final.exists() and not output.overwrite:
                errors.append(f"Output directory already exists: {final.name}. Choose another output name.")
        except EngineError as exc:
            errors.append(exc.message)
        except (KeyError, OSError) as exc:
            errors.append(f"Invalid model, output, or calibration path: {exc}")
        estimate = self.estimate_resources(operation_id, model, clean)
        if final and free_bytes(final.parent) < (estimate.disk_bytes or 0):
            errors.append("Insufficient disk space for the estimated model output and temporary files.")
        plan = None
        if not errors and source and dataset and final:
            args = [str(self.python), str(Path(__file__).with_name("gptqmodel_worker.py")),
                    "--engine", self.id, "--source", str(source), "--calibration", str(dataset),
                    "--output", "<job-staging>", "--config", "<job-config.json>"]
            plan = ExecutionPlan(operation_id=operation_id, engine_id=self.id, engine_version=self._tool_ready()[1],
                                 steps=[ExecutionStep(name=f"CPU {self.display_name} quantization",
                                                      description="Load the local Safetensors checkpoint, calibrate it, quantize weights and validate an independent output.",
                                                      args=args)], staging_path="<job-workspace>/output",
                                 final_path=str(final), input_path=str(source))
        warnings = [*entry.warnings]
        return ValidationResult(valid=not errors, errors=errors, warnings=warnings, clean_config=clean,
                                plan=plan, estimate=estimate)

    def estimate_resources(self, operation_id, model, config) -> ResourceEstimate:
        size = model.total_size_bytes or 0
        return ResourceEstimate(disk_bytes=int(size * 1.5), ram_bytes=int(size * 2.5), assumptions=[
            "CPU-only estimate: memory use varies with architecture, layer size and calibration length.",
            "Requires the source checkpoint, temporary tensors and a separate quantized checkpoint.",
            f"Calibration is limited to {config.get('calibration_examples', 64)} examples of up to {config.get('context_length', 512)} tokens."])

    def execute(self, ctx: JobContext, operation_id, model, config, output: OutputTarget) -> ExecutionResult:
        started = time.monotonic()
        valid = self.validate(operation_id, model, config, output, detect_hardware())
        if not valid.valid:
            raise EngineError("VALIDATION_FAILED", "; ".join(valid.errors), details={"errors": valid.errors}, status=422)
        source = Path(valid.plan.input_path)
        final = Path(valid.plan.final_path)
        stage = ctx.workspace / "output"
        stage.mkdir(parents=True, exist_ok=False)
        config_file = ctx.workspace / "quantization-config.json"
        dataset = resolve_within(self.settings.data_dir, config["calibration_path"])
        samples = self._read_calibration(dataset, config["calibration_examples"])
        config_file.write_text(json.dumps({"bits": config["bits"], "group_size": config["group_size"],
                                           "context_length": config["context_length"], "samples": samples}, ensure_ascii=False), encoding="utf-8")
        cmd = [str(self.python), str(Path(__file__).with_name("gptqmodel_worker.py")), "--engine", self.id,
               "--source", str(source), "--output", str(stage), "--config", str(config_file)]
        ctx.log("INFO", f"Starting {self.display_name} on CPU with {len(samples)} calibration samples.")
        ctx.progress(1.0, "Loading CPU quantization runtime")
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                                cwd=str(ctx.workspace), env={**os.environ, "HF_HUB_DISABLE_TELEMETRY": "1"})
        lines: queue.Queue[str | None] = queue.Queue()
        def consume() -> None:
            try:
                for line in proc.stdout:
                    lines.put(line.rstrip())
            finally:
                lines.put(None)
        threading.Thread(target=consume, daemon=True).start()
        try:
            while proc.poll() is None or not lines.empty():
                if ctx.cancel_event.wait(0.1):
                    proc.terminate()
                    try: proc.wait(timeout=10)
                    except subprocess.TimeoutExpired: proc.kill()
                    raise JobCancelled()
                if time.monotonic() - started > ctx.timeout_s:
                    proc.kill()
                    raise EngineError("QUANTIZATION_TIMEOUT", "Quantization exceeded the configured job timeout.", status=408)
                try: line = lines.get(timeout=0.2)
                except queue.Empty: continue
                if line is None:
                    continue
                if line:
                    ctx.log("INFO", line[:2000])
                    if "quantiz" in line.lower(): ctx.progress(None, "Quantizing model weights on CPU")
                    elif "save" in line.lower(): ctx.progress(None, "Saving quantized model")
            code = proc.wait()
        finally:
            if proc.poll() is None: proc.kill()
            if proc.stdout: proc.stdout.close()
        if code != 0:
            raise EngineError("QUANTIZATION_FAILED", "GPTQModel CPU workflow failed. Open the job logs for the underlying model/backend error.",
                              details={"returncode": code}, status=500)
        if not any(stage.glob("*.safetensors")):
            raise EngineError("OUTPUT_INVALID", "Quantizer completed without producing a Safetensors checkpoint.", status=500)
        fmt = ModelFormat.GPTQ if self.output_format is ModelFormat.GPTQ else ModelFormat.AWQ
        # Use the adapter selected by format, then require the output metadata to identify the expected quantizer.
        adapters = default_adapter_registry().adapters
        adapter = next(a for a in adapters if a.format is fmt)
        info = adapter.inspect(stage)
        if not info.files or info.has_errors or not info.complete:
            raise EngineError("OUTPUT_INVALID", "Quantized output failed model inspection; it was not published.", status=500)
        if info.format is not fmt:
            raise EngineError("OUTPUT_FORMAT_MISMATCH", f"The runtime output was identified as {info.format.value}, expected {fmt.value}.", status=500)
        ctx.progress(90, "Publishing validated model")
        final.parent.mkdir(parents=True, exist_ok=True)
        if final.exists():
            if not output.overwrite:
                raise EngineError("OUTPUT_EXISTS", "Output exists; overwrite is disabled.", status=409)
            shutil.rmtree(final)
        os.replace(stage, final)
        final_info = adapter.inspect(final)
        digest = hashlib.sha256()
        for file in sorted(p for p in final.rglob("*") if p.is_file()):
            digest.update(file.relative_to(final).as_posix().encode("utf-8"))
            with file.open("rb") as stream:
                while block := stream.read(8 * 1024 * 1024): digest.update(block)
        ctx.progress(100, "Done")
        return ExecutionResult(output_path=str(final), output_info=final_info, checksum_sha256=digest.hexdigest(),
                               elapsed_s=time.monotonic() - started, engine_id=self.id,
                               engine_version=valid.plan.engine_version, operation_id=operation_id,
                               commands=[cmd], stats={"config": {k: v for k, v in config.items() if not k.startswith("_")},
                                                    "calibration_samples": len(samples), "execution_device": "CPU",
                                                    "source_size_bytes": model.total_size_bytes,
                                                    "output_size_bytes": final_info.total_size_bytes})
