from __future__ import annotations

from pathlib import Path

import pytest

from app.adapters.gguf.adapter import GgufAdapter
from app.adapters.gguf.reader import GGUFError, read_header


def test_inspect_real_gguf_metadata(tiny_gguf: Path):
    info = GgufAdapter().inspect(tiny_gguf)
    assert not info.has_errors and info.complete
    assert info.architecture == "llama"
    assert info.name == "tiny-test-llama"
    assert info.context_length == 128
    assert info.precision in {"F16"} and info.quantization is None
    assert info.tokenizer_present is True
    # 21 tensors, params computed from tensor shapes (not guessed)
    h = read_header(tiny_gguf)
    assert info.parameter_count == sum(t.n_elements for t in h.tensors) > 0
    assert info.parameter_count_source == "tensor_shapes"
    assert info.total_size_bytes == tiny_gguf.stat().st_size


def test_truncated_gguf_is_flagged(tiny_gguf: Path):
    cut = tiny_gguf.with_name("cut.gguf")
    cut.write_bytes(tiny_gguf.read_bytes()[: tiny_gguf.stat().st_size - 4096])
    info = GgufAdapter().inspect(cut)
    assert info.has_errors and not info.complete
    assert any(f.code == "TRUNCATED" for f in info.findings)


def test_bad_magic(tmp_path: Path):
    p = tmp_path / "x.gguf"
    p.write_bytes(b"NOPE" + b"\0" * 64)
    with pytest.raises(GGUFError):
        read_header(p)
    info = GgufAdapter().inspect(p)
    assert info.has_errors and info.findings[0].code == "GGUF_INVALID"


def test_garbage_header_does_not_crash(tmp_path: Path):
    p = tmp_path / "g.gguf"
    p.write_bytes(b"GGUF" + b"\x03\x00\x00\x00" + b"\xff" * 16)  # absurd counts
    assert GgufAdapter().inspect(p).has_errors


def test_split_gguf_missing_shard_detected(tiny_gguf: Path):
    shard = tiny_gguf.with_name("model-00001-of-00002.gguf")
    shard.write_bytes(tiny_gguf.read_bytes())
    info = GgufAdapter().inspect(shard)
    assert info.shard_count == 2 and info.complete is False
    assert info.missing_files == ["model-00002-of-00002.gguf"]
    assert any(f.code == "MISSING_SHARDS" for f in info.findings)


def test_split_gguf_all_shards_present(tiny_gguf: Path):
    for i in (1, 2):
        tiny_gguf.with_name(f"m-0000{i}-of-00002.gguf").write_bytes(tiny_gguf.read_bytes())
    info = GgufAdapter().inspect(tiny_gguf.with_name("m-00002-of-00002.gguf"))
    assert info.complete and info.shard_count == 2
    assert info.primary_path.endswith("m-00001-of-00002.gguf")  # engines get the first shard
