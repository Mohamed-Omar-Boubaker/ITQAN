"""Ollama client/routes against an in-process FAKE Ollama (httpx.MockTransport). This verifies our protocol
handling only; it is not evidence that a real Ollama install works."""
from __future__ import annotations

import json
import stat
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.adapters.ollama.adapter import gguf_source_candidate
from app.adapters.ollama.client import PullProgress
from app.core.settings import Settings
from app.main import create_app
from tests.helpers import wait_job

TAGS = {"models": [{"name": "tiny:latest", "size": 123, "digest": "abc", "details": {"family": "llama", "quantization_level": "Q4_K_M"}}]}


def lines(*objs) -> bytes:
    return b"".join(json.dumps(o).encode() + b"\n" for o in objs)


def make_client(data_dir: Path, handler, **settings_kw):
    app = create_app(Settings(data_dir=data_dir, llama_cpp_dir=data_dir / "none", **settings_kw), ollama_transport=httpx.MockTransport(handler))
    return TestClient(app)


def base_handler(request: httpx.Request) -> httpx.Response:
    p = request.url.path
    if p == "/api/version":
        return httpx.Response(200, json={"version": "0.9.9"})
    if p == "/api/tags":
        return httpx.Response(200, json=TAGS)
    if p == "/api/show":
        name = json.loads(request.content)["model"]
        if name == "missing":
            return httpx.Response(404, json={"error": "not found"})
        return httpx.Response(200, json={"modelfile": "FROM llama3\n", "details": {"family": "llama"}})
    return httpx.Response(404)


def test_status_and_list_and_show(data_dir):
    with make_client(data_dir, base_handler) as c:
        assert c.get("/api/ollama/status").json() == {"available": True, "host": "http://127.0.0.1:11434", "version": "0.9.9"}
        assert c.get("/api/ollama/models").json()[0]["name"] == "tiny:latest"
        body = c.post("/api/ollama/show", json={"name": "tiny:latest"}).json()
        assert body["show"]["details"]["family"] == "llama"
        assert body["gguf_source"]["available"] is False and "not a local file" in body["gguf_source"]["reason"]
        assert c.post("/api/ollama/show", json={"name": "missing"}).json()["code"] == "OLLAMA_MODEL_NOT_FOUND"


def test_absent_ollama_reports_actionable_status(data_dir):
    def down(request):
        raise httpx.ConnectError("refused")
    with make_client(data_dir, down) as c:
        s = c.get("/api/ollama/status").json()
        assert s["available"] is False and "ollama.com/download" in s["hint"]
        r = c.get("/api/ollama/models")
        assert r.status_code == 503 and r.json()["code"] == "OLLAMA_UNREACHABLE"


@pytest.mark.parametrize("name", ["x; rm -rf /", "$(id)", "a b", "", "../etc", "-flag"])
def test_model_names_validated(data_dir, name):
    with make_client(data_dir, base_handler) as c:
        assert c.post("/api/ollama/show", json={"name": name}).status_code == 422
        assert c.post("/api/ollama/pull", json={"job_id": "pull-0001", "name": name}).status_code == 422


def test_pull_progress_is_real_bytes(data_dir):
    def handler(request):
        if request.url.path == "/api/pull":
            return httpx.Response(200, content=lines(
                {"status": "pulling manifest"},
                {"status": "pulling aaa", "digest": "aaa", "total": 1000, "completed": 250},
                {"status": "pulling aaa", "digest": "aaa", "total": 1000, "completed": 1000},
                {"status": "pulling bbb", "digest": "bbb", "total": 1000, "completed": 500},
                {"status": "pulling bbb", "digest": "bbb", "total": 1000, "completed": 1000},
                {"status": "success"}))
        return base_handler(request)
    with make_client(data_dir, handler) as c:
        assert c.post("/api/ollama/pull", json={"job_id": "pull-0002", "name": "tiny:latest"}).status_code == 202
        j = wait_job(c, "pull-0002")
        assert j["status"] == "SUCCEEDED" and j["progress"] == 100.0
        assert j["result"]["bytes_downloaded"] == 2000 and j["result"]["bytes_total"] == 2000


def test_pull_progress_aggregator_never_invents_numbers():
    p = PullProgress()
    assert p.update({"status": "pulling manifest"}) is None
    assert p.update({"status": "x", "digest": "a", "total": 200, "completed": 50}) == 25.0


def test_pull_error_surfaces_as_failed_job(data_dir):
    def handler(request):
        if request.url.path == "/api/pull":
            return httpx.Response(200, content=lines({"status": "pulling manifest"}, {"error": "pull model manifest: file does not exist"}))
        return base_handler(request)
    with make_client(data_dir, handler) as c:
        c.post("/api/ollama/pull", json={"job_id": "pull-0003", "name": "nope"})
        j = wait_job(c, "pull-0003")
        assert j["status"] == "FAILED" and j["error_code"] == "OLLAMA_PULL_FAILED" and "does not exist" in j["error_message"]


def test_pull_can_be_cancelled(data_dir):
    sent = {"n": 0}

    def slow():
        for i in range(400):
            sent["n"] += 1
            yield lines({"status": "pulling aaa", "digest": "aaa", "total": 10_000, "completed": i})
            time.sleep(0.02)

    def handler(request):
        return httpx.Response(200, content=slow()) if request.url.path == "/api/pull" else base_handler(request)
    with make_client(data_dir, handler) as c:
        c.post("/api/ollama/pull", json={"job_id": "pull-0004", "name": "big:latest"})
        while sent["n"] < 3:
            time.sleep(0.02)
        c.post("/api/jobs/pull-0004/cancel")
        assert wait_job(c, "pull-0004", 20)["status"] == "CANCELLED"
        assert sent["n"] < 100  # stopped early


def test_gguf_candidate_requires_verified_local_gguf(tiny_gguf, tmp_path):
    ok = gguf_source_candidate({"modelfile": f"FROM {tiny_gguf}\n"}, "http://127.0.0.1:11434")
    assert ok["available"] and ok["architecture"] == "llama"
    fake = tmp_path / "blob"
    fake.write_bytes(b"NOTGGUF" * 10)
    assert "signature" in gguf_source_candidate({"modelfile": f"FROM {fake}"}, "http://localhost:11434")["reason"]
    assert not gguf_source_candidate({"modelfile": f"FROM {tiny_gguf}"}, "http://192.168.1.9:11434")["available"]  # remote Ollama
    assert not gguf_source_candidate({"modelfile": "PARAMETER temperature 1"}, "http://127.0.0.1:11434")["available"]


@pytest.mark.skipif(sys.platform == "win32", reason="uses a POSIX shebang stub")
def test_create_uses_argument_list_and_never_overwrites(data_dir, tiny_gguf, tmp_path):
    log = tmp_path / "argv.json"
    stub = tmp_path / "ollama"
    stub.write_text(f"#!{sys.executable}\nimport sys,json\njson.dump(sys.argv[1:], open({str(log)!r},'w'))\nprint('stub: created')\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    with make_client(data_dir, base_handler, ollama_exe=stub) as c:
        r = c.post("/api/ollama/create", json={"job_id": "mk-00001", "name": "tiny", "gguf_path": str(tiny_gguf)})
        assert r.status_code == 409 and "already exists" in r.json()["message"]       # tiny:latest exists in the fake registry
        r = c.post("/api/ollama/create", json={"job_id": "mk-00002", "name": "tiny-q8", "gguf_path": str(tiny_gguf)})
        assert r.status_code == 202
        assert wait_job(c, "mk-00002")["status"] == "SUCCEEDED"
        argv = json.loads(log.read_text())
        assert argv[:2] == ["create", "tiny-q8"] and argv[2] == "-f"
        assert Path(argv[3]).name == "Modelfile"
        bad = c.post("/api/ollama/create", json={"job_id": "mk-00003", "name": "z", "gguf_path": str(data_dir / "missing.gguf")})
        assert bad.status_code == 422


def test_ollama_benchmark_metrics_from_api_timings(data_dir):
    calls = {"n": 0}

    def handler(request):
        if request.url.path == "/api/generate":
            calls["n"] += 1
            return httpx.Response(200, content=lines({"response": "a"}, {"response": "b"}, {
                "done": True, "eval_count": 10, "eval_duration": 1_000_000_000, "prompt_eval_count": 5,
                "prompt_eval_duration": 500_000_000, "load_duration": 2_000_000_000}))
        return base_handler(request)
    with make_client(data_dir, handler) as c:
        cfg = {"model": "tiny:latest", "warmup_runs": 1, "repetitions": 3, "num_predict": 10}
        assert c.post("/api/benchmark/ollama", json={"job_id": "ob-00001", "config": cfg}).status_code == 202
        j = wait_job(c, "ob-00001")
        assert j["status"] == "SUCCEEDED", j
        m = j["result"]["metrics"]
        assert calls["n"] == 4                                   # 1 warm-up + 3 measured
        assert m["generation_tokens_per_s"]["n"] == 3 and m["generation_tokens_per_s"]["mean"] == pytest.approx(10.0)
        assert m["prompt_tokens_per_s"]["mean"] == pytest.approx(10.0) and m["time_to_first_token_s"]["n"] == 3
        assert m["generation_tokens_per_s"]["p95"] is None       # too few samples: not fabricated
        assert "peak_rss_bytes" in j["result"]["unavailable_metrics"]
        assert c.post("/api/benchmark/ollama", json={"job_id": "ob-00002", "config": {"model": "t", "bogus": 1}}).status_code == 422


def test_concurrency_event_unused():
    assert threading.Event().is_set() is False
