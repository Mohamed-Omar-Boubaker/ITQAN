# backend\src\main\java\com\llmforge\engine\infrastructure

## Purpose

This folder groups project files for the infrastructure part of LLMForge.

## How this folder fits

The configured internal HTTP adapter is `ai/client/AiEngineClient.java`; this module has no separate engine database or repository. Installed tool state is resolved by Python at runtime, not stored as a static Java guarantee.

## Direct contents

No Java source currently belongs in this folder; capabilities are live responses, not local files or durable engine records.

## Relationships and learning path

See the [system boundary diagram](../../../../../../../../docs/architecture/overview.md#component-and-call-flow-diagram) and the [parent engine guide](../README.md).
