# Model formats and what LLMForge will do with them

This folder documents current inspection scope and installed-tool-dependent operations. A format adapter can identify a model even when conversion, quantization, or inference is unavailable. Runtime capability resolution is authoritative for the current machine.

| Format | Inspect | Operations offered (only when the matrix says AVAILABLE) |
|---|---|---|
| GGUF (single or split) | header, tensors, quantization, shard completeness, truncation | quantize, copy, imatrix, benchmark, perplexity |
| Safetensors (HF directory) | config, tokenizer, shards (index-checked), param count | convert → GGUF, convert → quantized GGUF (architecture must be registered in the installed converter) |
| PyTorch `.bin` | file listing only (never unpickled) | none (convert to Safetensors first) |
| GPTQ / AWQ / EXL2 | detected from `quantization_config` / marker files | none in this release (engines scaffolded, reported Unavailable) |
| ONNX | file listing, optional graph metadata with `onnx` installed | none in this release |

Multimodal models, adapter-only (LoRA) directories and incomplete downloads are flagged and block conversion.

Use the format-specific pages for details. The project-level diagram separating inspection adapters from operation engines is in [`../architecture/adapter-engine-model.md`](../architecture/adapter-engine-model.md).
