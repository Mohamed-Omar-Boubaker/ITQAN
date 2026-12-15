# Paired generation evaluation

LLMForge runs real generations through the configured local `llama-server`. The browser talks only to Spring Boot; Java submits registered artifact IDs and data-root-relative paths to the loopback-only Python engine. Models are loaded one at a time to limit peak memory. Every artifact is identified by its SHA-256 in the result.

## Prepare a dataset

Place a UTF-8 JSONL file under `<LLMFORGE_DATA_DIR>\datasets`. Each non-empty line is one example:

For a wiring smoke test, copy the included sample file into the configured data root and use `datasets/sample-generation-eval.jsonl` in the UI:

```powershell
New-Item -ItemType Directory -Force "$env:LLMFORGE_DATA_DIR\datasets" | Out-Null
Copy-Item .\docs\testing\sample-generation-eval.jsonl "$env:LLMFORGE_DATA_DIR\datasets\sample-generation-eval.jsonl"
```

If `LLMFORGE_DATA_DIR` is not set in your terminal, use the exact data directory shown in LLMForge Settings in place of `$env:LLMFORGE_DATA_DIR`.

```json
{"id":"case-001","prompt":"Return only the capital city of France.","task_type":"exact_match","reference":"Paris"}
{"id":"case-002","prompt":"Return JSON with an `ok` boolean set to true.","task_type":"json_valid","required_keys":["ok"]}
{"id":"case-003","prompt":"Explain your answer to the question in one sentence.","task_type":"human_review"}
```

Supported task types:

- `exact_match`: normalized exact string match (case and punctuation insensitive); reports a bounded accuracy score.
- `choice_accuracy`: multiple-choice accuracy for references A/B/C/D. It uses the final explicit `Answer`, `Final answer`, or `Option` marker when present; otherwise it reads an A-D letter at the start of the response. Explanatory text after the answer does not turn a correct choice into a wrong one.
- `token_f1`: unigram overlap F1 against a string reference. It is lexical, not semantic.
- `json_valid`: output parses as a JSON object and contains each `required_keys` entry; reports a bounded success rate.
- `human_review`: no automatic quality score. Opt into sample saving to export prompts, references, and generations for review.

Use a task-specific, representative held-out dataset. The included `sample-generation-eval.jsonl` is only a wiring smoke test; its prompts are not evidence of model quality. Do not use examples that were in training or tuning data when making quality claims. Keep prompt formatting, decoding settings, context, hardware, dataset checksum, and sample IDs fixed between baseline and quantized candidates.

### Prepare a broad benchmark comparison on Windows

From the project root, run:

```powershell
py .\scripts\prepare-mmlu-evaluation.py --examples 500 --seed 42
```

The script downloads the official MMLU archive, selects a deterministic sample balanced across its available test subjects, and writes `datasets/mmlu-test-500.jsonl` under the configured LLMForge data directory. It tags answers as `choice_accuracy` so model replies such as `D` followed by an explanation are scored by the selected letter rather than by comparing the whole response to `D`. For a dataset you already downloaded before this scoring fix, convert it without another download:

```powershell
py .\scripts\prepare-mmlu-evaluation.py --retag-existing datasets/mmlu-test-500.jsonl
```

This writes `datasets/mmlu-test-500-choice.jsonl`. In the UI, choose that file and set Maximum examples to `50` for the same 50 questions / 100 generations against two models. MMLU is a public benchmark; published benchmark questions may appear in model training data, so report this as a paired quantization comparison and do not call it contamination-free. Use a task-specific, private held-out set instead when measuring your own workload.

## Run a scientific comparison

1. Configure a compatible llama.cpp build containing `llama-quantize.exe` and `llama-server.exe`, then set its directory in Settings or `LLMFORGE_LLAMA_CPP_DIR`.
2. Import the original GGUF and quantize it from Optimization Studio. Use the desired supported quantization type and custom typed options. Validate the plan, review disk estimates and effective arguments, and start the job. Quantization creates a separate output; it does not modify the source.
3. In Scientific evaluation, select the original as baseline and the quantized artifact as candidate. Select the JSONL file and set the context, generation limit, repetitions, seed, decoding settings, and CPU thread count.
4. Validate the plan. LLMForge checks model compatibility, dataset schema, the installed server tool, checksums, and the total generation count before enabling Run.
5. Follow the job dashboard. Each completed model/sample/repetition updates the task-score and latency charts; the final job record includes per-model results, paired candidate-minus-baseline deltas, confidence intervals, model and dataset hashes, settings, tool version, and hardware metadata.
6. For human review, explicitly select sample saving and download the JSONL from the completed job. Saved generations can contain private data. The app does not write them unless opted in.

Results include per-sample-group mean, median, standard deviation, p95, range, and a deterministic 95% nonparametric percentile-bootstrap interval. Repetitions are grouped within sample for the score interval; candidate deltas are paired by sample and repetition. This quantifies uncertainty on the selected dataset, not generalization to all prompts. Latency, time-to-first-token, prompt/generation tokens per second, and peak process-tree RSS are reported only when available from actual runtime measurements. GPU utilization is currently marked unavailable. No missing metric is filled with a fabricated value.

`max_examples` uses deterministic reservoir sampling when capped. A job is limited to 2,000 input samples and 5,000 total generations across all selected models. Increase repetitions/sample size only when the total remains under that bound. Large context lengths and models can need substantial RAM; verify the preflight and close other applications before a full model run.

## Full-model test checklist

- Verify the original and candidate are registered GGUF artifacts with checksums.
- Use a representative model that fits available memory and enough free disk for the intermediate and output files.
- Quantize with a custom profile and confirm the output has a new artifact ID, parent lineage, a valid GGUF inspection, and a checksum different from the original.
- Compare the original and quantized artifacts with a held-out task dataset; verify dashboard sample count and that no samples are duplicated.
- Re-open the completed job after restarting LLMForge and confirm the summary remains available.
- Repeat with sample saving off and on; verify download is absent when off and produces a JSONL export when on.

The full-model quantization and generation run must be performed on a machine with the actual model, compatible llama.cpp executables, and sufficient resources. Automated tests validate dataset parsing, metric definitions, interval calculations, API contracts, UI build, and job rendering; they do not substitute for that hardware-dependent acceptance run.
