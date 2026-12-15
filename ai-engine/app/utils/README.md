# Shared AI engine utilities

`utils/` contains focused helpers for file metadata, hashing/checksums, model fingerprinting, and logging. Feature packages reuse these functions instead of reimplementing subtly different checks or exposing binary content through responses.

**Relationship:** adapters use metadata/hash helpers; optimization/evaluation use paths and checksums; job routes use structured logging. Path authorization itself belongs to `core/path_guard.py`. See [data and security boundaries](../../../docs/architecture/security.md).
