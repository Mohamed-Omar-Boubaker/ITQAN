"""In-engine job execution with durable state (state.json + job.log per job under <data>/jobs/<id>/).
Java is the system of record; this keeps the engine honest across its own restarts."""
from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from ..engines.base.engine import JobContext
from ..utils.files import atomic_write_json
from .errors import EngineError, JobCancelled
from .settings import Settings

TERMINAL = {"SUCCEEDED", "FAILED", "CANCELLED"}


def _now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass
class JobRecord:
    job_id: str
    status: str = "QUEUED"
    progress: float | None = 0.0
    stage: str = "Queued"
    error_code: str | None = None
    error_message: str | None = None
    created_at: str = field(default_factory=_now)
    started_at: str | None = None
    finished_at: str | None = None
    result: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class JobManager:
    def __init__(self, settings: Settings):
        self._s = settings
        self._pool = ThreadPoolExecutor(max_workers=settings.max_concurrent_jobs, thread_name_prefix="job")
        self._lock = threading.Lock()
        self._records: dict[str, JobRecord] = {}
        self._cancel: dict[str, threading.Event] = {}
        self._futures: dict[str, Future] = {}
        self._log_lock = threading.Lock()
        self._recover()

    # ---- paths ----
    def _dir(self, job_id: str) -> Path:
        return self._s.jobs_dir / job_id

    def _persist(self, rec: JobRecord) -> None:
        atomic_write_json(self._dir(rec.job_id) / "state.json", rec.to_dict())

    def _recover(self) -> None:
        """Jobs that were mid-flight when the engine died cannot be resumed; mark them FAILED, never SUCCEEDED."""
        if not self._s.jobs_dir.exists():
            return
        for state in self._s.jobs_dir.glob("*/state.json"):
            try:
                rec = JobRecord(**json.loads(state.read_text(encoding="utf-8")))
            except (OSError, ValueError, TypeError):
                continue
            if rec.status not in TERMINAL:
                rec.status, rec.error_code = "FAILED", "ENGINE_RESTARTED"
                rec.error_message = "The AI engine restarted while this job was running."
                rec.finished_at = _now()
                self._persist(rec)
            self._records[rec.job_id] = rec

    # ---- logging ----
    def _log(self, job_id: str, level: str, message: str) -> None:
        line = json.dumps({"ts": _now(), "level": level, "message": message}, ensure_ascii=False)
        with self._log_lock, open(self._dir(job_id) / "job.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def logs(self, job_id: str, after: int = 0, limit: int = 1000) -> tuple[list[dict[str, Any]], int]:
        p = self._dir(job_id) / "job.log"
        if not p.exists():
            return [], after
        with open(p, encoding="utf-8") as f:
            lines = f.read().splitlines()
        chunk = lines[after:after + limit]
        return [json.loads(x) for x in chunk], after + len(chunk)

    # ---- lifecycle ----
    def submit(self, job_id: str, runner: Callable[[JobContext], BaseModel | dict[str, Any]], *, keep_intermediates: bool,
               timeout_s: float, low_priority: bool) -> JobRecord:
        with self._lock:
            if job_id in self._records:
                raise EngineError("JOB_EXISTS", "A job with this id already exists.", status=409)
            rec = JobRecord(job_id=job_id)
            self._records[job_id] = rec
            self._cancel[job_id] = threading.Event()
        self._dir(job_id).mkdir(parents=True, exist_ok=True)
        self._persist(rec)

        def work() -> None:
            ev = self._cancel[job_id]
            if ev.is_set():
                return
            self._update(rec, status="RUNNING", stage="Starting", started_at=_now())
            ctx = JobContext(
                job_id=job_id, workspace=self._dir(job_id) / "work",
                log=lambda lvl, msg: self._log(job_id, lvl, msg),
                progress=lambda pct, stage: self._update(rec, progress=pct if pct is not None else rec.progress, stage=stage),
                cancel_event=ev, keep_intermediates=keep_intermediates, timeout_s=timeout_s, low_priority=low_priority)
            ctx.workspace.mkdir(parents=True, exist_ok=True)
            try:
                result = runner(ctx)
                self._update(rec, status="SUCCEEDED", progress=100.0, stage="Done", finished_at=_now(), result=result.model_dump(mode="json") if isinstance(result, BaseModel) else result)
            except JobCancelled:
                self._log(job_id, "WARN", "Job cancelled; staged output discarded.")
                self._update(rec, status="CANCELLED", stage="Cancelled", finished_at=_now())
            except EngineError as e:
                self._log(job_id, "ERROR", f"{e.code}: {e.message}")
                self._update(rec, status="FAILED", stage="Failed", error_code=e.code, error_message=e.message, finished_at=_now())
            except Exception as e:  # unexpected: surface it, never report success
                self._log(job_id, "ERROR", f"INTERNAL_ERROR: {e!r}")
                self._update(rec, status="FAILED", stage="Failed", error_code="INTERNAL_ERROR", error_message=str(e), finished_at=_now())
            finally:
                if not keep_intermediates:
                    import shutil
                    shutil.rmtree(ctx.workspace, ignore_errors=True)

        self._futures[job_id] = self._pool.submit(work)
        return rec

    def _update(self, rec: JobRecord, **changes: Any) -> None:
        with self._lock:
            for k, v in changes.items():
                setattr(rec, k, v)
            self._persist(rec)

    def get(self, job_id: str) -> JobRecord:
        rec = self._records.get(job_id)
        if rec is None:
            raise EngineError("JOB_NOT_FOUND", "Unknown job id.", status=404)
        return rec

    def cancel(self, job_id: str) -> JobRecord:
        rec = self.get(job_id)
        if rec.status in TERMINAL:
            return rec
        self._cancel[job_id].set()
        fut = self._futures.get(job_id)
        if rec.status == "QUEUED" and fut and fut.cancel():
            self._update(rec, status="CANCELLED", stage="Cancelled", finished_at=_now())
        else:
            self._update(rec, status="CANCELLING", stage="Cancelling")
        return rec

    def wait(self, job_id: str, timeout: float = 60) -> JobRecord:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            rec = self.get(job_id)
            if rec.status in TERMINAL:
                return rec
            time.sleep(0.05)
        return self.get(job_id)

    def shutdown(self) -> None:
        for ev in self._cancel.values():
            ev.set()
        self._pool.shutdown(wait=False, cancel_futures=True)
