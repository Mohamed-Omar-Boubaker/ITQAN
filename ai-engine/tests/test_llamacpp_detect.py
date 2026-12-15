from __future__ import annotations

from pathlib import Path

from app.capabilities.architecture_support import parse_converter_architectures, parse_converter_outtypes
from app.engines.llamacpp.detect import detect, parse_quantize_help
from tests.conftest import needs_llamacpp

HELP = (Path(__file__).parent / "fixtures" / "llama-quantize-help.txt").read_text()


def test_parse_help_fixture_from_real_build():
    types, flags, copy = parse_quantize_help(HELP)
    names = {t.name for t in types}
    assert {"Q8_0", "Q4_K_M", "Q6_K", "Q5_K_M", "F16"} <= names
    assert copy and "COPY" not in names                 # COPY is a separate operation, not a quant type
    assert "usage" not in {n.lower() for n in names}     # no false positives from prose lines
    assert {"--allow-requantize", "--imatrix", "--keep-split", "--output-tensor-type"} <= flags
    q8 = next(t for t in types if t.name == "Q8_0")
    assert q8.type_id == 7


def test_parse_help_unknown_text_yields_nothing():
    types, flags, copy = parse_quantize_help("random text\n  Q4_0 : not in an allowed list")
    assert types == [] and not copy


def test_converter_architecture_parsing():
    script = '''
@ModelBase.register("LlamaForCausalLM", "LlamaModel",
                    "MistralForCausalLM")
class LlamaModel(TextModel): ...
@MmprojModel.register("Idefics3ForConditionalGeneration")
class V(MmprojModel): ...
@ModelBase.register("Qwen2ForCausalLM")
class Q(TextModel): ...
parser.add_argument("--outtype", type=str, choices=["f32", "f16", "bf16", "q8_0", "auto"], default="f16")
'''
    assert parse_converter_architectures(script) == {"LlamaForCausalLM", "LlamaModel", "MistralForCausalLM", "Qwen2ForCausalLM"}
    assert parse_converter_outtypes(script) == ["f32", "f16", "bf16", "q8_0", "auto"]


@needs_llamacpp
def test_detect_real_toolchain(settings):
    tc = detect(settings)
    assert tc.quantize and tc.quantize.is_file()
    assert tc.version and "build" in tc.version
    assert len(tc.quant_types) > 10 and tc.supports_copy
    assert "--allow-requantize" in tc.quantize_flags
    # release archives ship no converter: it is only reported when one is actually configured
    assert (tc.convert_script is not None) == (settings.llama_cpp_convert_script is not None)


def test_missing_toolchain_reports_problem(no_tools_settings):
    tc = detect(no_tools_settings)
    assert tc.quantize is None and any("llama-quantize not found" in p for p in tc.problems)
