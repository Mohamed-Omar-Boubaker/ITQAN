# ITQAN

**A local-first workbench for importing, optimizing, evaluating, and comparing language models.** ITQAN brings model files, conversion and quantization tools, inference measurements, and experiment results into one Windows-friendly application. It helps users measure what changes when a model is converted or quantized, and what that costs in quality, speed, memory, and disk.

> **Project status:** local model optimization, paired evaluation, the dashboard, bounded dataset upload/discovery, durable jobs, normalized run history, saved experiments, and profile import/export are implemented. Flyway V8 backfills terminal evaluation and benchmark jobs into normalized run history at startup; dataset uploads accept JSONL/TXT up to 256 MiB. Clean-machine Windows installation, optional integrations, and offline workflows still need end-to-end acceptance. See the [release report](docs/release-report.md) and [acceptance matrix](docs/testing/acceptance-matrix.md).

## What it does

- Registers and inspects local model artifacts, including GGUF and supported Hugging Face layouts.
- Reports capabilities from the installed tools and model metadata instead of assuming a format or operation is supported.
- Runs supported conversion/quantization and evaluation/benchmark work as background jobs with progress, logs, cancellation, and saved results.
- Retries eligible failed or cancelled jobs as new attempts, preserving the original run and recording retry lineage.
- Integrates with a configured local Ollama service and provides a Hugging Face repository preview/download flow.
- Compares measured quality, latency, throughput, file size, and process memory; labels missing measurements instead of inventing values.
- Keeps model bytes, prompts, evaluation samples, and job data on the local machine by default.

### Real evaluation example

One completed paired MMLU evaluation compared Qwen3-0.6B F16 with Q4_K_M on 50 sampled questions from a 500-question prepared set, with one repetition. The observed accuracy was 40% (20/50) and 36% (18/50), respectively; the paired difference was −4 percentage points with a 95% interval from −14 to +4 points. On that setup, mean latency was 1.59 s vs 0.79 s, generation throughput was 27.3 vs 48.8 tokens/s, file size fell 67.9%, and measured peak process RSS fell 27%. This is a small, single-run result; its quality interval includes zero and it does not establish a general model-quality conclusion. The saved run is [available in the local app](http://127.0.0.1:8080/jobs/c470f5f0-a23b-42f7-b8cd-8856429b52e6) when LLMForge is running on this machine.

## Architecture at a glance

```mermaid
flowchart LR
    U[Local user] -->|browser| FE[React and TypeScript UI\nserved by Spring Boot at 127.0.0.1:8080]
    FE -->|versioned JSON API and SSE| BE[Java 21 / Spring Boot\n127.0.0.1:8080]
    BE -->|internal loopback API| PY[Python / FastAPI AI engine\n127.0.0.1:8001]
    BE <--> DB[(PostgreSQL\nmetadata, jobs, history)]
    BE --> FS[(LLMFORGE_DATA_DIR\nmodel files, datasets, outputs)]
    PY --> FS
    PY -->|typed adapter and capability interfaces| TOOLS[llama.cpp / inference tools]
    PY -->|official local API| OLLAMA[Optional Ollama\n127.0.0.1:11434]
    PY -. explicit download workflow .-> HF[Hugging Face Hub]
```

The browser calls Java only. Java owns application rules, persistence, artifact identity, and job orchestration. Python owns model-format adapters and long-running ML/tool execution. PostgreSQL stores structured metadata and history; model weights remain files on disk and are passed between services by validated IDs/paths. More details, including API direction, lifecycle, and UML ownership relationships, are in [the architecture guide](docs/architecture/README.md).

## Main workflows

1. **Inspect a model:** register a local file/directory or review a supported Hub repository, then inspect architecture, format, shards, size, checksum, and detected operations.
2. **Optimize:** choose a compatible operation and typed options; validate the plan; run it as a job; inspect the derived artifact and lineage. The original artifact remains distinct.
3. **Evaluate or benchmark:** select artifacts, a cataloged or uploaded dataset, task, prompts, generation settings, repetitions, and hardware/runtime context. Review only metrics the run actually recorded.
4. **Compare:** link completed jobs to saved experiments, reopen their results later, and export selected job summaries as CSV/JSON.
5. **Operate locally:** start/stop through the Windows scripts or shortcut and inspect service capabilities/diagnostics.

See the [user guide](docs/user-guide/README.md) for click-by-click workflows and limitations.

## Repository map

| Path | Responsibility |
| --- | --- |
| [`frontend/`](frontend/README.md) | React UI, routes, typed API client, visualizations, user interactions |
| [`backend/`](backend/README.md) | Java modular monolith: REST API, business rules, persistence, durable job orchestration |
| [`ai-engine/`](ai-engine/README.md) | Python service: format inspection, capability resolution, inference, quantization, evaluation, benchmarking |
| [`deployment/`](deployment/README.md) | Windows installation, configuration, start/stop, and environment checks |
| [`scripts/`](scripts/README.md) | Release packaging and evaluation-data preparation helpers |
| [`.github/`](.github/README.md) | CI workflow definitions and automation notes |
| [`docs/`](docs/README.md) | Architecture, API, schema, installation, user, model-format, testing, and release documentation |
| [`docs/testing/acceptance-matrix.md`](docs/testing/acceptance-matrix.md) | Feature evidence and outstanding acceptance items |
| [`website/`](website/README.md) | Public static landing page, separate from the local application and API |

## Public website (Vercel)

The `website/` directory contains a static product landing page. To deploy it, import this GitHub repository into Vercel, keep the project root at the repository root, select the **Other** framework preset, and deploy. The root [`vercel.json`](vercel.json) serves only `website/`; it does not deploy the local model API or application backend. See [`website/README.md`](website/README.md) for details.

The Windows download buttons point to GitHub Releases. The current release workflow publishes a ZIP package, not a standalone `.exe` installer.

Every source/project folder has its own README describing that part's purpose, direct contents, and relationship to its parent. Generated assets, caches, virtual environments, build outputs, and the user's runtime data are excluded because they are not source modules. The architecture guide contains component use case diagrams and relationship diagrams with cardinality, aggregation, and composition.

## Install and run on Windows

### Requirements

- Windows 11 x64 and PowerShell 5.1 or newer.
- Internet access during initial setup.
- Windows Package Manager (`winget`, included with Windows App Installer). ITQAN offers to install JDK 21, Python 3.11+, Node.js LTS, Maven, and PostgreSQL 16 if missing. If `winget` is unavailable, install **App Installer** from Microsoft Store and reopen PowerShell.
- Several gigabytes of free disk space for app tools. Models can need much more; keep them in the separate ITQAN data folder, not in this Git repository.

### 1. Clone the repository

In PowerShell, choose a writable folder for the project and run:

```powershell
git clone https://github.com/Mohamed-Omar-Boubaker/ITQAN.git
Set-Location .\ITQAN
```

### 2. Install the platform

Run the installer from the repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\deployment\windows\install-llmforge.ps1
```

The installer checks prerequisites and asks once before installing missing tools. Windows may request administrator approval. PostgreSQL's installer remains visible so you can set a password for its `postgres` administrator. Leave the PostgreSQL service running with its default local port, `5432`.

During ITQAN setup:

1. Choose the data directory, or press Enter for `%LOCALAPPDATA%\LLMForge\data`. Model files, datasets, jobs, and results are kept there, outside the project checkout.
2. Enter a new password for ITQAN's local `llmforge` database user.
3. Enter the `postgres` administrator password you set in the PostgreSQL installer. These are two different passwords. Setup creates the local `llmforge` database and saves the app password in the ignored file `deployment\windows\config.env`.

Setup then creates the Python environment, prepares the llama.cpp CPU tools and converter, installs ONNX CPU dependencies, builds the frontend and Java backend, and creates the **LLMForge** desktop shortcut. Keep internet access enabled until setup finishes. Never commit or share `deployment\windows\config.env`.

### 3. Start and stop ITQAN

Double-click the **LLMForge** desktop shortcut, or run this from the repository root:

```powershell
.\deployment\windows\start-llmforge.bat
```

The app opens at [http://127.0.0.1:8080](http://127.0.0.1:8080). ITQAN serves the frontend and Java API together on port `8080`, and starts the local AI engine privately on port `8001`. To stop ITQAN's owned services:

```powershell
.\deployment\windows\stop-llmforge.bat
```

The stop script leaves the database, models, and other user data in place.

### 4. Add a model and start using the workflows

ITQAN does not include model weights. Import a compatible model from disk or use the Hugging Face page to preview and explicitly confirm a download. Keep local model files in the configured data folder. Then choose a supported operation in Optimization Studio, or select models and a dataset in Evaluation or Benchmarks.

Optional integrations are set up only when you choose them:

- **Ollama:** open **Ollama Models** and confirm the official installer download if Ollama is not installed. Finish its Windows installer once; the ITQAN launcher starts its local service on later app starts.
- **GPTQ/AWQ:** in **Settings**, confirm **Install CPU quantization tools**. These use CPU and can take several gigabytes of disk space.
- **EXL2:** in **Settings**, confirm **Install EXL2 tools** on a compatible NVIDIA CUDA computer. ITQAN prepares CUDA PyTorch and can install CUDA Toolkit/C++ build tools. EXL2 does not run on CPU-only machines.

### Troubleshooting

- If PowerShell says scripts are blocked, use the installer command above; its execution-policy bypass applies only to that command.
- If setup cannot connect to PostgreSQL, confirm the service is running on `127.0.0.1:5432` and rerun the installer with the correct passwords. Keep `config.env` and the data folder between attempts.
- If the shortcut cannot start the app, check `%LOCALAPPDATA%\LLMForge\startup-error.log` and the log files in the configured data folder. Common causes are occupied ports `8080` or `8001`, or PostgreSQL not running.
- For model-specific operation limits, use the compatibility reasons shown in Optimization Studio. Tool availability does not guarantee that every architecture fits the installed converter or the computer's memory.

See the [complete Windows installation guide](docs/installation/windows.md) for configuration details and the [user guide](docs/user-guide/README.md) for workflow instructions. Clean-machine Windows installation and full release acceptance have not yet been confirmed on a separate computer.

### Frontend development mode

The desktop shortcut opens the packaged frontend served by Java. For hot reload, run the Java backend with the `dev` profile on port `8081`, then run the frontend dev server on port `8080`:

```powershell
Set-Location .\frontend
npm ci
npm run dev
```

Open [http://127.0.0.1:8080](http://127.0.0.1:8080); Vite proxies `/api` requests to the Java service on `127.0.0.1:8081`. The packaged app serves both frontend and API from port `8080`.


## Development commands

```powershell
# Frontend
cd frontend
npm ci
npm run typecheck
npm run lint
npm test
npm run build

# Java backend (from backend; JDK 21+)
cd ..\backend
mvn -B verify

# Python engine (from ai-engine)
cd ..\ai-engine
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m ruff check app tests
python -m pytest -q
```

These commands exercise automated checks; they do not replace machine-level acceptance such as clean installation, real tool execution, restart recovery, Ollama/Hugging Face integration, or offline operation. See [the test plan](docs/testing/test-plan.md) and [acceptance matrix](docs/testing/acceptance-matrix.md).

## Scope and honest limitations

Operation availability depends on the installed engine and inspected artifact. The Windows installer offers to install JDK, Python, Node, Maven, and PostgreSQL through winget; PostgreSQL's installer asks the user to choose its local administrator password. First launch prepares llama.cpp, the matching Hugging Face converter, and ONNX CPU packages. GGUF quantization and Hugging Face-to-GGUF conversion use llama.cpp; ONNX supports CPU dynamic weight quantization for single-file graphs without external weight data. GPTQ and AWQ use GPTQModel's CPU backend and require a complete Hugging Face Safetensors directory plus local calibration text. Their isolated runtime is downloaded only after the user confirms in Settings. EXL2 uses an implemented ExLlamaV2 conversion workflow on NVIDIA CUDA hardware; its isolated setup can also install CUDA Toolkit 12.6 and Visual Studio C++ Build Tools after confirmation. CPU-only computers cannot run EXL2. Downloading Hub models requires an explicit user action and internet access. Ollama is optional; the Windows desktop launcher starts its local API automatically when installed, and the Ollama page can download and open its official installer after confirmation. First-time setup requires internet access; offline use is expected only after tools, packages, and model files are present. Dataset uploads are limited to UTF-8 JSONL/TXT files up to 256 MiB; model-weight uploads are not provided. Flyway V8 backfills terminal legacy evaluation/benchmark jobs at startup. A clean-machine Windows install and full Windows release acceptance remain outstanding; consult the checklist for current evidence.

LLMForge does not bundle model weights. Users are responsible for source licenses, dataset terms, and lawful use of downloaded artifacts. No additional model installation is needed to continue with the already registered local Qwen3 artifact.

## Further reading

- [Architecture and UML diagrams](docs/architecture/README.md)
- [API and request conventions](docs/api/README.md)
- [Database schema and relationships](docs/database/README.md)
- [Windows install and dependencies](docs/installation/windows.md)
- [User guide and troubleshooting](docs/user-guide/README.md)
- [Testing and acceptance plan](docs/testing/README.md)
- [Current release report](docs/release-report.md)
- [MMLU paired generation evaluation runbook](docs/testing/generation-evaluation.md)
