# Capability resolution

This package combines inspected `ModelInfo`, installed engine/tool state, architecture support, and hardware facts into concrete operation availability, warnings, and reasons. It does not imply support solely from a format name.

**Flow:** format adapter → model metadata; engine registry → operation/tool capability; resolver → per-model matrix. A capability is a runtime snapshot and can change with tool versions or installed hardware. See [resolution architecture](../../../docs/architecture/capability-resolution.md), [persistent snapshot schema](../../../docs/database/erd.md), and the [AI use case diagram](../../../docs/architecture/use-cases.md#3-python-ai-execution-service).
