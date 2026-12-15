# backend\src\main\java\com\llmforge\settings\application

## Purpose

This folder groups project files for the application part of LLMForge.

## How this folder fits

Application layer: coordinates domain objects, repositories, and internal service ports to complete a user-facing use case. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `SettingsService.java` — applies defaults and persists the allowlisted workflow-preference map.

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../../../../../docs/architecture/use-cases.md](../../../../../../../../docs/architecture/use-cases.md). The root [README](../../../../../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
