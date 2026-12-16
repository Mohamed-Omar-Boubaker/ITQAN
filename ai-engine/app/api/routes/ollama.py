from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...adapters.gguf.adapter import GgufAdapter
from ...adapters.ollama.adapter import gguf_source_candidate
from ...adapters.ollama.client import PullProgress, validate_model_name
from ...core.errors import EngineError
from ...core.path_guard import resolve_within
from ...quantization.pipeline import run_step

router = APIRouter(prefix="/api/ollama", tags=["ollama"])
JOB_ID = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")


class NameBody(BaseModel):
    name: str


class PullBody(BaseModel):
    job_id: str = JOB_ID
    name: str


class CreateBody(BaseModel):
    job_id: str = JOB_ID
    name: str
    gguf_path: str


@router.get("/status")
def status(request: Request) -> dict[str, Any]:
    return request.app.state.ollama.status()


@router.get("/models")
def models(request: Request) -> list[dict[str, Any]]:
    return request.app.state.ollama.list_models()


@router.post("/show")
def show(body: NameBody, request: Request) -> dict[str, Any]:
    st = request.app.state
    data = st.ollama.show(body.name)
    return {"show": data, "gguf_source": gguf_source_candidate(data, st.settings.ollama_host)}


@router.post("/preview")
def preview(body: NameBody, request: Request) -> dict[str, Any]:
    """Fetch the public Ollama Library description/tags; this route never pulls model data."""
    return request.app.state.ollama.catalog_preview(body.name)


@router.post("/pull", status_code=202)
def pull(body: PullBody, request: Request) -> dict[str, Any]:
    """Downloads from the Ollama registry — requires internet. Progress/cancel via /api/jobs/{id}."""
    st = request.app.state
    name = validate_model_name(body.name)

    def runner(ctx):
        prog, last = PullProgress(), {"s": ""}

        def on_event(ev: dict[str, Any]) -> None:
            pct = prog.update(ev)
            if prog.status != last["s"]:
                ctx.log("INFO", prog.status)
                last["s"] = prog.status
            done, total = prog.bytes
            ctx.progress(pct, f"{prog.status} ({done}/{total} bytes)" if total else prog.status)

        st.ollama.pull(name, on_event, ctx.cancel_event)
        return {"kind": "ollama_pull", "name": name, "bytes_downloaded": prog.bytes[0], "bytes_total": prog.bytes[1]}

    rec = st.jobs.submit(body.job_id, runner, keep_intermediates=False, timeout_s=24 * 3600, low_priority=False)
    return {"job_id": rec.job_id, "status": rec.status}


@router.post("/create", status_code=202)
def create(body: CreateBody, request: Request) -> dict[str, Any]:
    """Optional post-processing: `ollama create <name> -f Modelfile` with FROM <abs path to a LLMForge GGUF>.
    Does not quantize and refuses to overwrite an existing Ollama tag."""
    st = request.app.state
    name = validate_model_name(body.name)
    gguf = resolve_within(st.settings.data_dir, body.gguf_path)
    info = GgufAdapter().inspect(gguf) if gguf.is_file() else None
    if info is None or info.has_errors or not info.complete:
        raise EngineError("INVALID_GGUF", "The GGUF file is missing or failed validation.", status=422)
    exe = st.settings.ollama_exe or (Path(p) if (p := shutil.which("ollama")) else None)
    if exe is None:
        raise EngineError("OLLAMA_CLI_MISSING", "The 'ollama' command was not found. Install Ollama or set LLMFORGE_OLLAMA_EXE.", status=422)
    existing = {m.get("name") for m in st.ollama.list_models()}
    if name in existing or f"{name}:latest" in existing:
        raise EngineError("OLLAMA_NAME_EXISTS", f"An Ollama model named '{name}' already exists; choose a new name (originals are never replaced).", status=409)

    def runner(ctx):
        modelfile = ctx.workspace / "Modelfile"
        modelfile.write_text(f"FROM {gguf}\n", encoding="utf-8")
        run_step(ctx, "ollama create", [str(exe), "create", name, "-f", str(modelfile)])
        return {"kind": "ollama_create", "name": name, "from": str(gguf)}

    rec = st.jobs.submit(body.job_id, runner, keep_intermediates=False, timeout_s=3600, low_priority=False)
    return {"job_id": rec.job_id, "status": rec.status}
