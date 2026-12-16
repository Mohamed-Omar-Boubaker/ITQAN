# Quantization pipeline

Coordinates supported operations from validated source through staging, output inspection/checksum, and result metadata. Llama.cpp runs GGUF quantization/conversion; ONNX Runtime runs CPU dynamic weight quantization for supported single-file ONNX graphs. Each engine performs its own validation and publishes output atomically.

**Relationship:** consumes an artifact and typed operation config; writes a separate output; only after verification may Java register it with a parent-artifact lineage link. Failure/cancel must not register a partial result. See [job lifecycle](../../../docs/architecture/job-lifecycle.md), [model relationship diagram](../../../docs/database/erd.md), and the [AI use case diagram](../../../docs/architecture/use-cases.md#3-python-ai-execution-service).
