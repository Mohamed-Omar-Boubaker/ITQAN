# `settings` — safe local workflow defaults

Exposes `GET/PUT /api/v1/settings/preferences` for allowlisted numeric defaults used to prefill evaluation and benchmark forms. The settings row is persisted in PostgreSQL; the browser keeps a local cache so these forms remain usable while the backend is unavailable.

Only context length, output tokens, CPU threads, sample count, repetitions, and warm-up count are stored. Model paths, database credentials, internal tokens, endpoints, and machine configuration are deliberately excluded. Machine-level settings remain in the protected local configuration file.

Settings are independent key/value rows and do not own jobs or artifacts. See the [schema guide](../../../../../../../docs/database/erd.md#entity-relationship-diagram), [security boundary](../../../../../../../docs/architecture/security.md), and [use cases](../../../../../../../docs/architecture/use-cases.md#1-react-user-interface).

Layers: `api/` validates versioned requests; `application/` applies safe defaults; `domain/` maps the JSON setting row; `infrastructure/` persists through JPA.
