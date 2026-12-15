"""Error type and the consistent error envelope {code, message, details, traceId}."""
from __future__ import annotations

from typing import Any


class EngineError(Exception):
    def __init__(self, code: str, message: str, *, details: dict[str, Any] | None = None, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
        self.status = status


class JobCancelled(Exception):
    """Raised inside a job runner when cancellation was requested and honoured."""


def envelope(code: str, message: str, details: dict[str, Any] | None, trace_id: str) -> dict[str, Any]:
    return {"code": code, "message": message, "details": details or {}, "traceId": trace_id}
