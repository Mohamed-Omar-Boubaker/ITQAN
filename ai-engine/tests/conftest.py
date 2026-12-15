from __future__ import annotations

import json
import os
import struct
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
from tinygguf import make_tiny_llama

from app.core.settings import Settings
from app.main import create_app

LLAMA_DIR = os.environ.get("LLMFORGE_LLAMA_CPP_DIR")
needs_llamacpp = pytest.mark.skipif(not LLAMA_DIR or not (Path(LLAMA_DIR) / "llama-quantize").exists()
                                    and not (Path(LLAMA_DIR) / "llama-quantize.exe").exists(),
                                    reason="LLMFORGE_LLAMA_CPP_DIR not set to a llama.cpp build")


CONVERT_SCRIPT = os.environ.get("LLMFORGE_LLAMA_CPP_CONVERT_SCRIPT")
CONVERTER_PY = os.environ.get("LLMFORGE_CONVERTER_PYTHON")
needs_converter = pytest.mark.skipif(
    not (LLAMA_DIR and CONVERT_SCRIPT and CONVERTER_PY and Path(CONVERT_SCRIPT).is_file() and Path(CONVERTER_PY).is_file()),
    reason="needs LLMFORGE_LLAMA_CPP_DIR, LLMFORGE_LLAMA_CPP_CONVERT_SCRIPT and LLMFORGE_CONVERTER_PYTHON (python with torch+transformers)")


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    d = tmp_path / "data"
    d.mkdir()
    return d


@pytest.fixture
def settings(data_dir: Path) -> Settings:
    kw = {"data_dir": data_dir}
    if LLAMA_DIR:
        kw["llama_cpp_dir"] = Path(LLAMA_DIR)
    return Settings(**kw)


@pytest.fixture
def no_tools_settings(data_dir: Path) -> Settings:
    """Settings that cannot find llama.cpp (PATH is not consulted because llama_cpp_dir points nowhere)."""
    return Settings(data_dir=data_dir, llama_cpp_dir=data_dir / "nonexistent", llama_cpp_convert_script=None, converter_python=None)


@pytest.fixture
def client(settings: Settings):
    with TestClient(create_app(settings)) as c:
        yield c


@pytest.fixture
def tiny_gguf(data_dir: Path) -> Path:
    d = data_dir / "models" / "src"
    d.mkdir(parents=True)
    return make_tiny_llama(d / "tiny-f16.gguf")


@pytest.fixture
def tiny_hf(data_dir: Path) -> Path:
    from tiny_hf import make_tiny_hf_llama
    return make_tiny_hf_llama(data_dir / "models" / "hf-tiny")


def write_safetensors(path: Path, tensors: dict[str, tuple[str, list[int]]], *, truncate: int = 0) -> None:
    """tensors: name -> (dtype, shape). Data is zero-filled; header is real."""
    sizes = {"F32": 4, "F16": 2, "BF16": 2, "I32": 4, "I8": 1}
    header, off = {}, 0
    for name, (dt, shape) in tensors.items():
        n = sizes[dt]
        for s in shape:
            n *= s
        header[name] = {"dtype": dt, "shape": shape, "data_offsets": [off, off + n]}
        off += n
    hb = json.dumps(header).encode()
    with open(path, "wb") as f:
        f.write(struct.pack("<Q", len(hb)) + hb + b"\0" * (off - truncate))


@pytest.fixture
def hf_dir(data_dir: Path):
    def build(name: str = "hf-model", *, config: dict | None = None, tokenizer: bool = True, shards: int = 1,
              missing_shard: bool = False, extra_files: tuple[str, ...] = ()) -> Path:
        d = data_dir / "models" / name
        d.mkdir(parents=True)
        cfg = {"architectures": ["LlamaForCausalLM"], "model_type": "llama", "max_position_embeddings": 2048}
        cfg.update(config or {})
        (d / "config.json").write_text(json.dumps(cfg))
        if tokenizer:
            (d / "tokenizer.json").write_text("{}")
        weight_map = {}
        for i in range(1, shards + 1):
            fname = "model.safetensors" if shards == 1 else f"model-{i:05d}-of-{shards:05d}.safetensors"
            weight_map[f"layer{i}.weight"] = fname
            if not (missing_shard and i == shards):
                write_safetensors(d / fname, {f"layer{i}.weight": ("BF16", [8, 16])})
        if shards > 1:
            (d / "model.safetensors.index.json").write_text(json.dumps({"weight_map": weight_map}))
        for extra in extra_files:
            (d / extra).write_text("{}")
        return d
    return build
