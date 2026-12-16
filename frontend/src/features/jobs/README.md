# Jobs feature

Shows the complete durable job history in pages and one job's status, progress, stage, logs, result, and available actions. Job detail supports direct route loading, safe retries as new linked jobs, and cancellation where applicable. Logs are read from Java's durable history, with new lines synchronized from the engine when available. Completed evaluation jobs render the interactive scientific dashboard; benchmark jobs render measured throughput/resource cards, repetition charts, and a readable statistics table; optimization jobs summarize artifact metadata and source/output size. Raw JSON remains available as supplementary technical detail. See [job lifecycle](../../../../docs/architecture/job-lifecycle.md) and [the evaluation runbook](../../../../docs/testing/generation-evaluation.md).

```mermaid
flowchart LR
  user[Local user] --> details((Open a job))
  details --> history[(Java job and log history)]
  cancel((Cancel active job)) -. "«extend»" .-> details
  retry((Retry eligible failed job)) -. "«extend»" .-> details
  retry --> child((Create linked new job))
  child --> history
  review((Review recorded evaluation result)) -. "«extend»" .-> details
```
