# backend\src\main\java\com\llmforge\common\error

## Purpose

This folder groups project files for the error part of LLMForge.

## How this folder fits

This layer is a supporting part of its parent module. Read the parent module guide before changing its contracts. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `ApiError.java`
- `ApiException.java`
- `ErrorCode.java`
- `GlobalExceptionHandler.java`
- `TraceIdFilter.java`

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../../../../../docs/architecture/use-cases.md](../../../../../../../../docs/architecture/use-cases.md). The root [README](../../../../../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
