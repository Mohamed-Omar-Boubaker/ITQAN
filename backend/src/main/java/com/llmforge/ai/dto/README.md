# backend\src\main\java\com\llmforge\ai\dto

## Purpose

The Python HTTP client does not duplicate engine response models as Java classes.

## How this folder fits

`AiEngineClient` consumes JSON trees because Python capability schemas evolve with installed native tools. At the public UI edge Java still returns typed contracts where stable; engine-owned dynamic options remain JSON and are checked by typed Python schemas. This directory intentionally contains no placeholder DTO classes.

## Direct contents

No Java DTO source is needed here; internal request/response mapping lives in `AiEngineClient` and feature controllers.

## Relationships and learning path

See the [Java/Python boundary](../../../../../../../../docs/architecture/overview.md#request-ownership) and [AI client implementation](../client/README.md).
