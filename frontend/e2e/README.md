# frontend\e2e

## Purpose

This folder groups project files for the e2e part of LLMForge.

## How this folder fits

Reserved for browser-level acceptance tests. No Playwright suite is currently implemented here; unit tests and production builds do not replace end-to-end Windows checks. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `smoke.spec.ts` — empty scaffold

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../docs/architecture/use-cases.md](../../docs/architecture/use-cases.md). The root [README](../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
