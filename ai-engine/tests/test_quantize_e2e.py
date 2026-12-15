"""End-to-end through the HTTP API with the REAL llama-quantize binary (skipped when unavailable)."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

from app.adapters.gguf.adapter import GgufAdapter
from tests.conftest import needs_llamacpp

pytestmark = needs_llamacpp


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def req(src: Path, out_dir: Path, name: str, cfg: dict, job_id: str = "job-00000001", **extra) -> dict:
    return {"path": str(src), "engine_id": "llamacpp", "operation_id": "quantize_gguf", "config": cfg,
            "output": {"dir": str(out_dir), "filename": name}, "job_id": job_id, **extra}


def wait(client, job_id: str, timeout: float = 60) -> dict:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in {"SUCCEEDED", "FAILED", "CANCELLED"}:
            return j
        time.sleep(0.1)
    raise AssertionError("job did not finish")


def test_validate_shows_plan_and_estimate(client, tiny_gguf, data_dir):
    out_dir = data_dir / "models" / "out"
    r = client.post("/api/operations/validate", json={k: v for k, v in req(tiny_gguf, out_dir, "t-q8.gguf", {"quant_type": "Q8_0", "threads": 1}).items() if k != "job_id"}).json()
    assert r["valid"], r
    args = r["plan"]["steps"][0]["args"]
    assert args[-2:] == ["Q8_0", "1"] and args[0].endswith("llama-quantize")
    assert r["estimate"]["kind"] == "estimate" and r["estimate"]["disk_bytes"] > 0


def test_unknown_and_unsafe_params_rejected(client, tiny_gguf, data_dir):
    body = {k: v for k, v in req(tiny_gguf, data_dir / "models" / "out", "x.gguf", {"quant_type": "Q8_0", "extra_args": "; rm -rf /"}).items() if k != "job_id"}
    r = client.post("/api/operations/validate", json=body).json()
    assert not r["valid"] and any("Unknown parameter 'extra_args'" in e for e in r["errors"])
    body["config"] = {"quant_type": "Q99_9"}
    assert not client.post("/api/operations/validate", json=body).json()["valid"]


def test_quantize_end_to_end_keeps_original_immutable(client, tiny_gguf, data_dir):
    before_sum, before_mtime = sha(tiny_gguf), tiny_gguf.stat().st_mtime_ns
    out_dir = data_dir / "models" / "out"
    r = client.post("/api/operations/execute", json=req(tiny_gguf, out_dir, "tiny-Q8_0.gguf", {"quant_type": "Q8_0", "threads": 1}))
    assert r.status_code == 202, r.text
    job = wait(client, "job-00000001")
    assert job["status"] == "SUCCEEDED", job
    res = job["result"]
    out = Path(res["output_path"])
    assert out == out_dir.resolve() / "tiny-Q8_0.gguf" and out.is_file()
    assert res["checksum_sha256"] == sha(out) and res["output_info"]["quantization"] == "Q8_0"
    assert res["output_info"]["architecture"] == "llama" and res["peak_rss_bytes"]
    assert out.stat().st_size < tiny_gguf.stat().st_size
    assert GgufAdapter().inspect(out).complete
    # original untouched
    assert sha(tiny_gguf) == before_sum and tiny_gguf.stat().st_mtime_ns == before_mtime
    # real progress + logs recorded, nothing left half-written
    logs = client.get("/api/jobs/job-00000001/logs").json()["entries"]
    assert any("converting to" in e["message"] for e in logs)
    assert not list(out_dir.glob(".*partial*")) and not (data_dir / "jobs" / "job-00000001" / "work").exists()


def test_overwrite_never_by_default(client, tiny_gguf, data_dir):
    out_dir = data_dir / "models" / "out"
    out_dir.mkdir(parents=True)
    existing = out_dir / "keep.gguf"
    existing.write_bytes(b"precious")
    r = client.post("/api/operations/execute", json=req(tiny_gguf, out_dir, "keep.gguf", {"quant_type": "Q8_0"}))
    assert r.status_code == 422 and "already exists" in r.json()["message"]
    assert existing.read_bytes() == b"precious"


def test_failed_job_leaves_no_valid_output(client, tiny_gguf, data_dir):
    """Quantizing an already-quantized file without requantize is rejected up front; with a bad input the tool fails."""
    out_dir = data_dir / "models" / "out"
    q = out_dir / "base-Q8_0.gguf"
    assert client.post("/api/operations/execute", json=req(tiny_gguf, out_dir, q.name, {"quant_type": "Q8_0"}, "job-00000002")).status_code == 202
    assert wait(client, "job-00000002")["status"] == "SUCCEEDED"
    # requantize w/o flag -> refused with an actionable message, no job created
    r = client.post("/api/operations/execute", json=req(q, out_dir, "re.gguf", {"quant_type": "Q4_0"}, "job-00000003"))
    assert r.status_code == 422 and "Allow requantizing" in r.json()["message"]
    assert client.get("/api/jobs/job-00000003").status_code == 404
    # tool-level failure: structurally valid GGUF of an architecture llama.cpp does not know -> the real tool rejects it
    from tests.tinygguf import make_tiny_llama
    bad = make_tiny_llama(out_dir / "unknown-arch.gguf", arch="madeupnet")
    r = client.post("/api/operations/execute", json=req(bad, out_dir, "never.gguf", {"quant_type": "Q8_0"}, "job-00000004"))
    assert r.status_code == 202, r.text
    j = wait(client, "job-00000004")
    assert j["status"] == "FAILED" and j["error_code"] == "PROCESS_FAILED", j
    assert not (out_dir / "never.gguf").exists() and not list(out_dir.glob(".*partial*"))
    logs = client.get("/api/jobs/job-00000004/logs").json()["entries"]
    assert any(e["level"] == "ERROR" for e in logs)


def test_requantize_with_flag_succeeds(client, tiny_gguf, data_dir):
    out_dir = data_dir / "models" / "out"
    client.post("/api/operations/execute", json=req(tiny_gguf, out_dir, "a-Q8_0.gguf", {"quant_type": "Q8_0"}, "job-00000005"))
    assert wait(client, "job-00000005")["status"] == "SUCCEEDED"
    r = client.post("/api/operations/execute", json=req(out_dir / "a-Q8_0.gguf", out_dir, "b-Q4_0.gguf", {"quant_type": "Q4_0", "allow_requantize": True}, "job-00000006"))
    assert r.status_code == 202
    j = wait(client, "job-00000006")
    assert j["status"] == "SUCCEEDED" and j["result"]["output_info"]["quantization"] == "Q4_0"


def test_copy_is_a_separate_operation(client, tiny_gguf, data_dir):
    out_dir = data_dir / "models" / "out"
    body = {"path": str(tiny_gguf), "engine_id": "llamacpp", "operation_id": "copy_gguf", "config": {},
            "output": {"dir": str(out_dir), "filename": "copy.gguf"}, "job_id": "job-00000007"}
    assert client.post("/api/operations/execute", json=body).status_code == 202
    j = wait(client, "job-00000007")
    assert j["status"] == "SUCCEEDED" and j["result"]["operation_id"] == "copy_gguf"
    assert j["result"]["output_info"]["precision"] == "F16"


def test_cancel_running_job_leaves_nothing(client, tiny_gguf, data_dir, monkeypatch):
    """Cancel a job while its subprocess is running (slowed with a wrapper so the window is deterministic)."""
    import sys

    import app.engines.llamacpp.quantize as qz
    slow = data_dir / "slow.py"
    slow.write_text("import time,sys\nprint('[  1/ 21] x',flush=True)\ntime.sleep(60)\n")
    orig = qz.build_args
    monkeypatch.setattr(qz, "build_args", lambda *a, **k: [sys.executable, str(slow)])
    out_dir = data_dir / "models" / "out"
    assert client.post("/api/operations/execute", json=req(tiny_gguf, out_dir, "c.gguf", {"quant_type": "Q8_0"}, "job-00000008")).status_code == 202
    for _ in range(100):
        if client.get("/api/jobs/job-00000008").json()["progress"] > 0:
            break
        time.sleep(0.05)
    assert client.post("/api/jobs/job-00000008/cancel").status_code == 200
    assert wait(client, "job-00000008", 30)["status"] == "CANCELLED"
    assert not (out_dir / "c.gguf").exists()
    monkeypatch.setattr(qz, "build_args", orig)


def test_threads_above_cpu_count_rejected(client, tiny_gguf, data_dir):
    import os
    body = {k: v for k, v in req(tiny_gguf, data_dir / "models" / "out", "x.gguf", {"quant_type": "Q8_0", "threads": (os.cpu_count() or 1) + 1}).items() if k != "job_id"}
    r = client.post("/api/operations/validate", json=body).json()
    assert not r["valid"] and any("CPU threads" in e for e in r["errors"])
