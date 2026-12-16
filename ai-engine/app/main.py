"""LLMForge AI engine entry point. Bound to loopback; never exposed to the browser."""
from __future__ import annotations

import hmac
import logging
import uuid
from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .adapters.base.registry import default_adapter_registry
from .adapters.huggingface.hub_client import HubClient
from .adapters.ollama.client import OllamaClient
from .api.routes import (
    benchmark,
    capabilities,
    evaluation,
    health,
    huggingface,
    imatrix,
    inspect,
    jobs,
    ollama,
    operations,
    tools,
)
from .core.errors import EngineError, envelope
from .core.job_manager import JobManager
from .core.settings import Settings, get_settings, is_loopback
from .engines.base.registry import default_engine_registry
from .utils.logging import configure_logging

log = logging.getLogger("llmforge.engine")


def create_app(settings: Settings | None = None, ollama_transport: httpx.BaseTransport | None = None,
               hub_transport: httpx.BaseTransport | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.ensure_dirs()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        app.state.jobs.shutdown()

    app = FastAPI(title="LLMForge AI Engine", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.adapters = default_adapter_registry()
    app.state.engines = default_engine_registry(settings)
    app.state.jobs = JobManager(settings)
    token = settings.hf_token.get_secret_value() if settings.hf_token else None
    app.state.hub = HubClient(settings.hf_endpoint, token, settings.ollama_timeout_s, hub_transport)
    app.state.ollama = OllamaClient(settings.ollama_host, settings.ollama_timeout_s, ollama_transport)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        trace = request.headers.get("x-trace-id") or uuid.uuid4().hex
        request.state.trace_id = trace
        token = settings.internal_token
        if token and request.url.path != "/health":
            supplied = request.headers.get("x-llmforge-token", "")
            if not hmac.compare_digest(supplied, token):
                return JSONResponse(envelope("UNAUTHORIZED", "Missing or invalid internal token.", None, trace), status_code=401)
        response = await call_next(request)
        response.headers["x-trace-id"] = trace
        return response

    @app.exception_handler(EngineError)
    async def engine_error(request: Request, exc: EngineError):
        return JSONResponse(envelope(exc.code, exc.message, exc.details, request.state.trace_id), status_code=exc.status)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        log.exception("Unhandled error")
        return JSONResponse(envelope("INTERNAL_ERROR", "Unexpected engine error.", None, getattr(request.state, "trace_id", "-")), status_code=500)

    for r in (health.router, capabilities.router, inspect.router, operations.router, jobs.router, ollama.router, benchmark.router, evaluation.router, imatrix.router, huggingface.router, tools.router):
        app.include_router(r)
    return app


def run() -> None:
    configure_logging()
    s = get_settings()
    if not is_loopback(s.host) and not s.allow_non_loopback:
        raise SystemExit(f"Refusing to bind AI engine to non-loopback host '{s.host}'. Set LLMFORGE_ALLOW_NON_LOOPBACK=true to override (not recommended).")
    uvicorn.run(create_app(s), host=s.host, port=s.port, log_level="info")


if __name__ == "__main__":
    run()
