# Adapters, engines and the compatibility matrix

Two independent plug-in axes, both in `ai-engine/app`:

* **Format adapters** (`adapters/`): `can_handle(path)` + `inspect(path) -> ModelInfo`. They read headers only
  (GGUF key/values + tensor table; Safetensors JSON header; HF `config.json`). Pickle-based `.bin` files are never unpickled.
  Order in `default_adapter_registry()` matters: quantized/ONNX/GGUF are tried before generic Safetensors/PyTorch.
* **Optimization engines** (`engines/`): `operations()`, `evaluate(model, hardware)`, `validate(...)`, `estimate_resources(...)`, `execute(...)`.
  `llamacpp` implements GGUF quantization/conversion. `onnxruntime` implements CPU dynamic weight quantization for single-file graphs without external weights. `gptq` and `awq` execute calibration-based CPU jobs through a separate GPTQModel virtual environment; outputs are inspected, checksummed and published as independent artifacts. `exllamav2` runs a real two-pass EXL2 converter job in an isolated CUDA environment; it is unavailable on CPU-only systems.

`capabilities/resolver.build_matrix()` asks every engine to `evaluate()` the inspected model on the detected hardware and returns
`AVAILABLE | AVAILABLE_WITH_WARNINGS | UNAVAILABLE` entries with concrete reasons, plus the formats reachable via available operations.
Parameters come from each operation's `ParamSpec` list; the same specs validate requests server-side (unknown keys rejected) and
generate the frontend form, so the UI can only offer what the installed tool supports.

Detection is read from the real tools: quantization types and option flags from `llama-quantize`'s usage text, supported HF
architectures and `--outtype` choices from the installed `convert_hf_to_gguf.py`.
