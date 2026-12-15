# backend\src\main\java\com\llmforge\ollama\domain

## Purpose

This folder groups project files for the domain part of LLMForge.

## How this folder fits

Domain layer: owns state and rules for this feature. It should not depend on Spring web controllers or the React UI. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Typed response ownership

The Java service relays the status/model/show objects from Python's official Ollama adapter as JSON. Frontend types live in `frontend/src/services/ollama.service.ts`; the Ollama runtime's response shape can change by installed version, so this package deliberately has no unused Java DTO. Pull operations use the shared durable Java job flow.

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../../../../../docs/architecture/use-cases.md](../../../../../../../../docs/architecture/use-cases.md). The root [README](../../../../../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
