# Master prompt acceptance matrix

**Status checked 2026-12-15.** This matrix separates implemented code from evidence. `Verified` means a specific check or workflow was actually observed; it does not grant acceptance to adjacent untested cases.

| Master requirement | Status | Evidence and remaining work |
| --- | --- | --- |
| Windows 11 install and prerequisite diagnostics | Partial | Shortcut/install launched on the user's current machine. A clean Windows profile/machine install is not verified. |
| Daily shortcut start, health wait, browser open | Partial | Current-machine start and health were confirmed. The updated stopper verified PID, executable path, and process start time, stopped only its two recorded app processes, and the launcher restarted them. Duplicate-start and clean-machine behavior remain unverified. |
| PostgreSQL persistence and restart recovery | Partial | Saved evaluation job `c470f5f0-a23b-42f7-b8cd-8856429b52e6` remained `SUCCEEDED` after the owned-service restart. Active-job recovery and clean-machine database behavior remain unverified. |
| React → Java → Python chain | Verified for one workflow | Real quantization/evaluation jobs completed and service health is UP. Clean-source rebuild and broad job classes remain unverified. |
| Local GGUF registration and metadata | Partial | Qwen3-0.6B GGUF was registered and used. Sharded, truncated, checksum mismatch, unsafe path, and unsupported-architecture cases need deliberate checks. |
| Hugging Face shard inspection | Not accepted | Preview/download code exists; no real live download and multi-shard registration acceptance recorded. |
| HF download preview, confirmation, pinning, cancellation, checksum | Not accepted end-to-end | UI/API path exists. Exercise exact selected files/revision, license/gating, disk preflight, cancellation, failure cleanup, and final registration against a real repository. |
| Ollama available / unavailable behavior | Partial | Current service is 0.40.21. `show` succeeded for the already-installed `qwen3:0.6b`, including real parameter/quantization metadata and its verified GGUF source. Benchmark also completed. Pull progress/cancel and absent-service behavior remain unaccepted; no additional model was pulled. |
| GGUF quantization, immutability, lineage | Verified for one artifact | User completed Qwen3-0.6B F16 → Q4_K_M; a distinct output/checksum was registered and original retained. Custom profile and broader error/cleanup cases remain. |
| Unsupported operation/architecture rejection | Not accepted end-to-end | Capability resolution is implemented; verify an unsupported architecture/tool on Windows and ensure no operation is offered or executed. |
| Paired generation evaluation | Verified for one run | Job `c470f5f0-a23b-42f7-b8cd-8856429b52e6`: 50 sampled public MMLU examples, one repetition. F16 20/50; Q4_K_M 18/50; paired difference −4 pp, 95% interval −14 to +4 pp. Interval includes zero. |
| Evaluation dashboard, direct saved route | Verified for one saved job | Direct route rendered the saved evaluation, six views, measured quality/performance/memory/size, and CSV action. Restart persistence of that route remains untested. |
| Statistical/reproducible quality claim | Limited | Run stores paired samples/configuration and bootstrap interval; sample is small, public, one repetition. Do not generalize its quality result. Repeat on a held-out workload before making broad claims. |
| Perplexity | Limited run verified | `llama-perplexity` completed for registered Qwen3-0.6B Q4_K_M, one chunk, context 128, using a 32-question MMLU-derived text sample. PPL 3.9723 ± 1.29066. This is a wiring/metric-path run on an instruction-tuned model and public task prompts, not a scientific quality claim. |
| Benchmark measurements | Verified for one Ollama workload | Ollama Qwen3-0.6B completed one warm-up plus two measured repetitions (16 generated tokens, fixed prompt/seed). Returned prompt/generation throughput and load time; TTFT, Ollama RSS, and GPU utilization were correctly unavailable. A llama-bench GGUF run remains outstanding. |
| Experiments and comparison | Existing CRUD exercised; latest export work unverified | Saved experiment CRUD persists names, notes, ready artifact membership, and baseline/candidate/reference roles. Earlier Maven/live PostgreSQL checks covered CRUD, not the newly added compare/export endpoints. The current UI has not had dedicated acceptance. |
| Dataset discovery and normalized run persistence | Implemented in source; not yet database-accepted | `.jsonl`/`.txt` discovery and safe path registration record file fingerprints; new terminal evaluation/benchmark jobs create normalized rows; experiments retain links to completed jobs. V3–V6 migrations and current lifecycle changes are pending; existing jobs are not backfilled. |
| Upload/large-file safety | Dataset upload implemented in source; not yet accepted | JSONL/TXT datasets stream to the local data root with a 256 MiB bound, safe filename, no-overwrite behavior, and upload progress. Verify boundary sizes, path/symlink safety, duplicate names, disconnect cleanup, and malformed content. Browser model-weight upload remains disabled. |
| Local data root, no weight proxy, no fake metrics | Partial | Architecture and current dashboard follow metadata/path and measured-value rules. Audit cleanup/edge paths and ensure all screens follow the same rule. |
| Offline supported workflows | Not accepted | Not run with network disabled after package/tool/model setup. |
| Source package/release ZIP | Previous source snapshot packaged; current feature pass not yet packaged | The existing ZIP predates retry/log/history/lineage/format/export changes. Rebuild and inspect after current verification; clean-machine install remains unaccepted. |
| Clean source build | Previous source snapshot verified; current feature pass unverified | The prior Maven run compiled 95 Java files and built the executable JAR. The ONNX engine source was syntax-compiled on 2026-12-15; no current full frontend/backend/Python test suite was run. |
| Automated tests and CI | Previous local checks passed; current feature pass unverified; hosted CI unverified | Frontend typecheck/lint/10 tests/build, Python Ruff/pytest, and Maven `verify` (10 tests) passed before recent feature changes. CI and tag-based release workflow exist but have no hosted-run evidence. |

## Source integrity finding

The source review implemented the required format, log-persistence, lineage, and comparison-export files, and removed verified-unused empty scaffolds. The latest recount found zero empty Java, TypeScript/TSX, or non-package Python source files. Current feature correctness remains unverified until a clean build and the acceptance paths in this table are run. Do not infer source completeness from an old JAR.

## Current measured comparison (scope-limited)

| Measurement | F16 | Q4_K_M |
| --- | ---: | ---: |
| MMLU choice accuracy | 40% (20/50) | 36% (18/50) |
| Mean latency | 1.59 s | 0.79 s |
| Generation throughput | 27.3 tok/s | 48.8 tok/s |
| Model file | 1.41 GB | 0.45 GB |
| Peak process RSS | 2.02 GB | 1.48 GB |

File reduction: 67.9%. Peak measured RSS reduction: 27%. Paired quality difference: −4 percentage points with a 95% interval from −14 to +4. Sample is 50/500 public MMLU questions, one repetition; the interval includes zero.
