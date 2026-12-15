# Frontend API services

Service modules turn UI requests into typed HTTP calls to Java `/api/v1`. They centralize endpoint paths, DTO typing, and export/download links. Keep the Python AI engine URL private: React must never call port `8001` directly.

Service calls should not interpret model bytes or invent result fields. Use the backend-returned metric/result schema and preserve errors for the feature's error state. See [`docs/api/README.md`](../../../docs/api/README.md) and [the boundary diagram](../../../docs/architecture/overview.md#component-and-call-flow-diagram).

`evaluation.service.ts` lists/registers local datasets and starts evaluation jobs; `benchmark.service.ts` starts benchmark jobs. `settings.service.ts` saves safe workflow defaults to Java/PostgreSQL and caches them in the browser; it never stores endpoints, tokens, or machine configuration.
