# Database relationship model

The diagram below reflects the current Flyway migrations, not a proposed future schema. PostgreSQL stores rows and structured JSON metadata. The bytes identified by `storage_path` and `relative_path` remain on disk. Optionality and ownership are shown explicitly.

## Entity relationship diagram

```mermaid
classDiagram
  class ModelArtifact
  class ModelFile
  class Job
  class JobLog
  class Dataset
  class EvaluationRun
  class BenchmarkRun
  class Experiment
  class ExperimentArtifact
  class ExperimentJob
  class CapabilitySnapshot
  class EngineStatus
  class OptimizationProfile
  class ApplicationSetting

  ModelArtifact "1" *-- "0..*" ModelFile : file and shard metadata
  ModelArtifact "0..* derived children" --> "0..1 parent" ModelArtifact : parent_artifact_id
  Job "0..* jobs" --> "0..1 input" ModelArtifact : input FK RESTRICT
  Job "0..* jobs" --> "0..1 output" ModelArtifact : output FK SET NULL
  ModelArtifact "0..* produced artifacts" --> "0..1 producing job" Job : produced_by_job_id SET NULL
  Job "1" *-- "0..*" JobLog : logs cascade
  Job "0..* retry attempts" --> "0..1 original job" Job : retry_of_job_id SET NULL
  EvaluationRun "0..* runs" --> "1 artifact" ModelArtifact : FK RESTRICT
  EvaluationRun "0..* runs" --> "0..1 dataset" Dataset : FK SET NULL
  EvaluationRun "0..* runs" --> "0..1 source job" Job : job_id SET NULL
  BenchmarkRun "0..* runs" --> "0..1 artifact" ModelArtifact : FK RESTRICT
  BenchmarkRun "0..* runs" --> "0..1 source job" Job : job_id SET NULL; unique job
  Experiment "1" *-- "0..*" ExperimentArtifact : membership rows cascade
  ExperimentArtifact "0..* memberships" --> "1 retained artifact" ModelArtifact : FK RESTRICT
  Experiment "0..* experiments" o-- "0..* independently owned artifacts" ModelArtifact : conceptual aggregation via membership
  Experiment "1" *-- "0..*" ExperimentJob : run links cascade
  ExperimentJob "0..* links" --> "1 retained job" Job : FK RESTRICT
  CapabilitySnapshot "0..* snapshots" --> "1 artifact" ModelArtifact : FK CASCADE
```

The stereotype labels explain the SQL FK behavior. `ExperimentArtifact` is the SQL join row owned by an experiment; the conceptual hollow aggregation edge shows that experiments group independently owned artifacts. The adjacent PlantUML version below includes row fields and is useful for renderers that support UML class diagrams.

```plantuml
@startuml
hide methods
skinparam classAttributeIconSize 0
skinparam linetype ortho

class ModelArtifact {
  id: UUID <<PK>>
  display_name: varchar
  source_type: enum
  format: enum
  storage_path: varchar <<unique>>
  checksum: varchar?
  kind: ORIGINAL | CONVERTED | OPTIMIZED
  status: IMPORTING | READY | FAILED | DELETING
  parent_artifact_id: UUID? <<FK self, RESTRICT>>
  produced_by_job_id: UUID? <<FK Job, SET NULL>>
  metadata_json: JSONB
}
class ModelFile {
  id: UUID <<PK>>
  artifact_id: UUID <<FK, CASCADE>>
  relative_path: varchar
  file_size: bigint
  checksum: varchar?
  shard_index: int?
  shard_count: int?
}
class OptimizationProfile {
  id: UUID <<PK>>
  name: varchar <<unique>>
  engine: varchar
  operation: varchar
  config_json: JSONB
}
class Job {
  id: UUID <<PK>>
  retry_of_job_id: UUID? <<FK self, SET NULL>>
  engine_log_cursor: int <<default 0>>
  job_type: enum
  status: enum
  progress: decimal? <<0..100; null means indeterminate>>
  input_artifact_id: UUID? <<FK, RESTRICT>>
  output_artifact_id: UUID? <<FK, SET NULL>>
  config_json: JSONB
  result_json: JSONB?
}
class JobLog {
  id: bigint <<PK>>
  job_id: UUID <<FK, CASCADE>>
  timestamp: timestamptz
  level: enum
  message: text
}
class Dataset {
  id: UUID <<PK>>
  name: varchar
  task_type: enum
  storage_path: varchar <<unique>>
  checksum: varchar?
  metadata_json: JSONB
}
class EvaluationRun {
  id: UUID <<PK>>
  artifact_id: UUID <<FK, RESTRICT>>
  dataset_id: UUID? <<FK, SET NULL>>
  job_id: UUID? <<FK, SET NULL>>
  config_json: JSONB
  metrics_json: JSONB?
  output_path: varchar?
  status: varchar
}
class BenchmarkRun {
  id: UUID <<PK>>
  artifact_id: UUID? <<FK, RESTRICT>>
  job_id: UUID? <<FK, SET NULL, unique>>
  runtime: varchar?
  model_identifier: varchar?
  config_json: JSONB
  metrics_json: JSONB?
  status: varchar
}
class Experiment {
  id: UUID <<PK>>
  name: varchar
  notes: text?
}
class ExperimentArtifact {
  experiment_id: UUID <<PK, FK, CASCADE>>
  artifact_id: UUID <<PK, FK, RESTRICT>>
  role: varchar
}
class ExperimentJob {
  experiment_id: UUID <<PK, FK, CASCADE>>
  job_id: UUID <<PK, FK, RESTRICT>>
}
class EngineStatus {
  engine_id: varchar <<PK>>
  display_name: varchar
  installed: boolean
  implemented: boolean
  version: varchar?
  details_json: JSONB
}
class CapabilitySnapshot {
  id: bigint <<PK>>
  artifact_id: UUID <<FK, CASCADE>>
  engine_id: varchar
  operation_id: varchar
  status: enum
  reasons_json: JSONB
}
class ApplicationSetting {
  key: varchar <<PK>>
  value_json: JSONB
}

ModelArtifact "1" *-- "0..*" ModelFile : rows for files/shards
ModelArtifact "0..1 parent" <-- "0..* derived artifacts" ModelArtifact : parent_artifact_id
Job "0..* jobs" --> "0..1 input" ModelArtifact : input_artifact_id
Job "0..* jobs" --> "0..1 output" ModelArtifact : output_artifact_id
Job "0..1 producer" <-- "0..* artifacts" ModelArtifact : produced_by_job_id
Job "1" *-- "0..*" JobLog : persisted logs
Job "0..* retry attempts" --> "0..1 original job" Job : retry_of_job_id
EvaluationRun "0..*" --> "1" ModelArtifact : measured artifact
EvaluationRun "0..*" --> "0..1" Dataset : optional dataset
EvaluationRun "0..*" --> "0..1" Job : source job
BenchmarkRun "0..*" --> "0..1" ModelArtifact : optional registered artifact
BenchmarkRun "0..*" --> "0..1" Job : unique source job
Experiment "1" *-- "0..*" ExperimentArtifact : membership row; DB cascades
ExperimentArtifact "0..* memberships" --> "1" ModelArtifact : artifact row is retained
Experiment "1" *-- "0..*" ExperimentJob : run association row; DB cascades
ExperimentJob "0..* links" --> "1" Job : job row is retained
CapabilitySnapshot "0..*" --> "1" ModelArtifact : per-artifact capability
@enduml
```

## Relationship semantics

### Composition: owned metadata rows

- `ModelArtifact 1 *-- 0..* ModelFile`: the SQL file rows belong to the artifact and use `ON DELETE CASCADE`. This does **not** mean deleting an artifact automatically deletes arbitrary files on disk; filesystem cleanup is a separate guarded storage operation.
- `Job 1 *-- 0..* JobLog`: a job owns its log rows; the migration cascades log rows when the job row is deleted.
- `Experiment 1 *-- 0..* ExperimentArtifact`: the experiment owns its membership rows; deleting an experiment cascades those join rows. It does not own the referenced artifact's lifecycle.
- `Experiment 1 *-- 0..* ExperimentJob`: the experiment owns its run-association rows; deleting an experiment removes those links only. A referenced job remains independently owned and uses `ON DELETE RESTRICT`.

### Aggregation: grouping independent artifacts

Experiment membership is conceptually an aggregation: an experiment groups independently registered model artifacts and analysis jobs. The schema implements artifact grouping with `experiment_artifact` and run grouping with `experiment_job`; composite primary keys prevent duplicate members. Both referenced models and jobs use `ON DELETE RESTRICT`, so membership cannot silently remove or orphan them. Artifact roles (for example baseline/candidate) are stored on their association row.

### Associations and lineage

- **Lineage:** `parent_artifact_id` references one artifact or is null. A source can have zero or many children; each derived artifact has at most one parent. Deleting a parent with children is restricted.
- **Jobs:** every job has zero or one input and zero or one output artifact reference. Many jobs can share an input. `input_artifact_id` restricts deletion while referenced; deleting an output sets that reference to null. Job completion, not row presence, determines whether a result is valid.
- **Retries:** `retry_of_job_id` is a nullable self-reference with `ON DELETE SET NULL`. One original job may have zero or many retry jobs, and every retry has at most one original. A retry is a separate operation/config/result and never rewinds the original job state.
- **Produced artifact:** `produced_by_job_id` is nullable and uses `SET NULL`; it records provenance without making artifact lifetime depend on a job row.
- **Evaluation:** each evaluation-run row requires one artifact; its dataset and source job are optional and become null if their rows are deleted. A paired evaluation job creates one normalized row per model. The current schema does not require every generation sample to be stored as a row; opted-in detailed samples are files under the data root.
- **Benchmark:** a benchmark row is linked to one source job. The registered artifact is optional because an Ollama benchmark can target an installed tag that is not registered as a local artifact; its runtime/model tag are recorded separately.
- **Experiment runs:** an experiment can link terminal evaluation/benchmark jobs. These links enable repeatable comparison from the saved experiment; they do not imply that the run used only the artifacts in the experiment's artifact membership.
- **Capabilities:** snapshots are artifact-specific and cascade with the artifact; they record detected support/reasons at a point in time, not timeless compatibility.
- **Settings:** application settings are key/value rows without a parent entity.

## What is not stored in PostgreSQL

Model weights, tokenizer/shard contents, dataset lines, and raw generated prompt text are file data. SQL stores validated paths, sizes, checksums, configuration/result JSON, and job logs. This design supports local storage, restartable metadata, and small API messages. Do not put model byte arrays in JPA entities or browser responses.

## Schema files

- `V1__core_schema.sql`: artifact/file registry, profiles, jobs/logs, datasets, evaluation/benchmark run records, experiment membership, settings.
- `V2__engines_and_capabilities.sql`: artifact findings/provenance fields and detected engine/capability snapshots.
- `V3__analysis_run_lifecycle.sql`: links normalized evaluation/benchmark records to source jobs and allows Ollama benchmark rows without a local artifact.
- `V4__experiment_run_membership.sql`: links saved experiments to completed analysis jobs.
- `V5__job_retry_lineage.sql`: records explicit parent-child relationships between retried jobs.
- `V6__durable_job_log_cursor.sql`: stores the last ingested Python log offset for each job.

Run database acceptance against PostgreSQL, not only H2 unit tests. Existing job results remain the source of truth for the browser; run rows are written for new terminal analysis jobs. Existing jobs are not backfilled. Experiment-to-run membership is a separate association and does not transfer ownership of a job.
