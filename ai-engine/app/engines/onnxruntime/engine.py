"""CPU dynamic weight quantization for self-contained ONNX graphs."""
from __future__ import annotations

import importlib.util
import time
from pathlib import Path

from ...adapters.base.model_info import ModelFormat
from ...adapters.onnx.adapter import OnnxAdapter
from ...core.errors import EngineError
from ...core.hardware import HardwareInfo, detect_hardware
from ...core.path_guard import resolve_within, sanitize_filename
from ...utils.files import atomic_publish, free_bytes
from ...utils.hashing import sha256_file
from ..base.engine import EngineStatus, ExecutionResult, JobContext, PackageEngine
from ..base.operation import (CompatibilityEntry, CompatibilityStatus, ExecutionPlan, ExecutionStep,
                              OperationKind, OperationDescriptor, OutputTarget, ResourceEstimate, ValidationResult)
from ..base.param_spec import ParamOption, ParamSpec, ParamType, validate_params


class OnnxRuntimeEngine(PackageEngine):
    id, display_name = "onnxruntime", "ONNX Runtime"
    required_modules = ("onnx", "onnxruntime")
    needs_cuda = False
    input_formats = (ModelFormat.ONNX,)
    output_format = ModelFormat.ONNX
    operation_id = "quantize_onnx"
    operation_label = "Quantize ONNX model"
    operation_description = "CPU dynamic post-training weight quantization for a self-contained ONNX graph."
    implemented = True

    def operations(self) -> list[OperationDescriptor]:
        return [OperationDescriptor(
            id=self.operation_id, kind=OperationKind.QUANTIZE, engine_id=self.id,
            label=self.operation_label, description=self.operation_description,
            input_formats=[ModelFormat.ONNX], output_format=ModelFormat.ONNX,
            params=[
                ParamSpec(key="weight_type", label="Quantized weight type", type=ParamType.ENUM, required=True,
                          default="QInt8", group="quantization",
                          options=[ParamOption(value="QInt8", label="Signed 8-bit (QInt8)"),
                                   ParamOption(value="QUInt8", label="Unsigned 8-bit (QUInt8)")]),
                ParamSpec(key="per_channel", label="Per-channel quantization", type=ParamType.BOOLEAN,
                          default=True, group="quantization", description="Can improve accuracy at the cost of extra conversion time."),
                ParamSpec(key="reduce_range", label="Use reduced range", type=ParamType.BOOLEAN,
                          default=False, group="advanced"),
            ])]

    def status(self) -> EngineStatus:
        missing = self._missing()
        return EngineStatus(id=self.id, name=self.display_name, installed=not missing,
                            version=self._version(), implemented=True,
                            problems=[f"Python package(s) not installed: {', '.join(missing)}"] if missing else [],
                            details={"required_modules": list(self.required_modules), "provider": "CPUExecutionProvider", "mode": "dynamic-weight-quantization"})

    @staticmethod
    def _external_weights(path: Path) -> bool:
        import onnx
        graph = onnx.load(str(path), load_external_data=False)
        return any(int(t.data_location) == int(onnx.TensorProto.EXTERNAL) for t in graph.graph.initializer)

    def evaluate(self, model, hw: HardwareInfo) -> list[CompatibilityEntry]:
        op = self.operations()[0]
        reasons: list[str] = []
        if model.format is not ModelFormat.ONNX:
            reasons.append(f"Input format {model.format.value} is not accepted (needs ONNX).")
        if not model.complete or model.has_errors:
            reasons.append("The model failed inspection (incomplete or invalid).")
        missing = self._missing()
        if missing:
            reasons.append(f"Python package(s) not installed: {', '.join(missing)}.")
        if model.format is not ModelFormat.ONNX:
            pass
        elif model.is_directory:
            reasons.append("This workflow currently accepts one .onnx file; multi-file model directories are not supported.")
        elif model.primary_path and Path(model.primary_path).is_file() and not missing:
            try:
                if self._external_weights(Path(model.primary_path)):
                    reasons.append("This graph uses external weight data; import a self-contained ONNX file for this operation.")
            except Exception as exc:
                reasons.append(f"Could not inspect ONNX graph: {exc}")
        return [CompatibilityEntry(engine_id=self.id, engine_name=self.display_name,
                                   status=CompatibilityStatus.UNAVAILABLE if reasons else CompatibilityStatus.AVAILABLE,
                                   operation=op, reasons=reasons)]

    def validate(self, operation_id, model, config, output, hw) -> ValidationResult:
        if operation_id != self.operation_id:
            return ValidationResult(valid=False, errors=[f"Unknown operation '{operation_id}' for ONNX Runtime."])
        entry = self.evaluate(model, hw)[0]
        if entry.status is CompatibilityStatus.UNAVAILABLE:
            return ValidationResult(valid=False, errors=entry.reasons)
        clean, errors = validate_params(self.operations()[0].params, config)
        try:
            source = resolve_within(self._data_root(), model.primary_path)
            if not source.is_file(): errors.append("ONNX source file does not exist.")
            out_dir = resolve_within(self._data_root(), output.dir)
            name = sanitize_filename(output.filename, required_suffix=".onnx")
            final = out_dir / name
            if final.exists() and not output.overwrite: errors.append(f"Output file already exists: {final.name}. Overwrite is disabled.")
            if source == final: errors.append("Output cannot overwrite the source model.")
        except EngineError as exc:
            errors.append(exc.message)
            source = final = None
        estimate = self.estimate_resources(operation_id, model, clean)
        if final is not None and estimate.disk_bytes and free_bytes(final.parent) < estimate.disk_bytes:
            errors.append("Insufficient disk space for the estimated ONNX output.")
        plan = None if errors or source is None else ExecutionPlan(
            operation_id=operation_id, engine_id=self.id, engine_version=self._version(),
            steps=[ExecutionStep(name="Dynamic weight quantization", description="Run ONNX Runtime CPU quantization API", args=["onnxruntime.quantization.quantize_dynamic", str(source), str(final)])],
            staging_path="<jobs>/<job-id>/staging/quantized.onnx", final_path=str(final), input_path=str(source))
        return ValidationResult(valid=not errors, errors=errors, clean_config=clean, plan=plan, estimate=estimate)

    def _data_root(self) -> Path:
        # Model paths are already constrained by the app's configured model data directory.
        from ...core.settings import get_settings
        return get_settings().data_dir

    def _version(self) -> str | None:
        try:
            import onnxruntime
            return onnxruntime.__version__
        except Exception:
            return None

    def estimate_resources(self, operation_id, model, config) -> ResourceEstimate:
        size = model.total_size_bytes or 0
        return ResourceEstimate(disk_bytes=int(size * 1.2), ram_bytes=int(size * 2.5), assumptions=[
            "Estimate reserves room for the source plus a quantized output and temporary graph data.",
            "Dynamic quantization uses CPU; actual output size and peak memory depend on graph operators."])

    def execute(self, ctx: JobContext, operation_id: str, model, config, output: OutputTarget) -> ExecutionResult:
        started = time.monotonic()
        valid = self.validate(operation_id, model, config, output, detect_hardware())
        if not valid.valid:
            raise EngineError("VALIDATION_FAILED", "; ".join(valid.errors), details={"errors": valid.errors}, status=422)
        import onnxruntime as ort
        from onnxruntime.quantization import QuantType, quantize_dynamic
        source = Path(valid.plan.input_path)
        final = Path(valid.plan.final_path)
        staging_dir = ctx.workspace / "staging"
        staging_dir.mkdir(parents=True, exist_ok=True)
        staged = staging_dir / output.filename
        try:
            ctx.progress(5.0, "Preparing ONNX graph")
            if ctx.cancel_event.is_set():
                from ...core.errors import JobCancelled
                raise JobCancelled()
            ctx.log("INFO", f"Dynamic quantization using ONNX Runtime {ort.__version__} CPU")
            ctx.progress(None, "Quantizing ONNX weights")
            weight_type = QuantType.QInt8 if valid.clean_config["weight_type"] == "QInt8" else QuantType.QUInt8
            quantize_dynamic(str(source), str(staged), weight_type=weight_type,
                             per_channel=valid.clean_config["per_channel"],
                             reduce_range=valid.clean_config["reduce_range"])
            if ctx.cancel_event.is_set():
                from ...core.errors import JobCancelled
                raise JobCancelled()
            info = OnnxAdapter().inspect(staged)
            if not staged.is_file() or info.has_errors:
                raise EngineError("OUTPUT_INVALID", "The quantized ONNX output failed inspection.", status=500)
            ctx.progress(90.0, "Validating and publishing output")
            checksum = sha256_file(staged)
            atomic_publish(staged, final, overwrite=output.overwrite, tag=ctx.job_id[:8])
            info = OnnxAdapter().inspect(final)
            ctx.progress(100.0, "Done")
            return ExecutionResult(output_path=str(final), output_info=info, checksum_sha256=checksum,
                                   elapsed_s=time.monotonic() - started, engine_id=self.id,
                                   engine_version=ort.__version__, operation_id=operation_id,
                                   commands=[["onnxruntime.quantization.quantize_dynamic", str(source), str(final)]],
                                   stats={"config": valid.clean_config, "source_size_bytes": model.total_size_bytes,
                                          "output_size_bytes": info.total_size_bytes, "execution_provider": "CPUExecutionProvider"})
        finally:
            staged.unlink(missing_ok=True)
