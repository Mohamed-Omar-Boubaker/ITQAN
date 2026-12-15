# Route-level product features

Each folder is a user workflow loaded by the router. Feature pages compose shared components and call typed functions in `src/services/`; keep API serialization out of page components where practical. Java is the only backend the browser calls.

| Feature | User task |
| --- | --- |
| `dashboard/` | View local system and model/job overview. |
| `model-library/` | Browse artifacts, inspect details, and follow lineage. |
| `import-model/` | Register a local model or explicitly review a Hub download. |
| `optimization/` | Choose a runtime-supported operation and start a job. |
| `jobs/` | Follow status/logs, cancel where valid, inspect saved results. |
| `evaluation/` | Configure quality/perplexity or generation evaluation. |
| `benchmarks/` | Configure supported performance measurements. |
| `experiments/` | Compare completed runs and export summaries; saved experiment management remains incomplete. |
| `ollama/` | Inspect and operate on the configured local Ollama service. |
| `settings/` | View or change supported application preferences/diagnostics. |

See the [frontend use case diagram](../../../docs/architecture/use-cases.md#1-react-user-interface) and [current acceptance matrix](../../../docs/testing/acceptance-matrix.md).
