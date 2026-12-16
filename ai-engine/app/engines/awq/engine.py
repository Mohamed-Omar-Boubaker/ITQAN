from ...adapters.base.model_info import ModelFormat
from ..huggingface_quantization import HuggingFaceQuantizationEngine


class AwqEngine(HuggingFaceQuantizationEngine):
    id, display_name = "awq", "AWQ (GPTQModel)"
    operation_id = "quantize_awq"
    operation_label = "Quantize to AWQ"
    operation_description = "CPU-capable activation-aware AWQ quantization using GPTQModel's portable Torch backend and calibration text."
    output_format = ModelFormat.AWQ
