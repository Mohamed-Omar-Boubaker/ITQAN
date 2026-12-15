# Quantization pipeline

Coordinates a supported quantization operation from a validated source through staging, native tool execution, output inspection/checksum, and result metadata. Llama.cpp quantization is the currently implemented path; quantization options are derived from the installed binary and validated again before process launch.

**Relationship:** consumes an artifact and typed operation config; writes a separate output; only after verification may Java register it with a parent-artifact lineage link. Failure/cancel must not register a partial result. See [job lifecycle](../../../docs/architecture/job-lifecycle.md), [model relationship diagram](../../../docs/database/erd.md), and the [AI use case diagram](../../../docs/architecture/use-cases.md#3-python-ai-execution-service).
