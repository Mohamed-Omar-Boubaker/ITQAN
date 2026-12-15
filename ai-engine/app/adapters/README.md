# Format adapters

Adapters identify and inspect model files without loading full weights into RAM where the format allows header-based inspection. The registry delegates by `can_handle(path)` and `inspect(path) -> ModelInfo`; it orders specific/quantized formats before generic layouts.

**Relationship:** adapters describe artifacts; they do not promise an operation. Capability resolution passes `ModelInfo` to independent engines. See [adapter/engine architecture](../../../docs/architecture/adapter-engine-model.md) and [format use-case diagram](../../../docs/architecture/use-cases.md#3-python-ai-execution-service).

Current adapter families include GGUF, Safetensors/Hugging Face, PyTorch `.bin` inspection, ONNX, GPTQ, AWQ, EXL2, and Ollama metadata. Pickle files are not unpickled; support can be inspect-only.
