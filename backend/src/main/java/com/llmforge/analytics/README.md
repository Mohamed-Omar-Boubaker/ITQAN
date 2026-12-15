# `analytics` — comparisons and exports

Implements saved experiment metadata, artifact membership, completed analysis-job links, and comparison/export workflows. The API stores experiment names, notes, model roles, job associations, and versioned updates in PostgreSQL; model bytes and job results stay in their independent owners.

**Relationships:** one experiment composes role-bearing artifact membership rows and completed-job association rows. Each linked artifact/job remains independently owned. Deleting an experiment removes only its join rows; it never deletes model artifacts, jobs, or files. See [the database diagram](../../../../../../../docs/database/erd.md#entity-relationship-diagram), [API reference](../../../../../../../docs/api/README.md#saved-experiments), and [comparison use case](../../../../../../../docs/architecture/use-cases.md#2-java-application-service).

Layers: `api/` experiment CRUD DTOs/routes; `application/` validation, membership reconciliation, and serialization; `domain/` experiment, role-bearing membership, and job association; `infrastructure/` JPA aggregate loading.
