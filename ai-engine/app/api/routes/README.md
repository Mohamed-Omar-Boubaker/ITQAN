# ai-engine\app\api\routes

## Purpose

This folder groups project files for the routes part of LLMForge.

## How this folder fits

FastAPI route handlers expose the internal Python service contract to Java. The service binds to loopback; the browser calls Java instead. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `__init__.py` — empty scaffold
- `benchmark.py`
- `capabilities.py`
- `evaluation.py`
- `health.py`
- `huggingface.py`
- `imatrix.py`
- `inspect.py`
- `jobs.py`
- `ollama.py`
- `operations.py`

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../docs/architecture/use-cases.md](../../../../docs/architecture/use-cases.md). The root [README](../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
