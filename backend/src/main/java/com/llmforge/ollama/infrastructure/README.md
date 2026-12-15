# backend\src\main\java\com\llmforge\ollama\infrastructure

## Purpose

This folder groups project files for the infrastructure part of LLMForge.

## How this folder fits

Infrastructure layer: implements persistence or external-service adapters behind application contracts. Keep paths and writes validated at this boundary. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Client ownership

The local Ollama HTTP adapter is implemented in Python so benchmark requests and model status use one configured host/timeout path. Java's `OllamaService` calls the private `AiEngineClient`; there is intentionally no second Java client with potentially different endpoint/security settings.

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../../../../../docs/architecture/use-cases.md](../../../../../../../../docs/architecture/use-cases.md). The root [README](../../../../../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
