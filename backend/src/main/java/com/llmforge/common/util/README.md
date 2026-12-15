# backend\src\main\java\com\llmforge\common\util

## Purpose

This folder groups project files for the util part of LLMForge.

## How this folder fits

This layer is a supporting part of its parent module. Read the parent module guide before changing its contracts. The parent module owns the larger workflow and contracts. This directory is not a standalone service.

## Direct contents

- `PathGuard.java`

## Relationships and learning path

`PathGuard` canonicalizes paths under the configured root and rejects traversal or symlink escape. Checksums for artifacts are computed by the importing/registration workflows that own those files; there is no duplicated utility hashing service. See the [security design](../../../../../../../../docs/architecture/security.md).
