"""Hugging Face Hub downloads over the documented REST endpoints (revision info + /resolve/<commit>/<file>).
Nothing is downloaded unless the caller confirms the exact byte total; every file is size- and SHA-256-verified
(when the Hub provides an LFS digest) and the pinned commit is recorded. Requires internet."""
from __future__ import annotations

import hashlib
import re
import threading
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote

import httpx

from ...core.errors import EngineError, JobCancelled

_REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}(/[A-Za-z0-9][A-Za-z0-9._-]{0,95})?$")
_REV_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$")
_EXACT = {"config.json", "generation_config.json", "tokenizer.json", "tokenizer.model", "tokenizer_config.json",
          "special_tokens_map.json", "added_tokens.json", "vocab.json", "merges.txt", "model.safetensors.index.json"}
CHUNK = 1024 * 1024


def validate_repo_id(repo_id: str) -> str:
    if ".." in repo_id or not _REPO_RE.fullmatch(repo_id or ""):
        raise EngineError("INVALID_REPO_ID", "Repository id must look like 'owner/name'.", details={"repo_id": repo_id}, status=422)
    return repo_id


def validate_revision(rev: str) -> str:
    if ".." in rev or not _REV_RE.fullmatch(rev or ""):
        raise EngineError("INVALID_REVISION", "Revision must be a branch, tag or commit id.", details={"revision": rev}, status=422)
    return rev


def safe_relative(name: str) -> str:
    p = PurePosixPath(name)
    if (not name or p.is_absolute() or "\\" in name or ":" in name or any(part in ("", ".", "..") for part in p.parts)
            or len(name) > 240):
        raise EngineError("HF_UNSAFE_FILENAME", "The repository lists a file name that is not a safe relative path.",
                          details={"name": name}, status=422)
    return name


def plan_files(siblings: list[dict[str, Any]], explicit: list[str] | None) -> tuple[str, list[dict[str, Any]], list[str]]:
    """Choose which repository files to fetch. Returns (kind, files, warnings)."""
    by_name = {s["rfilename"]: s for s in siblings if isinstance(s.get("rfilename"), str)}
    warnings: list[str] = []
    if explicit:
        missing = [n for n in explicit if n not in by_name]
        if missing:
            raise EngineError("HF_FILE_NOT_FOUND", f"Not in the repository: {', '.join(missing[:5])}", status=422)
        chosen = [by_name[n] for n in explicit]
        kind = "gguf" if all(n.lower().endswith(".gguf") for n in explicit) else "custom"
    else:
        names = list(by_name)
        top = [n for n in names if "/" not in n]
        st = [n for n in top if n.endswith(".safetensors")]
        ggufs = [n for n in names if n.lower().endswith(".gguf")]
        bins = [n for n in top if re.fullmatch(r"pytorch_model.*\.bin(\.index\.json)?", n)]
        if st:
            kind, picked = "hf_checkpoint", [n for n in top if n in _EXACT or n.endswith(".safetensors")]
            if bins:
                warnings.append("PyTorch .bin files in the repository were skipped because Safetensors weights exist.")
        elif ggufs:
            raise EngineError("HF_SELECT_FILES", "This repository holds GGUF files; choose which one(s) to download (they are large).",
                              details={"gguf_files": [{"name": n, "size": by_name[n].get("size")} for n in ggufs]}, status=422)
        elif bins:
            kind, picked = "hf_checkpoint", [n for n in top if n in _EXACT or re.fullmatch(r"pytorch_model.*\.bin(\.index\.json)?", n)]
            warnings.append("Only PyTorch .bin weights exist; they can be inspected but not converted in this release.")
        else:
            raise EngineError("HF_NO_WEIGHTS", "No Safetensors, GGUF or PyTorch weights were found in this repository.", status=422)
        chosen = [by_name[n] for n in picked]
    files = []
    for s in chosen:
        name = safe_relative(s["rfilename"])
        lfs = s.get("lfs") or {}
        size = lfs.get("size", s.get("size"))
        if not isinstance(size, int):
            raise EngineError("HF_SIZE_UNKNOWN", f"The Hub did not report a size for {name}.", status=502)
        files.append({"name": name, "size": size, "sha256": lfs.get("sha256")})
    return kind, files, warnings


class HubClient:
    def __init__(self, endpoint: str, token: str | None, timeout_s: float = 30.0, transport: httpx.BaseTransport | None = None):
        self.endpoint = endpoint.rstrip("/")
        self._token = token
        self._timeout = timeout_s
        self._transport = transport

    def _client(self) -> httpx.Client:
        headers = {"Authorization": f"Bearer {self._token}"} if self._token else {}
        return httpx.Client(base_url=self.endpoint, timeout=httpx.Timeout(self._timeout, read=120), transport=self._transport,
                            follow_redirects=True, headers=headers)

    def _map(self, r: httpx.Response, what: str) -> EngineError:
        c = r.status_code
        if c == 401:
            return EngineError("HF_AUTH_REQUIRED", f"{what} needs authentication. Set LLMFORGE_HF_TOKEN for private repositories.", status=401)
        if c == 403:
            return EngineError("HF_GATED", f"{what} is gated. Accept its license on the model page, then set LLMFORGE_HF_TOKEN.", status=403)
        if c == 404:
            return EngineError("HF_NOT_FOUND", f"{what} was not found on the Hub.", status=404)
        return EngineError("HF_ERROR", f"The Hub returned HTTP {c} for {what}.", status=502)

    @staticmethod
    def _unreachable(e: Exception) -> EngineError:
        return EngineError("HF_UNREACHABLE", "Cannot reach the Hugging Face Hub. This operation needs an internet connection.",
                           details={"reason": type(e).__name__}, status=503)

    def revision_info(self, repo_id: str, revision: str) -> dict[str, Any]:
        validate_repo_id(repo_id)
        validate_revision(revision)
        try:
            with self._client() as c:
                r = c.get(f"/api/models/{repo_id}/revision/{quote(revision, safe='')}", params={"blobs": "true"})
        except httpx.HTTPError as e:
            raise self._unreachable(e) from e
        if r.status_code != 200:
            raise self._map(r, f"Repository '{repo_id}'")
        data = r.json()
        sha = data.get("sha")
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise EngineError("HF_ERROR", "The Hub did not return a commit id.", status=502)
        card = data.get("cardData") or {}
        lic = card.get("license") if isinstance(card, dict) else None
        lic = lic or next((t[8:] for t in data.get("tags", []) if isinstance(t, str) and t.startswith("license:")), None)
        return {"sha": sha, "siblings": data.get("siblings", []), "license": lic, "gated": data.get("gated", False),
                "private": bool(data.get("private"))}

    def download_file(self, repo_id: str, commit: str, f: dict[str, Any], dest_root: Path, on_bytes: Callable[[int], None],
                      cancel: threading.Event) -> str:
        """Stream one file to `dest_root/<name>`, verifying size and (if known) SHA-256. Returns the SHA-256."""
        target = dest_root / safe_relative(f["name"])
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".part")
        h = hashlib.sha256()
        got = 0
        try:
            with self._client().stream("GET", f"/{repo_id}/resolve/{commit}/{quote(f['name'])}") as r:
                if r.status_code != 200:
                    r.read()
                    raise self._map(r, f"File '{f['name']}'")
                with open(part, "wb") as out:
                    for chunk in r.iter_bytes(CHUNK):
                        if cancel.is_set():
                            raise JobCancelled()
                        out.write(chunk)
                        h.update(chunk)
                        got += len(chunk)
                        on_bytes(len(chunk))
        except OSError as e:
            code = "DISK_FULL" if getattr(e, "errno", None) == 28 else "IO_ERROR"
            raise EngineError(code, f"Could not write {f['name']}: {e}", status=507 if code == "DISK_FULL" else 500) from e
        except httpx.HTTPError as e:
            raise self._unreachable(e) from e
        if got != f["size"]:
            raise EngineError("HF_SIZE_MISMATCH", f"{f['name']}: received {got} bytes, expected {f['size']}.", status=502)
        digest = h.hexdigest()
        if f.get("sha256") and digest != f["sha256"]:
            raise EngineError("HF_CHECKSUM_MISMATCH", f"{f['name']}: SHA-256 does not match the Hub's value (corrupt download).", status=502)
        part.replace(target)
        return digest
