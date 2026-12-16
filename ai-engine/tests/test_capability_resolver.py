from __future__ import annotations

from app.adapters.base.model_info import ModelFormat
from app.adapters.base.registry import default_adapter_registry
from app.capabilities.resolver import build_matrix
from app.core.hardware import GpuInfo, HardwareInfo
from app.engines.base.operation import CompatibilityStatus as S
from app.engines.base.registry import default_engine_registry
from tests.conftest import needs_llamacpp

CPU_ONLY = HardwareInfo(cpu_logical=8, cpu_physical=4, ram_total_bytes=16 << 30, ram_available_bytes=8 << 30, gpus=[])
WITH_GPU = CPU_ONLY.model_copy(update={"gpus": [GpuInfo(name="RTX", memory_total_mb=24000)]})


def entries(matrix):
    return {e.operation.id: e for e in matrix.entries}


@needs_llamacpp
def test_gguf_matrix_offers_only_valid_operations(settings, tiny_gguf):
    info = default_adapter_registry().inspect(tiny_gguf)
    m = build_matrix(info, default_engine_registry(settings), CPU_ONLY)
    e = entries(m)
    assert e["quantize_gguf"].status in (S.AVAILABLE, S.AVAILABLE_WITH_WARNINGS)
    assert e["copy_gguf"].status is not S.UNAVAILABLE
    assert e["convert_hf_to_gguf"].status is S.UNAVAILABLE and any("not accepted" in r for r in e["convert_hf_to_gguf"].reasons)
    for op in ("quantize_gptq", "quantize_awq", "quantize_exl2", "quantize_onnx"):
        assert e[op].status is S.UNAVAILABLE and e[op].reasons          # never advertised
    assert m.reachable_formats == [ModelFormat.GGUF]                    # only a real path is offered


def test_no_llamacpp_means_nothing_available(no_tools_settings, tiny_gguf):
    info = default_adapter_registry().inspect(tiny_gguf)
    m = build_matrix(info, default_engine_registry(no_tools_settings), CPU_ONLY)
    assert all(e.status is S.UNAVAILABLE for e in m.entries) and m.reachable_formats == []
    assert any("not installed" in r for r in entries(m)["quantize_gguf"].reasons)


def test_cpu_quantizers_report_missing_runtime_and_exl2_requires_cuda(no_tools_settings, hf_dir):
    info = default_adapter_registry().inspect(hf_dir())
    for hw in (CPU_ONLY, WITH_GPU):
        matrix = entries(build_matrix(info, default_engine_registry(no_tools_settings), hw))
        e = matrix["quantize_gptq"]
        assert e.status is S.UNAVAILABLE
        assert any("GPTQModel CPU runtime is not installed" in r for r in e.reasons)
        exl2 = matrix["quantize_exl2"]
        assert any("not installed" in r for r in exl2.reasons)
    cpu_exl2 = entries(build_matrix(info, default_engine_registry(no_tools_settings), CPU_ONLY))["quantize_exl2"]
    assert any("No NVIDIA CUDA GPU" in r for r in cpu_exl2.reasons)


def test_convert_unavailable_reasons(no_tools_settings, hf_dir):
    info = default_adapter_registry().inspect(hf_dir())
    e = entries(build_matrix(info, default_engine_registry(no_tools_settings), CPU_ONLY))["convert_hf_to_gguf"]
    assert e.status is S.UNAVAILABLE and any("convert_hf_to_gguf.py not found" in r for r in e.reasons)


def test_incomplete_model_blocks_everything(settings, tiny_gguf):
    shard = tiny_gguf.with_name("m-00001-of-00003.gguf")
    shard.write_bytes(tiny_gguf.read_bytes())
    info = default_adapter_registry().inspect(shard)
    m = build_matrix(info, default_engine_registry(settings), CPU_ONLY)
    assert all(e.status is S.UNAVAILABLE for e in m.entries)
