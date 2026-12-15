# backend\src\main\java\com\llmforge\optimization\application

## Purpose

This folder groups project files for the application part of LLMForge.

## How this folder fits

Application layer: coordinates domain objects, repositories, and internal service ports to complete a user-facing use case. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `OptimizationProfileService.java`
- `OptimizationService.java`

## Relationships and learning path

`OptimizationService` sends model-relative paths and typed requests to the engine for compatibility/resource preflight. `JobService` validates again before queue submission, so validation and execution share the live installed capability source. `OptimizationProfileService` handles persistent profile CRUD. See the [capability-resolution flow](../../../../../../../../docs/architecture/capability-resolution.md).
