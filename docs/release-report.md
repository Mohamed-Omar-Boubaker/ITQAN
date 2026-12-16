# LLMForge release and verification report — 2026-12-14

## Current status

This checkout is **not a fully accepted release**. The current-source backend was rebuilt and restarted on the user's Windows installation. Java, PostgreSQL 16.16, and Python engine report `UP`; startup applied Flyway migrations V3–V7. Read-only API requests for experiments, datasets, settings preferences, format capabilities, jobs, and models succeeded. The Windows ZIP contains the executable backend JAR and refreshed dashboard assets. This is a development source package, not clean-machine acceptance.

The paired Qwen3-0.6B F16 vs Q4_K_M MMLU job completed on 50 sampled questions, one repetition. See the [acceptance matrix](testing/acceptance-matrix.md) for measured results and limits. The confidence interval includes zero; this is not a general quality claim.

The current feature pass added dataset/run/settings/experiment/profile workflows, bounded dataset upload, retry lineage, Java-persisted job logs, full-history paging, format capability reporting, artifact lineage display, and server-side comparison/CSV/JSON export. Current builds and automated suites passed. A source recount found zero empty Java, TypeScript/TSX, or non-package Python source files.

## Package

- Current source archive: `dist-release/LLMForge-Windows.zip` (about 58.1 MiB; rebuilt 2026-12-14). Inspection confirmed the executable backend JAR matches the verified build, current source and V7 are included, the refreshed UI is embedded, and no model weight files are present.
- Excludes model weights, local runtime data, node_modules, Python virtual environments, Maven cache, local secrets, and third-party native runtime binaries.
- The release ZIP was assembled from the verified frontend and backend outputs. It is not a signed installer and has not been certified on a clean machine.

## Implemented workflow surface

- System health, component/capability reporting, model registry, model detail/lineage, and local-path import/inspection.
- Optimization validation and asynchronous execution through Python; durable Java job state, progress polling/SSE, logs, cancellation, and output artifact registration.
- Ollama status, installed models, detail inspection, and pull jobs through official API routes.
- Hugging Face repository preview with revision/commit, selected files, license, exact bytes and disk preflight; explicit download confirmation; asynchronous download; checksum validation; artifact registration.
- Optimization profiles, dashboard, model library, import, optimization studio, jobs, Ollama, diagnostics, perplexity evaluation, llama.cpp/Ollama benchmark, and completed-run comparison/export screens.
- Paged durable job history, Java-persisted engine log entries, explicit retries for eligible failed/cancelled operations with retry lineage, and a model artifact lineage view that preserves one-parent/many-child provenance.
- Live format inspection catalog plus backend comparison/export endpoints that accept only completed evaluation/benchmark jobs; CSV export is long-form and records only measured fields.
- Paired generation evaluation with task-specific exact match, token F1, JSON validity, human-review sample export, same-seed baseline/candidate comparison, paired deltas, deterministic bootstrap intervals, 95th percentile summaries, checksums and hardware/tool metadata. The job screen graphs real per-sample score and latency events as they arrive; saved JSONL samples have a local job download route restricted to the job's expected output path.
- A Windows helper prepares a deterministic, subject-balanced MMLU test subset as LLMForge JSONL and records source/seed/hash metadata. Its archive parser was smoke-checked with a synthetic fixture. The completed paired job used a prepared local 500-question public MMLU set and sampled 50 questions; do not reuse that fact as evidence that every first-time archive-download path passed.
- Windows prerequisite checker, automated PostgreSQL app-database setup, data-root configuration, installer, app-style desktop shortcut, launch/stop scripts, official llama.cpp Windows CPU auto-installer, uninstall, and source release packaging.

## Checks run in this workspace

- Frontend: Node.js 24.15.0; React 19.3.1; Vite 8.4.2; TypeScript 6.0.3; Vitest 5.1.2. Typecheck, lint, 10 Vitest tests, and production build passed. Vite reports one page chunk above its default 500 kB threshold (599.71 kB minified, 200.36 kB gzip).
- Backend: Spring Boot 3.5.0, Maven 3.9.11, Java 21.0.13 runtime with Java 21 bytecode target. Current-source clean `mvn clean verify` passed: 10 JUnit tests, zero failures/errors; 72 Java source files compiled and an executable JAR was built. Spring integration tests use an ephemeral H2 schema generated from JPA entities and cover experiment create/read/update/delete with artifact roles.
- The current backend restarted on PostgreSQL, validated and applied V3–V7, and returned health `UP`. Read-only checks of experiments, datasets, settings preferences, format capabilities, jobs, and models returned successfully. This does not establish browser end-to-end or clean-machine installation.
- AI engine: Python 3.14.4, pinned FastAPI 0.166.0 / Uvicorn 0.56.0 / Pydantic 2.14.4 / psutil 7.2.2 / huggingface_hub 2.6.0. Ruff and pytest passed (105 passed, 28 skipped), including generation JSONL, score definitions, and bootstrap summary checks. Tests requiring optional external tools/platform behavior are skipped when unavailable.
- The default release script's first `npm ci` attempt was blocked by access denied in the existing user npm cache. Dependencies were restored from the lockfile into a project-local cache; frontend checks/build and Maven clean verification passed. Verified outputs were embedded and packaged with the release script's build step skipped. The ZIP was inspected for its executable JAR, UI, V7 migration, and absence of model weights.
- The default release script's `npm ci` step was blocked by access denied in the existing user npm cache. Frontend checks/build and Maven clean verification were run separately; their verified outputs were embedded and packaged with the release script's build step skipped. The ZIP was inspected for its executable JAR, UI, V7 migration, and absence of model weights.
- All PowerShell deployment and release scripts parsed without syntax errors. The user ran the Windows installer/shortcut and confirmed the live dashboard reports Java backend, PostgreSQL and AI engine UP. The installer now automates database/user setup after a secure one-time administrator-password prompt.
- The user installed llama.cpp b13171 and completed Qwen3-0.6B F16 → Q4_K_M quantization successfully. The output was validated and registered as a separate optimized artifact with its own checksum; the original artifact remains separately registered. A paired MMLU generation evaluation and dashboard are now complete for one 50-question, one-repetition run.
- Release archive contents were inspected: prompt and source are present; no model weights, `node_modules`, or runtime-data folder were found.

## Not tested or incomplete

- The user's machine has JDK 21 and PostgreSQL 16. The launcher restarted both services after the build; PostgreSQL reached schema version 7 and health returned `UP`. The launcher now records timezone-independent file-time markers, and the stop script compares legacy UTC markers without reparsing them. Both live service identities match their markers. Clean-machine install and active-job interruption/recovery remain untested.
- The local Ollama service returned available at `127.0.0.1:11434`, version 0.40.21, with zero installed models. No model was pulled; live `show`/`pull`, cancellation, and absent-service behavior remain unverified. A paired generation evaluation/dashboard is complete for one 50-question, one-repetition public MMLU run; it remains a limited sample. Use [the paired evaluation guide](testing/generation-evaluation.md); the included 3-example file is only a wiring smoke test.
- The custom quantization plus scientific evaluation/dashboard acceptance remains outstanding for a larger target model. This current Qwen3-0.6B job proves a complete small-model quantization path, not the larger-model run.
- Dataset discovery/registration, normalized analysis-run writes on terminal jobs, experiment-to-job membership/read paths, durable safe workflow defaults, profile JSON import/export, retries, durable log ingestion, history paging, format/lineage endpoints, and server-side comparison export are in the current source and archive. V3–V7 applied successfully to PostgreSQL 16.16. V8 now backfills terminal legacy analysis jobs where source job rows remain; the configured database currently has no job rows and one unlinked benchmark-run record.
- Browser model-weight upload is not implemented; model import uses a path under the configured data root. Evaluation JSONL/TXT data has a separate bounded multipart upload capped at 256 MiB; it is not a chunked model-upload path.
- Clean Windows 11 install, offline acceptance, Playwright E2E, and hosted GitHub Actions CI have not been run. Current-machine install/shortcut start and health were confirmed.
- The paired dashboard has been driven by the completed Qwen3-0.6B MMLU evaluation and reopened through a direct saved-job route after backend restart.
- These gaps mean the master prompt’s full acceptance criteria are not met; do not describe this build as complete or production accepted.

## Launch after prerequisites

Follow [the Windows installation guide](installation/windows.md), configure PostgreSQL and `deployment/windows/config.env`, install/configure optional llama.cpp and Ollama as needed, then use `deployment/windows/start-llmforge.bat`. See the [acceptance matrix](testing/acceptance-matrix.md) for current status and remaining acceptance work.

## Update — 2026-12-15

Flyway V8 adds a one-time backfill from terminal `EVALUATE`/`BENCHMARK` jobs to the normalized run tables. The SQL was executed atomically against the configured local database and inserted zero rows because the job table was empty. One prior benchmark-run row had a null source-job link; it was left intact. On the next backend startup, Flyway records V8; the statements are conflict-safe if rerun.

The dataset upload service already enforces JSONL/TXT-only uploads, a streaming 256 MiB cap, sanitized unique filenames, and data-root checks. Focused regression tests were added, but the test command could not resolve Spring Boot parent POM 3.5.0 because Maven Central network access was denied. The separate clean-machine Windows install remains outstanding; the full install/start/stop procedure is documented in [`installation/windows.md`](installation/windows.md).

The root README now has a quick Windows install/run section and a Vite development-mode recipe. The local Git repository was initialized; no commit or remote was made. Ignore rules keep machine-specific config, model files, build outputs, virtual environments, and release archives out of a GitHub source push.

## Update — 2026-12-15 (automatic tools and live workflows)

- First-launch tool preparation now downloads/configures llama.cpp CPU binaries and the matching b13171 source converter, installs ONNX + ONNX Runtime CPU packages, and keeps converter PyTorch/protobuf dependencies in a separate local virtual environment. This avoids dependency conflicts with the AI service and ONNX packages.
- Setup completed on the current Windows machine. The converter CLI starts, ONNX 1.23.2 and ONNX Runtime 1.32.0 import successfully, and the live capability API reports llama.cpp, HF converter, and ONNX Runtime ready. The updated app was restarted; AI, Java, Vite, and Ollama all returned healthy.
- Ran an Ollama Qwen3-0.6B benchmark: one warm-up and two measured repetitions completed successfully; the API returned measured throughput/load-time fields and explicit unavailable fields.
- Ollama `show` succeeded for the already-installed `qwen3:0.6b`, returning parameter size, Q4_K_M metadata, template presence, and the verified source GGUF path. No model was pulled or deleted.
- Ran llama-perplexity on the registered Ollama-origin Qwen3-0.6B Q4_K_M GGUF using one 128-token context chunk from a small text file derived from the existing public MMLU sample. The job succeeded with PPL 3.9723 ± 1.29066. This only confirms the execution path; the model is instruction-tuned and the corpus is a tiny public-task sample, so do not use this number for a quality comparison.
- ONNX dynamic quantization is implemented for single-file graphs without external weight data, but no real ONNX artifact was available for an execution run. GPTQ/AWQ have CPU execution workflows and a consent-driven isolated runtime installer; they still need acceptance with a real Safetensors model/calibration corpus. EXL2 now has an implemented ExLlamaV2 CUDA conversion workflow and a consent-driven setup path, but needs acceptance on a compatible NVIDIA system; it is unavailable on CPU-only machines. Real Hugging Face download/conversion, llama-bench, Ollama pull/show cancellation, offline use, clean-machine install, and hosted CI still need acceptance.
