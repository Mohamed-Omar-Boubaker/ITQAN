# Component use case diagrams

Each diagram uses oval nodes for use cases and an explicitly named actor node. The dotted arrow points **from the extension/including use case to the base/included use case**. `«include»` is mandatory shared behavior; `«extend»` is optional or conditional behavior. These diagrams describe system boundaries and current intended responsibilities; they do not prove that an end-to-end acceptance test passed.

## 1. React user interface

```mermaid
flowchart LR
  user["Actor: Local operator"]
  subgraph ui["LLMForge browser UI"]
    browse((Browse model library))
    inspect((Inspect model and lineage))
    configure((Configure supported operation))
    validate((Review validation and warnings))
    start((Start asynchronous job))
    view((View job details))
    follow((Follow progress and logs))
    cancel((Cancel job where allowed))
    retry((Retry failed or cancelled supported job))
    review((Review evaluation dashboard))
    compare((Compare completed results))
    export((Export CSV or JSON))
    dataset((Choose or register local evaluation data))
    linkRun((Link completed run to experiment))
    preferences((Set safe workflow defaults))
    local((Register local model path))
    hub((Preview and request Hub download))
    ollama((Manage configured Ollama models))
  end
  user --> browse
  user --> inspect
  user --> configure
  user --> start
  user --> view
  user --> retry
  user --> follow
  user --> review
  user --> compare
  user --> local
  user --> hub
  user --> ollama
  start -. "«include»" .-> validate
  follow -. "«extend»" .-> view
  cancel -. "«extend»" .-> view
  retry -. "«extend»" .-> view
  export -. "«extend»" .-> compare
  user --> export
  user --> dataset
  user --> linkRun
  user --> preferences
  dataset -. "«include»" .-> validate
  linkRun -. "«extend»" .-> compare
```

**Boundary:** the browser calls Java services only. It does not read model files or call Python port `8001`. Saved job routes such as `/jobs/{id}` are React routes served by the Spring Boot SPA fallback.

## 2. Java application service

```mermaid
flowchart LR
  ui["Actor: React client"]
  python["Actor: Python engine"]
  db["Actor: PostgreSQL"]
  subgraph java["Java modular monolith"]
    api((Serve versioned API))
    guard((Validate DTO and local origin))
    register((Register artifact metadata))
    capability((Resolve capabilities))
    job((Persist and orchestrate job))
    sync((Synchronize status logs and result))
    persistLogs((Persist engine log entries))
    events((Publish SSE job updates))
    profiles((Manage optimization profiles))
    datasets((Discover and fingerprint local datasets))
    history((Persist normalized analysis run))
    experiment((Manage artifact and run membership))
    settings((Persist allowlisted workflow preferences))
    retry((Reconstruct supported retry request))
  end
  ui --> api
  api -. "«include»" .-> guard
  register -. "«extend»" .-> api
  capability -. "«extend»" .-> api
  job -. "«extend»" .-> api
  job -. "«include»" .-> sync
  events -. "«include»" .-> sync
  ui --> events
  job --> python
  register --> db
  job --> db
  sync --> db
  sync -. "«include»" .-> persistLogs
  persistLogs --> db
  profiles --> db
  ui --> profiles
  ui --> datasets
  datasets --> db
  sync -. "«include»" .-> history
  history --> db
  ui --> experiment
  experiment --> db
  ui --> settings
  settings --> db
  ui --> retry
  retry --> python
  retry --> db
```

Java owns API contracts, validation, durable state, artifact identity/lineage, and job orchestration. Python is an internal execution collaborator. The browser never receives the engine's private address or token.

## 3. Python AI execution service

```mermaid
flowchart LR
  java["Actor: Trusted Java service"]
  llama["Actor: llama.cpp tools"]
  ollama["Actor: Local Ollama service"]
  hub["Actor: Hugging Face Hub"]
  subgraph engine["Python AI engine"]
    inspect((Inspect model headers and shards))
    resolve((Resolve installed capabilities))
    estimate((Estimate resources))
    validate((Validate typed operation))
    optimize((Convert or quantize))
    evaluate((Run inference and evaluation))
    benchmark((Run benchmark))
    monitor((Monitor process and resources))
    download((Download selected Hub files))
    useollama((Use Ollama API))
    path((Check path under data root))
    verify((Verify output and record checksum))
  end
  java --> inspect
  java --> resolve
  java --> estimate
  java --> validate
  java --> optimize
  java --> evaluate
  java --> benchmark
  optimize -. "«include»" .-> path
  optimize -. "«include»" .-> resolve
  optimize -. "«include»" .-> monitor
  optimize -. "«include»" .-> verify
  evaluate -. "«include»" .-> path
  evaluate -. "«include»" .-> monitor
  benchmark -. "«include»" .-> monitor
  optimize --> llama
  evaluate --> llama
  benchmark --> llama
  useollama --> ollama
  download --> hub
  java --> download
  java --> useollama
```

Format adapters describe what a file contains; engines describe what operations the installed tool can execute. An adapter's presence does not imply quantization is available. The resolver returns availability plus explicit warnings/reasons.

## 4. PostgreSQL and local artifact storage

```mermaid
flowchart LR
  java["Actor: Java application service"]
  disk["Actor: Local filesystem under data root"]
  maintainer["Actor: Database maintainer"]
  subgraph persistence["Persistence boundary"]
    artifact((Persist artifact metadata))
    files((Record model file and shard rows))
    lineage((Record parent lineage))
    retries((Record retry-parent relationship))
    job((Persist job state and result metadata))
    logs((Append job logs))
    membership((Persist experiment artifact and run membership))
    compare((Read results for comparison))
    bytes((Keep model and dataset bytes on disk))
    migrate((Apply versioned schema migrations))
  end
  java --> artifact
  java --> job
  java --> logs
  java --> retries
  java --> membership
  java --> compare
  artifact -. "«include»" .-> files
  lineage -. "«extend»" .-> artifact
  artifact -. "«include»" .-> bytes
  job -. "«include»" .-> logs
  bytes --> disk
  maintainer --> migrate
```

For entity cardinalities and delete semantics, read [the ERD](../database/erd.md). `ModelArtifact` owns its file metadata rows, and `Job` owns persisted log rows plus retry links. An experiment aggregates independently owned artifacts and references independently owned jobs through membership rows. Model-file ownership stays in the model workflows; evaluation owns the bounded text/JSONL upload path.

## 5. Windows lifecycle

```mermaid
flowchart LR
  user["Actor: Windows user"]
  os["Actor: Windows OS and services"]
  subgraph deploy["Windows deployment"]
    check((Check prerequisites))
    configure((Configure data root and database))
    shortcut((Install desktop shortcut))
    start((Start owned services))
    health((Wait for health))
    open((Open local app window))
    stop((Stop owned services))
    retain((Retain user model data))
  end
  user --> check
  user --> configure
  user --> shortcut
  user --> start
  user --> stop
  start -. "«include»" .-> health
  start -. "«include»" .-> open
  stop -. "«include»" .-> retain
  start --> os
  stop --> os
```

The scripts should act only on LLMForge-owned processes and retain user data unless the user explicitly chooses to remove it. Clean-machine setup, stop ownership, and restart recovery are still acceptance items.

## 6. Developer scripts and CI

```mermaid
flowchart LR
  dev["Actor: Developer"]
  ci["Actor: CI runner"]
  release["Actor: Release maintainer"]
  data["Actor: Evaluation-data maintainer"]
  subgraph tools["Project automation"]
    py((Run Python checks))
    web((Run frontend checks))
    java((Run Java verification))
    all((Run complete CI workflow))
    prep((Prepare JSONL from local benchmark archive))
    package((Build source ZIP))
    inspect((Inspect package contents and exclusions))
  end
  dev --> py
  dev --> web
  dev --> java
  ci --> all
  all -. "«include»" .-> py
  all -. "«include»" .-> web
  all -. "«include»" .-> java
  data --> prep
  release --> package
  package -. "«include»" .-> inspect
```

`.github/workflows/ci.yml` defines CI jobs and `release.yml` defines the tag-triggered Windows source release workflow, but no hosted successful run is recorded. The MMLU helper prepares an already downloaded archive; it does not download model weights or execute evaluations.

## 7. Documentation and testing

```mermaid
flowchart LR
  reviewer["Actor: Recruiter or reviewer"]
  learner["Actor: New learner or developer"]
  operator["Actor: Local operator"]
  maintainer["Actor: Maintainer"]
  subgraph docs["Project documentation"]
    understand((Understand purpose and architecture))
    workflow((Learn a model workflow))
    install((Install and troubleshoot))
    reference((Inspect API schema and formats))
    tests((Run automated checks))
    acceptance((Review evidence and open gaps))
  end
  reviewer --> understand
  learner --> understand
  learner --> workflow
  operator --> install
  operator --> workflow
  maintainer --> reference
  maintainer --> tests
  maintainer --> acceptance
  tests -. "«include»" .-> acceptance
```

Start at the [project README](../../README.md), then use [`docs/README.md`](../README.md) for topic navigation. Documentation is not evidence: acceptance status must reflect executed checks and real workflow results.
