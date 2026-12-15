"""HF -> GGUF -> quantized GGUF with the REAL llama.cpp converter (running under a separate Python that has torch)
and the REAL llama-quantize / llama-imatrix. Skipped unless the three LLMFORGE_* env vars point at them."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from app.adapters.base.model_info import ModelFormat
from app.adapters.base.registry import default_adapter_registry
from app.adapters.gguf.adapter import GgufAdapter
from app.capabilities.resolver import build_matrix
from app.core.hardware import detect_hardware
from app.engines.base.operation import CompatibilityStatus as S
from app.engines.base.registry import default_engine_registry
from app.engines.llamacpp.detect import detect
from tests.conftest import needs_converter
from tests.helpers import wait_job

pytestmark = needs_converter


def tree_hash(d: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(d.rglob("*")):
        if p.is_file():
            h.update(p.name.encode() + p.read_bytes())
    return h.hexdigest()


def op(src: Path, out_dir: Path, name: str, operation: str, cfg: dict, job_id: str) -> dict:
    return {"path": str(src), "engine_id": "llamacpp", "operation_id": operation, "config": cfg,
            "output": {"dir": str(out_dir), "filename": name}, "job_id": job_id}


def test_detect_reads_the_real_converter(settings):
    tc = detect(settings)
    assert "LlamaForCausalLM" in tc.converter_architectures and len(tc.converter_architectures) > 50
    assert "f16" in tc.converter_outtypes and tc.converter_missing_modules == []
    assert tc.convert_script and tc.converter_python


def test_matrix_for_hf_directory(settings, tiny_hf):
    info = default_adapter_registry().inspect(tiny_hf)
    assert info.format is ModelFormat.SAFETENSORS and info.complete and info.architecture == "LlamaForCausalLM"
    m = build_matrix(info, default_engine_registry(settings), detect_hardware())
    e = {x.operation.id: x for x in m.entries}
    assert e["convert_hf_to_gguf"].status is not S.UNAVAILABLE and e["convert_and_quantize_hf"].status is not S.UNAVAILABLE
    assert e["quantize_gguf"].status is S.UNAVAILABLE                      # wrong input format for that operation
    assert e["quantize_gptq"].status is S.UNAVAILABLE                      # still honest about unimplemented engines
    assert m.reachable_formats == [ModelFormat.GGUF]


def test_unsupported_architecture_is_reported_not_attempted(settings, tiny_hf):
    cfg = json.loads((tiny_hf / "config.json").read_text())
    cfg["architectures"] = ["TotallyMadeUpForCausalLM"]
    (tiny_hf / "config.json").write_text(json.dumps(cfg))
    info = default_adapter_registry().inspect(tiny_hf)
    e = {x.operation.id: x for x in build_matrix(info, default_engine_registry(settings), detect_hardware()).entries}
    assert e["convert_hf_to_gguf"].status is S.UNAVAILABLE
    assert any("TotallyMadeUpForCausalLM" in r and "not registered" in r for r in e["convert_hf_to_gguf"].reasons)


def test_convert_to_gguf_keeps_source_immutable(client, tiny_hf, data_dir):
    before = tree_hash(tiny_hf)
    out_dir = data_dir / "models" / "converted"
    r = client.post("/api/operations/execute", json=op(tiny_hf, out_dir, "hf-tiny-F16.gguf", "convert_hf_to_gguf", {"outtype": "f16"}, "conv-0001"))
    assert r.status_code == 202, r.text
    j = wait_job(client, "conv-0001", 180)
    assert j["status"] == "SUCCEEDED", j
    out = Path(j["result"]["output_path"])
    info = GgufAdapter().inspect(out)
    src = default_adapter_registry().inspect(tiny_hf)
    assert info.complete and info.architecture == "llama" and info.precision == "F16" and info.tokenizer_present
    assert info.parameter_count == src.parameter_count                      # every source weight made it across
    assert j["result"]["checksum_sha256"] == hashlib.sha256(out.read_bytes()).hexdigest()
    assert tree_hash(tiny_hf) == before and not list(out_dir.glob(".*partial*"))


def test_convert_and_quantize_with_and_without_intermediate(client, tiny_hf, data_dir):
    out_dir = data_dir / "models" / "cq"
    cfg = {"quant_type": "Q8_0", "intermediate_type": "f16", "keep_intermediate": True}
    assert client.post("/api/operations/execute", json=op(tiny_hf, out_dir, "m-Q8_0.gguf", "convert_and_quantize_hf", cfg, "cq-00001")).status_code == 202
    j = wait_job(client, "cq-00001", 240)
    assert j["status"] == "SUCCEEDED", j
    res = j["result"]
    assert res["output_info"]["quantization"] == "Q8_0" and res["stats"]["lineage"] == ["SOURCE", "CONVERTED", "OPTIMIZED"]
    (inter,) = res["intermediates"]
    assert inter["role"] == "CONVERTED" and Path(inter["path"]).is_file() and inter["info"]["precision"] == "F16"
    assert len(res["commands"]) == 2 and Path(res["commands"][0][1]).name == "convert_hf_to_gguf.py"
    assert Path(res["output_path"]).stat().st_size < Path(inter["path"]).stat().st_size

    cfg["keep_intermediate"] = False
    client.post("/api/operations/execute", json=op(tiny_hf, out_dir, "m2-Q4_0.gguf", "convert_and_quantize_hf", {**cfg, "quant_type": "Q4_0"}, "cq-00002"))
    j2 = wait_job(client, "cq-00002", 240)
    assert j2["status"] == "SUCCEEDED" and j2["result"]["intermediates"] == []
    assert sorted(p.name for p in out_dir.iterdir() if p.is_file()) == ["m-Q8_0-F16-intermediate.gguf", "m-Q8_0.gguf", "m2-Q4_0.gguf"]
    assert not (data_dir / "jobs" / "cq-00002" / "work").exists()


def test_validation_blocks_overwriting_intermediate(client, tiny_hf, data_dir):
    out_dir = data_dir / "models" / "cq"
    out_dir.mkdir(parents=True)
    (out_dir / "x-Q8_0-F16-intermediate.gguf").write_bytes(b"mine")
    body = op(tiny_hf, out_dir, "x-Q8_0.gguf", "convert_and_quantize_hf", {"quant_type": "Q8_0", "intermediate_type": "f16", "keep_intermediate": True}, "cq-00003")
    r = client.post("/api/operations/execute", json=body)
    assert r.status_code == 422 and "Intermediate file already exists" in r.json()["message"]
    assert (out_dir / "x-Q8_0-F16-intermediate.gguf").read_bytes() == b"mine"


def test_converter_failure_leaves_no_output(client, tiny_hf, data_dir):
    (tiny_hf / "tokenizer.model").write_bytes(b"this is not a sentencepiece model")   # passes inspection, breaks the real converter
    out_dir = data_dir / "models" / "bad"
    client.post("/api/operations/execute", json=op(tiny_hf, out_dir, "bad.gguf", "convert_and_quantize_hf", {"quant_type": "Q8_0", "intermediate_type": "f16"}, "cq-00004"))
    j = wait_job(client, "cq-00004", 180)
    assert j["status"] == "FAILED" and j["error_code"] == "PROCESS_FAILED"
    assert not out_dir.exists() or not any(out_dir.iterdir())
    assert any(e["level"] == "ERROR" for e in client.get("/api/jobs/cq-00004/logs").json()["entries"])


def test_imatrix_then_quantize_with_it(client, tiny_gguf, data_dir):
    ds = data_dir / "datasets"
    ds.mkdir(exist_ok=True)
    (ds / "calib.txt").write_text(" ".join(["hello world the quick brown fox"] * 400))
    out_dir = data_dir / "models" / "imx"
    body = {"job_id": "imx-0001", "path": str(tiny_gguf), "config": {"dataset_path": str(ds / "calib.txt"), "context_length": 64, "max_chunks": 4, "threads": 1},
            "output": {"dir": str(out_dir), "filename": "tiny.imatrix"}}
    assert client.post("/api/imatrix/compute", json=body).status_code == 202
    j = wait_job(client, "imx-0001")
    assert j["status"] == "SUCCEEDED", j
    r = j["result"]
    assert r["chunk_count"] == 4 and r["tensor_entries"] > 0 and Path(r["path"]).is_file()
    assert r["checksum_sha256"] == hashlib.sha256(Path(r["path"]).read_bytes()).hexdigest()

    q = op(tiny_gguf, out_dir, "tiny-Q4_0.gguf", "quantize_gguf", {"quant_type": "Q4_0", "imatrix_path": r["path"], "threads": 1}, "imx-0002")
    assert client.post("/api/operations/execute", json=q).status_code == 202
    jq = wait_job(client, "imx-0002")
    assert jq["status"] == "SUCCEEDED" and jq["result"]["output_info"]["quantization"] == "Q4_0"
    assert "--imatrix" in jq["result"]["commands"][0]
    assert any("loaded" in e["message"] and "importance matrix" in e["message"] for e in client.get("/api/jobs/imx-0002/logs").json()["entries"])


def test_imatrix_guards(client, tiny_gguf, data_dir):
    ds = data_dir / "datasets"
    ds.mkdir(exist_ok=True)
    (ds / "c.txt").write_text("hello world " * 200)

    def post(cfg, name, jid):
        return client.post("/api/imatrix/compute", json={"job_id": jid, "path": str(tiny_gguf), "config": {"context_length": 64, **cfg}, "output": {"dir": str(data_dir / "models" / "i"), "filename": name}})
    assert "must end with .imatrix" in post({"dataset_path": str(ds / "c.txt")}, "x.bin", "ig-00001").json()["message"]
    assert post({"dataset_path": str(ds / "missing.txt")}, "x.imatrix", "ig-00002").json()["code"] == "DATASET_NOT_FOUND"
    assert "trained context" in post({"dataset_path": str(ds / "c.txt"), "context_length": 4096}, "x.imatrix", "ig-00003").json()["message"]
    assert post({"dataset_path": str(ds / "c.txt"), "bogus": 1}, "x.imatrix", "ig-00004").status_code == 422
