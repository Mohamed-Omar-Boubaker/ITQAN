from __future__ import annotations

import os
import shutil
import threading
import time
from pathlib import Path
from typing import Any

from ...adapters.base.model_info import ModelFormat, ModelInfo
from ...adapters.gguf.adapter import GgufAdapter
from ...adapters.gguf.types import UNQUANTIZED_TYPES
from ...core.errors import EngineError
from ...core.hardware import HardwareInfo, detect_hardware
from ...core.path_guard import resolve_within, sanitize_filename
from ...core.settings import Settings
from ...quantization.pipeline import finalize_gguf, run_step
from ...utils.files import atomic_publish, free_bytes
from ...utils.hashing import sha256_file
from ..base.engine import Engine, EngineStatus, ExecutionResult, JobContext
from ..base.operation import (
    CompatibilityEntry,
    CompatibilityStatus,
    ExecutionPlan,
    ExecutionStep,
    OperationDescriptor,
    OperationKind,
    OutputTarget,
    Preset,
    ResourceEstimate,
    ValidationResult,
)
from ..base.param_spec import ParamOption, ParamSpec, ParamType, validate_params
from . import convert_hf, quantize
from .detect import LlamaCppToolchain, detect

OP_QUANTIZE, OP_COPY, OP_CONVERT = "quantize_gguf", "copy_gguf", "convert_hf_to_gguf"
OP_CONVERT_QUANT = "convert_and_quantize_hf"
_INTERMEDIATE_TYPES = ("f32", "f16", "bf16")
_GGML_TENSOR_TYPES = ["F32", "F16", "BF16", "Q8_0", "Q6_K", "Q5_K", "Q4_K"]
_PRESET_PREFS = {"quality": ["Q8_0", "Q6_K", "Q5_K_M"], "balanced": ["Q5_K_M", "Q4_K_M"], "compact": ["Q3_K_M", "Q4_K_S", "Q2_K"]}
_PRESET_TEXT = {"quality": "Closest to the original; largest file.", "balanced": "Good quality/size trade-off.", "compact": "Smallest practical size; more quality loss."}


class LlamaCppEngine(Engine):
    id = "llamacpp"
    display_name = "llama.cpp"

    def __init__(self, settings: Settings):
        self._s = settings
        self._tc: LlamaCppToolchain | None = None
        self._lock = threading.Lock()

    # ---------------- detection ----------------
    def toolchain(self, refresh: bool = False) -> LlamaCppToolchain:
        with self._lock:
            if self._tc is None or refresh:
                self._tc = detect(self._s)
            return self._tc

    def status(self) -> EngineStatus:
        tc = self.toolchain()
        return EngineStatus(
            id=self.id, name=self.display_name, installed=tc.quantize is not None, version=tc.version, implemented=True,
            problems=list(tc.problems),
            details={
                "quantize": str(tc.quantize) if tc.quantize else None, "cli": str(tc.cli) if tc.cli else None,
                "server": str(tc.server) if tc.server else None, "imatrix": str(tc.imatrix) if tc.imatrix else None,
                "bench": str(tc.bench) if tc.bench else None, "perplexity": str(tc.perplexity) if tc.perplexity else None,
                "convert_script": str(tc.convert_script) if tc.convert_script else None,
                "converter_python": str(tc.converter_python) if tc.converter_python else None,
                "quant_types": [t.name for t in tc.quant_types], "supports_copy": tc.supports_copy,
                "quantize_flags": sorted(tc.quantize_flags),
                "converter_architectures_count": len(tc.converter_architectures),
                "converter_outtypes": tc.converter_outtypes, "converter_missing_modules": tc.converter_missing_modules,
            })

    # ---------------- operation descriptors ----------------
    def operations(self) -> list[OperationDescriptor]:
        tc = self.toolchain()
        hw_threads = max(1, os.cpu_count() or 1)
        names = [t.name for t in tc.quant_types]
        ops: list[OperationDescriptor] = []

        qparams = [
            ParamSpec(key="quant_type", label="Quantization type", type=ParamType.ENUM, required=True, group="quantization",
                      description="Types reported by the installed llama-quantize.",
                      options=[ParamOption(value=t.name, label=t.name, description=t.description or None) for t in tc.quant_types]),
            ParamSpec(key="threads", label="CPU threads", type=ParamType.INTEGER, minimum=1, maximum=hw_threads, group="runtime",
                      description="Leave empty to let llama.cpp decide."),
        ]
        f = tc.quantize_flags
        if "--allow-requantize" in f:
            qparams.append(ParamSpec(key="allow_requantize", label="Allow requantizing an already-quantized model", type=ParamType.BOOLEAN,
                                     default=False, group="source", description="Needed when the source is not F16/F32/BF16. Quality degrades."))
        if "--leave-output-tensor" in f:
            qparams.append(ParamSpec(key="leave_output_tensor", label="Keep output tensor unquantized", type=ParamType.BOOLEAN,
                                     default=False, advanced=True, group="advanced"))
        if "--pure" in f:
            qparams.append(ParamSpec(key="pure", label="Pure quantization (no mixed tensor types)", type=ParamType.BOOLEAN,
                                     default=False, advanced=True, group="advanced"))
        for key, flag, label in (("output_tensor_type", "--output-tensor-type", "Output tensor type"),
                                 ("token_embedding_type", "--token-embedding-type", "Token embedding type")):
            if flag in f:
                qparams.append(ParamSpec(key=key, label=label, type=ParamType.ENUM, advanced=True, group="advanced",
                                         options=[ParamOption(value=t, label=t) for t in _GGML_TENSOR_TYPES]))
        if "--imatrix" in f:
            qparams.append(ParamSpec(key="imatrix_path", label="Importance matrix file", type=ParamType.PATH, advanced=True,
                                     group="advanced", description="Path inside the LLMForge data directory."))
        if "--keep-split" in f:
            qparams.append(ParamSpec(key="keep_split", label="Keep split (sharded) layout", type=ParamType.BOOLEAN, default=False,
                                     advanced=True, group="advanced"))
        presets = []
        for pid, prefs in _PRESET_PREFS.items():
            pick = next((p for p in prefs if p in names), None)
            if pick:
                presets.append(Preset(id=pid, label=pid.capitalize(), description=f"{_PRESET_TEXT[pid]} ({pick})", values={"quant_type": pick}))
        ops.append(OperationDescriptor(id=OP_QUANTIZE, kind=OperationKind.QUANTIZE, engine_id=self.id, label="Quantize GGUF",
                                       description="Re-encode GGUF tensors to a smaller type with llama-quantize.",
                                       input_formats=[ModelFormat.GGUF], output_format=ModelFormat.GGUF, params=qparams, presets=presets))
        ops.append(OperationDescriptor(id=OP_COPY, kind=OperationKind.COPY, engine_id=self.id, label="Copy / re-pack GGUF (no quantization)",
                                       description="Copies tensors unchanged (COPY). Not a quantization result.",
                                       input_formats=[ModelFormat.GGUF], output_format=ModelFormat.GGUF,
                                       params=[p for p in qparams if p.key in {"threads", "keep_split"}]))
        outtypes = tc.converter_outtypes or ["f16"]
        ops.append(OperationDescriptor(
            id=OP_CONVERT, kind=OperationKind.CONVERT, engine_id=self.id, label="Convert Hugging Face model to GGUF",
            description="Runs the installed llama.cpp convert_hf_to_gguf.py. Supported architectures depend on that script.",
            input_formats=[ModelFormat.SAFETENSORS], output_format=ModelFormat.GGUF,
            params=[ParamSpec(key="outtype", label="Output precision", type=ParamType.ENUM, required=True, default="f16" if "f16" in outtypes else outtypes[0],
                              group="conversion", options=[ParamOption(value=o, label=o.upper()) for o in outtypes])]))
        inter = [t for t in _INTERMEDIATE_TYPES if t in outtypes] or ["f16"]
        cq = [qparams[0], ParamSpec(key="intermediate_type", label="Intermediate GGUF precision", type=ParamType.ENUM, required=True,
                                    default="f16" if "f16" in inter else inter[0], group="conversion",
                                    options=[ParamOption(value=t, label=t.upper()) for t in inter],
                                    description="High-precision GGUF produced first, then quantized."),
              ParamSpec(key="keep_intermediate", label="Keep the intermediate GGUF", type=ParamType.BOOLEAN, default=False, group="output",
                        description="Registered as a separate CONVERTED artifact between the source and the optimized model."),
              *[p for p in qparams if p.key in {"threads", "imatrix_path"}]]
        ops.append(OperationDescriptor(
            id=OP_CONVERT_QUANT, kind=OperationKind.CONVERT, engine_id=self.id, label="Convert Hugging Face model → quantized GGUF",
            description="Two stages: convert_hf_to_gguf.py to a high-precision GGUF, then llama-quantize.",
            input_formats=[ModelFormat.SAFETENSORS], output_format=ModelFormat.GGUF, params=cq, presets=presets))
        return ops

    # ---------------- compatibility ----------------
    def evaluate(self, model: ModelInfo, hw: HardwareInfo) -> list[CompatibilityEntry]:
        tc = self.toolchain()
        entries: list[CompatibilityEntry] = []
        for op in self.operations():
            reasons: list[str] = []
            warns: list[str] = []
            if model.format not in op.input_formats:
                reasons.append(f"Input format {model.format.value} is not accepted by this operation "
                               f"(needs {', '.join(f.value for f in op.input_formats)}).")
            if not model.complete or model.has_errors:
                reasons.append("The model failed inspection (missing shards, truncation, or invalid data). See model findings.")
            if op.kind in (OperationKind.QUANTIZE, OperationKind.COPY):
                if tc.quantize is None:
                    reasons.append("llama-quantize is not installed/configured.")
                elif op.kind is OperationKind.QUANTIZE and not tc.quant_types:
                    reasons.append("No quantization types could be read from the installed llama-quantize.")
                elif op.kind is OperationKind.COPY and not tc.supports_copy:
                    reasons.append("Installed llama-quantize does not offer COPY.")
                if model.format is ModelFormat.GGUF:
                    if model.multimodal:
                        warns.append("Multimodal/projector GGUF detected; only this file is processed, companion components are not.")
                    if op.kind is OperationKind.QUANTIZE and model.quantization:
                        warns.append(f"Source is already quantized ({model.quantization}); requantizing degrades quality and needs 'Allow requantizing'.")
                    if model.shard_count > 1:
                        warns.append(f"Split GGUF ({model.shard_count} shards); all shards were verified present.")
                    warns.append("Architecture support is decided by the installed llama.cpp build; unsupported architectures fail at load time.")
            if op.id == OP_CONVERT_QUANT:
                if tc.quantize is None:
                    reasons.append("llama-quantize is not installed/configured.")
                elif not tc.quant_types:
                    reasons.append("No quantization types could be read from the installed llama-quantize.")
            if op.kind is OperationKind.CONVERT:
                reasons += self._convert_reasons(tc, model)
            status = (CompatibilityStatus.UNAVAILABLE if reasons else
                      CompatibilityStatus.AVAILABLE_WITH_WARNINGS if warns else CompatibilityStatus.AVAILABLE)
            entries.append(CompatibilityEntry(engine_id=self.id, engine_name=self.display_name, engine_version=tc.version,
                                              operation=op, status=status, reasons=reasons, warnings=warns if not reasons else []))
        return entries

    @staticmethod
    def _convert_reasons(tc: LlamaCppToolchain, m: ModelInfo) -> list[str]:
        r: list[str] = []
        if tc.convert_script is None:
            r.append("convert_hf_to_gguf.py not found. Set LLMFORGE_LLAMA_CPP_CONVERT_SCRIPT or use a llama.cpp source checkout.")
            return r
        if tc.converter_missing_modules:
            r.append(f"Converter Python packages missing: {', '.join(tc.converter_missing_modules)}.")
        if m.format is ModelFormat.PYTORCH_BIN:
            r.append("PyTorch .bin conversion has not been verified in this release; convert the checkpoint to Safetensors first.")
        elif m.format in (ModelFormat.GPTQ, ModelFormat.AWQ, ModelFormat.EXL2):
            r.append(f"{m.format.value}-quantized checkpoints cannot be converted by this workflow; start from the full-precision source.")
        elif m.format is ModelFormat.SAFETENSORS:
            if not m.is_directory:
                r.append("Conversion needs the full model directory (config + tokenizer), not a single .safetensors file.")
            if m.config_present is False:
                r.append("config.json is missing.")
            if m.tokenizer_present is False:
                r.append("Tokenizer files are missing.")
            if m.adapter_only:
                r.append("Adapter-only (LoRA) directory: base weights are not present.")
            if m.multimodal:
                r.append("Multimodal model: vision/audio components are not handled by this workflow.")
            if not tc.converter_architectures:
                r.append("Could not read supported architectures from the converter script, so support cannot be verified.")
            elif m.architecture and m.architecture not in tc.converter_architectures:
                r.append(f"Architecture '{m.architecture}' is not registered in the installed converter.")
            elif not m.architecture:
                r.append("Model architecture could not be determined from config.json.")
        return r

    # ---------------- validation / plan ----------------
    def _plan(self, op: str, model: ModelInfo, cfg: dict[str, Any], out: OutputTarget, staging_dir: Path, final: Path) -> ExecutionPlan:
        tc = self.toolchain()
        staging = staging_dir / out.filename
        if op == OP_CONVERT_QUANT:
            inter = staging_dir / self._intermediate_name(out.filename, cfg["intermediate_type"])
            steps = [ExecutionStep(name="Convert to GGUF", description="Run convert_hf_to_gguf.py",
                                   args=convert_hf.build_args(tc, Path(model.primary_path), inter, {"outtype": cfg["intermediate_type"]})),
                     ExecutionStep(name="Quantize", description="Run llama-quantize on the intermediate",
                                   args=quantize.build_args(tc, inter, staging, cfg["quant_type"], cfg))]
        elif op == OP_CONVERT:
            args = convert_hf.build_args(tc, Path(model.primary_path), staging, cfg)
            steps = [ExecutionStep(name="Convert to GGUF", description="Run convert_hf_to_gguf.py", args=args)]
        else:
            qt = "COPY" if op == OP_COPY else cfg["quant_type"]
            args = quantize.build_args(tc, Path(model.primary_path), staging, qt, cfg)
            steps = [ExecutionStep(name="Quantize" if op == OP_QUANTIZE else "Copy tensors", description="Run llama-quantize", args=args)]
        return ExecutionPlan(operation_id=op, engine_id=self.id, engine_version=tc.version, steps=steps,
                             staging_path=str(staging), final_path=str(final), input_path=model.primary_path)

    @staticmethod
    def _intermediate_name(filename: str, outtype: str) -> str:
        return f"{Path(filename).stem}-{outtype.upper()}-intermediate.gguf"

    def validate(self, operation_id: str, model: ModelInfo, config: dict[str, Any], output: OutputTarget, hw: HardwareInfo) -> ValidationResult:
        ops = {o.id: o for o in self.operations()}
        if operation_id not in ops:
            return ValidationResult(valid=False, errors=[f"Unknown operation '{operation_id}' for engine llamacpp."])
        entry = next(e for e in self.evaluate(model, hw) if e.operation.id == operation_id)
        if entry.status is CompatibilityStatus.UNAVAILABLE:
            return ValidationResult(valid=False, errors=entry.reasons)
        op = ops[operation_id]
        clean, errors = validate_params(op.params, config)
        warnings = list(entry.warnings)

        # model path must live inside the data root
        try:
            resolve_within(self._s.data_dir, model.primary_path)
        except EngineError as e:
            errors.append(e.message)
        # output target
        final = None
        try:
            out_dir = resolve_within(self._s.data_dir, output.dir)
            fname = sanitize_filename(output.filename, required_suffix=".gguf")
            final = out_dir / fname
            if final.exists() and not output.overwrite:
                errors.append(f"Output file already exists: {final.name}. Overwrite is disabled.")
        except EngineError as e:
            errors.append(e.message)
        if operation_id == OP_CONVERT_QUANT and final is not None and clean.get("keep_intermediate"):
            inter_final = final.parent / self._intermediate_name(fname, clean["intermediate_type"])
            if inter_final.exists() and not output.overwrite:
                errors.append(f"Intermediate file already exists: {inter_final.name}. Overwrite is disabled.")
        if operation_id == OP_QUANTIZE and model.quantization and not clean.get("allow_requantize"):
            errors.append(f"Source is already quantized ({model.quantization}). Enable 'Allow requantizing' to proceed.")
        if operation_id == OP_QUANTIZE and model.precision in UNQUANTIZED_TYPES and clean.get("quant_type") in UNQUANTIZED_TYPES:
            warnings.append("Target precision is not smaller than the source.")
        if clean.get("imatrix_path"):
            try:
                p = resolve_within(self._s.data_dir, clean["imatrix_path"])
                if not p.is_file():
                    errors.append("Importance matrix file does not exist.")
                else:
                    clean["imatrix_path"] = str(p)
            except EngineError as e:
                errors.append(e.message)

        estimate = self.estimate_resources(operation_id, model, clean)
        if final is not None and estimate.disk_bytes is not None:
            free = free_bytes(final.parent)
            if free < estimate.disk_bytes:
                errors.append(f"Insufficient disk space: about {estimate.disk_bytes/2**30:.1f} GiB needed (estimate), {free/2**30:.1f} GiB free.")
        if estimate.ram_bytes is not None and estimate.ram_bytes > hw.ram_available_bytes:
            warnings.append(f"Estimated peak RAM {estimate.ram_bytes/2**30:.1f} GiB exceeds currently available {hw.ram_available_bytes/2**30:.1f} GiB.")
        if errors or final is None:
            return ValidationResult(valid=False, errors=errors, warnings=warnings, clean_config=clean, estimate=estimate)
        plan = self._plan(operation_id, model, clean, OutputTarget(dir=output.dir, filename=fname, overwrite=output.overwrite),
                          Path("<jobs>/<job-id>/staging"), final)
        return ValidationResult(valid=True, warnings=warnings, clean_config=clean, plan=plan, estimate=estimate)

    def estimate_resources(self, operation_id: str, model: ModelInfo, config: dict[str, Any]) -> ResourceEstimate:
        size = model.total_size_bytes or 0
        if operation_id in (OP_CONVERT, OP_CONVERT_QUANT):
            ot = str(config.get("intermediate_type") or config.get("outtype", "f16"))
            factor = {"f32": 4, "f16": 2, "bf16": 2, "q8_0": 1.1}.get(ot, 2)
            params = model.parameter_count
            out = int(params * factor) if params else size
            note = ["Output ≈ parameters × bytes per weight of the chosen type (+10%).",
                    "Converter RAM use varies by architecture and is not estimated."]
            if operation_id == OP_CONVERT_QUANT:
                out = int(out * 2)   # intermediate + quantized output coexist in the workspace
                note.append("Disk counts the intermediate plus the quantized output (upper bound).")
            return ResourceEstimate(disk_bytes=int(out * 1.1), ram_bytes=None, assumptions=note)
        largest = (model.metadata or {}).get("largest_tensor_elements") or 0
        return ResourceEstimate(disk_bytes=int(size * 1.05), ram_bytes=int(largest * 4 * 3) if largest else None, assumptions=[
            "Disk: upper bound = source size + 5% (quantizing normally shrinks the file).",
            "RAM: ≈ 3 × the largest tensor in FP32; the source file is memory-mapped, so page cache is not counted."])

    # ---------------- execution ----------------
    def execute(self, ctx: JobContext, operation_id: str, model: ModelInfo, config: dict[str, Any], output: OutputTarget) -> ExecutionResult:
        t0 = time.monotonic()
        # Re-run preflight at execution time: the machine may have changed since the user validated.
        v = self.validate(operation_id, model, config, output, detect_hardware())
        if not v.valid:
            raise EngineError("VALIDATION_FAILED", "; ".join(v.errors), details={"errors": v.errors}, status=422)
        out_dir = resolve_within(self._s.data_dir, output.dir)
        final = out_dir / output.filename
        staging_dir = ctx.workspace / "staging"
        staging_dir.mkdir(parents=True, exist_ok=True)
        plan = self._plan(operation_id, model, v.clean_config, output, staging_dir, final)
        if operation_id == OP_CONVERT_QUANT:
            return self._execute_convert_quant(ctx, plan, model, v.clean_config, output, final, staging_dir, t0)
        step = plan.steps[0]
        progress_re = quantize.PROGRESS_RE if operation_id != OP_CONVERT else None
        try:
            res = run_step(ctx, step.name, step.args, progress_re=progress_re, span=(0.0, 95.0))
            info, checksum = finalize_gguf(ctx, Path(plan.staging_path), output, final)
        finally:
            if not ctx.keep_intermediates:
                shutil.rmtree(staging_dir, ignore_errors=True)
        ctx.progress(100.0, "Done")
        return ExecutionResult(output_path=str(final), output_info=info, checksum_sha256=checksum, elapsed_s=time.monotonic() - t0,
                               peak_rss_bytes=res.peak_rss_bytes, engine_id=self.id, engine_version=plan.engine_version,
                               operation_id=operation_id, commands=[s.args for s in plan.steps],
                               stats={"config": v.clean_config, "source_size_bytes": model.total_size_bytes,
                                      "output_size_bytes": info.total_size_bytes})

    def _execute_convert_quant(self, ctx: JobContext, plan: ExecutionPlan, model: ModelInfo, cfg: dict[str, Any], output: OutputTarget,
                               final: Path, staging_dir: Path, t0: float) -> ExecutionResult:
        conv, quant = plan.steps
        intermediates: list[dict[str, Any]] = []
        inter_path = Path(conv.args[conv.args.index("--outfile") + 1])
        peak = 0
        try:
            r1 = run_step(ctx, conv.name, conv.args, span=(0.0, 40.0))
            peak = max(peak, r1.peak_rss_bytes or 0)
            ctx.progress(40.0, "Validating intermediate")
            inter_info = GgufAdapter().inspect(inter_path)
            if inter_info.has_errors or not inter_info.complete:
                raise EngineError("OUTPUT_INVALID", "The converted intermediate failed GGUF validation: "
                                  + "; ".join(f.message for f in inter_info.findings if f.level == "error"), status=500)
            r2 = run_step(ctx, quant.name, quant.args, progress_re=quantize.PROGRESS_RE, span=(40.0, 95.0))
            peak = max(peak, r2.peak_rss_bytes or 0)
            info, checksum = finalize_gguf(ctx, Path(plan.staging_path), output, final)
            if cfg.get("keep_intermediate"):
                inter_final = final.parent / self._intermediate_name(output.filename, cfg["intermediate_type"])
                inter_sum = sha256_file(inter_path)
                atomic_publish(inter_path, inter_final, overwrite=output.overwrite, tag=ctx.job_id[:8])
                intermediates.append({"role": "CONVERTED", "path": str(inter_final), "checksum_sha256": inter_sum,
                                      "info": GgufAdapter().inspect(inter_final).model_dump(mode="json")})
        finally:
            if not ctx.keep_intermediates:
                shutil.rmtree(staging_dir, ignore_errors=True)
        ctx.progress(100.0, "Done")
        return ExecutionResult(output_path=str(final), output_info=info, checksum_sha256=checksum, elapsed_s=time.monotonic() - t0,
                               peak_rss_bytes=peak or None, engine_id=self.id, engine_version=plan.engine_version,
                               operation_id=OP_CONVERT_QUANT, commands=[s.args for s in plan.steps], intermediates=intermediates,
                               stats={"config": cfg, "source_size_bytes": model.total_size_bytes, "output_size_bytes": info.total_size_bytes,
                                      "lineage": ["SOURCE", *[i["role"] for i in intermediates], "OPTIMIZED"]})
