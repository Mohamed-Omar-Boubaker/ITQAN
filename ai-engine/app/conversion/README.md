# Conversion helpers

`conversion/` contains safe path and helper code used for model-format conversion. A conversion engine is offered only if the installed converter supports the inspected architecture and requested output. Conversion creates a new derived artifact; it is not a copy or a quantization result.

See [capability resolution](../../../docs/architecture/capability-resolution.md), [GGUF conversion scope](../../../docs/model-formats/gguf.md), and [AI engine use cases](../../../docs/architecture/use-cases.md#3-python-ai-execution-service). Architecture coverage must be detected from the installed converter, with unsupported/multimodal limitations surfaced.
