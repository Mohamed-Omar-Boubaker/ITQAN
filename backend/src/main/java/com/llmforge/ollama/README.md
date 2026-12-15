# `ollama` — local Ollama integration

Owns the Java client/service boundary to the configured local Ollama API: endpoint status, installed-model metadata, details, and asynchronous pull/create workflows where implemented. Ollama's own model store remains independently owned by Ollama.

**Relationships:** the Java service calls the configured Ollama endpoint with timeouts; it does not infer that an Ollama model is a universal GGUF file. Any compatible source registration must follow actual inspection. See [format limitations](../../../../../../../docs/model-formats/README.md), [local integration use cases](../../../../../../../docs/architecture/use-cases.md#1-react-user-interface), and the [acceptance matrix](../../../../../../../docs/testing/acceptance-matrix.md). A live Ollama setup has not yet been fully verified.

Layers: `api/` endpoints; `application/` integration orchestration; `domain/` status/model values; `infrastructure/` HTTP/service calls.
