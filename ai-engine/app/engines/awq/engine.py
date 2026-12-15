from ...adapters.base.model_info import ModelFormat
from ..base.engine import PackageEngine


class AwqEngine(PackageEngine):
    id, display_name = "awq", "AWQ (AutoAWQ)"
    required_modules = ("awq",)
    needs_cuda = True
    input_formats = (ModelFormat.SAFETENSORS,)
    output_format = ModelFormat.AWQ
    operation_id = "quantize_awq"
    operation_label = "Quantize to AWQ"
    operation_description = "Activation-aware weight quantization of a full-precision Hugging Face checkpoint (needs calibration data)."
