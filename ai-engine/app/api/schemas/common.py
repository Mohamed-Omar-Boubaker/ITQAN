from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ...engines.base.operation import OutputTarget


class PathRequest(BaseModel):
    path: str = Field(min_length=1)


class OperationRequest(BaseModel):
    path: str = Field(min_length=1, description="Artifact path (inside the data root) to operate on")
    engine_id: str
    operation_id: str
    config: dict[str, Any] = Field(default_factory=dict)
    output: OutputTarget


class ExecuteRequest(OperationRequest):
    job_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    keep_intermediates: bool = False
    timeout_s: float | None = Field(default=None, gt=0)
    low_priority: bool = False
