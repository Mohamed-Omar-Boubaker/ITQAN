# FastAPI routes and schemas

`api/` defines the Python engine's internal routes and Pydantic request/response schemas. Route modules are mounted by `app/main.py`; they should validate and delegate to core, adapter, capability, inference, evaluation, and benchmark services.

Java is the trusted in-product client. This API is not called by React and must remain loopback-only with the internal token guard enabled when configured. See [component call flow](../../../docs/architecture/overview.md), [engine use cases](../../../docs/architecture/use-cases.md#3-python-ai-execution-service), and [API docs](../../../docs/api/README.md).
