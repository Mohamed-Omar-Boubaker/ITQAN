# backend\src\main\java\com\llmforge\job\application

## Purpose

This folder groups project files for the application part of LLMForge.

## How this folder fits

Application layer: coordinates domain objects, repositories, and internal service ports to complete a user-facing use case. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `JobEventPublisher.java`
- `JobService.java`

## Relationships and learning path

`JobService` directly owns the start/validate/sync/cancel/retry workflow and persists job logs/status; `JobEventPublisher` fans state changes out through SSE. The scheduled sync reconciles Java jobs with Python while it is reachable; the Python manager marks interrupted engine jobs failed on its restart. See [job lifecycle](../../../../../../../../docs/architecture/job-lifecycle.md).
