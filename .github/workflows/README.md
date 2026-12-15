# GitHub Actions workflows

- `ci.yml` runs Python Ruff/pytest, frontend typecheck/lint/unit tests/build, and Maven verification on Linux.
- `release.yml` runs on version tags, installs Maven, verifies and packages the Windows source ZIP, and attaches that ZIP to the GitHub release. No hosted run has been accepted yet.

The maintainer workflow use case is in [developer scripts and CI](../../docs/architecture/use-cases.md#6-developer-scripts-and-ci). Do not report CI/release automation as working until a workflow run succeeds and its artifact contents are inspected.
