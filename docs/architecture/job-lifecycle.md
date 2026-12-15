# Asynchronous job lifecycle

Long operations use the job API so the browser remains responsive. Java is the durable application record; Python manages execution and reports stage/progress/log/result information. A queued/running task must not be shown as successful until output validation and registration finish.

## State model

```mermaid
stateDiagram-v2
  [*] --> QUEUED
  QUEUED --> VALIDATING
  VALIDATING --> RUNNING
  VALIDATING --> FAILED
  VALIDATING --> CANCELLED
  RUNNING --> CANCELLING
  RUNNING --> SUCCEEDED
  RUNNING --> FAILED
  RUNNING --> CANCELLED
  CANCELLING --> CANCELLED
  CANCELLING --> FAILED
  SUCCEEDED --> [*]
  FAILED --> [*]
  CANCELLED --> [*]
```

Allowed transitions are enforced in the job domain/state machine; terminal states do not transition back to running. Retrying a failed or cancelled supported job creates a new job with an explicit `retry_of_job_id` self-reference. The original terminal record is preserved. HF download retries re-resolve the selected files and proceed only if the exact confirmed byte size is unchanged.

## Ownership and aggregation

One Java `Job` record describes a requested action and retains type, status, progress (nullable when indeterminate), stage, input/output artifact references, config snapshot, result metadata, timestamps, error details, an optional retry-parent reference, and the last ingested Python-log offset. A Job **composes** zero or more persisted `JobLog` rows. During active-job polling and when job logs are requested, Java reads only new Python log entries and persists them under the job before serving them from PostgreSQL. This keeps previously collected logs available during an engine outage or restart. Retry lineage is a nullable self-referencing association; deleting an old job sets that reference to null and does not cascade to the retry. Python owns its execution record; Java owns the durable job/log history presented by the application.

The `Job` references artifacts by identity. It does not own model bytes. On success, the backend registers an output `ModelArtifact`, which points to the source artifact as parent; on failure/cancellation, partial staging output is cleaned according to policy and never registered as a ready artifact.

## Observability paths

- `GET /api/v1/jobs` and `GET /api/v1/jobs/{id}` read persistent state.
- `GET /api/v1/jobs/{id}/logs` reads the log history.
- `POST /api/v1/jobs/{id}/retry` creates a new job from saved settings when the operation supports safe replay; it never rewinds the original job.
- `GET /api/v1/jobs/events` streams job updates to the UI using SSE.
- The UI also polls selected details so a missed event does not become permanent stale state.

The tested generation dashboard loads a saved result on direct route navigation. Restart recovery, active-job reconciliation after process interruption, and clean-stop behavior remain separate acceptance items; consult the checklist before claiming them.
