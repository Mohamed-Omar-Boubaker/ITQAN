# backend\src\main\java\com\llmforge\benchmark\domain

## Purpose

This folder groups project files for the domain part of LLMForge.

## How this folder fits

Domain layer: owns state and rules for this feature. It should not depend on Spring web controllers or the React UI. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `BenchmarkRun.java` — a benchmark result associated with its source job and optional registered artifact (Ollama runs use a model tag).

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../../../../../docs/architecture/use-cases.md](../../../../../../../../docs/architecture/use-cases.md). The root [README](../../../../../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
