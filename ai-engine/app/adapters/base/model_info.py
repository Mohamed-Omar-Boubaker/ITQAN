"""Format-neutral description of a model artifact as produced by an adapter's inspect()."""
from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class ModelFormat(str, Enum):
    GGUF = "GGUF"
    SAFETENSORS = "SAFETENSORS"
    PYTORCH_BIN = "PYTORCH_BIN"
    ONNX = "ONNX"
    GPTQ = "GPTQ"
    AWQ = "AWQ"
    EXL2 = "EXL2"
    UNKNOWN = "UNKNOWN"


class Finding(BaseModel):
    level: Literal["info", "warning", "error"]
    code: str
    message: str


class ModelFileInfo(BaseModel):
    relative_path: str
    size_bytes: int
    shard_index: int | None = None  # 1-based
    shard_count: int | None = None


class ModelInfo(BaseModel):
    format: ModelFormat
    root_path: str                      # file or directory that was inspected
    primary_path: str                   # what engines should be handed (first shard / directory)
    is_directory: bool
    architecture: str | None = None     # GGUF general.architecture, or HF config architectures[0]
    model_type: str | None = None
    name: str | None = None
    parameter_count: int | None = None
    parameter_count_source: Literal["tensor_shapes", "config", "unavailable"] = "unavailable"
    precision: str | None = None        # dominant tensor dtype by element count
    quantization: str | None = None     # None for unquantized
    context_length: int | None = None
    total_size_bytes: int = 0
    files: list[ModelFileInfo] = Field(default_factory=list)
    shard_count: int = 1
    complete: bool = True               # every expected shard/file present and not truncated
    missing_files: list[str] = Field(default_factory=list)
    tokenizer_present: bool | None = None
    config_present: bool | None = None
    multimodal: bool = False
    adapter_only: bool = False
    license: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    findings: list[Finding] = Field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        return any(f.level == "error" for f in self.findings)

    def add(self, level: Literal["info", "warning", "error"], code: str, message: str) -> None:
        self.findings.append(Finding(level=level, code=code, message=message))
