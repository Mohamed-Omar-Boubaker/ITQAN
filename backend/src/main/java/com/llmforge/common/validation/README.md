# backend\src\main\java\com\llmforge\common\validation

## Purpose

Request validation and data-root path safety are implemented by separate shared validators.

## How this folder fits

There are no marker annotations in this package. DTO validation uses Jakarta Bean Validation at the controller boundary; filesystem containment and symlink checks are centralized in `common/util/PathGuard` and feature services.

## Direct contents

No standalone source class currently lives here; this README explains why the directory does not provide an unused validation abstraction.

## Relationships and learning path

See [shared path validation](../util/README.md) and the [security design](../../../../../../../../docs/architecture/security.md).
