# Windows deployment scripts

This directory contains the Windows installer, environment checker, data-root configurator, shortcut creator, daily launcher, stopper, Ollama/llama.cpp helpers, and uninstall guidance.

## Expected operator flow

1. Follow the [complete Windows install and run guide](../../docs/installation/windows.md), then run `check-environment.ps1` to inspect prerequisites.
2. Use the installer/configuration flow to set the data root and database connection. Database administrator credentials should be entered interactively; secrets do not belong in source files.
3. Install/configure optional inference tools only when their workflows are needed. GGUF quantization requires a compatible llama.cpp installation; Ollama is optional.
4. Use the desktop shortcut or `start-llmforge.ps1`. The launcher starts owned services, waits for health, and opens the local app.
5. Use `stop-llmforge.ps1` for an owned-process stop. This should leave artifacts and database content in place.

## Use case diagram

See [Windows lifecycle and release](../../docs/architecture/use-cases.md#6-windows-lifecycle-and-release). The relationship is **launcher includes health check and browser open**; **stop includes data retention**. Clean-machine installation has not been accepted yet; the installation guide provides the reproducible steps for that run.

## Configuration and ownership

`config.template.env` documents settings; the user-specific `config.env` must not be committed or packaged. Scripts use process ownership/lock records rather than broad process-name kills. The default service ports are Java `8080`, AI engine `8001`, Vite development `5173`, and PostgreSQL `5432`; bind application services to loopback. See [troubleshooting](../../docs/user-guide/troubleshooting.md) for diagnostics.
