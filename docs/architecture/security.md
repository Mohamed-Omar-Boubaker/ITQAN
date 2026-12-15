# Security and local data boundaries

LLMForge is designed for a single local operator and binds application services to loopback by default. This does not make every input safe by itself: model archives, path values, repository metadata, option payloads, and external tools still require validation.

## Boundaries

| Boundary | Expected control |
| --- | --- |
| Browser → Java | Same-origin local UI, versioned typed API, DTO validation, local-origin/CSRF guard. |
| Java → Python | Private loopback address, internal token when configured, traceable request IDs, typed data. |
| Python → filesystem | Paths constrained to configured `LLMFORGE_DATA_DIR`, staging paths, traversal/symlink guards, checksum/atomic publish where supported. |
| Python → native process | Argument arrays, typed allowlisted options, working directory and timeout, process ownership/resource monitoring. |
| Application → Hugging Face | Explicit user-selected repository revision/files, license/gating/size review, confirmation, staged download and verification. |
| Application → Ollama | Configurable loopback endpoint and timeouts; user-created/pulled model names remain distinct from GGUF artifacts. |

## Data handling

Model weights, dataset content, prompts, generated samples, and job outputs are local filesystem data. Database rows keep metadata, checksums, configuration and history. Do not expose model bytes through Java or browser JSON endpoints. Never delete Ollama content or user model data without explicit user choice. Do not package secrets or local user data.

## Status

This document explains the intended controls and code architecture; it is not a security audit. Clean Windows install, threat-path review, offline acceptance, and full workflow tests must be tracked as completed only when actually exercised. Current feature evidence and remaining acceptance work are in the [acceptance matrix](../testing/acceptance-matrix.md).
