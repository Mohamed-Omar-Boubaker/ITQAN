# `optimization` — typed operation requests and profiles

Owns optimization request/response DTOs, validation/start endpoints, and named saved profiles. Requests are operation-specific data, not raw shell strings. The AI engine reports which operations and parameters are available on the installed machine; Java validates the request and creates an asynchronous job.

**Relationships:** profiles persist an engine/operation/config snapshot. A job stores its own `config_json`; the current schema has no direct profile foreign key. See the [capability-resolution guide](../../../../../../../docs/architecture/capability-resolution.md), [optimization use case](../../../../../../../docs/architecture/use-cases.md#2-java-application-service), and [job schema](../../../../../../../docs/database/erd.md).

Layers: `api/` controllers and DTOs; `application/` profile and operation workflows; `domain/` profile/config rules; `infrastructure/` profile persistence.
