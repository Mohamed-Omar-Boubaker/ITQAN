from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/{job_id}")
def get_job(job_id: str, request: Request) -> dict:
    return request.app.state.jobs.get(job_id).to_dict()


@router.post("/{job_id}/cancel")
def cancel(job_id: str, request: Request) -> dict:
    return request.app.state.jobs.cancel(job_id).to_dict()


@router.get("/{job_id}/logs")
def logs(job_id: str, request: Request, after: int = 0, limit: int = 1000) -> dict:
    jobs = request.app.state.jobs
    jobs.get(job_id)  # 404 when unknown
    entries, nxt = jobs.logs(job_id, after, min(limit, 5000))
    return {"entries": entries, "next": nxt}
