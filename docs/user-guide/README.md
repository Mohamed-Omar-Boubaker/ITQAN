# LLMForge user guide

## Add a local model

Place a supported model file or Hugging Face-style model folder somewhere under the configured data root. Open **Import model**, enter its relative path (for example, `models\my-model.gguf`), and select **Inspect and register**. The AI engine reads metadata and validates available shards; it does not load the full model into browser memory. Incomplete or invalid files are rejected.

Open the model from **Model library** to review its format, architecture, checksum, and files. The optimization studio offers operations only when the installed engine reports them as compatible.

## Optimize a GGUF model

Select a registered model in **Optimization studio**, choose an available operation, and configure only the parameters reported by the local engine. Review the estimate and read-only execution plan, then select **Start optimization job**. The job page shows live status, progress, logs, and cancellation when available. A successful output is registered as a separate optimized artifact with a link to its source.

The Profiles area saves settings for the current engine and operation. Loading a profile for a different operation is prevented. Profiles can be duplicated, deleted, exported to a small JSON file, and imported on another LLMForge install. Imported settings still go through the installed engine's preflight. **Reset operation values** clears the current form back to engine defaults.

## Quantize Safetensors with GPTQ or AWQ

In **Settings → Optional quantization tools**, select **Install CPU quantization tools** and confirm the download. ITQAN installs CPU-only PyTorch and GPTQModel into its own virtual environment under the local data folder; it does not download a model. Once ready, the Optimization studio can run GPTQ or AWQ against a complete local Hugging Face Safetensors directory (weights, `config.json`, and tokenizer files). Select a local `.txt`, `.json`, or `.jsonl` calibration corpus under the ITQAN data folder, then choose bits, group size, and bounded sample/context settings. These CPU jobs can be slow and require substantial RAM and disk space; review the estimate before starting. The original model remains intact and the validated quantized folder is registered as a separate artifact. EXL2 is also implemented as an NVIDIA CUDA job. On a compatible GPU PC, confirm **Install EXL2 tools** in Settings; ITQAN prepares an isolated CUDA PyTorch/ExLlamaV2 environment and installs missing CUDA Toolkit 12.6 and Visual Studio 2022 C++ Build Tools through winget. Windows may request administrator approval. EXL2 accepts `.txt`, `.jsonl`, or `.parquet` calibration data, or uses the built-in corpus if none is selected. CPU-only computers cannot run EXL2.

## Ollama

The Ollama page checks the configured endpoint, lists installed models and shows metadata from the official API. On Windows, the desktop launcher starts an installed local Ollama service automatically. If Ollama is missing, the page links to the official installer. Pulling a model requires internet and creates a cancellable job. LLMForge does not delete models from Ollama. Ollama’s model store is not treated as a guaranteed GGUF export; use a local GGUF or a supported Hugging Face source for optimization.

## Hugging Face downloads

On **Import model**, choose **Hugging Face**, enter `owner/repository` and a branch/revision, then preview. Review the resolved commit, files, license warnings, exact size, and free disk. Tick the confirmation only if you approve that exact download. A job is created and can be cancelled from its job page. Gated repositories require an accepted license and a token configured locally. LLMForge does not fetch model weights during preview.

## Evaluation and benchmark

Evaluation supports paired generated-answer tasks and perplexity on compatible GGUF models. Choose **Choose dataset from this computer** to safely save a JSONL task file or plain-text corpus locally (up to 256 MiB), or place it under the data root's `datasets/` folder for automatic discovery. Files elsewhere under the data root can be registered with their relative path. LLMForge records size and SHA-256 and keeps file bytes local. Validate the plan before starting generation; Python preflight checks each JSONL row and runtime requirements. Perplexity requires `llama-perplexity` and is not a generated-answer quality score.

Benchmark can run llama.cpp `llama-bench` against a registered GGUF or use the configured Ollama API with an installed model tag. Choose a fixed workload and repetitions. The job result contains measured metrics, raw results, and a configuration fingerprint; metrics the selected runtime cannot report are marked unavailable.

On the **Experiments** page, enter a name and optional notes, select ready model artifacts with baseline/candidate/reference roles, and link completed evaluation/benchmark jobs. Save to keep the group and run links in PostgreSQL. Use **Compare linked runs** to reopen those exact results, or select jobs separately. Editing replaces the association lists; deleting a group never deletes model files or job history. Exports preserve the metrics each run actually reported. Results with different fingerprints, settings, hardware, or runtime may not be comparable.

## Settings and limits

Settings provides service/hardware diagnostics and editable workflow defaults for evaluation and benchmark forms. These allowlisted, non-secret defaults are stored in PostgreSQL and cached in the browser. Machine endpoints and paths are configured in `deployment/windows/config.env`; restart LLMForge after changing them. The model library, local/HF import, optimization, jobs, Ollama, evaluation, benchmark submission, and completed-run export screens use local API data. Unsupported architectures and engine paths are reported instead of simulated.

Full clean-machine Windows/PostgreSQL acceptance, browser end-to-end checks for experiment/run links, and live Ollama/Hugging Face/benchmark tool checks remain outstanding. Dataset upload is a separate bounded JSONL/TXT upload (maximum 256 MiB); model binaries are imported from local paths. New terminal analysis jobs create normalized run records, and Flyway V8 backfills older terminal evaluation/benchmark jobs on startup. See the [acceptance matrix](../testing/acceptance-matrix.md) for current release evidence.
