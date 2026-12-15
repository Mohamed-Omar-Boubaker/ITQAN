from __future__ import annotations

import time


def wait_job(client, job_id: str, timeout: float = 90) -> dict:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in {"SUCCEEDED", "FAILED", "CANCELLED"}:
            return j
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish")
