from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...benchmarking.runner import run_llamacpp_bench, run_ollama_bench, validate_llamacpp, validate_ollama
from ...core.path_guard import resolve_within

router = APIRouter(prefix="/api/benchmark", tags=["benchmark"])
JOB_ID = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")


class LlamaBody(BaseModel):
    job_id: str = JOB_ID
    path: str
    config: dict[str, Any] = {}
    timeout_s: float | None = Field(default=None, gt=0)


class OllamaBody(BaseModel):
    job_id: str = JOB_ID
    config: dict[str, Any]


@router.post("/llamacpp", status_code=202)
def llamacpp(body: LlamaBody, request: Request) -> dict[str, Any]:
    st = request.app.state
    model = st.adapters.inspect(resolve_within(st.settings.data_dir, body.path))
    tc = st.engines.get("llamacpp").toolchain()
    cfg = validate_llamacpp(tc, model, body.config)
    rec = st.jobs.submit(body.job_id, lambda ctx: run_llamacpp_bench(ctx, tc, model, cfg), keep_intermediates=False,
                         timeout_s=body.timeout_s or st.settings.default_process_timeout_s, low_priority=False)
    return {"job_id": rec.job_id, "status": rec.status}


@router.post("/ollama", status_code=202)
def ollama(body: OllamaBody, request: Request) -> dict[str, Any]:
    """Runs generations on an installed Ollama model; only on explicit request."""
    st = request.app.state
    cfg = validate_ollama(body.config)
    rec = st.jobs.submit(body.job_id, lambda ctx: run_ollama_bench(ctx, st.ollama, cfg), keep_intermediates=False,
                         timeout_s=st.settings.default_process_timeout_s, low_priority=False)
    return {"job_id": rec.job_id, "status": rec.status}
