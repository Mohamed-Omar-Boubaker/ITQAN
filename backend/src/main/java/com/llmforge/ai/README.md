# `ai` — internal Python client

The `AiEngineClient` and DTOs form Java's internal HTTP boundary to FastAPI. Only Java uses this client. It passes typed requests, artifact IDs, and guarded local paths, then maps engine status, job details, logs, and results into Java-owned workflows.

See [the service call diagram](../../../../../../../docs/architecture/overview.md#component-and-call-flow-diagram), [Python component use case](../../../../../../../docs/architecture/use-cases.md#3-python-ai-execution-service), and [security boundary](../../../../../../../docs/architecture/security.md). Do not expose Python credentials or the port directly to the browser.
