from __future__ import annotations

from fastapi import APIRouter, Request

from ...adapters.base.model_info import ModelInfo
from ...capabilities.matrix import CompatibilityMatrix
from ...capabilities.resolver import build_matrix
from ...core.hardware import detect_hardware
from ...core.path_guard import resolve_within
from ..schemas.common import PathRequest

router = APIRouter(prefix="/api", tags=["inspect"])


@router.post("/inspect", response_model=ModelInfo)
def inspect(body: PathRequest, request: Request) -> ModelInfo:
    st = request.app.state
    return st.adapters.inspect(resolve_within(st.settings.data_dir, body.path))


@router.post("/compatibility", response_model=CompatibilityMatrix)
def compatibility(body: PathRequest, request: Request) -> CompatibilityMatrix:
    """Inspect the artifact and return the compatibility matrix across all engines (shown before execution)."""
    st = request.app.state
    info = st.adapters.inspect(resolve_within(st.settings.data_dir, body.path))
    return build_matrix(info, st.engines, detect_hardware())
