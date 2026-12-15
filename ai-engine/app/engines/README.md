# Optimization engines

An engine describes supported operation IDs, hardware/tool requirements, typed parameters, validation, resource estimates, and execution. The runtime registry and capability resolver decide what can actually be offered.

**Relationship:** an engine consumes adapter-produced `ModelInfo`; it is separate from the format adapter. Llama.cpp is the implemented local GGUF quantization path. Other family adapters can report unavailable until real execution exists. See [adapter/engine design](../../../docs/architecture/adapter-engine-model.md), [capability flow](../../../docs/architecture/capability-resolution.md), and the [AI use case](../../../docs/architecture/use-cases.md#3-python-ai-execution-service).

Never pass arbitrary shell text. Engines produce argument arrays from validated typed options and restrict work to guarded staging/output paths.
