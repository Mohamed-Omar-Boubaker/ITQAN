# `model` — artifact registry

Owns Java-facing model artifact metadata, local/Hugging Face import workflows, artifact details, and lineage APIs. Artifact bytes stay on disk; the database keeps identity, inspected facts, checksum/path metadata, and a nullable parent reference for derived outputs.

**Relationships:** a model has zero or many file/shard metadata rows; a derived model has at most one parent; jobs can refer to an artifact as input/output. See [database multiplicities](../../../../../../../docs/database/erd.md#entity-relationship-diagram) and the [Java component use case](../../../../../../../docs/architecture/use-cases.md#2-java-application-service).

`api` maps request DTOs and exposes `GET /models/{id}/lineage`; `application` coordinates registration, inspection, and lineage assembly; `domain` owns registry rules; `infrastructure` persists artifact records. Lineage returns the selected artifact's ancestor chain and registered descendants, with a single parent per derived artifact and potentially many derived children. It does not imply shared or aggregated file storage. Model details must not be represented as model-weight byte arrays.
