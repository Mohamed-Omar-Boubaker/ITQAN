# backend\src\main\java\com\llmforge\model\api

## Purpose

This folder groups project files for the api part of LLMForge.

## How this folder fits

HTTP boundary: controllers accept versioned requests, validate DTOs, call application services, and return typed responses. Keep business rules and filesystem work out of controllers. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

The model endpoints register an existing path under the data root, return inspected metadata, report live compatibility, and expose the selected artifact's connected provenance lineage. Responses contain paths and metadata, never model-weight bytes.

## Direct contents

- `HuggingFaceController.java`
- `ModelController.java`
- `ModelDtos.java`

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../../../../../docs/architecture/use-cases.md](../../../../../../../../docs/architecture/use-cases.md). The root [README](../../../../../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
