# Windows deployment scripts

This directory contains the Windows installer, environment checker, data-root configurator, shortcut creator, daily launcher, stopper, Ollama/llama.cpp helpers, and uninstall guidance.

## Expected operator flow

1. Follow the [complete Windows install and run guide](../../docs/installation/windows.md). `install-llmforge.ps1` detects missing build tools and offers to install them through winget; `check-environment.ps1` remains a read-only diagnostic.
2. Use the installer/configuration flow to set the data root and database connection. Database administrator credentials should be entered interactively; secrets do not belong in source files.
3. First launch prepares the llama.cpp CPU toolchain, matching HF converter, and ONNX CPU quantization packages. This first setup needs internet access. If Ollama is installed, the launcher starts its local API automatically; from the Ollama page, the user can confirm a download of the official installer and open it.
4. Use the desktop shortcut or `start-llmforge.ps1`. The launcher starts the AI engine, Java backend, and Vite frontend, waits for health, and opens the app at `127.0.0.1:5173`.
5. Use `stop-llmforge.ps1` for an owned-process stop. This should leave artifacts and database content in place.

## Use case diagram

See [Windows lifecycle and release](../../docs/architecture/use-cases.md#6-windows-lifecycle-and-release). The relationship is **launcher includes health check and browser open**; **stop includes data retention**. Clean-machine installation has not been accepted yet; the installation guide provides the reproducible steps for that run.

## Configuration and ownership

`config.template.env` documents settings; the user-specific `config.env` must not be committed or packaged. Scripts use process ownership/lock records rather than broad process-name kills. The default service ports are Vite frontend `5173`, Java API `8080`, AI engine `8001`, and PostgreSQL `5432`; bind application services to loopback. See [troubleshooting](../../docs/user-guide/troubleshooting.md) for diagnostics.
