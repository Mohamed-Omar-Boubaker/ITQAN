# Database and persistence

PostgreSQL is the metadata and history store. Flyway owns schema changes in `backend/src/main/resources/db/migration`; JPA validates the mapped schema rather than silently creating tables. Migration V8 backfills terminal legacy evaluation and benchmark jobs into their normalized run tables while preserving the original job rows. Model and dataset bytes live on the filesystem under `LLMFORGE_DATA_DIR`. This distinction keeps large binary files out of SQL transactions and API payloads.

See [`erd.md`](erd.md) for UML cardinalities, FK actions, and the difference between composition and aggregation. The schema includes experiment/evaluation tables, but schema presence is not proof that every corresponding end-user lifecycle is complete; check the current [acceptance matrix](../testing/acceptance-matrix.md).
