from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from ..adapters.base.model_info import ModelFormat
from ..engines.base.operation import CompatibilityEntry, CompatibilityStatus


class ConversionEdge(BaseModel):
    from_format: ModelFormat
    to_format: ModelFormat
    engine_id: str
    operation_id: str


class CompatibilityMatrix(BaseModel):
    model_format: ModelFormat
    architecture: str | None
    generated_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    entries: list[CompatibilityEntry]
    reachable_formats: list[ModelFormat]     # formats obtainable via AVAILABLE operations
    conversion_edges: list[ConversionEdge]

    @property
    def available(self) -> list[CompatibilityEntry]:
        return [e for e in self.entries if e.status is not CompatibilityStatus.UNAVAILABLE]
