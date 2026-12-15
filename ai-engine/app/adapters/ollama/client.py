"""Client for Ollama's official HTTP API (GET /api/version, /api/tags, POST /api/show, /api/pull, /api/generate).
Model names are sent in JSON bodies only; nothing is parsed from shell output."""
from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Callable
from typing import Any

import httpx

from ...core.errors import EngineError, JobCancelled

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,127}(:[A-Za-z0-9._-]{1,64})?$")


def validate_model_name(name: str) -> str:
    if not _NAME_RE.fullmatch(name or ""):
        raise EngineError("INVALID_MODEL_NAME", "Model name must look like 'name', 'namespace/name' or 'name:tag'.",
                          details={"name": name}, status=422)
    return name


class OllamaClient:
    def __init__(self, host: str, timeout_s: float = 30.0, transport: httpx.BaseTransport | None = None):
        self.host = host.rstrip("/")
        self._timeout = timeout_s
        self._transport = transport

    def _client(self, read_timeout: float | None = None) -> httpx.Client:
        t = httpx.Timeout(self._timeout, read=read_timeout if read_timeout is not None else self._timeout)
        return httpx.Client(base_url=self.host, timeout=t, transport=self._transport)

    def _unreachable(self, e: Exception) -> EngineError:
        return EngineError("OLLAMA_UNREACHABLE", f"Cannot reach Ollama at {self.host}. Is it installed and running?",
                           details={"reason": str(e)}, status=503)

    # ---- read-only ----
    def status(self) -> dict[str, Any]:
        """Lightweight availability check. Never starts generation."""
        try:
            with self._client() as c:
                r = c.get("/api/version")
            r.raise_for_status()
            return {"available": True, "host": self.host, "version": r.json().get("version")}
        except (httpx.HTTPError, ValueError) as e:
            return {"available": False, "host": self.host, "version": None,
                    "error": f"Ollama is not reachable at {self.host}: {e}",
                    "hint": "Install Ollama from https://ollama.com/download and start it, or fix the configured host."}

    def list_models(self) -> list[dict[str, Any]]:
        try:
            with self._client() as c:
                r = c.get("/api/tags")
            r.raise_for_status()
            return list(r.json().get("models", []))
        except httpx.HTTPStatusError as e:
            raise EngineError("OLLAMA_ERROR", f"Ollama returned HTTP {e.response.status_code}.", status=502) from e
        except (httpx.HTTPError, ValueError) as e:
            raise self._unreachable(e) from e

    def show(self, name: str) -> dict[str, Any]:
        validate_model_name(name)
        try:
            with self._client() as c:
                r = c.post("/api/show", json={"model": name})
            if r.status_code == 404:
                raise EngineError("OLLAMA_MODEL_NOT_FOUND", f"Model '{name}' is not installed in Ollama.", status=404)
            r.raise_for_status()
            return dict(r.json())
        except EngineError:
            raise
        except httpx.HTTPStatusError as e:
            raise EngineError("OLLAMA_ERROR", f"Ollama returned HTTP {e.response.status_code}.", status=502) from e
        except (httpx.HTTPError, ValueError) as e:
            raise self._unreachable(e) from e

    # ---- pull (needs internet; streamed) ----
    def pull(self, name: str, on_event: Callable[[dict[str, Any]], None], cancel: threading.Event) -> None:
        validate_model_name(name)
        try:
            with self._client(read_timeout=300).stream("POST", "/api/pull", json={"model": name, "stream": True}) as r:
                if r.status_code != 200:
                    r.read()
                    raise EngineError("OLLAMA_PULL_FAILED", f"Ollama refused the pull (HTTP {r.status_code}).", details={"body": r.text[:500]}, status=502)
                for line in r.iter_lines():
                    if cancel.is_set():
                        raise JobCancelled()  # leaving the context closes the connection, which stops the download
                    if not line.strip():
                        continue
                    ev = json.loads(line)
                    if "error" in ev:
                        raise EngineError("OLLAMA_PULL_FAILED", str(ev["error"]), status=502)
                    on_event(ev)
        except (JobCancelled, EngineError):
            raise
        except (httpx.HTTPError, ValueError) as e:
            raise self._unreachable(e) from e

    # ---- timed generation for benchmarks (explicit user action only) ----
    def generate_timed(self, name: str, prompt: str, options: dict[str, Any], cancel: threading.Event) -> dict[str, Any]:
        validate_model_name(name)
        t0 = time.monotonic()
        ttft: float | None = None
        final: dict[str, Any] = {}
        try:
            with self._client(read_timeout=600).stream("POST", "/api/generate",
                                                       json={"model": name, "prompt": prompt, "stream": True, "options": options}) as r:
                if r.status_code != 200:
                    r.read()
                    raise EngineError("OLLAMA_GENERATE_FAILED", f"Ollama returned HTTP {r.status_code}.", details={"body": r.text[:500]}, status=502)
                for line in r.iter_lines():
                    if cancel.is_set():
                        raise JobCancelled()
                    if not line.strip():
                        continue
                    ev = json.loads(line)
                    if "error" in ev:
                        raise EngineError("OLLAMA_GENERATE_FAILED", str(ev["error"]), status=502)
                    if ttft is None and ev.get("response"):
                        ttft = time.monotonic() - t0
                    if ev.get("done"):
                        final = ev
        except (JobCancelled, EngineError):
            raise
        except (httpx.HTTPError, ValueError) as e:
            raise self._unreachable(e) from e
        return {"ttft_s": ttft, "wall_s": time.monotonic() - t0, "prompt_eval_count": final.get("prompt_eval_count"),
                "prompt_eval_duration_ns": final.get("prompt_eval_duration"), "eval_count": final.get("eval_count"),
                "eval_duration_ns": final.get("eval_duration"), "load_duration_ns": final.get("load_duration")}


class PullProgress:
    """Aggregates Ollama pull events (per-layer digest/total/completed) into one real byte-based percentage."""

    def __init__(self) -> None:
        self.layers: dict[str, list[int]] = {}
        self.status = "starting"

    def update(self, ev: dict[str, Any]) -> float | None:
        self.status = str(ev.get("status", self.status))
        if ev.get("digest") and ev.get("total"):
            self.layers[ev["digest"]] = [int(ev["total"]), int(ev.get("completed", 0))]
        if self.status == "success":
            return 100.0
        total = sum(t for t, _ in self.layers.values())
        done = sum(c for _, c in self.layers.values())
        return min(99.0, 100.0 * done / total) if total else None

    @property
    def bytes(self) -> tuple[int, int]:
        return sum(c for _, c in self.layers.values()), sum(t for t, _ in self.layers.values())
