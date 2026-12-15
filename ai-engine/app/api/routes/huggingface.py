from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...adapters.huggingface.hub_client import plan_files, validate_repo_id, validate_revision
from ...core.errors import EngineError
from ...core.path_guard import sanitize_filename
from ...utils.files import free_bytes

router = APIRouter(prefix="/api/hf", tags=["huggingface"])
DISK_MARGIN = 1.15


class PreviewBody(BaseModel):
    repo_id: str
    revision: str = "main"
    files: list[str] | None = None


class DownloadBody(PreviewBody):
    job_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    dest_name: str | None = None
    confirmed_total_bytes: int = Field(ge=0, description="Must equal the total from /preview: explicit consent to this exact download")


def _plan(request: Request, body: PreviewBody) -> dict[str, Any]:
    st = request.app.state
    validate_repo_id(body.repo_id)
    validate_revision(body.revision)
    info = st.hub.revision_info(body.repo_id, body.revision)
    kind, files, warnings = plan_files(info["siblings"], body.files)
    total = sum(f["size"] for f in files)
    free = free_bytes(st.settings.models_dir)
    if info["gated"]:
        warnings.append("Repository is gated; a token with accepted license is required (LLMFORGE_HF_TOKEN).")
    return {"repo_id": body.repo_id, "requested_revision": body.revision, "commit_sha": info["sha"], "license": info["license"],
            "gated": bool(info["gated"]), "private": info["private"], "kind": kind, "files": files, "total_bytes": total,
            "free_bytes": free, "fits_on_disk": free >= int(total * DISK_MARGIN), "requires_internet": True, "warnings": warnings}


@router.post("/preview")
def preview(body: PreviewBody, request: Request) -> dict[str, Any]:
    """Read-only: lists exactly what would be downloaded and how big it is. Downloads nothing."""
    return _plan(request, body)


@router.post("/download", status_code=202)
def download(body: DownloadBody, request: Request) -> dict[str, Any]:
    st = request.app.state
    plan = _plan(request, body)
    if body.confirmed_total_bytes != plan["total_bytes"]:
        raise EngineError("DOWNLOAD_NOT_CONFIRMED", "Confirm the exact download size shown by /preview before downloading.",
                          details={"total_bytes": plan["total_bytes"]}, status=422)
    if not plan["fits_on_disk"]:
        raise EngineError("INSUFFICIENT_DISK", f"Not enough free disk: need about {int(plan['total_bytes'] * DISK_MARGIN)} bytes, {plan['free_bytes']} free.",
                          details={"needed_bytes": int(plan["total_bytes"] * DISK_MARGIN), "free_bytes": plan["free_bytes"]}, status=422)
    dest_name = sanitize_filename(body.dest_name or body.repo_id.replace("/", "--"))
    final = st.settings.models_dir / "huggingface" / dest_name
    if final.exists():
        raise EngineError("DESTINATION_EXISTS", f"'{dest_name}' already exists; originals are never overwritten.", status=409)

    def runner(ctx):
        root = ctx.workspace / "dl"
        root.mkdir(parents=True, exist_ok=True)
        total, done = plan["total_bytes"], {"n": 0}
        sums: dict[str, str] = {}

        def on_bytes(n: int) -> None:
            done["n"] += n
            ctx.progress(min(95.0, 95.0 * done["n"] / total) if total else None, f"Downloading ({done['n']}/{total} bytes)")

        for f in plan["files"]:
            ctx.log("INFO", f"GET {f['name']} ({f['size']} bytes) @ {plan['commit_sha'][:12]}")
            sums[f["name"]] = st.hub.download_file(body.repo_id, plan["commit_sha"], f, root, on_bytes, ctx.cancel_event)
        ctx.progress(96.0, "Validating download")
        gguf = [f["name"] for f in plan["files"] if f["name"].lower().endswith(".gguf")]
        target = root / sorted(gguf)[0] if plan["kind"] == "gguf" and gguf else root
        info = st.adapters.inspect(target)
        if info.has_errors or not info.complete:
            raise EngineError("OUTPUT_INVALID", "Downloaded files failed validation: " + "; ".join(f.message for f in info.findings if f.level == "error"), status=502)
        final.parent.mkdir(parents=True, exist_ok=True)
        try:
            root.replace(final)               # atomic when on the same filesystem (workspace lives under the data root)
        except OSError:
            tmp = final.with_name(f".{final.name}.partial-{ctx.job_id[:8]}")
            try:
                shutil.move(str(root), str(tmp))
                tmp.replace(final)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        rel = Path(info.primary_path).relative_to(root)        # "." for a directory model, the file name for a GGUF
        final_info = st.adapters.inspect(final / rel)
        return {"kind": "hf_download", "repo_id": body.repo_id, "commit_sha": plan["commit_sha"], "license": plan["license"],
                "source_url": f"{st.hub.endpoint}/{body.repo_id}", "path": str(final), "primary_path": final_info.primary_path,
                "info": final_info.model_dump(mode="json"), "total_bytes": total,
                "files": [{**f, "sha256_verified": sums[f["name"]]} for f in plan["files"]], "downloaded_at_internet": True}

    rec = st.jobs.submit(body.job_id, runner, keep_intermediates=False, timeout_s=24 * 3600, low_priority=False)
    return {"job_id": rec.job_id, "status": rec.status, "total_bytes": plan["total_bytes"], "commit_sha": plan["commit_sha"]}
