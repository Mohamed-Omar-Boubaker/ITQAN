# ai-engine\app\engines\base

## Purpose

This folder groups project files for the base part of LLMForge.

## How this folder fits

Execution-engine integration for this backend family. Operations must be reported as unavailable unless the required tool/runtime is actually detected and supported. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `__init__.py` — empty scaffold
- `engine.py`
- `operation.py`
- `param_spec.py`
- `registry.py`

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../docs/architecture/use-cases.md](../../../../docs/architecture/use-cases.md). The root [README](../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
