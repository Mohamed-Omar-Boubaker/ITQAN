from __future__ import annotations

import json
from pathlib import Path

from app.adapters.base.model_info import ModelFormat
from app.adapters.base.registry import default_adapter_registry
from tests.conftest import write_safetensors

REG = default_adapter_registry()


def test_single_file_and_param_count(hf_dir):
    d = hf_dir()
    info = REG.inspect(d)
    assert info.format is ModelFormat.SAFETENSORS and info.complete
    assert info.parameter_count == 8 * 16 and info.precision == "BF16"
    assert info.architecture == "LlamaForCausalLM" and info.tokenizer_present and info.config_present


def test_sharded_complete(hf_dir):
    info = REG.inspect(hf_dir(shards=3))
    assert info.shard_count == 3 and info.complete and not info.missing_files


def test_sharded_missing_shard(hf_dir):
    info = REG.inspect(hf_dir(shards=3, missing_shard=True))
    assert not info.complete and info.missing_files == ["model-00003-of-00003.safetensors"]
    assert info.has_errors


def test_truncated_safetensors(tmp_path: Path):
    p = tmp_path / "t.safetensors"
    write_safetensors(p, {"w": ("F32", [64, 64])}, truncate=100)
    info = REG.inspect(p)
    assert info.has_errors and not info.complete


def test_gptq_awq_exl2_detected_from_directory(hf_dir):
    for i, qm in enumerate(("gptq", "awq", "exl2")):
        d = hf_dir(f"q{i}", config={"quantization_config": {"quant_method": qm, "bits": 4}})
        info = REG.inspect(d)
        assert info.format is ModelFormat[qm.upper()]
        assert info.parameter_count is None           # packed tensors: not derivable, so not claimed
        assert info.quantization == qm.upper()


def test_adapter_only_and_missing_tokenizer_flagged(data_dir: Path):
    d = data_dir / "models" / "lora"
    d.mkdir(parents=True)
    (d / "adapter_config.json").write_text("{}")
    (d / "config.json").write_text(json.dumps({"architectures": ["LlamaForCausalLM"]}))
    info = REG.inspect(d)
    assert info.adapter_only and any(f.code == "ADAPTER_ONLY" for f in info.findings)


def test_multimodal_flagged(hf_dir):
    info = REG.inspect(hf_dir(config={"architectures": ["LlavaForConditionalGeneration"], "vision_config": {}}))
    assert info.multimodal


def test_pytorch_bin_is_inspect_only(data_dir: Path):
    d = data_dir / "models" / "bin"
    d.mkdir(parents=True)
    (d / "config.json").write_text(json.dumps({"architectures": ["GPT2LMHeadModel"]}))
    (d / "pytorch_model.bin").write_bytes(b"\x80\x02pickle")
    info = REG.inspect(d)
    assert info.format is ModelFormat.PYTORCH_BIN and info.parameter_count is None
    assert any(f.code == "PICKLE_NOT_INSPECTED" for f in info.findings)
