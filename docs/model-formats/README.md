# Model formats and what LLMForge will do with them

This folder documents current inspection scope and installed-tool-dependent operations. A format adapter can identify a model even when conversion, quantization, or inference is unavailable. Runtime capability resolution is authoritative for the current machine.

| Format | Inspect | Operations offered (only when the matrix says AVAILABLE) |
|---|---|---|
| GGUF (single or split) | header, tensors, quantization, shard completeness, truncation | quantize, copy, imatrix, benchmark, perplexity |
| Safetensors (HF directory) | config, tokenizer, shards (index-checked), param count | convert → GGUF, convert → quantized GGUF (architecture must be registered in the installed converter) |
| PyTorch `.bin` | file listing only (never unpickled) | none (convert to Safetensors first) |
| GPTQ / AWQ / EXL2 | detected from `quantization_config` / marker files | GPTQ and AWQ quantize full Hugging Face Safetensors directories using local CPU calibration; EXL2 quantizes them on NVIDIA CUDA hardware |
| ONNX | file listing and graph metadata | CPU dynamic weight quantization for a single self-contained `.onnx` file |

Multimodal models, adapter-only (LoRA) directories and incomplete downloads are flagged and block conversion.

Ollama keeps pulled models in its own registry, so a pull alone does not add an ITQAN artifact. For a local Ollama model whose installed Modelfile exposes a GGUF that passes signature and header validation, the Ollama page can copy that file into ITQAN's data directory and register it. The copy then appears in Optimization Studio and can use the GGUF operations supported by the local toolchain; the Ollama original remains untouched. Other Ollama models must be imported from a compatible local GGUF or Hugging Face/Safetensors source.

Use the format-specific pages for details. The project-level diagram separating inspection adapters from operation engines is in [`../architecture/adapter-engine-model.md`](../architecture/adapter-engine-model.md).
