from ...adapters.base.model_info import ModelFormat
from ..base.engine import PackageEngine


class Exl2Engine(PackageEngine):
    id, display_name = "exllamav2", "EXL2 (ExLlamaV2)"
    required_modules = ("exllamav2",)
    needs_cuda = True
    input_formats = (ModelFormat.SAFETENSORS,)
    output_format = ModelFormat.EXL2
    operation_id = "quantize_exl2"
    operation_label = "Quantize to EXL2"
    operation_description = "Variable-bitrate EXL2 quantization of a full-precision Hugging Face checkpoint."
