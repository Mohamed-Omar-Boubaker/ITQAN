from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...core.path_guard import resolve_within
from ...engines.base.operation import OutputTarget
from ...engines.llamacpp.imatrix import IMATRIX_PARAMS, run_imatrix, validate_imatrix

router = APIRouter(prefix="/api/imatrix", tags=["imatrix"])


class ImatrixBody(BaseModel):
    job_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    path: str
    config: dict[str, Any]
    output: OutputTarget
    timeout_s: float | None = Field(default=None, gt=0)


@router.get("/params")
def params() -> list[dict[str, Any]]:
    return [p.model_dump(mode="json") for p in IMATRIX_PARAMS]


@router.post("/compute", status_code=202)
def compute(body: ImatrixBody, request: Request) -> dict[str, Any]:
    st = request.app.state
    model = st.adapters.inspect(resolve_within(st.settings.data_dir, body.path))
    tc = st.engines.get("llamacpp").toolchain()
    cfg, ds, final = validate_imatrix(st.settings, tc, model, body.config, body.output)
    rec = st.jobs.submit(body.job_id, lambda ctx: run_imatrix(ctx, tc, model, cfg, ds, body.output, final), keep_intermediates=False,
                         timeout_s=body.timeout_s or st.settings.default_process_timeout_s, low_priority=False)
    return {"job_id": rec.job_id, "status": rec.status}
