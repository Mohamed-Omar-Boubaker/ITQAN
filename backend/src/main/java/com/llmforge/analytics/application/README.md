# backend\src\main\java\com\llmforge\analytics\application

## Purpose

Owns durable experiment membership and server-side comparison/export for completed analysis jobs.

## How this folder fits

`ExperimentService` validates and saves artifact roles and run links. `ExportService` loads two to one hundred successful evaluation/benchmark jobs in request order, returns structured comparison JSON, and emits safe long-form CSV or JSON attachments. It exports only recorded metrics; matching metric names do not prove two runs are comparable.

## Direct contents

- `ExperimentService.java`
- `ExportService.java` — validated comparison and CSV/JSON export

## Relationships and learning path

See the [experiment relationships](../../../../../../../../docs/database/erd.md#aggregation-grouping-independent-artifacts) and the [API export contract](../../../../../../../../docs/api/README.md#saved-experiments).
