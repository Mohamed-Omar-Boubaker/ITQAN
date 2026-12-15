from __future__ import annotations

from fastapi import APIRouter, Request

from ...core.hardware import detect_hardware
from ...core.path_guard import resolve_within
from ...engines.base.operation import ValidationResult
from ..schemas.common import ExecuteRequest, OperationRequest

router = APIRouter(prefix="/api/operations", tags=["operations"])


@router.post("/validate", response_model=ValidationResult)
def validate(body: OperationRequest, request: Request) -> ValidationResult:
    st = request.app.state
    model = st.adapters.inspect(resolve_within(st.settings.data_dir, body.path))
    engine = st.engines.get(body.engine_id)
    return engine.validate(body.operation_id, model, body.config, body.output, detect_hardware())


@router.post("/execute", status_code=202)
def execute(body: ExecuteRequest, request: Request) -> dict:
    st = request.app.state
    model = st.adapters.inspect(resolve_within(st.settings.data_dir, body.path))
    engine = st.engines.get(body.engine_id)
    # Fail fast (HTTP 4xx) on invalid requests instead of creating a doomed job.
    v = engine.validate(body.operation_id, model, body.config, body.output, detect_hardware())
    if not v.valid:
        from ...core.errors import EngineError
        raise EngineError("VALIDATION_FAILED", "; ".join(v.errors), details={"errors": v.errors}, status=422)
    timeout = body.timeout_s or st.settings.default_process_timeout_s
    rec = st.jobs.submit(
        body.job_id, lambda ctx: engine.execute(ctx, body.operation_id, model, v.clean_config, body.output),
        keep_intermediates=body.keep_intermediates, timeout_s=timeout, low_priority=body.low_priority)
    return {"job_id": rec.job_id, "status": rec.status}
