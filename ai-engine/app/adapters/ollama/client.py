"""Client for Ollama's official HTTP API (GET /api/version, /api/tags, POST /api/show, /api/pull, /api/generate).
Model names are sent in JSON bodies only; nothing is parsed from shell output."""
from __future__ import annotations

import json
import re
import threading
import time
from html.parser import HTMLParser
from collections.abc import Callable
from typing import Any
from urllib.parse import quote, unquote, urlsplit

import httpx

from ...core.errors import EngineError, JobCancelled

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,127}(:[A-Za-z0-9._-]{1,64})?$")


class _LibraryPageParser(HTMLParser):
    """Extract only public title/description and model tag links from Ollama's library page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.title = ""
        self._in_title = False
        self._anchor: tuple[str, list[str]] | None = None
        self.anchors: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta":
            key = values.get("name", "").lower() or values.get("property", "").lower()
            if key in {"description", "og:description", "og:title"} and values.get("content"):
                self.meta[key] = values["content"].strip()
        elif tag == "title":
            self._in_title = True
        elif tag == "a":
            self._anchor = (values.get("href", ""), [])

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._anchor is not None:
            self._anchor[1].append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "a" and self._anchor is not None:
            href, parts = self._anchor
            self.anchors.append((href, " ".join(" ".join(parts).split())))
            self._anchor = None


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

    def catalog_preview(self, name: str) -> dict[str, Any]:
        """Read Ollama's public library page before allowing a registry pull."""
        validate_model_name(name)
        model = name.split(":", 1)[0]
        if model.startswith("hf.co/") or any(part in {".", ".."} for part in model.split("/")):
            raise EngineError("OLLAMA_CATALOG_UNAVAILABLE", "This model name has no Ollama Library page to preview.", status=422)
        page_path = "/".join(quote(part, safe="._-") for part in model.split("/"))
        url = f"https://ollama.com/library/{page_path}"
        try:
            with httpx.Client(timeout=10.0, follow_redirects=True, headers={"User-Agent": "ITQAN model preview"}) as c:
                response = c.get(url)
            if response.status_code == 404:
                suggestions = self._search_library(model)
                if suggestions:
                    return {
                        "name": name,
                        "title": f"Search results for {model}",
                        "description": "Choose the exact model name from Ollama Library before reviewing its tags and download size.",
                        "library_url": f"https://ollama.com/search?q={quote(model, safe='')}",
                        "variants": [],
                        "search_only": True,
                        "suggestions": suggestions,
                    }
                raise EngineError("OLLAMA_MODEL_NOT_FOUND", f"No Ollama Library model matched '{model}'. Search by its exact library name, such as glm-4.7-flash.", status=404)
            response.raise_for_status()
            page = _LibraryPageParser()
            page.feed(response.text)
            description = page.meta.get("og:description") or page.meta.get("description") or "Description is not listed by Ollama for this model."
            prefix = f"/library/{model}"
            variants = []
            for href, label in page.anchors:
                decoded_href = unquote(urlsplit(href).path)
                suffix = decoded_href[len(prefix):] if decoded_href.startswith(prefix) else ""
                has_size = re.search(r"\b\d+(?:\.\d+)?\s*(?:KB|MB|GB|TB)\b", label, re.IGNORECASE)
                if suffix.startswith(":") and "/tags" not in decoded_href and label and has_size:
                    if label not in variants:
                        variants.append(label)
            return {
                "name": name if ":" in name else f"{name}:latest",
                "title": page.meta.get("og:title") or page.title.strip() or model,
                "description": description,
                "library_url": url,
                "variants": variants[:60],
                "search_only": False,
                "suggestions": [],
            }
        except EngineError:
            raise
        except (httpx.HTTPError, ValueError) as e:
            raise EngineError("OLLAMA_CATALOG_UNAVAILABLE", "Could not read Ollama's public model information. Check your internet connection and try again.", details={"reason": str(e)}, status=502) from e

    @staticmethod
    def _search_library(query: str) -> list[dict[str, str]]:
        """Find canonical Library names when a short input is incomplete or ambiguous."""
        with httpx.Client(timeout=10.0, follow_redirects=True, headers={"User-Agent": "ITQAN model preview"}) as c:
            response = c.get("https://ollama.com/search", params={"q": query})
        response.raise_for_status()
        page = _LibraryPageParser()
        page.feed(response.text)
        suggestions: list[dict[str, str]] = []
        seen: set[str] = set()
        for href, label in page.anchors:
            path = unquote(urlsplit(href).path)
            if not path.startswith("/library/"):
                continue
            model_name = path.removeprefix("/library/").strip("/")
            if not model_name or ":" in model_name or not re.fullmatch(r"[A-Za-z0-9._/-]{1,128}", model_name):
                continue
            if model_name in seen:
                continue
            seen.add(model_name)
            library_path = "/".join(quote(part, safe="._-") for part in model_name.split("/"))
            suggestions.append({"name": model_name, "label": label or model_name,
                                "library_url": f"https://ollama.com/library/{library_path}"})
            if len(suggestions) >= 12:
                break
        return suggestions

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
