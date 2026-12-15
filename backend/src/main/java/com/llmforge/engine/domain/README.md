# backend\src\main\java\com\llmforge\engine\domain

## Purpose

Java does not duplicate the Python engine's dynamic operation and compatibility domain models.

## How this folder fits

Operation descriptors, typed parameter specs, and compatibility entries are owned by Python because they are detected from installed tools. Java relays the current JSON response through `AiEngineClient`; duplicating version-sensitive engine types here would create a second source of truth.

## Direct contents

No Java domain source currently lives here; engine-owned contracts are intentionally not duplicated.

## Relationships and learning path

See the [adapter/engine ownership](../../../../../../../../docs/architecture/adapter-engine-model.md) and the [parent module guide](../README.md).
