# Experiments feature

Manages saved experiment names, notes, ready model artifacts, and links to completed analysis jobs. Artifact roles are baseline/candidate/reference. The Java API persists records and links; edits replace association sets and deletes affect membership rows only, never model files or job history. Selected runs display measured values in a comparison chart and statistics table, with a chart withheld when configuration fingerprints differ. Export the same recorded metric structures through the server's validated CSV/JSON endpoints. See [API routes](../../../../docs/api/README.md#saved-experiments), [schema relationships](../../../../docs/database/erd.md), and [acceptance matrix](../../../../docs/testing/acceptance-matrix.md).

```mermaid
flowchart LR
  user[Local user] --> save((Save experiment))
  save --> experiment[(Experiment record)]
  experiment -->|composition: owned link rows| artifactLinks[(Artifact membership rows)]
  artifactLinks -->|reference only| artifacts[(Independently owned model artifacts)]
  experiment -->|composition: owned link rows| jobLinks[(Completed-run links)]
  jobLinks -->|reference only| jobs[(Independently owned jobs and results)]
  user --> compare((Compare linked or selected runs))
  compare --> export((Export recorded CSV or JSON))
  compare --> jobs
```
