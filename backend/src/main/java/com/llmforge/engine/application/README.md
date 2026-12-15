# backend\src\main\java\com\llmforge\engine\application

## Purpose

The Java engine module exposes live engine capabilities through the internal AI client.

## How this folder fits

The model compatibility endpoint delegates to Python so hardware, installed binaries, and architecture-specific limits are resolved in one place. `EngineController` similarly relays engine capabilities. There is no duplicate Java compatibility service.

## Direct contents

There is no Java application source in this folder; workflow boundaries are `EngineController` and `ModelController`.

## Relationships and learning path

See [capability resolution](../../../../../../../../docs/architecture/capability-resolution.md) and [the parent engine guide](../README.md).
