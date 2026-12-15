# `engine` — compatibility and tool capabilities

Owns Java-facing engine status and compatibility matrix behavior. It combines inspected model facts with capabilities reported by the AI engine so the UI can show available, warning, and unavailable operations with reasons.

**Relationships:** an artifact can have many capability snapshots; a snapshot is tied to an engine and operation and records the detected engine version/reasons at the time. It is a snapshot, not a permanent compatibility guarantee. See [capability-resolution details](../../../../../../../docs/architecture/capability-resolution.md), [schema](../../../../../../../docs/database/erd.md), and [use case](../../../../../../../docs/architecture/use-cases.md#2-java-application-service).

Layers: `api/` capability routes; `application/` resolver coordination; `domain/` compatibility/status values; `infrastructure/` calls to Python.
