# Deployment

This folder holds the supported local deployment path. Windows scripts configure the data root and prerequisites, start only LLMForge-owned services, wait for health, open the local app, and stop owned processes. User model data must remain in the configured data directory and must not be removed by routine application stop or uninstall.

The detailed entry point is [`windows/README.md`](windows/README.md), followed by the [Windows installation guide](../docs/installation/windows.md) and [architecture lifecycle diagram](../docs/architecture/use-cases.md#6-windows-lifecycle-and-release). The scripts have not yet passed every clean-machine and stop/restart acceptance case; see the [acceptance matrix](../docs/testing/acceptance-matrix.md).
