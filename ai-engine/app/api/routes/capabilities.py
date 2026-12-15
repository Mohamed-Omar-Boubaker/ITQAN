from __future__ import annotations

from fastapi import APIRouter, Request

from ...benchmarking.runner import LLAMACPP_PARAMS, OLLAMA_PARAMS
from ...core.hardware import detect_hardware
from ...evaluation.runner import PERPLEXITY_PARAMS

router = APIRouter(prefix="/api", tags=["capabilities"])


@router.get("/capabilities")
def capabilities(request: Request, refresh: bool = False) -> dict:
    st = request.app.state
    if refresh:
        for eng in st.engines.all():
            if hasattr(eng, "toolchain"):
                eng.toolchain(refresh=True)
    llama = st.engines.get("llamacpp").toolchain()
    return {
        "hardware": detect_hardware().model_dump(),
        "formats": [a.describe() for a in st.adapters.adapters],
        "engines": [{"status": e.status().model_dump(), "operations": [o.model_dump(mode="json") for o in e.operations()]}
                    for e in st.engines.all()],
        "measurements": {
            "benchmark_llamacpp": {"available": llama.bench is not None, "params": [p.model_dump(mode="json") for p in LLAMACPP_PARAMS]},
            "perplexity": {"available": llama.perplexity is not None, "params": [p.model_dump(mode="json") for p in PERPLEXITY_PARAMS]},
            "benchmark_ollama": {"available": True, "requires": "running Ollama", "params": [p.model_dump(mode="json") for p in OLLAMA_PARAMS]},
        },
    }
