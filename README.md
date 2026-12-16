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

One completed paired MMLU evaluation compared Qwen3-0.6B F16 with Q4_K_M on 50 sampled questions from a 500-question prepared set, with one repetition. The observed accuracy was 40% (20/50) and 36% (18/50), respectively; the paired difference was −4 percentage points with a 95% interval from −14 to +4 points. On that setup, mean latency was 1.59 s vs 0.79 s, generation throughput was 27.3 vs 48.8 tokens/s, file size fell 67.9%, and measured peak process RSS fell 27%. This is a small, single-run result; its quality interval includes zero and it does not establish a general model-quality conclusion. The saved run is [available in the local app](http://127.0.0.1:5173/jobs/c470f5f0-a23b-42f7-b8cd-8856429b52e6) when LLMForge is running on this machine.

## Architecture at a glance

```mermaid
flowchart LR
    U[Local user] -->|browser| FE[React and TypeScript UI\nVite at 127.0.0.1:5173]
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

Every source/project folder has its own README describing that part's purpose, direct contents, and relationship to its parent. Generated assets, caches, virtual environments, build outputs, and the user's runtime data are excluded because they are not source modules. The architecture guide contains component use case diagrams and relationship diagrams with cardinality, aggregation, and composition.

## Install and run on Windows

The supported desktop-style setup uses Windows 11, JDK 21, Python 3.11+, Node.js/npm, Maven, and PostgreSQL 16 with its service running. Install these prerequisites first; the project installer configures LLMForge, but does not install Java, Python, Node.js, Maven, or PostgreSQL. See the [complete Windows setup guide](docs/installation/windows.md) for exact setup and troubleshooting instructions.

From a PowerShell window in this project folder, run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\deployment\windows\install-llmforge.ps1
```

The installer creates local data folders and ignored `deployment/windows/config.env`, prepares the Python environment, builds the frontend/backend, configures the app database (with an administrator password prompt on first setup), and creates a desktop shortcut. Then open **LLMForge** from the shortcut or run:

```powershell
.\deployment\windows\start-llmforge.bat
```

The desktop shortcut starts the local AI engine, Java backend, and Vite frontend, then opens [http://127.0.0.1:5173](http://127.0.0.1:5173). The frontend proxies API requests to the Java backend at port `8080`. Stop its owned services with:

```powershell
.\deployment\windows\stop-llmforge.bat
```

First launch prepares the official llama.cpp CPU tools, the matching Hugging Face-to-GGUF converter and its Python dependencies, and the ONNX Runtime CPU quantization packages under the configured local data directory/app environment. This can take several minutes and requires an internet connection the first time. These are CPU-capable paths; installing packages cannot enable CUDA-only methods on a machine without a compatible NVIDIA GPU.

### Frontend development mode

The desktop shortcut starts the same frontend automatically. To run it manually, start the local backend services with `start-llmforge.bat`, then in another PowerShell window run:

```powershell
Set-Location .\frontend
npm ci
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Vite proxies `/api` requests to the Java backend at `127.0.0.1:8080`; the browser does not call the Python service directly.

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

Operation availability depends on the installed engine and inspected artifact. GGUF quantization and Hugging Face-to-GGUF conversion use llama.cpp; ONNX supports CPU dynamic weight quantization for single-file graphs without external weight data. GPTQ and AWQ are implemented with GPTQModel's CPU backends and require a complete Hugging Face Safetensors directory plus local calibration text. Their isolated CPU PyTorch/GPTQModel runtime is downloaded and configured only after the user confirms in Settings. EXL2 is GPU-bound and remains unavailable on CPU-only machines. Downloading Hub models requires an explicit user action and network access. Ollama is optional; the Windows desktop launcher starts its local API automatically when installed. First-time setup requires internet access; offline use is expected only after tools, packages, and model files are present. Dataset uploads are limited to UTF-8 JSONL/TXT files up to 256 MiB; model-weight uploads are not provided. Flyway V8 backfills terminal legacy evaluation/benchmark jobs at startup. A clean-machine Windows install and full Windows release acceptance remain outstanding; consult the checklist for current evidence.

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
