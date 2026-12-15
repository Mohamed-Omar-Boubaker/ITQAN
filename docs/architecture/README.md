# Architecture guide

This guide explains how a user action travels from the browser through the business service to model tooling, and how model files relate to jobs and results. It is intended for developers and new readers; start with [the system overview](overview.md), then use [the component use cases](use-cases.md), [job lifecycle](job-lifecycle.md), [adapter and engine model](adapter-engine-model.md), [capability resolution](capability-resolution.md), [database relationships](../database/erd.md), and [security boundaries](security.md).

## Reading the diagrams

- `A --> B` in the component diagram means A initiates a call to B. Dotted arrows indicate optional or development-only connections.
- In the PlantUML use case diagrams, `<<include>>` is required behavior reused by another use case. `<<extend>>` is optional/conditional behavior added to a base use case. The arrow points from the including/extending case to its target.
- In the data diagram, `*--` is composition (the contained database rows are lifecycle-dependent on their parent), `o--` is aggregation (the group refers to independently owned objects), and plain associations carry foreign-key references. Multiplicities show how many rows may be related.
- A model's lineage is a self-association: a derived artifact has at most one parent, and a source can have any number of derived descendants.

## Trust and responsibility boundaries

The React client uses only the versioned Java API. The Java service checks requests, owns persistent state, and calls the internal Python API. Python accepts calls from the local application service, validates paths under the configured data root, inspects models, resolves installed capabilities, and invokes tools with typed arguments. Model bytes do not pass through the browser or a Java REST byte-array proxy. The optional external boundaries are the locally installed Ollama service and explicitly requested Hugging Face downloads.

## Architecture status

The diagrams describe the implemented architecture, not proof that every path has passed end-to-end acceptance. A feature may be present in code and still lack a machine-level integration run. Check [the acceptance matrix](../testing/acceptance-matrix.md) and [release report](../release-report.md) for evidence and gaps.
