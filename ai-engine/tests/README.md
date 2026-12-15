# AI engine tests

Tests cover route contracts, adapters, validation, metrics, paired evaluation summaries, path handling, and process behavior. `tests/fixtures/README.md` describes test assets. Cases requiring optional native tools or machine-specific integrations may be skipped when unavailable; a skipped test is not end-to-end acceptance.

Run from `ai-engine/`: `python -m ruff check app tests` and `python -m pytest -q`. Current evidence and external-tool gaps are recorded in [`docs/testing/acceptance-matrix.md`](../../docs/testing/acceptance-matrix.md).
