# Backend tests

Backend tests cover Java business rules, API behavior, path guards, and import/job services. Tests using H2 help verify code paths but do not substitute for PostgreSQL restart recovery, real Python tool execution, or Windows install acceptance.

Run `mvn verify` from `backend/` with Java 21+. Current acceptance evidence is in [`docs/testing/acceptance-matrix.md`](../../../docs/testing/acceptance-matrix.md).
