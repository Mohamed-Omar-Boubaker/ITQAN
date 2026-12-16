from __future__ import annotations

from ...core.errors import EngineError
from ...core.settings import Settings
from .engine import Engine


class EngineRegistry:
    def __init__(self) -> None:
        self._engines: dict[str, Engine] = {}

    def register(self, engine: Engine) -> None:
        self._engines[engine.id] = engine

    def get(self, engine_id: str) -> Engine:
        try:
            return self._engines[engine_id]
        except KeyError:
            raise EngineError("ENGINE_NOT_FOUND", f"Unknown engine '{engine_id}'.", status=404) from None

    def all(self) -> list[Engine]:
        return list(self._engines.values())


def default_engine_registry(settings: Settings) -> EngineRegistry:
    from ..awq.engine import AwqEngine
    from ..exllamav2.engine import Exl2Engine
    from ..gptq.engine import GptqEngine
    from ..llamacpp.engine import LlamaCppEngine
    from ..onnxruntime.engine import OnnxRuntimeEngine

    reg = EngineRegistry()
    reg.register(LlamaCppEngine(settings))
    for eng in (GptqEngine(settings), AwqEngine(settings), Exl2Engine(settings), OnnxRuntimeEngine()):
        reg.register(eng)
    return reg
