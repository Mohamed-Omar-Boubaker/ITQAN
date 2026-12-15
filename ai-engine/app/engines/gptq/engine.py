from ...adapters.base.model_info import ModelFormat
from ..base.engine import PackageEngine


class GptqEngine(PackageEngine):
    id, display_name = "gptq", "GPTQ (GPTQModel)"
    required_modules = ("gptqmodel",)
    needs_cuda = True
    input_formats = (ModelFormat.SAFETENSORS,)
    output_format = ModelFormat.GPTQ
    operation_id = "quantize_gptq"
    operation_label = "Quantize to GPTQ"
    operation_description = "Post-training GPTQ quantization of a full-precision Hugging Face checkpoint (needs calibration data)."
