# backend\src\main\java\com\llmforge\common\api

## Purpose

This folder groups project files for the api part of LLMForge.

## How this folder fits

HTTP boundary: controllers accept versioned requests, validate DTOs, call application services, and return typed responses. Keep business rules and filesystem work out of controllers. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `ApiPaths.java`
- `SystemController.java`

## Relationships and learning path

`SystemController` provides health/capability diagnostics; there is no application shutdown HTTP route because the Windows stopper owns and verifies its child PIDs. See the [parent guide](../README.md) and [Windows lifecycle](../../../../../../../../docs/architecture/use-cases.md#5-windows-lifecycle).
