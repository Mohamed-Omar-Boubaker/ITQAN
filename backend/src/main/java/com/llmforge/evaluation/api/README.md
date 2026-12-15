# backend\src\main\java\com\llmforge\evaluation\api

## Purpose

This folder groups project files for the api part of LLMForge.

## How this folder fits

HTTP boundary: controllers accept versioned requests, validate DTOs, call application services, and return typed responses. Keep business rules and filesystem work out of controllers. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `EvaluationController.java`
- `DatasetController.java` — `GET /api/v1/evaluations/datasets` discovers local datasets; `POST` registers an existing safe data-root path.

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../../../../../docs/architecture/use-cases.md](../../../../../../../../docs/architecture/use-cases.md). The root [README](../../../../../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
