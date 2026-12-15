# AI engine application package

This is the Python service's domain and execution code. `main.py` creates FastAPI state (registries, engine manager, job manager, Hub/Ollama clients), installs trace/error handling and internal-token verification, and mounts route modules. Route handlers validate and delegate; they do not replace Java's durable product-level registry.

## Component use case

Use the [AI engine use case diagram](../../docs/architecture/use-cases.md#3-python-ai-execution-service) for actors, required `<<include>>` behavior, optional integrations, and the Java boundary. The [overview](../../docs/architecture/overview.md) gives the end-to-end call path.

## Package relationships

```mermaid
flowchart TD
  API[api routes and schemas] --> Core[core job, process, path, settings]
  API --> AdapterRegistry[adapters registry]
  API --> Cap[capability resolver]
  Cap --> AdapterRegistry
  Cap --> EngineRegistry[engines registry]
  EngineRegistry --> Engine[operation engine]
  Engine --> Quant[quantization pipeline]
  Engine --> Convert[conversion helpers]
  API --> Eval[evaluation and local inference lifecycle]
  API --> Bench[benchmarking runner]
  Core --> Utils[file, checksum, logging]
  Eval --> Utils
  API --> Utils
```

`adapters/` answer “what is this artifact and what metadata can be read safely?”; `engines/` answer “what operation can the installed tool actually perform?”; `capabilities/` joins those facts with hardware/tool detection. `core/path_guard.py` and the configured data root constrain file access. See the individual directory READMEs for local detail.
