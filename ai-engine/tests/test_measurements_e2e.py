"""Benchmark + perplexity with the REAL llama.cpp tools (skipped when LLMFORGE_LLAMA_CPP_DIR is unset)."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.evaluation import metrics
from tests.conftest import needs_llamacpp
from tests.helpers import wait_job


def bench_body(path: Path, job_id: str, **cfg) -> dict:
    base = {"prompt_tokens": 16, "gen_tokens": 8, "repetitions": 3, "threads": 1}
    return {"job_id": job_id, "path": str(path), "config": {**base, **cfg}}


@needs_llamacpp
def test_llamacpp_benchmark_real(client, tiny_gguf):
    assert client.post("/api/benchmark/llamacpp", json=bench_body(tiny_gguf, "bench-001")).status_code == 202
    j = wait_job(client, "bench-001")
    assert j["status"] == "SUCCEEDED", j
    r = j["result"]
    pp, tg = r["metrics"]["prompt_tokens_per_s"], r["metrics"]["generation_tokens_per_s"]
    assert pp["n"] == 3 and tg["n"] == 3 and pp["mean"] > 0 and tg["mean"] > 0
    assert pp["p95"] is None                                       # fewer than 20 samples
    assert r["metrics"]["peak_rss_bytes"] and r["metrics"]["total_tokens_per_s"]["derived"] is True
    assert "time_to_first_token" in r["unavailable_metrics"]       # llama-bench cannot report it: marked, not invented
    assert r["tool_version"] and r["hardware"]["backends"]


@needs_llamacpp
def test_benchmark_fingerprint_reflects_settings(client, tiny_gguf):
    prints = []
    for i, cfg in enumerate(({}, {}, {"gen_tokens": 4})):
        client.post("/api/benchmark/llamacpp", json=bench_body(tiny_gguf, f"fp-0000{i}", repetitions=1, **cfg))
        prints.append(wait_job(client, f"fp-0000{i}")["result"]["config_fingerprint"])
    assert prints[0] == prints[1] != prints[2]


@needs_llamacpp
def test_benchmark_validation(client, tiny_gguf, data_dir, hf_dir):
    for cfg, frag in (({"repetitions": 0}, "at least"), ({"extra": "x"}, "Unknown parameter")):
        r = client.post("/api/benchmark/llamacpp", json=bench_body(tiny_gguf, "bad-00001", **cfg))
        assert r.status_code == 422 and frag in r.json()["message"]
    r = client.post("/api/benchmark/llamacpp", json={"job_id": "bad-00002", "path": str(hf_dir()), "config": {}})
    assert r.status_code == 422 and r.json()["code"] == "MODEL_NOT_BENCHMARKABLE"
    assert client.get("/api/jobs/bad-00001").status_code == 404     # invalid requests never create jobs


@pytest.fixture
def dataset(data_dir: Path) -> Path:
    d = data_dir / "datasets"
    d.mkdir(parents=True, exist_ok=True)
    p = d / "text.txt"
    p.write_text(" ".join(["hello world the quick brown fox"] * 400))
    return p


@needs_llamacpp
def test_perplexity_real_and_reproducible(client, tiny_gguf, dataset):
    body = {"path": str(tiny_gguf), "config": {"dataset_path": str(dataset), "context_length": 64, "max_chunks": 4, "threads": 1}}
    results = []
    for i in (1, 2):
        assert client.post("/api/evaluation/perplexity", json={**body, "job_id": f"ppl-0000{i}"}).status_code == 202
        j = wait_job(client, f"ppl-0000{i}")
        assert j["status"] == "SUCCEEDED", j
        results.append(j["result"])
    a, b = results
    assert 100 < a["metrics"]["perplexity"] < 2000 and a["metrics"]["perplexity_stderr"] > 0     # random model: PPL ≈ vocab size
    assert a["metrics"]["chunks_evaluated"] == 4
    assert a["metrics"]["perplexity"] == b["metrics"]["perplexity"]                              # deterministic
    assert a["comparability"]["vocab_size"] == 512 and a["comparability"]["dataset_sha256"]
    assert a["config_fingerprint"] == b["config_fingerprint"]


@needs_llamacpp
def test_perplexity_guards(client, tiny_gguf, dataset, data_dir):
    def post(cfg, jid):
        return client.post("/api/evaluation/perplexity", json={"job_id": jid, "path": str(tiny_gguf), "config": cfg})
    assert "trained context" in post({"dataset_path": str(dataset), "context_length": 4096}, "pg-00001").json()["message"]
    assert post({"dataset_path": "/etc/hostname", "context_length": 64}, "pg-00002").json()["code"] == "PATH_OUTSIDE_DATA_ROOT"
    assert post({"dataset_path": str(data_dir / "datasets" / "nope.txt"), "context_length": 64}, "pg-00003").json()["code"] == "DATASET_NOT_FOUND"
    binary = data_dir / "datasets" / "bin.txt"
    binary.write_bytes(b"abc\x00def" * 100)
    assert post({"dataset_path": str(binary), "context_length": 64}, "pg-00004").json()["code"] == "DATASET_INVALID"


def test_text_metrics():
    assert metrics.exact_match("The Cat!", "the cat") == 1.0 and metrics.exact_match("a", "b") == 0.0
    assert metrics.token_f1("the quick fox", "quick brown fox") == pytest.approx(2 * (2 / 3) * (2 / 3) / (4 / 3))
    assert metrics.token_f1("", "") == 1.0 and metrics.token_f1("x", "") == 0.0
    assert metrics.json_valid('{"a": 1}', ["a"]) and not metrics.json_valid('{"a": 1}', ["b"])
    assert not metrics.json_valid("[1]") and not metrics.json_valid("nope")
