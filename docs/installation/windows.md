# Windows installation and run guide

This guide covers a fresh source checkout on Windows 11. LLMForge runs on your computer: the React browser UI calls the Java service on loopback, Java talks to the Python engine on loopback, PostgreSQL stores metadata/history, and model/dataset files stay under the configured data directory.

## 1. Install prerequisites

Install these before running the project installer:

- **Windows 11 x64** and PowerShell 5.1 or newer.
- **JDK 21** (not just a JRE). Set `JAVA_HOME` to the JDK folder if Windows does not find it automatically.
- **Python 3.11+** with the `python` command available.
- **Node.js 22 LTS** with npm available.
- **Maven 3.9+** with `mvn` on `PATH`.
- **PostgreSQL 16+** installed and its Windows service running. The PostgreSQL `psql` client must be available on `PATH` or under `%ProgramFiles%\PostgreSQL\16\bin`.

Optional: install Ollama if you want its local model API. llama.cpp is configured in step 5 only when you need GGUF optimization, local inference evaluation, or supported benchmarks. Model files can require tens or hundreds of gigabytes; choose a data drive with enough free space.

Check the prerequisites without changing the computer:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\deployment\windows\check-environment.ps1
```

Resolve every `[MISSING]` item before continuing. Ollama is optional. The installer does not install Java, Python, Node.js, Maven, PostgreSQL, or Windows services for them.

## 2. Install LLMForge

1. Download/clone the repository and extract it into a folder you can write to (for example, `C:\Users\<you>\source\ITQAN`). Do not put model files inside the repository.
2. Make sure PostgreSQL is started. The installer connects to `127.0.0.1:5432`.
3. Open PowerShell in the repository root, then run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\deployment\windows\install-llmforge.ps1
```

4. Press Enter to use `%LOCALAPPDATA%\LLMForge\data`, or enter a different data folder. LLMForge creates `models`, `datasets`, `jobs`, `tmp`, `logs`, and related folders there.
5. On the first install, enter the PostgreSQL administrator (`postgres`) password when prompted. Setup creates/repairs the least-privilege `llmforge` database user and database, then uses the local app password in the ignored `deployment\windows\config.env` file. The installer also generates the private Java-to-Python token. **Do not upload or share `config.env`.**
6. Setup creates the Python virtual environment, installs the pinned engine packages, builds the frontend and Java backend, runs Maven verification, embeds the web UI, and creates the **LLMForge** desktop shortcut.

If PowerShell blocks scripts, use the exact command above; its execution-policy bypass applies only to this invocation. Do not change the machine-wide execution policy.

## 3. Start and stop the app

Double-click the **LLMForge** shortcut, or run from the repository root:

```powershell
.\deployment\windows\start-llmforge.bat
```

The launcher starts the Python engine and Java backend as hidden, owned processes, waits for their health endpoints, and opens the app in an Edge app window when Edge is available. Otherwise it uses the default browser.

- App: [http://127.0.0.1:8080](http://127.0.0.1:8080)
- Health: [http://127.0.0.1:8080/actuator/health](http://127.0.0.1:8080/actuator/health)
- Java API prefix: `http://127.0.0.1:8080/api/v1`
- Python engine (internal): `http://127.0.0.1:8001`

Stop only LLMForge-owned services with:

```powershell
.\deployment\windows\stop-llmforge.bat
```

This leaves PostgreSQL, model files, datasets, and job data intact. Startup logs are under `%LOCALAPPDATA%\LLMForge\startup-error.log` and `<LLMFORGE_DATA_DIR>\logs`.

## 4. Enable local GGUF tools (optional)

For GGUF quantization/inference, run this once after installation:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\deployment\windows\setup-llamacpp.ps1
```

The script downloads an official llama.cpp Windows x64 CPU release, stores it under the configured data directory, and records its release tag. It needs internet access. Restart LLMForge after setup. You can provide a previously downloaded tool directory with `-Directory C:\path\to\llama.cpp\bin`. GPU builds are a manual configuration.

Ollama is optional and must be installed/running separately. Hugging Face preview works without downloading; an actual model download needs internet and explicit confirmation in the UI. Gated repositories also need a locally configured Hugging Face token.

## 5. Frontend development mode

To use Vite hot reload while keeping the Java/Python services managed by the launcher, start LLMForge first. In a second PowerShell window:

```powershell
Set-Location .\frontend
npm ci
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Vite proxies `/api` to the Java service on port 8080. The packaged UI is served by Java at port 8080.

Stop Vite with Ctrl+C, then stop LLMForge with `stop-llmforge.bat`. After frontend source changes, `npm run build` creates `frontend\dist`; the installer copies the production assets into Spring Boot resources. Stop the app before rebuilding so Windows can replace the backend JAR.

## Database and migrations

PostgreSQL stores model metadata, settings, jobs, logs, datasets, and normalized evaluation/benchmark history. Model weights and dataset contents are files under the data directory, not database blobs. Flyway applies migrations automatically when the Java service starts; JPA validates the schema. V8 adds a one-time backfill for terminal evaluation and benchmark jobs created before normalized run history was linked to jobs. Existing source jobs are preserved.

Back up the PostgreSQL database and the data directory separately. The uninstall script removes the shortcut and leaves user data in place by default. Do not delete the data directory unless you intend to remove local models, datasets, and job outputs.

## Upload and privacy limits

The dataset endpoint accepts `.jsonl` and `.txt` only, with a maximum file size of 256 MiB. It streams to a temporary file under the data directory, sanitizes the filename, chooses a unique destination, computes a checksum, and rejects unsafe/out-of-root files. It is not a model upload endpoint; import local models from paths under the data directory. The app binds to loopback and does not configure telemetry.

## Troubleshooting

- **Prerequisite check fails:** install the missing item, restart PowerShell, and rerun `check-environment.ps1`.
- **PostgreSQL connection/setup fails:** start the PostgreSQL service, confirm port 5432 is local, and rerun the installer with the correct administrator password. The installer may be rerun; keep `config.env` and the data folder.
- **Launcher says a service is already starting:** wait for the existing startup to finish. If it exited, inspect the startup error and service logs before retrying.
- **Java service does not become healthy:** check `backend.stderr.log`, confirm port 8080 is free, and ensure `config.env` has the correct Java and database settings.
- **AI engine does not become healthy:** check `ai-engine.stderr.log`, confirm port 8001 is free, and rerun setup if `ai-engine\.venv` is incomplete.
- **Quantization is unavailable:** configure llama.cpp with step 4, check free disk/RAM, and confirm the inspected model/operation is supported by the installed tool version.

## Acceptance status

The installer, launcher, database setup, and migrations are implemented. This source checkout has not yet been installed on a separate clean Windows machine/profile; this guide is the reproducible procedure for that acceptance run. Do not describe clean-machine or full release acceptance as passed until that run is completed. See the [acceptance matrix](../testing/acceptance-matrix.md) and [dependency notes](dependencies.md).
