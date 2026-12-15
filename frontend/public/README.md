# frontend\public

## Purpose

This folder groups project files for the public part of LLMForge.

## How this folder fits

Static public assets copied by Vite into the frontend build. Do not put model files, private configuration, or user data here. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `favicon.svg`
- `llmforge-icon.svg`
- `manifest.webmanifest`

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../docs/architecture/use-cases.md](../../docs/architecture/use-cases.md). The root [README](../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
