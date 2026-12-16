from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.settings import Settings, is_loopback
from app.main import create_app


def test_health(client):
    assert client.get("/health").json() == {"status": "UP", "service": "llmforge-ai-engine"}


def test_error_envelope_for_outside_path(client):
    r = client.post("/api/inspect", json={"path": "/etc/passwd"}, headers={"x-trace-id": "abc123"})
    body = r.json()
    assert r.status_code == 400 and body["code"] == "PATH_OUTSIDE_DATA_ROOT" and body["traceId"] == "abc123"
    assert set(body) == {"code", "message", "details", "traceId"}


def test_internal_token_enforced_except_health(data_dir):
    app = create_app(Settings(data_dir=data_dir, internal_token="s3cret"))
    with TestClient(app) as c:
        assert c.get("/health").status_code == 200
        assert c.get("/api/capabilities").status_code == 401
        assert c.get("/api/capabilities", headers={"x-llmforge-token": "wrong"}).status_code == 401
        assert c.get("/api/capabilities", headers={"x-llmforge-token": "s3cret"}).status_code == 200


def test_loopback_detection():
    assert is_loopback("127.0.0.1") and is_loopback("localhost") and is_loopback("::1")
    assert not is_loopback("0.0.0.0") and not is_loopback("192.168.1.5")


def test_capabilities_lists_all_engines_and_formats(client):
    body = client.get("/api/capabilities").json()
    assert {e["status"]["id"] for e in body["engines"]} == {"llamacpp", "gptq", "awq", "exllamav2", "onnxruntime"}
    assert {f["format"] for f in body["formats"]} == {"GGUF", "ONNX", "GPTQ", "AWQ", "EXL2", "SAFETENSORS", "PYTORCH_BIN"}
    for engine_id in ("gptq", "awq", "exllamav2"):
        engine = next(e for e in body["engines"] if e["status"]["id"] == engine_id)
        assert engine["status"]["implemented"] is True


def test_unknown_job_404(client):
    assert client.get("/api/jobs/nope").json()["code"] == "JOB_NOT_FOUND"
