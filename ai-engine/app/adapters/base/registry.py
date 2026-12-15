from __future__ import annotations

from pathlib import Path

from ...core.errors import EngineError
from .format_adapter import FormatAdapter
from .model_info import ModelInfo


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: list[FormatAdapter] = []

    def register(self, adapter: FormatAdapter) -> None:
        self._adapters.append(adapter)

    @property
    def adapters(self) -> list[FormatAdapter]:
        return list(self._adapters)

    def detect(self, path: Path) -> FormatAdapter:
        if not path.exists():
            raise EngineError("PATH_NOT_FOUND", "Model path does not exist.", details={"path": str(path)}, status=404)
        for adapter in self._adapters:  # order matters: specific formats before generic ones
            if adapter.can_handle(path):
                return adapter
        raise EngineError("UNRECOGNIZED_FORMAT", "Could not recognise a supported model format at this path.",
                          details={"path": str(path)}, status=422)

    def inspect(self, path: Path) -> ModelInfo:
        return self.detect(path).inspect(path)


def default_adapter_registry() -> AdapterRegistry:
    from ..awq.adapter import AwqAdapter
    from ..exl2.adapter import Exl2Adapter
    from ..gguf.adapter import GgufAdapter
    from ..gptq.adapter import GptqAdapter
    from ..onnx.adapter import OnnxAdapter
    from ..pytorch_bin.adapter import PytorchBinAdapter
    from ..safetensors.adapter import SafetensorsAdapter

    reg = AdapterRegistry()
    for cls in (GgufAdapter, OnnxAdapter, GptqAdapter, AwqAdapter, Exl2Adapter, SafetensorsAdapter, PytorchBinAdapter):
        reg.register(cls())
    return reg
