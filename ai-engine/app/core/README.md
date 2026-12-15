# Execution core

`core/` provides cross-engine execution infrastructure: asynchronous job management, path containment, process launch/timeout, settings, machine detection, and error/log behavior. Process RSS/time observations are collected by the process runner that launches each native tool; there is no separate resource-monitor module.

**Relationships:** AI request routes create engine jobs; workers run guarded processes and report status; Java persists the product-level durable job record. Python job state alone is not the database source of truth. See [job lifecycle](../../../docs/architecture/job-lifecycle.md), [security boundaries](../../../docs/architecture/security.md), and the [AI use cases](../../../docs/architecture/use-cases.md#3-python-ai-execution-service).
