# Java application modules

This package is the Java modular monolith. Each first-level package is a business capability; it is not a separate deployable service. Where present, the common layer roles are:

- `api`: HTTP controllers and DTOs; maps HTTP to the application service.
- `application`: workflow orchestration and transaction boundaries.
- `domain`: business entities, rules, and state transitions.
- `infrastructure`: JPA repositories and external-service adapters.

## Package map

`model` owns artifact identity and lineage; `format` reports detected file inspection support; `engine` relays live operation compatibility; `optimization` validates typed requests and persists profiles; `job` owns durable jobs, retry lineage, and persisted logs; `evaluation` and `benchmark` submit work and persist normalized terminal runs; `analytics` persists experiments and validates/exports completed-run comparisons; `ollama` relays the configured local Ollama API; `settings` persists allowlisted app preferences; `ai` is the Python HTTP client boundary; `common` and `config` provide cross-cutting infrastructure. File storage is feature-specific: local model paths are guarded in the model/optimization workflows, while the evaluation package owns bounded text/JSONL uploads.

The concrete cross-module responsibilities and actor cases are in [`backend/README.md`](../../../../../../README.md#java-backend) and the [Java use case](../../../../../../docs/architecture/use-cases.md#2-java-application-service). The package dependency direction should stay inward: controller → application → domain/repository or client, not controller → Python directly.

## Important relationships

- `Job` references zero or one input artifact and zero or one output artifact; the same artifact may be referenced by many jobs.
- `ModelArtifact.parent_artifact_id` expresses immutable derived-from lineage. A derived artifact has at most one parent.
- A job owns its persisted log rows. A job result may include JSON metadata and data-root file paths, never model bytes in PostgreSQL.
- Experiment membership is a relation to independently owned artifacts; deleting membership must not delete model files.

See [`docs/database/erd.md`](../../../../../../docs/database/erd.md) for exact multiplicities and FK behavior.
