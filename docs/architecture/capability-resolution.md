# Capability resolution

LLMForge decides whether an operation is available from inspected artifact metadata plus detected local tools and hardware. It does not infer support from a filename alone or present a quantization type that the installed executable does not report.

## Resolution flow

```mermaid
flowchart TD
  Input[Artifact ID or guarded path] --> Inspect[Format adapter: inspect headers/metadata]
  Inspect --> Model[ModelInfo: format, architecture, shards, quantization]
  Model --> Detect[Detect tool executable, version, options, hardware]
  Detect --> Engine[Each operation engine evaluates ModelInfo + hardware]
  Engine --> Status{Availability}
  Status -->|AVAILABLE| Offer[Return typed supported operations]
  Status -->|AVAILABLE_WITH_WARNINGS| Warn[Return operation plus explicit caveats]
  Status -->|UNAVAILABLE| Reason[Return concrete reason; do not offer action]
  Offer --> Specs[Parameter specifications generate validation/UI fields]
  Warn --> Specs
  Specs --> Validate[Server validates typed option names and values]
  Validate --> Execute[Only implemented operation can execute]
```

## Two plug-in axes

- **Adapter:** `can_handle(path)` and `inspect(path) -> ModelInfo`; it answers what a file appears to contain and reads only safe metadata/header structures. Pickle-based PyTorch files are not unpickled.
- **Engine:** reports operation IDs and parameter specs, checks model/hardware/tool requirements, estimates resources, validates values, and executes supported operations.
- **Resolver:** combines the inspection result with engine evaluations, preserving `AVAILABLE`, `AVAILABLE_WITH_WARNINGS`, or `UNAVAILABLE` and explanatory reasons.

Supported options are sourced from installed tools where available (for example `llama-quantize` usage output and converter architecture/output-type support). The frontend form is generated from typed parameter specs; the backend engine revalidates the same allowlist. That closes the UI/API gap where a caller could submit hidden arbitrary arguments.

An adapter existing is not proof of an execution path. For example, some formats may be inspectable while their quantization engine is not implemented or installed. The exact current engine implementations and limits are in [adapter-engine-model.md](adapter-engine-model.md) and [format documentation](../model-formats/README.md).
