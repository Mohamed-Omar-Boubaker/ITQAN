# Python AI execution engine

`ai-engine/` is the local FastAPI service for model-aware and tool-heavy work. It is called by Java over loopback and is not a browser API. It inspects formats, detects installed engines and supported options, validates requests, invokes tools with typed argument arrays, monitors processes/resources, and returns metadata/events. It does not own the Java artifact registry or the browser-facing product contract.

## Use case and trust boundary

See the [Python engine use case](../docs/architecture/use-cases.md#3-python-ai-execution-service). The [system diagram](../docs/architecture/overview.md#component-and-call-flow-diagram) shows Java as the only in-product API client. Python blocks a non-loopback bind unless explicitly configured otherwise; production configuration should leave that override disabled and use the internal token.

## Internal structure

| Directory | Role |
| --- | --- |
| `app/api/` | FastAPI route handlers and request/response schemas. |
| `app/adapters/` | Format-specific model identification and metadata inspection. |
| `app/capabilities/` | Runtime detection and compatibility matrix. |
| `app/engines/` | Operation providers, parameter specifications, validation, estimates, execution. |
| `app/core/` | Job manager, process runner, path guard, settings, hardware/resource utilities, shared errors. |
| `app/conversion/`, `app/quantization/` | Conversion path checks and quantization pipeline. |
| `app/evaluation/`, `app/benchmarking/` | Evaluation owns local inference launch, task scoring, and perplexity; benchmarking owns llama.cpp/Ollama measurement runners. |
| `app/benchmarking/` | Benchmark measurement aggregation. |
| `app/utils/` | File, checksum, fingerprint, and logging helpers. |
| `tests/` | Unit tests and fixtures; optional external tool cases may be skipped when unavailable. |

Adapters and engines are independent axes. A Safetensors adapter can inspect a model even when no installed engine can convert it. The engine's runtime capability response, not a static UI list, determines which operation parameters are offered. See [adapter and engine design](../docs/architecture/adapter-engine-model.md) and [capability resolution](../docs/architecture/capability-resolution.md).

## Run for development

Python 3.11+ is specified. Use a project virtual environment and install `requirements-dev.txt`; pinning and optional dependencies are documented in the manifests. The app defaults to `127.0.0.1:8001` and exposes health/capability routes for Java. Run checks from this folder:

```powershell
python -m ruff check app tests
python -m pytest -q
```

These checks do not establish that optional llama.cpp binaries, CUDA backends, Hugging Face downloads, or Ollama are present. Never pass arbitrary user shell text to a native process; use validated operation specs and path-guarded files under `LLMFORGE_DATA_DIR`.
