# Frontend test support

`test/` contains shared setup and helpers for Vitest/Testing Library. Unit/component tests can verify rendering and client behavior, but do not prove the full browser-to-Java-to-Python workflow; Playwright acceptance remains tracked separately.

Run `npm test` from `frontend/`. Acceptance evidence is in [`docs/testing/acceptance-matrix.md`](../../../docs/testing/acceptance-matrix.md).
