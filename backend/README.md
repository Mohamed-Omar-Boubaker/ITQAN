# Java backend

The Spring Boot backend is LLMForge's business and persistence boundary. The browser calls `/api/v1`; Java validates DTOs, owns artifact and job records, persists state through JPA/Flyway, and calls the private Python service for model execution. The backend also serves the production React build and forwards client routes such as `/jobs/{id}` to the SPA entry point.

## Responsibilities

- **API and policy:** versioned REST endpoints, request validation, consistent error responses, loopback/local-origin protection, and API documentation.
- **Domain workflows:** model registration/lineage, capability and format queries, optimization profiles, asynchronous job orchestration, evaluation/benchmark requests, settings, and result comparisons.
- **Persistence:** PostgreSQL metadata through Spring Data JPA; Flyway migrations define the schema. Model bytes stay in the data directory.
- **Engine boundary:** an internal `AiEngineClient` sends typed JSON/validated paths and receives status, progress, logs, and result metadata. The UI never calls Python directly.

## Backend use case

See the [Java modular-monolith diagram](../docs/architecture/use-cases.md#2-java-application-service) for use cases, `<<include>>`/`<<extend>>` relations, and collaborating actors. The [system overview](../docs/architecture/overview.md) shows network and data flow.

## Module map

| Package | Responsibility |
| --- | --- |
| `model` | Artifact registry, metadata, parent lineage, local/HF import endpoints. |
| `format` | Format and operation capability summaries. |
| `engine` | Engine status, capability resolution, compatibility reporting. |
| `optimization` | Typed optimization requests, validation/start, saved profiles. |
| `job` | Durable job state, details, logs, cancellation, event stream. |
| `evaluation` | Dataset discovery/upload, evaluation job submission, and normalized run persistence. |
| `benchmark` | Benchmark job submission and normalized run persistence. |
| `analytics` | Persisted experiment metadata, artifact and job membership, run comparison, and downloadable CSV/JSON exports. |
| `ollama` | Configured local Ollama status/model/pull integration. |
| `settings` | Persisted, allowlisted workflow preferences; no secrets or endpoints are stored through this API. |
| `ai` | Internal Python client; JSON trees preserve the internal engine contract without duplicating response DTOs. |
| `common`, `config` | Health, shared errors/path guards, application wiring and local-origin security. |

File ownership is feature-specific: model import and optimization validate model paths under the data root; `evaluation` streams only bounded JSONL/TXT datasets. There is intentionally no generic model-binary upload service because large model bytes are never accepted through a Java request body.

Each bounded context uses `api`, `application`, `domain`, and `infrastructure` packages where it has enough behavior to warrant those layers. The code-level directory map is in [`src/main/java/com/llmforge/README.md`](src/main/java/com/llmforge/README.md).

## Local development

Requires JDK 21+, Maven, and a configured local PostgreSQL database for normal development. From this directory:

```powershell
..\.tools\apache-maven-3.9.11\bin\mvn.cmd verify
```

The application defaults to `127.0.0.1:8080`. Set `LLMFORGE_DB_URL`, `LLMFORGE_DB_USER`, `LLMFORGE_DB_PASSWORD`, `LLMFORGE_DATA_DIR`, and the internal AI-engine settings using local environment/deployment configuration. Do not store credentials in source. H2-backed tests do not prove PostgreSQL recovery or end-to-end engine operation.

## Data ownership and safety

`model_artifact` stores identity/metadata; `model_file` stores per-file metadata. File bytes stay under the configured data root. Derived artifacts point to a parent; the application should register successful outputs separately and never silently overwrite the input. Jobs retain input/output references and logs. See [the database relationship diagram](../docs/database/erd.md) for cardinality and delete behavior.

## Acceptance limits

Backend unit/integration test success is not the same as a clean Windows install, full API-to-Python model run, restart recovery, or verified external integration. The acceptance matrix records which paths have actually been exercised.
