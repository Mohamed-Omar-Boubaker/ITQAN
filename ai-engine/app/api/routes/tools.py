from __future__ import annotations

from fastapi import APIRouter, Request

from ...core.optional_tools import exl2_setup_from_request, ollama_setup_from_request, setup_from_request

router = APIRouter(prefix="/api/tools", tags=["optional tools"])


@router.get("")
def list_tools(request: Request) -> dict:
    return {"quantization": setup_from_request(request).status(),
            "exl2": exl2_setup_from_request(request).status(),
            "ollama": ollama_setup_from_request(request).status()}


@router.post("/gptqmodel/install", status_code=202)
def install_gptqmodel(request: Request) -> dict:
    # This endpoint only starts a fixed allowlisted setup; package names and command options
    # are defined in OptionalToolSetup and never supplied by the browser.
    return setup_from_request(request).start()


@router.post("/exl2/install", status_code=202)
def install_exl2(request: Request) -> dict:
    return exl2_setup_from_request(request).start()


@router.post("/ollama/install", status_code=202)
def install_ollama(request: Request) -> dict:
    return ollama_setup_from_request(request).start()
