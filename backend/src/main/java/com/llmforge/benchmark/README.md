# `benchmark` — performance measurement requests

Owns Java request/application paths for asynchronous benchmark work. The Python engine or configured local benchmark tool collects supported measurements; Java persists job state and exposes the result metadata for comparison.

**Relationships:** new terminal benchmark jobs create one normalized run row linked to their source job. The model artifact is optional for Ollama runs against installed tags; runtime and model identifier are stored separately. Measured fields remain result JSON, not inferred artifact properties. Real llama.cpp/Ollama tool execution remains an acceptance item; see the [acceptance matrix](../../../../../../../docs/testing/acceptance-matrix.md), [schema relationships](../../../../../../../docs/database/erd.md), and [component use cases](../../../../../../../docs/architecture/use-cases.md#2-java-application-service).

Layers: `api/`, `application/`, `domain/`, and `infrastructure/` separate request routing, orchestration, run data, and persistence.
