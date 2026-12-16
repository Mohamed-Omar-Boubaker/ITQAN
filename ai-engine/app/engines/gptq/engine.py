from ...adapters.base.model_info import ModelFormat
from ..huggingface_quantization import HuggingFaceQuantizationEngine


class GptqEngine(HuggingFaceQuantizationEngine):
    id, display_name = "gptq", "GPTQ (GPTQModel)"
    operation_id = "quantize_gptq"
    operation_label = "Quantize to GPTQ"
    operation_description = "CPU-capable post-training GPTQ quantization of a full-precision Hugging Face checkpoint using calibration text."
    output_format = ModelFormat.GPTQ
