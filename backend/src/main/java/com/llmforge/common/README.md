# `common` — shared API and runtime behavior

Contains cross-cutting endpoints and utilities such as health/capability reporting, shared error response data, and lifecycle hooks. Keep feature rules in their owning bounded context rather than growing a generic common business layer.

The common API is used by operators and the app shell; shared response/error conventions are documented in [`docs/api/README.md`](../../../../../../../docs/api/README.md). Health reports service availability, not complete acceptance of every model workflow.
