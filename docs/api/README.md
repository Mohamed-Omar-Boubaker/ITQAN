# API reference

The Spring Boot API is available at `http://127.0.0.1:8080/api/v1`. The browser talks only to this service. Spring proxies internal AI operations to FastAPI on loopback; do not call the AI engine from browser code. OpenAPI and Swagger UI are provided by springdoc at `/v3/api-docs` and `/swagger-ui/index.html` when the backend is running.

Errors use the shared envelope:

```json
{"code":"VALIDATION_FAILED","message":"Request could not be accepted.","details":{},"traceId":"..."}
```

## Implemented routes

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/system/health` | Java, database, and AI-engine health states |
| GET | `/system/capabilities` | Combined engine/tool capabilities |
| GET | `/settings/preferences` | Read safe evaluation/benchmark workflow defaults |
| PUT | `/settings/preferences` | Validate and save those defaults (no secrets or endpoints accepted) |
| GET | `/engines/capabilities` | Optimization engines and operations |
| GET | `/formats/capabilities` | Format/operation capability information |
| GET | `/models` | Registered model summaries |
| GET | `/models/{id}` | Metadata, source, lineage, and files |
| GET | `/models/{id}/lineage` | Connected parent/derived artifact family |
| GET | `/models/{id}/compatibility` | Operations reported compatible by the engine |
| POST | `/models/import` | Inspect and register a path under the configured data root |
| POST | `/models/import-ollama` | Copy and inspect a verified local Ollama GGUF into ITQAN storage |
| POST | `/huggingface/preview` | Preview repository files, revision, bytes, license, and disk fit |
| POST | `/huggingface/download` | Start a confirmed HF download job (202) |
| GET | `/ollama/status` | Configured Ollama connection state |
| GET | `/ollama/models` | Installed Ollama model tags |
| POST | `/ollama/show` | Inspect an installed Ollama tag |
| POST | `/ollama/preview` | Read-only description and tag/size details from the public Ollama Library |
| POST | `/ollama/pull` | Start a pull job after explicit confirmation (`confirmed: true`, 202) |
| GET/POST | `/optimization-profiles` | List and create profiles |
| POST | `/optimization-profiles/{id}/duplicate` | Duplicate a profile |
| POST | `/optimizations/validate` | Validate a proposed operation and show its execution plan |
| POST | `/jobs/optimizations` | Start an optimization job (202) |
| POST | `/evaluations/perplexity` | Start llama.cpp perplexity evaluation (202) |
| GET | `/evaluations/datasets` | Discover `.jsonl`/`.txt` files under `LLMFORGE_DATA_DIR/datasets`, register fingerprints, and list managed datasets |
| POST | `/evaluations/datasets` | Register a supported existing path relative to `LLMFORGE_DATA_DIR` |
| POST | `/evaluations/datasets/upload` | Stream a bounded JSONL/TXT dataset into the local data root (maximum 256 MiB) |
| POST | `/evaluations/generation/validate` | Preflight paired task evaluation, data, model set, and runtime |
| POST | `/evaluations/generation` | Start paired generated-answer evaluation (202) |
| POST | `/benchmarks` | Start llama.cpp or Ollama benchmark (202) |
| GET | `/jobs` | Recent durable jobs and results |
| GET | `/jobs/history?page=0&size=50` | Page through the full durable job history (size is capped at 100) |
| GET | `/jobs/{id}` | Job status, progress, result, and errors |
| POST | `/jobs/{id}/cancel` | Request safe cancellation |
| POST | `/jobs/{id}/retry` | Create a new attempt from a failed/cancelled job's saved settings (202) |
| GET | `/jobs/{id}/logs` | Paginated Java-persisted job logs (`after`, `limit`); synchronizes new entries from Python when available |
| GET | `/jobs/events` | Server-sent job updates |
| GET | `/experiments` | List saved experiment metadata and artifact roles |
| GET | `/experiments/{id}` | Read one saved experiment |
| GET | `/experiments/{id}/jobs` | Read linked jobs, including jobs older than the recent-jobs list |
| POST | `/experiments` | Create a named experiment with notes and artifact roles |
| PUT | `/experiments/{id}` | Update experiment metadata and replace its membership set |
| DELETE | `/experiments/{id}` | Delete experiment metadata and membership links only |
| POST | `/experiments/compare` | Return selected successful evaluation/benchmark summaries as structured JSON |
| POST | `/experiments/compare/export` | Stream a server-generated CSV or JSON file for selected jobs |

### Saved experiments

Experiment writes accept `name`, optional `notes`, an `artifacts` array of `{artifactId, role}`, and optional `jobIds`. Roles are `BASELINE`, `CANDIDATE`, or `REFERENCE`; each artifact may appear once and must be registered and ready. Job links may include only terminal evaluation/benchmark jobs. `PUT` replaces both membership sets. Deletion cascades only to `experiment_artifact` and `experiment_job` links; artifact records/files and job results are retained. The experiment UI can select and reopen its linked successful jobs, and the dedicated linked-jobs route retrieves older runs beyond the recent-jobs listing.

Comparison accepts two to one hundred distinct successful evaluation or benchmark job IDs. It retains each run's metric structure, config fingerprint, and model metadata; matching key names do not imply that values are scientifically comparable. The export route accepts `{"jobIds":["...","..."],"format":"CSV"}` or `format: "JSON"`, validates that every job is eligible, and returns a downloadable attachment. CSV is long-form (`job_id`, `job_type`, completion time, fingerprint, model, metric path, and value); JSON retains structured configs and result summaries.

JSON DTOs use camelCase at the Java boundary; the Java client translates internal payloads to the Python engine’s snake_case contract. Job starts return `202 Accepted`; the response contains the durable job ID. Poll the job or subscribe to SSE for state changes. Results are recorded with the job and are available through `GET /jobs/{id}`.

Ollama pulls are gated by a read-only `/ollama/preview` of the official library entry and require `confirmed: true` on the pull request. The preview shows its description, available tags, and published size estimates; it does not download model files. Retry is available for optimization, perplexity/generation evaluation, benchmark, Ollama pull, and Hugging Face download jobs when their saved request is sufficient. It accepts no new user-supplied command or path. A retry is a distinct job, and `retryOfJobId` points to the original. Hugging Face retries first re-preview the selected repository files and require the byte count to match the original confirmation; if the size changed, the user must review a new preview in the import flow.

### Hugging Face request shapes

`POST /huggingface/preview` accepts `{"repoId":"owner/model","revision":"main"}`. The response reports the resolved commit SHA, exact selected files and total bytes, license/gated warnings, free disk, and whether the configured data drive has the safety margin. Preview does not download files.

`POST /huggingface/download` accepts the same repo/revision plus `confirmedTotalBytes` equal to the preview byte count. Optional `destinationName` must be a safe folder name. Downloads are pinned to the preview-resolved commit at the engine and downloaded model files are checksum-verified before registry insertion.

### Analysis request shapes

`POST /evaluations/perplexity` accepts an `artifactId` and `config` with a `dataset_path` relative to the data root, `context_length`, optional `max_chunks`, and optional `threads`. It requires a valid GGUF and configured `llama-perplexity` tool. Perplexity is not an answer-quality score and is meaningful only for compatible base-style text models.

`POST /benchmarks` accepts `runtime` (`llamacpp` or `ollama`), optional `artifactId` for llama.cpp, and runtime-specific `config`. llama.cpp supports prompt/generation tokens, repetition count, and threads. Ollama supports an installed model tag, fixed prompt, context, seed, warmups, and repetitions. Metrics not reported by the selected runtime remain explicitly unavailable.

## Dataset behavior and remaining routes

Dataset discovery is local-file based: `.jsonl` and `.txt` files directly inside the configured `datasets/` folder are found automatically. `POST /evaluations/datasets` can register another existing in-root file using a relative path; `POST /evaluations/datasets/upload` safely streams a user-selected JSONL/TXT file into that local folder with a 256 MiB bound and no-overwrite naming. Responses include the data-root-relative path, SHA-256, byte size, and non-empty line count. Dataset bytes terminate in Java's local file store and are never forwarded to Python as request bodies; Python reads the validated relative path. Python preflight validates JSONL task schema and runtime compatibility before a run.

The API does not expose chunked browser upload or separate normalized evaluation/benchmark run list endpoints. Durable results are available through the job API; comparison and server-side CSV/JSON export accept those durable job IDs.
