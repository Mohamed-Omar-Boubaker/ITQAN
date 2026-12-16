from __future__ import annotations

from fastapi import APIRouter, Request

from ...core.optional_tools import setup_from_request

router = APIRouter(prefix="/api/tools", tags=["optional tools"])


@router.get("")
def list_tools(request: Request) -> dict:
    return {"quantization": setup_from_request(request).status(),
            "exl2": {"id": "exllamav2", "name": "EXL2 converter", "installed": False,
                     "phase": "gpu-required", "supports_cpu": False,
                     "message": "EXL2 conversion requires an NVIDIA CUDA GPU and a compatible CUDA/PyTorch build. It cannot be installed as a CPU workflow."}}


@router.post("/gptqmodel/install", status_code=202)
def install_gptqmodel(request: Request) -> dict:
    # This endpoint only starts a fixed allowlisted setup; package names and command options
    # are defined in OptionalToolSetup and never supplied by the browser.
    return setup_from_request(request).start()
