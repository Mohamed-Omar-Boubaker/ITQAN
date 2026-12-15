# ai-engine\app\adapters\safetensors

## Purpose

This folder groups project files for the safetensors part of LLMForge.

## How this folder fits

Format adapters inspect source artifacts and report metadata/capabilities through the Python adapter registry. These do not transfer model bytes through the browser. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `__init__.py` — empty scaffold
- `adapter.py`
- `reader.py`

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../docs/architecture/use-cases.md](../../../../docs/architecture/use-cases.md). The root [README](../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
