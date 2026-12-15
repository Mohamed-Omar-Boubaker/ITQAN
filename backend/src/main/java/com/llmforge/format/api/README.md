# backend\src\main\java\com\llmforge\format\api

## Purpose

Returns detected model-format inspection support through the versioned API.

## How this folder fits

`FormatController` exposes `GET /api/v1/formats/capabilities`. It delegates to the application service and returns typed capability records; it never touches model files. Runtime compatibility is model-specific and belongs to the engines compatibility route.

## Direct contents

- `FormatController.java` — versioned read-only format catalog endpoint

## Relationships and learning path

The controller depends on the format application service; the service obtains the adapter catalog through `AiEngineClient`. See the [parent module guide](../README.md), the [workflow map](../../../../../../../../docs/architecture/overview.md), and the [API reference](../../../../../../../../docs/api/README.md).
