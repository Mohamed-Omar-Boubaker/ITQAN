# MASTER BUILD PROMPT — LLMForge

## Mission

Build LLMForge, a production-quality local-first Windows desktop-style web application for importing and inspecting language models, configuring and running conversions/quantization, evaluating quality, benchmarking resources, comparing experiments, and exporting reports. The user starts it from a desktop shortcut; it starts only its own local services, opens the browser after health checks, and stops cleanly. After packages, tools, and model files are installed, supported core workflows must work offline. Model weights, prompts, datasets, and results stay local by default. Deliver a source ZIP without large weights or unlicensed third-party binaries.

Do not stop at a mockup, pseudocode, TODO, or nonfunctional screen. Implement, exercise, fix, package, and document supported features. Report untested acceptance criteria as incomplete.

## Architecture and non-negotiable rules

- Use a modular monolith for Java business logic and persistence, with one Python AI execution service. Java owns business rules, validation, artifact registry, job orchestration, API contracts, audit/history, and lifecycle. Python owns model adapters, ML libraries, conversion, quantization, inference, evaluation, benchmarking, and process/resource monitoring.
- React/TypeScript browser calls Java only. Java calls Python internally. Services bind to loopback by default. Python is never exposed to the LAN. Java and Python share a configurable `LLMFORGE_DATA_DIR` and pass validated artifact IDs/paths rather than model bytes.
- Never load model weights in browser or proxy large files as Java/Python REST byte arrays. Any upload must stream/chunk. Binary artifacts stay on disk; metadata/history stay in PostgreSQL.
- Long operations are durable asynchronous jobs with honest states, progress, stages, logs, safe cancellation, restart recovery, and cleanup. No invented compatibility, fake progress, metrics, model results, or completion claims.
- Source artifacts are immutable. Derived artifacts get new IDs and parent lineage. Validate architecture, format, quantization, files/shards, tokenizer/config, engine support, RAM, disk, and tool versions before execution. Preserve unsupported and multimodal limitations in the UI.
- Do not build shell commands from user strings. Use argument arrays and typed allowlisted options. Constrain paths to the data root, prevent traversal/symlink escape, sanitize names, checksum files, write atomically, time out processes, and never overwrite by default.
- No telemetry or cloud login. Downloads require internet and clear user consent. Protect local browser writes with exact local-origin/CSRF strategy. Never delete Ollama models or user model data without explicit confirmation.

## Required stack and ports

- Frontend: React 19, strict TypeScript, Vite, Tailwind/shadcn-style components, React Router, TanStack Query, typed API client, ECharts, React Hook Form/Zod, SSE or WebSocket, Vitest/Testing Library/Playwright. Dev `127.0.0.1:5173`; production static files packaged in Spring Boot.
- Backend: Java 21, Spring Boot 3, Web, Validation, Data JPA, Actuator, Maven, PostgreSQL 16+, Flyway, OpenAPI, JUnit 5/Mockito/Testcontainers where practical. `127.0.0.1:8080`.
- AI engine: Python 3.11+, FastAPI/Uvicorn/Pydantic, pinned Hugging Face and Safetensors support, llama.cpp tools (`convert_hf_to_gguf.py`, `llama-quantize`, `llama-cli` or server), pandas, psutil, pytest; optional evaluation dependencies remain extras. `127.0.0.1:8001`.
- PostgreSQL is an installed Windows service or documented alternative; Docker is not required. Ollama is optional on `127.0.0.1:11434`. Artifacts use the filesystem. Add GitHub Actions CI and stable pinned versions.

## Repository organization

Keep distinct layers and feature folders: `frontend/{public,src/{app,assets,components,features,hooks,lib,services,types,styles}}`; `backend/src/main/java/com/llmforge/{config,common,model,format,ollama,optimization,job,evaluation,benchmark,analytics,storage,ai}` plus resources, migrations, tests, and `pom.xml`; `ai-engine/app/{api,core,adapters,conversion,quantization,inference,evaluation,benchmarking,utils}` plus tests and pinned manifests; `deployment/windows`; `docs/{architecture,api,database,installation,user-guide,testing,model-formats}`; `scripts`, `.github/workflows`, `.env.example`, README, and LICENSE.

## Data and model management

Use normalized PostgreSQL with Flyway for model artifact/file registry, optimization profiles, jobs/logs, evaluation and benchmark runs, experiments and artifact roles, datasets, and application settings. Include UUID identities, timestamps, constraints, foreign keys, indexes, and safe state transitions. Store JSON configuration/metadata separately from model bytes.

Support local single GGUF import and local Hugging Face directories with `config.json`, tokenizer, and one or more Safetensors shards (or explicitly supported PyTorch files). Validate GGUF/Safetensors shards and checksums without loading weights into RAM. Include safe streamed/chunked uploads if browser uploads are provided. Display reliable architecture, parameters, precision, quantization, size, shard count, source/license, and compatibility. Keep originals immutable; delete only when no active job uses an artifact. Label disk/RAM estimates as estimates.

Hugging Face downloads must preview selected files, pinned commit, license/gated status and exact size; check disk; require confirmation; stream to staging; support cancellation; verify size/checksums; inspect before atomic publish; and register the resulting source artifact. Never silently download weights.

## Ollama integration (required)

Provide a dedicated screen for configured endpoint status, installed models via official `/api/tags`, details via `/api/show`, and `/api/pull` streamed progress/errors/cancellation. Let the user enter a model tag; do not invent a search API. Ollama installed content is not a universal GGUF export. For quantization, prefer user-selected GGUF or import a supported HF/Safetensors source and convert through an installed compatible llama.cpp version. Only offer “Register compatible GGUF source” after actual signature and metadata validation. Optionally create a new Ollama model from an output GGUF using a generated Modelfile and `ollama create`; never alter the original tag. Configure host and timeouts.

## Adapters and optimization

Provide typed adapters with `inspect`, `validate`, `supported_operations`, `estimate_resources`, and `execute`. MVP execution must support real GGUF→GGUF quantization through llama.cpp and dynamically discover quant types/capabilities. HF/Safetensors import/inspection is supported; conversion is limited to architectures verified by the installed converter. PyTorch `.bin` is inspect/import only unless verified. ONNX is future scope. Flag incomplete multimodal encoders.

Users can create, save, duplicate, import/export, and reset profiles. Include source, operation, output directory/name/template, intermediate retention, never-overwrite default, engine/tool version, supported quantization type, quality/balanced/compact/custom presets, only-supported advanced tensor/output/imatrix controls, threads, detected GPU/backend, memory-map/split controls, typed safe options, concurrent jobs/resource thresholds/temp/priority, and evaluation/benchmark dataset/task/sample/prompt/context/generation/repetition/seed/hardware/timeout/metrics controls. Show live actionable validation, execution plan arguments (read-only), labeled resource/disk estimates, caveats, and confirmation for high disk risk. Advanced controls are collapsed by default; never expose arbitrary shell text.

Pipeline: resolve source; inspect/validate; check compatibility/resources/tools; convert to high precision GGUF only when supported; quantize safely; inspect output; checksum and register a new derived artifact; record config, tool version, logs, elapsed time, and resource peaks; clean staging per policy. Failed/cancelled output is never registered as valid. Quantization types (e.g. Q8_0, Q6_K, Q5_K_M, Q4_K_M, Q3_K_M) are offered only if the installed engine reports support. Copy is not quantization.

## Evaluation, benchmarking, experiments

Support valid text perplexity; task-appropriate EM/accuracy/F1/ROUGE; JSON schema validity; human-review export; optional LLM judge never as the sole metric. Benchmark latency, TTFT where measurable, prompt/generation/total tokens per second, load time, peak RAM, CPU/GPU use, and model size. Use warmups and repetitions; report mean/median/stddev/p95 when sample size allows. Save raw outputs and metric definitions with reproducible config. Comparisons use the same prompts/settings/seed/hardware/runtime; missing or incomparable metrics are explicitly marked, never fabricated. Compare 2+ artifacts and export CSV/JSON.

## Screens and API

Build real-data responsive dark/light screens for dashboard; model library/tabs/details/lineage; local/HF/Ollama import; Ollama models; optimization studio; queue/jobs/logs/cancel/retry where valid; evaluation; benchmark; experiment comparison/charts/export; settings/diagnostics. Include accessible labels and loading/empty/error states. No fake production charts.

All APIs are versioned `/api/v1`; include health/capabilities/resources; model registry/import/delete; formats; Ollama status/models/show/pull; profiles; optimization validate/start; jobs/list/detail/cancel/logs/SSE; evaluation; benchmark; experiments/compare/export; settings. Validate DTOs and return a consistent `{code,message,details,traceId}` error envelope. Generate OpenAPI documentation.

## Windows install, privacy, and release

Provide read-only prerequisite diagnostics; first-run installer for config/data root/Python venv/packages/build/database guidance/llama.cpp configuration/shortcut; hidden daily launcher that checks config, starts only owned services, waits for health, opens browser, prevents duplicate starts, and logs to the data root; stopper that terminates only verified owned PIDs and removes stale locks; uninstall/backup guidance that retains user data unless selected. No broad process kills or secret defaults. Include source ZIP, built JAR and embedded static UI, but omit model weights and large third-party binaries. Provide first-install and daily-launch documentation.

## Acceptance and work plan

Test clean Windows 11 install, shortcut start/stop ownership, frontend→Java→Python, absent/present Ollama, local GGUF/HF shard import, unsupported architecture handling, real llama.cpp quantization, immutable source/separate output/failed-job cleanup, reproducible evaluation/benchmark, experiment comparison and CSV/JSON export, restart persistence, offline supported workflows, disk/RAM warnings, and absence of fake metrics. Use a tiny legally distributable test model or instruct the tester to obtain one; do not bundle GB-scale weights.

Implement vertical slices: P0 bootstrap/database/health/UI shell; P1 artifact registry and GGUF import; P2 llama.cpp capability/quantization; P3 Ollama; P4 HF import/conversion; P5 evaluation/benchmark; P6 experiments/comparison/export; P7 Windows packaging, hardening, tests, release. Do not start with a drag-and-drop pipeline editor. Inspect the existing repo/machine first, keep code buildable at each slice, fix failures, and document exact tested versions and every unrun acceptance item. Ask only for a genuinely blocking unsafe or ambiguous choice.

## Deliverables

Complete source repository; `LLMForge-Windows.zip`; this retained build prompt; architecture, database ERD, API, install, user, troubleshooting and test docs; safe config templates/scripts; tests/CI; and an honest release report of implemented features, exercised workflows, dependency versions, launch instructions, and remaining limitations. Do not claim full completion until all acceptance criteria are actually run.
