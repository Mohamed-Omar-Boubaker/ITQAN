# backend\src\main\java\com\llmforge\evaluation\domain

## Purpose

This folder groups project files for the domain part of LLMForge.

## How this folder fits

Domain layer: owns state and rules for this feature. It should not depend on Spring web controllers or the React UI. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `Dataset.java` — persisted dataset identity, format, managed storage path, checksum, task type, and JSON metadata.
- `EvaluationRun.java` — a per-artifact evaluation result associated with its source job and optional dataset.

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../../../../../docs/architecture/use-cases.md](../../../../../../../../docs/architecture/use-cases.md). The root [README](../../../../../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
