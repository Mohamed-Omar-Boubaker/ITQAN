# GitHub automation

`.github/` stores repository automation. The `workflows/ci.yml` file describes Python, frontend, and Java checks on pushes and pull requests. A workflow file is configuration, not a successful run; the acceptance matrix records whether CI has actually executed. Keep CI logs and release claims aligned with current source and dependency versions.
