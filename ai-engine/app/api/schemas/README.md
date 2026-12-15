# ai-engine\app\api\schemas

## Purpose

Defines shared Pydantic request models used by the internal AI API.

## How this folder fits

The routes use `common.py` for operation/path requests. Other route schemas are declared next to the route that owns their exact validation behavior. Schemas validate requests but never load model bytes into API memory; file paths remain bounded by core path policy.

## Direct contents

- `common.py` — typed path, operation, output, timeout, and execution request models

## Relationships and learning path

These shared operation models and route-local Pydantic bodies define the private Java-to-Python contract. See [Python service use cases](../../../../docs/architecture/use-cases.md#3-python-ai-execution-service).
