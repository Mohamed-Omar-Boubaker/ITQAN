# backend\src\main\java\com\llmforge\evaluation\infrastructure

## Purpose

This folder groups project files for the infrastructure part of LLMForge.

## How this folder fits

Infrastructure layer: implements persistence or external-service adapters behind application contracts. Keep paths and writes validated at this boundary. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `DatasetRepository.java` — dataset metadata access by managed storage path and creation time.
- `EvaluationRunRepository.java` — persistence and idempotence check by source job.

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../../../../../docs/architecture/use-cases.md](../../../../../../../../docs/architecture/use-cases.md). The root [README](../../../../../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
