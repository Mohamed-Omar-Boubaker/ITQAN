# LLMForge implementation and verification status

**Updated 2026-12-15.** This is the status of the current source checkout and the user's Windows 11 installation. It does not claim that all requirements in [`MASTER_BUILD_PROMPT.md`](MASTER_BUILD_PROMPT.md) have been accepted.

## Verified or directly observed

- ✅ A real Qwen3-0.6B F16 → Q4_K_M quantization job completed. The optimized output was registered as a separate artifact with a new checksum; the source remained distinct.
- ✅ Paired generation evaluation job `c470f5f0-a23b-42f7-b8cd-8856429b52e6` completed on 50 sampled questions from a prepared 500-question public MMLU set, one repetition. F16 scored 20/50 (40%); Q4_K_M scored 18/50 (36%); paired difference −4 percentage points, 95% interval −14 to +4 points. Mean latency was 1.59 s vs 0.79 s, generation speed 27.3 vs 48.8 tokens/s, model file reduction 67.9%, measured peak process RSS reduction 27%. The interval includes zero; this small public-benchmark sample is not a broad quality claim.
- ✅ The local Java/database/Python health endpoint returned `UP` on 2026-12-14.
- ✅ After rebuilding and restarting the application, direct navigation to `/jobs/c470f5f0-a23b-42f7-b8cd-8856429b52e6` returned the React shell (HTTP 200), and `/api/v1/jobs/{id}` returned the persisted `SUCCEEDED` result. The dashboard has six views and summary CSV export.
- ✅ Current-source frontend TypeScript/lint/Vitest/build checks passed (10 Vitest tests); Python Ruff/pytest passed; current-source Maven clean `verify` passed (10 JUnit tests, executable JAR). See [`docs/release-report.md`](docs/release-report.md) for the exact checks and limits.
- ✅ On 2026-12-14, clean Maven verification rebuilt 72 Java sources and passed all 10 JUnit tests. PostgreSQL 16.16 startup validated and applied Flyway migrations V3–V7. Experiments, datasets, settings preferences, format capabilities, jobs, models, and combined service health endpoints responded successfully.
- ✅ `dist-release/LLMForge-Windows.zip` was rebuilt from the verified outputs and inspected: it includes the executable JAR, current source, V7 migration, and embedded UI; no model weights were included.
- ✅ Windows shortcut startup and live health were confirmed on the user's current machine. The installer, launcher, stopper, and data configuration scripts exist. Launcher-created service markers now include timezone-independent start times; both current running processes match their recorded PID, executable, and start marker.
- ✅ Root and component README/architecture documentation was expanded in this update. This is documentation work, not proof that product features are complete.
- ✅ Added Flyway V8 to backfill terminal legacy evaluation/benchmark jobs into normalized run history. The migration SQL was run atomically against the configured local database; it inserted zero rows because the `job` table is empty. One existing benchmark-run row has no linked source job, so it was preserved and cannot be reconstructed. Flyway will record V8 on the next backend startup.
- 🟡 Added focused dataset-upload regression coverage for the 256 MiB cap, extension allowlist, path-safe filename handling, and collision-safe unique naming. The test has not run: Maven could not resolve Spring Boot parent 3.5.0 because network access was denied and the artifact is absent from the local Maven cache.

## Implemented surfaces that still need end-to-end acceptance

- 🟡 Local GGUF import and real quantization were exercised for Qwen3-0.6B; broader architecture rejection, disk/RAM edge cases, and clean-machine Windows llama.cpp installation are not accepted.
- 🟡 Paired generation evaluation and dashboard are exercised on one real run, and its saved result survived an application restart. A separate controlled rerun has not been accepted; do not rerun the expensive comparison unless requested.
- 🟡 Hugging Face preview/download is present but not live-tested. Ollama status is live (`available`, v0.40.21, zero installed models); model show/pull and absent-service behavior are unverified.
- 🟡 Python capabilities and Java API health report all three services running; full offline workflows still need a dedicated check.

## Known incomplete work

- ⬜ Clean Windows 11 install acceptance from a clean machine/profile, active-job interruption/recovery, and a full PostgreSQL restart-persistence scenario. The current launcher was restarted and all services returned healthy after migration.
- ⬜ Real Hugging Face repository download with pinned revision/files/checksum. Ollama status was live-checked (`available`, version 0.40.21) and returned zero installed models; installed-model show/pull and absent-service behavior remain unverified.
- ⬜ Real benchmark-tool execution and separate perplexity evaluation on supported local artifacts.
- 🟡 Dataset discovery/registration persists file identity, SHA-256, size, and non-empty line count; terminal analysis jobs write normalized run rows linked to source jobs. Saved experiments can link completed analysis jobs and reopen comparisons. V8 backfills terminal older analysis jobs where source job rows still exist; full workflow acceptance is still pending.
- 🟡 Failed/cancelled supported jobs can be retried as new linked jobs; Hugging Face retries use the previously confirmed commit and check its byte count before start. V5 retry migration is applied; retry behavior still needs end-to-end acceptance.
- 🟡 Java ingests engine logs into durable `job_log` rows, and history is pageable. V6 cursor migration is applied; high-volume paging and log-tail behavior still need end-to-end acceptance.
- 🟡 Model details show connected artifact lineage, and the format-capabilities endpoint reports live adapter inspection support without implying model-specific execution support.
- 🟡 Experiment comparisons have Java JSON/CSV export endpoints that validate successful evaluation/benchmark jobs; the UI downloads server-produced attachments. Export contents and browser downloads still need end-to-end acceptance.
- 🟡 Model import remains a guarded local-path workflow; no generic model-binary upload is exposed. Evaluation has a separate 256 MiB bounded JSONL/TXT upload with safe naming, streaming, and progress. Regression coverage was added but could not be run because Maven dependency resolution was blocked; model weights are never accepted by this dataset endpoint.
- ✅ Current source passed Maven `clean verify`; the executable JAR, embedded UI, and V7 migration are included in `dist-release/LLMForge-Windows.zip`.
- 🟡 Playwright end-to-end suite and GitHub Actions CI execution. CI and tag-based Windows release workflows are defined, but no hosted Actions run is recorded.

## Source completeness

The unused empty Java, TypeScript/TSX, and non-package Python scaffolds found during feature review were implemented where needed or removed after code-import/call-site review. A source recount on 2026-12-14 found **zero empty Java source files, zero empty frontend TypeScript/TSX source files, and zero empty non-package Python source files**; empty `__init__.py` files remain as intentional Python package markers. Current source builds and automated suites pass as listed below.

The remaining empty files under source control are only Python `__init__.py` package markers.


## Acceptance matrix

| Area | Current evidence | Remaining acceptance |
| --- | --- | --- |
| Windows install/shortcut/start | Current machine launcher stopped only its two recorded processes and restarted them; health UP | Clean-machine install, active-job recovery, offline use |
| Browser → Java → Python | Health UP; real quantization/evaluation jobs; saved result survived app restart | Clean-machine repeatable workflow and active-job recovery |
| GGUF import/quantization | Real Qwen3-0.6B F16 → Q4_K_M; separate output | Clean build, edge cases, custom profile, unsupported model response |
| Paired evaluation/dashboard | Real 50-question paired MMLU run; saved route loads and shows metrics | Restart recovery; more representative private/held-out evaluation if making quality claims |
| Ollama | Status/list live-checked; zero tags returned | Show/pull progress and cancellation with a user-selected model; absent-service case |
| Hugging Face | Preview/download code/UI | Real pinned download, license/disk/error/cancel behavior |
| Benchmark/perplexity | Screens and job paths exist | Run supported native tools and verify recorded statistics |
| Experiments/exports | Saved experiment CRUD with artifact roles and completed-job links; linked comparisons and server-generated CSV/JSON export. V3–V7 applied to PostgreSQL 16.16. V8 backfill SQL ran against the configured DB and found no source job rows; one unlinked benchmark record remains preserved. | Flyway recording V8 at next startup; browser acceptance of run membership, retries/log paging, normalized analysis runs, and CSV/JSON downloads |
| Security/storage | Local path guards and loopback architecture present; bounded local dataset upload added | Audit path guards and verify upload size, traversal, symlink, no-overwrite, and partial-cleanup cases; general model upload remains disabled |
| Offline workflows | Offline intended after setup | Stop network and exercise supported preinstalled workflows |
| Tests/CI/release | Previous Maven/frontend/Python suites passed as documented in the release report; current focused upload test is blocked by Maven Central network denial. CI and tag workflow are defined. | Focused upload test, Playwright, hosted GitHub Actions run, clean-machine acceptance |

## Environment and launch

The user's Windows installation has JDK 21, Java 26 available for the previous Maven run, PostgreSQL 16, Maven 3.9.11 under `.tools`, Node/npm, and a Python environment. The application reported backend, database, and AI engine UP. Use [`deployment/windows/check-environment.ps1`](deployment/windows/check-environment.ps1) to refresh prerequisites. Follow [`docs/installation/windows.md`](docs/installation/windows.md) for launch/configuration. Do not delete the user's model or evaluation data during acceptance.

## Current verification

On 2026-12-14, current source compiled 72 Java files and Maven `clean verify` passed 10 JUnit tests. Frontend typecheck/lint, 10 Vitest tests, and production build passed. Python Ruff and pytest passed (105 passed, 28 skipped). The backend restarted on PostgreSQL 16.16, validated and applied migrations V3–V7, and health returned `UP` for Java, PostgreSQL, and Python. Read-only API checks passed for experiments, datasets, settings preferences, format capabilities, jobs, and models. The rebuilt ZIP contains the executable JAR, V7 migration, and embedded UI with no model weight files. Clean-machine, browser end-to-end, hosted CI, HF/Ollama pull, benchmark/perplexity, interruption/recovery, and offline acceptance remain incomplete. See [`docs/release-report.md`](docs/release-report.md).

## Update — 2026-12-15

- Added `V8__backfill_legacy_analysis_runs.sql`. It maps existing terminal evaluation/benchmark jobs into normalized history without deleting or changing source jobs. The migration was executed in one PostgreSQL transaction against the configured local database: zero evaluation/benchmark jobs were present, so it inserted zero rows. One existing benchmark record had no source job link; it remains preserved and cannot be reconstructed. The next Java/Flyway startup records V8 in the migration history.
- Added `DatasetServiceUploadTest` for size rejection, unsupported extensions, path-like filenames, and duplicate-name handling. The focused Maven run did not start: Maven Central access was denied and the Spring Boot parent POM was not in the local Maven cache.
- Rewrote the Windows installation guide and root README quick-start with prerequisites, install, database setup, daily start/stop, optional llama.cpp, Vite development mode, data/privacy boundaries, and troubleshooting.
- Clean-machine acceptance remains unperformed because this work ran on the already-configured Windows desktop. The guide now states this plainly and gives the procedure for a separate clean profile/machine. See `docs/installation/windows.md`.
- Initialized the local Git repository for source review/push. No commit or remote was created. `.gitignore` excludes local secrets, generated release bundles, build outputs, virtual environments, and model weights.
