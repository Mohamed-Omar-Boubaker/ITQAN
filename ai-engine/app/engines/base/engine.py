"""Optimization-engine contract. Each engine is an independent plug-in; none is special-cased by the API."""
from __future__ import annotations

import importlib.util
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from ...adapters.base.model_info import ModelFormat, ModelInfo
from ...core.hardware import HardwareInfo
from .operation import (
    CompatibilityEntry,
    CompatibilityStatus,
    OperationDescriptor,
    OutputTarget,
    ResourceEstimate,
    ValidationResult,
)


class EngineStatus(BaseModel):
    id: str
    name: str
    installed: bool
    version: str | None = None
    implemented: bool = True        # False => adapter scaffold exists but no execution workflow yet
    details: dict[str, Any] = Field(default_factory=dict)
    problems: list[str] = Field(default_factory=list)


@dataclass
class JobContext:
    job_id: str
    workspace: Path
    log: Callable[[str, str], None]                       # (level, message)
    progress: Callable[[float | None, str], None]         # (percent or None=indeterminate, stage)
    cancel_event: threading.Event
    keep_intermediates: bool = False
    timeout_s: float = 6 * 3600
    low_priority: bool = False


class ExecutionResult(BaseModel):
    output_path: str
    output_info: ModelInfo
    checksum_sha256: str
    elapsed_s: float
    peak_rss_bytes: int | None = None
    engine_id: str
    engine_version: str | None = None
    operation_id: str
    commands: list[list[str]] = Field(default_factory=list)
    stats: dict[str, Any] = Field(default_factory=dict)
    intermediates: list[dict[str, Any]] = Field(default_factory=list)   # kept CONVERTED artifacts, parent-first


class Engine(ABC):
    id: str
    display_name: str

    @abstractmethod
    def status(self) -> EngineStatus: ...

    @abstractmethod
    def operations(self) -> list[OperationDescriptor]:
        """Operation descriptors this engine could offer on this machine (params reflect detected tool features)."""

    @abstractmethod
    def evaluate(self, model: ModelInfo, hw: HardwareInfo) -> list[CompatibilityEntry]:
        """One entry per operation with AVAILABLE/UNAVAILABLE and concrete reasons for *this* model + hardware."""

    @abstractmethod
    def validate(self, operation_id: str, model: ModelInfo, config: dict[str, Any], output: OutputTarget,
                 hw: HardwareInfo) -> ValidationResult: ...

    @abstractmethod
    def estimate_resources(self, operation_id: str, model: ModelInfo, config: dict[str, Any]) -> ResourceEstimate: ...

    @abstractmethod
    def execute(self, ctx: JobContext, operation_id: str, model: ModelInfo, config: dict[str, Any],
                output: OutputTarget) -> ExecutionResult: ...


class PackageEngine(Engine):
    """Base for engines driven by an optional Python package (GPTQ/AWQ/EXL2/ONNX Runtime).

    These engines are *detected* honestly but their execution workflows are not implemented in this
    release, so every operation is reported UNAVAILABLE with the precise reasons. Nothing is faked."""

    required_modules: tuple[str, ...] = ()
    needs_cuda: bool = False
    input_formats: tuple[ModelFormat, ...] = ()
    output_format: ModelFormat = ModelFormat.UNKNOWN
    operation_id: str = ""
    operation_label: str = ""
    operation_description: str = ""
    implemented: bool = False

    def _missing(self) -> list[str]:
        return [m for m in self.required_modules if importlib.util.find_spec(m) is None]

    def status(self) -> EngineStatus:
        missing = self._missing()
        problems = [f"Python package(s) not installed: {', '.join(missing)}"] if missing else []
        if not self.implemented:
            problems.append("Execution workflow is not implemented in this release.")
        return EngineStatus(id=self.id, name=self.display_name, installed=not missing, version=None,
                            implemented=self.implemented, problems=problems,
                            details={"required_modules": list(self.required_modules), "needs_cuda": self.needs_cuda})

    def operations(self) -> list[OperationDescriptor]:
        from .operation import OperationKind
        return [OperationDescriptor(id=self.operation_id, kind=OperationKind.QUANTIZE, engine_id=self.id,
                                    label=self.operation_label, description=self.operation_description,
                                    input_formats=list(self.input_formats), output_format=self.output_format, params=[])]

    def evaluate(self, model: ModelInfo, hw: HardwareInfo) -> list[CompatibilityEntry]:
        op = self.operations()[0]
        reasons: list[str] = []
        if model.format not in self.input_formats:
            reasons.append(f"Input format {model.format.value} is not accepted (needs {', '.join(f.value for f in self.input_formats)}).")
        if not model.complete or model.has_errors:
            reasons.append("The model failed inspection (incomplete or invalid).")
        missing = self._missing()
        if missing:
            reasons.append(f"Python package(s) not installed: {', '.join(missing)}.")
        if self.needs_cuda and not hw.cuda_available:
            reasons.append("No CUDA-capable GPU detected.")
        if not self.implemented:
            reasons.append("Adapter scaffolded, but its execution workflow is not implemented in this release.")
        return [CompatibilityEntry(engine_id=self.id, engine_name=self.display_name, operation=op,
                                   status=CompatibilityStatus.UNAVAILABLE if reasons else CompatibilityStatus.AVAILABLE,
                                   reasons=reasons)]

    def validate(self, operation_id, model, config, output, hw) -> ValidationResult:
        return ValidationResult(valid=False, errors=["Operation is not available in this release."])

    def estimate_resources(self, operation_id, model, config) -> ResourceEstimate:
        return ResourceEstimate(assumptions=["No estimate: operation not implemented."])

    def execute(self, ctx, operation_id, model, config, output):
        from ...core.errors import EngineError
        raise EngineError("OPERATION_NOT_IMPLEMENTED", f"{self.display_name} execution is not implemented.", status=501)
