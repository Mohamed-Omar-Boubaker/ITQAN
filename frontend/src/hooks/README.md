# Shared React hooks

`hooks/` contains reusable query/action/state behavior used by more than one screen. Feature-specific validation and resource queries should stay close to their feature unless general reuse is clear.

Hooks may call the typed Java service layer; they must not call Python directly or treat a browser cache as durable job history. See [frontend architecture](../../README.md) and [job state flow](../../../docs/architecture/job-lifecycle.md).
