# `evaluation` — quality evaluation requests

Owns Java API/application services for evaluation requests and result-facing records. It delegates inference and task scoring to the Python engine while Java records long-running jobs and exposes results to the UI.

Dataset metadata is persisted in PostgreSQL and points to a file beneath `LLMFORGE_DATA_DIR`. The API discovers JSONL/text files in `datasets/`, can register an existing in-root path, and safely streams a user-selected dataset into local storage with a 256 MiB cap. A SHA-256 checksum plus byte and line metadata is recorded. New terminal evaluation jobs create one normalized `evaluation_run` row per artifact, linked to the durable source job and optional dataset. Existing completed jobs are not backfilled. The original job record remains the source for detailed browser results.

Layers: `api/` endpoints; `application/` request/job orchestration; `domain/` dataset and run concepts; `infrastructure/` persistence. Do not present unmeasured quality metrics. See [the database model](../../../../../../../docs/database/erd.md), [paired evaluation guide](../../../../../../../docs/testing/generation-evaluation.md), and [evaluation use cases](../../../../../../../docs/architecture/use-cases.md#1-react-user-interface).
