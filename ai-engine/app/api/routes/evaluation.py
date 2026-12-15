from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...core.errors import EngineError
from ...core.path_guard import resolve_within
from ...evaluation.generation import load_generation_dataset, run_generation_evaluation, validate_generation
from ...evaluation.runner import run_perplexity, validate_perplexity

router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])


class PerplexityBody(BaseModel):
    job_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    path: str
    config: dict[str, Any]
    timeout_s: float | None = Field(default=None, gt=0)


class GenerationModel(BaseModel):
    artifact_id: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=255)
    path: str = Field(min_length=1, max_length=2048)
    checksum_sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")


class GenerationBody(BaseModel):
    job_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    models: list[GenerationModel] = Field(min_length=2, max_length=4)
    config: dict[str, Any]
    timeout_s: float | None = Field(default=None, gt=0)


def _generation_inputs(body: GenerationBody, request: Request):
    st = request.app.state
    engine = st.engines.get("llamacpp")
    tc = engine.toolchain()
    infos: list[tuple[str, str, Any]] = []
    seen: set[str] = set()
    for item in body.models:
        if item.artifact_id in seen:
            raise EngineError("DUPLICATE_MODEL", "Select each model artifact only once.", status=422)
        seen.add(item.artifact_id)
        model_path = resolve_within(st.settings.data_dir, item.path)
        info = st.adapters.inspect(model_path)
        infos.append((item.artifact_id, item.display_name, info, item.checksum_sha256.lower()))
    clean = validate_generation(st.settings, tc.server, [m[2] for m in infos], body.config)
    dataset, checksum, rows, _total = load_generation_dataset(st.settings.data_dir, clean["dataset_path"], clean.get("max_examples"), clean["seed"])
    count = len(rows) * clean["repetitions"] * len(infos)
    if count > 5_000:
        raise EngineError("EVALUATION_TOO_LARGE", f"This run would generate {count} outputs; limit is 5,000.", status=422)
    return st, tc, infos, clean, dataset, checksum, rows, count


@router.post("/generation/validate")
def validate_generation_request(body: GenerationBody, request: Request) -> dict[str, Any]:
    st, tc, models, clean, dataset, checksum, rows, count = _generation_inputs(body, request)
    return {"valid": True, "tool": "llama-server", "tool_version": tc.version,
            "dataset": {"path": str(dataset), "sha256": checksum, "examples": len(rows)},
            "generation_count": count, "save_samples": clean["save_samples"],
            "models": [{"artifact_id": mid, "display_name": name, "format": info.format.value,
                        "architecture": info.architecture, "quantization": info.quantization,
                        "checksum_sha256": checksum_value, "file_size_bytes": info.total_size_bytes
                        } for mid, name, info, checksum_value in models],
            "warning": "Results apply only to this dataset and prompt formatting. Only use a held-out dataset for scientific quality claims."}


@router.post("/generation", status_code=202)
def generation(body: GenerationBody, request: Request) -> dict[str, Any]:
    st, tc, models, clean, _dataset, _checksum, _rows, count = _generation_inputs(body, request)
    timeout = body.timeout_s or st.settings.default_process_timeout_s
    rec = st.jobs.submit(body.job_id,
                         lambda ctx: run_generation_evaluation(ctx, st.settings, tc.server, tc.version, models, clean),
                         keep_intermediates=False, timeout_s=timeout, low_priority=False)
    return {"job_id": rec.job_id, "status": rec.status, "generation_count": count}


@router.post("/perplexity", status_code=202)
def perplexity(body: PerplexityBody, request: Request) -> dict[str, Any]:
    st = request.app.state
    model = st.adapters.inspect(resolve_within(st.settings.data_dir, body.path))
    tc = st.engines.get("llamacpp").toolchain()
    cfg, ds = validate_perplexity(st.settings, tc, model, body.config)
    rec = st.jobs.submit(body.job_id, lambda ctx: run_perplexity(ctx, tc, model, cfg, ds), keep_intermediates=False,
                         timeout_s=body.timeout_s or st.settings.default_process_timeout_s, low_priority=False)
    return {"job_id": rec.job_id, "status": rec.status}
