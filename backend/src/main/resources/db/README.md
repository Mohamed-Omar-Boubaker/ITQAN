# Database schema resources

`migration/` contains ordered Flyway SQL changes for the metadata store. Add a new versioned migration for schema changes; preserve already-applied migration contents. These resources define PostgreSQL rows and constraints only. Model and dataset bytes stay under the configured filesystem data root.

See the [database relationship and ownership diagrams](../../../../../docs/database/README.md) and [`application.yml`](../application.yml) for datasource/migration configuration.
