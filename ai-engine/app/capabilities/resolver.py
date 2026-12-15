from __future__ import annotations

from ..adapters.base.model_info import ModelInfo
from ..core.hardware import HardwareInfo
from ..engines.base.operation import CompatibilityStatus
from ..engines.base.registry import EngineRegistry
from .matrix import CompatibilityMatrix, ConversionEdge


def build_matrix(model: ModelInfo, engines: EngineRegistry, hw: HardwareInfo) -> CompatibilityMatrix:
    entries = [e for eng in engines.all() for e in eng.evaluate(model, hw)]
    edges = [ConversionEdge(from_format=model.format, to_format=e.operation.output_format, engine_id=e.engine_id,
                            operation_id=e.operation.id)
             for e in entries if e.status is not CompatibilityStatus.UNAVAILABLE]
    reachable = sorted({e.to_format for e in edges}, key=lambda f: f.value)
    return CompatibilityMatrix(model_format=model.format, architecture=model.architecture, entries=entries,
                               reachable_formats=reachable, conversion_edges=edges)
