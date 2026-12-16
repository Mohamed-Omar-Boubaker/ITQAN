"""Real ExLlamaV2 EXL2 conversion workflow (NVIDIA CUDA only)."""
from __future__ import annotations

import hashlib
import json
import os
import queue
import shutil
import subprocess
import threading
import time
from pathlib import Path

from ...adapters.base.model_info import ModelFormat
from ...adapters.base.registry import default_adapter_registry
from ...core.errors import EngineError, JobCancelled
from ...core.hardware import HardwareInfo, detect_hardware
from ...core.path_guard import resolve_within, sanitize_filename
from ...core.settings import Settings, get_settings
from ...utils.files import free_bytes
from ..base.engine import Engine, EngineStatus, ExecutionResult, JobContext
from ..base.operation import (CompatibilityEntry, CompatibilityStatus, ExecutionPlan, ExecutionStep,
                              OperationDescriptor, OperationKind, OutputTarget, ResourceEstimate,
                              ValidationResult)
from ..base.param_spec import ParamOption, ParamSpec, ParamType, validate_params


class Exl2Engine(Engine):
    id, display_name = "exllamav2", "EXL2 (ExLlamaV2)"
    operation_id = "quantize_exl2"
    operation_label = "Quantize to EXL2"
    operation_description = "CUDA accelerated, calibration-aware variable-bit ExL2 quantization of a full Hugging Face Safetensors model."
    implemented = True

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._ready_cache: tuple[float, bool, str | None] = (0.0, False, None)

    @property
    def tool_root(self) -> Path:
        return self.settings.data_dir / "tools" / "exllamav2"

    @property
    def python(self) -> Path:
        return self.tool_root / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    @property
    def converter(self) -> Path:
        return self.tool_root / "source" / "convert.py"

    def _ready(self) -> tuple[bool, str | None]:
        if not self.python.is_file() or not self.converter.is_file():
            return False, None
        checked, ready, version = self._ready_cache
        if time.monotonic() - checked < 20:
            return ready, version
        try:
            run = subprocess.run([str(self.python), "-c", "import torch, exllamav2; print(exllamav2.__version__ if hasattr(exllamav2, '__version__') else 'installed'); print(torch.cuda.is_available())"],
                                 capture_output=True, text=True, timeout=15, check=False)
            lines = run.stdout.strip().splitlines()
            if run.returncode == 0 and len(lines) >= 2 and lines[-1].strip().lower() == "true":
                self._ready_cache = (time.monotonic(), True, lines[0].strip())
                return True, lines[0].strip()
        except (OSError, subprocess.SubprocessError):
            pass
        self._ready_cache = (time.monotonic(), False, None)
        return False, None

    def status(self) -> EngineStatus:
        ready, version = self._ready()
        gpu = detect_hardware().cuda_available
        problems = []
        if not gpu:
            problems.append("No NVIDIA CUDA GPU is detected. EXL2 quantization cannot run on CPU.")
        if not ready:
            problems.append("ExLlamaV2's isolated CUDA converter is not installed. Use Settings on a compatible NVIDIA system to prepare it.")
        return EngineStatus(id=self.id, name=self.display_name, installed=ready, version=version,
                            implemented=True, problems=problems,
                            details={"needs_cuda": True, "execution_device": "NVIDIA CUDA", "converter": str(self.converter),
                                     "python": str(self.python), "setup_available": gpu})

    def operations(self) -> list[OperationDescriptor]:
        return [OperationDescriptor(id=self.operation_id, kind=OperationKind.QUANTIZE, engine_id=self.id,
            label=self.operation_label, description=self.operation_description,
            input_formats=[ModelFormat.SAFETENSORS], output_format=ModelFormat.EXL2,
            params=[
                ParamSpec(key="bits", label="Target average bits per weight", type=ParamType.NUMBER, required=True,
                          default=4.0, minimum=2.0, maximum=8.0, group="quantization",
                          description="EXL2 target bitrate (BPW); lower values save VRAM with greater quality loss."),
                ParamSpec(key="head_bits", label="Output head bits", type=ParamType.ENUM, required=True, default="6",
                          options=[ParamOption(value=v, label=f"{v}-bit") for v in ("2", "3", "4", "5", "6", "8")], group="quantization"),
                ParamSpec(key="calibration_path", label="Calibration dataset (optional)", type=ParamType.PATH,
                          description="Optional .txt, .jsonl, or .parquet file. ITQAN converts text files to Parquet for the converter. If omitted, ExLlamaV2 uses its built-in general-purpose corpus.", group="calibration"),
                ParamSpec(key="dataset_rows", label="Calibration rows", type=ParamType.INTEGER, required=True, default=100,
                          minimum=1, maximum=2048, group="calibration"),
                ParamSpec(key="context_length", label="Tokens per sample", type=ParamType.INTEGER, required=True, default=2048,
                          minimum=128, maximum=2048, group="calibration"),
            ])]

    def evaluate(self, model, hw: HardwareInfo) -> list[CompatibilityEntry]:
        op = self.operations()[0]
        reasons: list[str] = []
        warnings: list[str] = []
        if model.format is not ModelFormat.SAFETENSORS:
            reasons.append("Input must be a full-precision Hugging Face Safetensors model directory.")
        if not model.is_directory or model.adapter_only:
            reasons.append("A complete model directory is required; a single file or adapter is not supported.")
        if not model.complete or model.has_errors or model.config_present is not True or model.tokenizer_present is not True:
            reasons.append("The model folder must pass inspection and include config.json, tokenizer files, and all weight shards.")
        if model.multimodal:
            reasons.append("Multimodal architectures are not supported by this converter workflow.")
        if not hw.cuda_available:
            reasons.append("No NVIDIA CUDA GPU detected. EXL2 requires CUDA and has no CPU execution mode.")
        ready, _ = self._ready()
        if not ready:
            reasons.append("The isolated ExLlamaV2 CUDA converter is not installed. Install it from Settings on a compatible GPU machine.")
        if model.total_size_bytes and model.total_size_bytes > hw.ram_available_bytes * 0.8:
            warnings.append("Model files exceed 80% of available system RAM; conversion may exhaust memory.")
        if not reasons and not warnings:
            warnings.append("Conversion also needs substantial free VRAM; the model may exceed this GPU even when a CUDA device is detected.")
        if not reasons:
            warnings.append("Architecture support depends on the installed ExLlamaV2 converter; an unsupported architecture can still fail when loaded for conversion.")
        return [CompatibilityEntry(engine_id=self.id, engine_name=self.display_name, operation=op,
                                   status=CompatibilityStatus.UNAVAILABLE if reasons else CompatibilityStatus.AVAILABLE_WITH_WARNINGS,
                                   reasons=reasons, warnings=warnings if not reasons else [])]

    def _data_root(self) -> Path:
        return self.settings.data_dir

    def validate(self, operation_id, model, config, output, hw: HardwareInfo) -> ValidationResult:
        errors: list[str] = []
        if operation_id != self.operation_id: errors.append(f"Unknown operation '{operation_id}' for EXL2.")
        entry = self.evaluate(model, hw)[0]
        errors.extend(entry.reasons)
        clean, param_errors = validate_params(self.operations()[0].params, config)
        errors.extend(param_errors)
        source = final = calibration = None
        try:
            source = resolve_within(self._data_root(), model.primary_path)
            if not source.is_dir(): errors.append("Safetensors model directory does not exist.")
            final_dir = resolve_within(self._data_root(), output.dir)
            name = sanitize_filename(output.filename)
            final = final_dir / name
            if source == final or source in final.parents: errors.append("Output cannot replace or be placed inside the source model.")
            if final.exists() and not output.overwrite: errors.append("Output directory already exists and overwrite is disabled.")
            raw_calibration = clean.get("calibration_path")
            if raw_calibration:
                calibration = resolve_within(self._data_root(), raw_calibration)
                if not calibration.is_file(): errors.append("Calibration dataset does not exist.")
                elif calibration.suffix.lower() not in {".parquet", ".txt", ".jsonl"}: errors.append("EXL2 calibration input must be .parquet, .txt, or .jsonl.")
        except EngineError as exc:
            errors.append(exc.message)
        estimate = self.estimate_resources(operation_id, model, clean)
        if final is not None and free_bytes(final.parent) < (estimate.disk_bytes or 0): errors.append("Insufficient free disk space for the estimated EXL2 output and working files.")
        plan = None
        if not errors and source and final:
            args = [str(self.python), str(self.converter), "-i", str(source), "-o", "<job-workspace>/exl2-work", "-nr", "-cf", "<staging-output>", "-b", str(clean.get("bits", 4.0))]
            if calibration: args.extend(["-c", str(calibration)])
            plan = ExecutionPlan(operation_id=operation_id, engine_id=self.id, engine_version=self._version(),
                steps=[ExecutionStep(name="EXL2 conversion", description="Measure layer error, solve mixed-precision allocation, quantize weights on NVIDIA CUDA, and compile a complete EXL2 model directory.", args=args)],
                staging_path="<jobs>/<job-id>/staging/exl2", final_path=str(final), input_path=str(source))
        return ValidationResult(valid=not errors, errors=errors, warnings=entry.warnings, clean_config=clean,
                                plan=plan, estimate=estimate)

    def estimate_resources(self, operation_id, model, config) -> ResourceEstimate:
        size = model.total_size_bytes or 0
        return ResourceEstimate(disk_bytes=int(size * 2.2), ram_bytes=int(size * 1.5), assumptions=[
            "Disk estimate reserves space for source, quantized output, and converter work files.",
            "VRAM demand depends on model architecture/width and is not reliably inferred from file size. ExLlamaV2 documents roughly 8 GB VRAM and 16 GB RAM for a 7B model."])

    def _version(self) -> str | None:
        ready, version = self._ready()
        return version if ready else None

    @staticmethod
    def _prepare_calibration(source: Path, target: Path) -> Path:
        if source.suffix.lower() == ".parquet": return source
        try:
            raw = source.read_text(encoding="utf-8-sig")
            values: list[str] = []
            if source.suffix.lower() == ".jsonl":
                for line_no, line in enumerate(raw.splitlines(), 1):
                    if not line.strip(): continue
                    row = json.loads(line)
                    if isinstance(row, str): value = row
                    elif isinstance(row, dict): value = next((row[k] for k in ("text", "content", "prompt", "input") if isinstance(row.get(k), str)), None)
                    else: value = None
                    if value and value.strip(): values.append(value.strip())
                    elif value is None: raise ValueError(f"JSONL row {line_no} has no text/content/prompt/input field.")
            else:
                values = [part.strip() for part in raw.split("\n\n") if part.strip()]
                if len(values) < 2: values = [part.strip() for part in raw.splitlines() if part.strip()]
            if not values: raise ValueError("No calibration text samples were found.")
            import pyarrow as pa
            import pyarrow.parquet as pq
            target.parent.mkdir(parents=True, exist_ok=True)
            pq.write_table(pa.table({"text": values}), target)
            return target
        except (OSError, UnicodeError, ValueError, TypeError, ImportError) as exc:
            raise EngineError("CALIBRATION_INVALID", f"Could not prepare EXL2 calibration data: {exc}", status=422) from exc

    def execute(self, ctx: JobContext, operation_id: str, model, config, output: OutputTarget) -> ExecutionResult:
        started = time.monotonic()
        valid = self.validate(operation_id, model, config, output, detect_hardware())
        if not valid.valid:
            raise EngineError("VALIDATION_FAILED", "; ".join(valid.errors), details={"errors": valid.errors}, status=422)
        source, final = Path(valid.plan.input_path), Path(valid.plan.final_path)
        stage = ctx.workspace / "staging" / "exl2-output"
        work = ctx.workspace / "exl2-work"
        shutil.rmtree(stage, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)
        stage.parent.mkdir(parents=True, exist_ok=True)
        work.mkdir(parents=True, exist_ok=True)
        args = [str(self.python), str(self.converter), "-i", str(source), "-o", str(work), "-nr", "-cf", str(stage),
                "-b", str(valid.clean_config["bits"]), "-hb", str(int(valid.clean_config["head_bits"])),
                "-r", str(valid.clean_config["dataset_rows"]), "-l", str(valid.clean_config["context_length"]), "-so"]
        if valid.clean_config.get("calibration_path"):
            calibration = resolve_within(self._data_root(), valid.clean_config["calibration_path"])
            prepared = self._prepare_calibration(calibration, ctx.workspace / "calibration.parquet")
            args.extend(["-c", str(prepared)])
        env = {**os.environ, "PYTHONUNBUFFERED": "1"}
        ctx.log("INFO", f"Starting ExLlamaV2 EXL2 conversion at {valid.clean_config['bits']} BPW on NVIDIA CUDA.")
        proc = subprocess.Popen(args, cwd=str(self.tool_root / "source"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, bufsize=1, env=env)
        lines: queue.Queue[str | None] = queue.Queue()
        def read_output() -> None:
            try:
                assert proc.stdout is not None
                for line in proc.stdout: lines.put(line.rstrip())
            finally: lines.put(None)
        threading.Thread(target=read_output, daemon=True).start()
        finished = False
        try:
            while proc.poll() is None or not finished:
                if ctx.cancel_event.is_set():
                    proc.terminate()
                    try: proc.wait(timeout=10)
                    except subprocess.TimeoutExpired: proc.kill()
                    raise JobCancelled()
                if time.monotonic() - started > ctx.timeout_s:
                    proc.kill()
                    raise EngineError("QUANTIZATION_TIMEOUT", "EXL2 conversion exceeded the configured job timeout.", status=408)
                try: line = lines.get(timeout=0.3)
                except queue.Empty: continue
                if line is None: finished = True
                elif line:
                    ctx.log("INFO", line[:2000])
                    low = line.lower()
                    if "measur" in low: ctx.progress(None, "Measuring quantization error on CUDA")
                    elif "optim" in low or "solv" in low: ctx.progress(None, "Allocating layer bitrates")
                    elif "quantiz" in low: ctx.progress(None, "Quantizing and compiling EXL2 weights on CUDA")
                    elif "tokeniz" in low: ctx.progress(None, "Preparing calibration samples")
            code = proc.wait()
        finally:
            if proc.poll() is None: proc.kill()
            if proc.stdout: proc.stdout.close()
        if code != 0:
            raise EngineError("QUANTIZATION_FAILED", "ExLlamaV2 conversion failed. See the job log for the CUDA, architecture, or memory error.", details={"returncode": code}, status=500)
        adapter = next(a for a in default_adapter_registry().adapters if a.format is ModelFormat.EXL2)
        if not stage.is_dir(): raise EngineError("OUTPUT_INVALID", "Converter completed without an EXL2 output directory.", status=500)
        info = adapter.inspect(stage)
        if not info.files or info.has_errors or not info.complete or info.format is not ModelFormat.EXL2:
            raise EngineError("OUTPUT_INVALID", "EXL2 output failed model inspection and was not published.", status=500)
        ctx.progress(90, "Publishing inspected EXL2 model")
        final.parent.mkdir(parents=True, exist_ok=True)
        backup = final.with_name(final.name + ".old-" + ctx.job_id[:8])
        if final.exists():
            if not output.overwrite: raise EngineError("OUTPUT_EXISTS", "Output directory exists; overwrite is disabled.", status=409)
            os.replace(final, backup)
        try: os.replace(stage, final)
        except Exception:
            if backup.exists() and not final.exists(): os.replace(backup, final)
            raise
        if backup.exists(): shutil.rmtree(backup, ignore_errors=True)
        final_info = adapter.inspect(final)
        digest = hashlib.sha256()
        for file in sorted(p for p in final.rglob("*") if p.is_file()):
            digest.update(file.relative_to(final).as_posix().encode("utf-8"))
            with file.open("rb") as stream:
                while block := stream.read(8 * 1024 * 1024): digest.update(block)
        ctx.progress(100, "Done")
        return ExecutionResult(output_path=str(final), output_info=final_info, checksum_sha256=digest.hexdigest(),
            elapsed_s=time.monotonic() - started, engine_id=self.id, engine_version=self._version(), operation_id=operation_id,
            commands=[args], stats={"config": valid.clean_config, "source_size_bytes": model.total_size_bytes,
                                  "output_size_bytes": final_info.total_size_bytes, "execution_device": "NVIDIA CUDA"})
