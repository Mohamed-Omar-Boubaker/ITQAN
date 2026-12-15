# Shared frontend libraries

`lib/` holds cross-feature infrastructure such as the typed HTTP client, event stream helpers, and small pure utilities. It should not become a second domain layer. Java remains the source of truth for business rules and persisted state.

The SSE helper subscribes to Java's job event endpoint; detail pages may also poll so transient event loss does not freeze the UI. See [job lifecycle](../../../docs/architecture/job-lifecycle.md).
