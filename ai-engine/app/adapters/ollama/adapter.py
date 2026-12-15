"""Ollama ↔ GGUF relationship. Ollama's registry is NOT an export API. The only thing we do is check whether
`/api/show` reports a local file that is verifiably a GGUF; registering it is a separate, explicit user action."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ...core.settings import is_loopback
from ..gguf.adapter import GgufAdapter

_FROM = re.compile(r"^\s*FROM\s+(.+?)\s*$", re.IGNORECASE | re.MULTILINE)


def gguf_source_candidate(show: dict[str, Any], ollama_host: str) -> dict[str, Any]:
    from urllib.parse import urlparse
    host = urlparse(ollama_host).hostname or ""
    if not is_loopback(host):
        return {"available": False, "reason": "Ollama is not on this machine, so its files cannot be inspected."}
    m = _FROM.search(str(show.get("modelfile", "")))
    if not m:
        return {"available": False, "reason": "The Modelfile does not name a source file. Provide the GGUF or the Hugging Face/Safetensors source instead."}
    ref = m.group(1).strip().strip('"')
    p = Path(ref)
    if not p.is_absolute() or not p.is_file():
        return {"available": False, "reason": "The Modelfile source is not a local file (it is a model reference). Ollama's registry is not a guaranteed export interface; provide the GGUF or Hugging Face/Safetensors source."}
    try:
        with open(p, "rb") as f:
            magic = f.read(4)
    except OSError:
        return {"available": False, "reason": "The source file could not be read."}
    if magic != b"GGUF":
        return {"available": False, "reason": "The referenced file is not a GGUF (signature check failed)."}
    info = GgufAdapter().inspect(p)
    if info.has_errors or not info.complete:
        return {"available": False, "reason": "The referenced GGUF failed validation: " + "; ".join(f.message for f in info.findings if f.level == "error")}
    return {"available": True, "path": str(p), "format": info.format.value, "architecture": info.architecture,
            "quantization": info.quantization, "size_bytes": info.total_size_bytes,
            "note": "Verified GGUF signature and header. Importing copies it into the LLMForge data directory; the Ollama original stays untouched."}
