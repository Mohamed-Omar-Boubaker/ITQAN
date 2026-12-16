# System architecture

LLMForge is a local-first desktop-style web application. In packaged use, Spring Boot serves the built React assets and the versioned API together from `127.0.0.1:8080`. During development, Vite uses that same UI port while Spring Boot runs on `127.0.0.1:8081` behind Vite's API proxy. A Java modular monolith coordinates the application; one Python service performs model-aware work. PostgreSQL stores structured state, while large model and dataset bytes remain in the shared filesystem data root.

## Component and call-flow diagram

```mermaid
flowchart LR
    Person[Local user] --> Browser[React 19 / TypeScript]
    Browser -->|HTTP JSON / SSE\n/api/v1| Java[Spring Boot 3 / Java 21\n127.0.0.1:8080]
    Java -->|internal HTTP\nvalidated IDs and paths| Python[FastAPI AI engine\n127.0.0.1:8001]
    Java <-->|JPA transactions| DB[(PostgreSQL 16+\nFlyway-owned schema)]
    Java -->|metadata + safe path operations| Files[(LLMFORGE_DATA_DIR)]
    Python -->|read source / write staging and outputs| Files
    Python --> Adapters[Format adapters]
    Adapters --> Engines[Capability-aware engines]
    Engines -->|argument arrays, timeout, monitoring| Native[llama.cpp and supported inference tools]
    Python -->|configured local API| Ollama[Optional Ollama service]
    Python -. user-approved repository file download .-> Hub[Hugging Face Hub]
    Browser -->|dev-only hot reload| Vite[Vite server\n127.0.0.1:8080]
    Vite -->|dev-only API proxy| DevJava[Spring Boot dev profile\n127.0.0.1:8081]
```

## Request ownership

| Concern | Owner | Why |
| --- | --- | --- |
| Screens, forms, navigation, accessibility, visualizations | `frontend/` | Presentation only; React does not call Python directly. |
| Request validation, artifact registry, profiles, job state, persisted history, API errors | Java `backend/` | One authority for business rules and persistent application state. |
| Format inspection, capability detection, conversion/quantization, inference, scoring, benchmarking, process monitoring | Python `ai-engine/` | ML and native tool dependencies stay behind one execution boundary. |
| Artifact and dataset bytes, job sample files, staging outputs | Shared filesystem under `LLMFORGE_DATA_DIR` | Large binary data stays out of SQL columns and service payloads. |
| Artifact metadata, parent lineage, jobs/logs, profile/settings, experiment membership, run records | PostgreSQL | Transactional metadata and searchable history. |

## Workflow-to-component map

This table traces the important UI-to-data relationships. API paths are relative to `/api/v1` on Java. Python paths are internal and are not browser endpoints.

| Workflow | React entry point | Java boundary | Execution collaborator | Durable state and files |
| --- | --- | --- | --- | --- |
| Local model registration | Import model / model library | `POST /models/import`, then `GET /models/{id}` | Java asks Python to inspect model metadata | `ModelArtifact` and `ModelFile` rows; original bytes remain at the configured path. |
| Capability and compatibility | Model details / optimization form | `GET /engines/capabilities`, `GET /models/{id}/compatibility`, `POST /optimizations/validate` | Python adapters, engine registry, resolver, detected tool help/version | Optional artifact capability snapshot; reasons/warnings are returned to UI. |
| Quantization/optimization | Optimization Studio → job details | `POST /optimizations/validate`, `POST /jobs/optimizations`, `GET /jobs/{id}` | Python job manager → typed engine → native tool such as `llama-quantize` | Java `Job` + `JobLog`; successful output is a new `ModelArtifact` with parent link; bytes are written under data root. |
| Paired generation evaluation | Evaluation form → saved job dashboard → experiment comparison | Dataset catalog at `/evaluations/datasets`; validate/start evaluation, then `/jobs/{id}` and `/jobs/events` | Python evaluation route → local inference server → task scorer/bootstrap summary | Job remains source of truth; each new terminal analysis job also creates normalized run rows linked to the job and may be linked to a saved experiment. Optional JSONL sample file stays under the data root. |
| Perplexity | Evaluation form | `POST /evaluations/perplexity` | Python evaluation route and supported llama.cpp tool | Job result/config; input dataset remains a local data-root file. |
| Benchmark | Benchmarks form | `POST /benchmarks` | Python benchmark runner and the selected local runtime/tool | Job result/config plus one normalized benchmark-run row linked to the terminal source job. |
| Hugging Face download | Import model preview/download | `POST /huggingface/preview`, `POST /huggingface/download` | Python Hub client resolves pinned revision and downloads selected files | Job record; staged downloaded bytes are inspected/checksummed before `ModelArtifact` registration. Live download acceptance is incomplete. |
| Ollama | Ollama models page | `/ollama/status`, `/ollama/models`, `/ollama/show`, `/ollama/preview`, `/ollama/pull` | Java proxies local Ollama APIs and a read-only Ollama Library preview; Python also has a runtime adapter for benchmark/inference paths | Pull jobs require explicit user confirmation. Ollama keeps its own model data; application job/history metadata may be stored in PostgreSQL. |
| Compare completed runs | Experiments page | `/experiments` CRUD and membership routes; linked jobs are read from `/experiments/{id}/jobs` | Browser compares returned result objects and creates CSV/JSON download | Experiment metadata, artifact roles, and job links persist; job results remain independently owned. |
| Dataset catalog/upload | Evaluation form | `/evaluations/datasets` list/register/upload | Java streams bounded JSONL/TXT uploads into the data root; Python later reads the in-root path | Dataset metadata, fingerprint, size, checksum, and nonempty line count persist; model-weight uploads are not accepted here. |
| Retry failed work | Job details | `POST /jobs/{id}/retry` | Java reconstructs a supported request from the original config; Hugging Face retries re-preview exact size | Each retry is a new job with `retry_of_job_id`; the original terminal record remains unchanged. |
| Model lineage | Model details | `GET /models/{id}/lineage` | Java builds the connected registered artifact family from parent references | Derived artifacts remain separate files/rows; lineage links express provenance, not file aggregation. |

**Important:** an API row or database table can exist while its full lifecycle is incomplete. The current acceptance status in [`../testing/acceptance-matrix.md`](../testing/acceptance-matrix.md) is authoritative about whether the path has actually been exercised.

## Typical optimization sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as React UI
    participant API as Java API
    participant DB as PostgreSQL
    participant Engine as Python engine
    participant Tool as llama.cpp
    participant Disk as Data directory
    User->>UI: choose source, operation, typed options
    UI->>API: validate request
    API->>Engine: inspect and resolve installed capability
    Engine->>Disk: read model headers and shard metadata
    Engine-->>API: capability, warnings, estimate
    API-->>UI: validation plan
    User->>UI: confirm and start
    UI->>API: create asynchronous job
    API->>DB: persist QUEUED job and input reference
    API->>Engine: submit internal job request
    Engine->>Disk: create constrained staging path
    Engine->>Tool: execute safe argument array
    Tool->>Disk: write derived model
    Engine->>Disk: inspect, checksum, validate output
    Engine-->>API: stage/progress/log/result events
    API->>DB: persist job state and log history
    API->>DB: register derived artifact after success only
    UI->>API: poll job and receive SSE updates
    API-->>UI: status, progress, logs, result
    UI-->>User: show job and artifact lineage
```

The line `register derived artifact after success only` is a key lifecycle rule: a failed or cancelled partial output must not appear as a valid model. The API and Python service report measured progress/stages; indeterminate progress is represented honestly where a tool cannot provide a percentage.

## Service startup and ports

| Service | Default bind | Purpose |
| --- | --- | --- |
| Spring Boot | `127.0.0.1:8080` packaged; `127.0.0.1:8081` dev | Packaged app UI, Java API, API docs, health and capabilities. |
| Python FastAPI | `127.0.0.1:8001` | Private execution API called by Java. |
| Vite | `127.0.0.1:8080` during development only | Hot-reload UI; API requests are proxied to the dev Java service. Not used by the desktop shortcut. |
| PostgreSQL | `127.0.0.1:5432` by default | Persistent metadata and job history. |
| Ollama (optional) | `127.0.0.1:11434` by default | Locally installed model catalog and inference/pull API. |

See [job lifecycle](job-lifecycle.md), [capability resolution](capability-resolution.md), and [security](security.md) for detailed constraints. Startup ownership and full restart recovery remain part of the acceptance checklist.
