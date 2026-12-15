# backend\src\main\java\com\llmforge\format\application

## Purpose

Maps the AI engine's active adapter catalog into versioned Java API records.

## How this folder fits

`FormatCapabilityService` reads the `formats` portion of internal `/api/capabilities`, filters malformed entries, and returns typed inspection capabilities. It deliberately does not turn adapter presence into a claim that a particular model can be quantized; the per-artifact engine compatibility workflow decides that.

## Direct contents

- `FormatCapabilityService.java` — runtime catalog mapper

## Relationships and learning path

See [format capability resolution](../../../../../../../../docs/architecture/capability-resolution.md) and the [parent module guide](../README.md).
