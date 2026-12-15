"""Contract every model-format adapter implements. Adapters only *inspect*; optimization engines execute."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from .model_info import ModelFormat, ModelInfo


class FormatAdapter(ABC):
    format: ModelFormat
    display_name: str

    @abstractmethod
    def can_handle(self, path: Path) -> bool:
        """Cheap structural check (extension / marker files). Must not read weights."""

    @abstractmethod
    def inspect(self, path: Path) -> ModelInfo:
        """Return metadata without loading tensor data into memory."""

    def describe(self) -> dict[str, str]:
        return {"format": self.format.value, "name": self.display_name}
