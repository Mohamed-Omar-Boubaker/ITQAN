from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from ...adapters.base.model_info import Finding, ModelFormat
from .param_spec import ParamSpec


class OperationKind(str, Enum):
    QUANTIZE = "QUANTIZE"
    CONVERT = "CONVERT"
    COPY = "COPY"
    OPTIMIZE = "OPTIMIZE"


class Preset(BaseModel):
    id: str
    label: str
    description: str
    values: dict[str, Any]


class OperationDescriptor(BaseModel):
    id: str
    kind: OperationKind
    engine_id: str
    label: str
    description: str
    input_formats: list[ModelFormat]
    output_format: ModelFormat
    params: list[ParamSpec] = Field(default_factory=list)
    presets: list[Preset] = Field(default_factory=list)


class CompatibilityStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    AVAILABLE_WITH_WARNINGS = "AVAILABLE_WITH_WARNINGS"
    UNAVAILABLE = "UNAVAILABLE"


class CompatibilityEntry(BaseModel):
    engine_id: str
    engine_name: str
    engine_version: str | None = None
    operation: OperationDescriptor
    status: CompatibilityStatus
    reasons: list[str] = Field(default_factory=list)     # why unavailable
    warnings: list[str] = Field(default_factory=list)    # caveats when available


class ExecutionStep(BaseModel):
    name: str
    description: str
    args: list[str]            # shown read-only in the UI "Execution plan"


class ResourceEstimate(BaseModel):
    kind: str = "estimate"     # always labelled as an estimate
    disk_bytes: int | None = None
    ram_bytes: int | None = None
    assumptions: list[str] = Field(default_factory=list)


class ExecutionPlan(BaseModel):
    operation_id: str
    engine_id: str
    engine_version: str | None
    steps: list[ExecutionStep]
    staging_path: str
    final_path: str
    input_path: str


class OutputTarget(BaseModel):
    dir: str
    filename: str
    overwrite: bool = False


class ValidationResult(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    clean_config: dict[str, Any] = Field(default_factory=dict)
    plan: ExecutionPlan | None = None
    estimate: ResourceEstimate | None = None
    findings: list[Finding] = Field(default_factory=list)
