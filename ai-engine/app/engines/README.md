# Optimization engines

An engine describes supported operation IDs, hardware/tool requirements, typed parameters, validation, resource estimates, and execution. The runtime registry and capability resolver decide what can actually be offered.

**Relationship:** an engine consumes adapter-produced `ModelInfo`; it is separate from the format adapter. Llama.cpp handles GGUF quantization and HF-to-GGUF conversion. ONNX Runtime implements CPU dynamic weight quantization for a single self-contained ONNX graph. GPTQ and AWQ use GPTQModel's CPU Torch backends to execute real calibration-based jobs for complete Hugging Face Safetensors directories. Their large optional runtime is installed in a separate local virtual environment only after confirmation in Settings. EXL2 remains unavailable without a compatible CUDA GPU and its GPU toolchain; it is not represented as a CPU operation. See [adapter/engine design](../../../docs/architecture/adapter-engine-model.md), [capability flow](../../../docs/architecture/capability-resolution.md), and the [AI use case](../../../docs/architecture/use-cases.md#3-python-ai-execution-service).

Never pass arbitrary shell text. Engines produce argument arrays from validated typed options and restrict work to guarded staging/output paths.
