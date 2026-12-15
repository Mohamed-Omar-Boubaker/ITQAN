# backend\src\main\java\com\llmforge\model\infrastructure

## Purpose

This folder groups project files for the infrastructure part of LLMForge.

## How this folder fits

Infrastructure layer: implements persistence or external-service adapters behind application contracts. Keep paths and writes validated at this boundary. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `ModelArtifactRepository.java`

## Relationships and learning path

`ModelArtifactRepository` retrieves registry entities and ready artifacts. File/shard rows are persisted through the artifact aggregate's cascade; no second repository is needed. See [artifact multiplicity and ownership](../../../../../../../../docs/database/erd.md).
