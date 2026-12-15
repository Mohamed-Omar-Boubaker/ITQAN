# `format` — format and operation catalog

Exposes detected format-inspection support to the UI at `GET /api/v1/formats/capabilities`. It does not inspect model weights or claim that every format can be optimized. The AI engine's adapter catalog is the factual source for file formats; operation availability is resolved separately for each inspected artifact and installed engine.

**Relationships:** format capability entries relate a format to operations and reasons/warnings; per-artifact snapshots are represented by the capability snapshot schema. See [capability resolution](../../../../../../../docs/architecture/capability-resolution.md), [format support](../../../../../../../docs/model-formats/README.md), and [Java use cases](../../../../../../../docs/architecture/use-cases.md#2-java-application-service).

Layers: `api/` queries; `application/` maps the engine's detected format catalog; `domain/` returns a typed inspection-support description. There is no separate format database table; the response is derived from the runtime adapter registry.
