# `job` — asynchronous execution record

Owns the public job API, durable state transitions, progress/stage details, logs, cancellation requests, and event streaming. `JobService` coordinates with the internal Python client and persists status changes; the browser follows jobs through API polling and SSE.

**Relationships:** each job has zero or one input and output artifact reference and owns zero or many persisted log rows. A successful output is registered as a separate artifact. See [job life cycle](../../../../../../../docs/architecture/job-lifecycle.md), [schema relationships](../../../../../../../docs/database/erd.md#relationship-semantics), and the [Java use case](../../../../../../../docs/architecture/use-cases.md#2-java-application-service).

Layers: `api/` controllers and DTOs; `application/` orchestration; `domain/` state machine; `infrastructure/` persistence and events. Terminal states describe one run. `POST /jobs/{id}/retry` creates a new job only from FAILED/CANCELLED runs where the original configuration supports safe reconstruction; `retry_of_job_id` is a nullable self-reference, and retries do not mutate the original job or its results.
