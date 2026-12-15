# Spring resources

Contains Spring profiles/configuration and the Flyway-owned SQL migrations. Production values are environment-driven; never place machine-specific credentials here. `application.yml` binds loopback by default and points the AI client at the private Python service.

The migrations define metadata schema only; model weights remain in `LLMFORGE_DATA_DIR`. See [`docs/database/README.md`](../../../../docs/database/README.md) and [configuration/security](../../../../docs/architecture/security.md).
