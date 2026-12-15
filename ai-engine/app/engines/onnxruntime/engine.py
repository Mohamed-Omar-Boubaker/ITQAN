from ...adapters.base.model_info import ModelFormat
from ..base.engine import PackageEngine


class OnnxRuntimeEngine(PackageEngine):
    id, display_name = "onnxruntime", "ONNX Runtime"
    required_modules = ("onnx", "onnxruntime")
    needs_cuda = False
    input_formats = (ModelFormat.ONNX,)
    output_format = ModelFormat.ONNX
    operation_id = "quantize_onnx"
    operation_label = "Quantize ONNX model"
    operation_description = "ONNX Runtime post-training quantization of an ONNX graph."
