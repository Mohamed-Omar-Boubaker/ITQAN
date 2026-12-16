# ai-engine\app\engines\exllamav2

## Purpose

This engine runs ExLlamaV2's two-pass conversion workflow for full Hugging Face Safetensors directories. It measures quantization error, allocates per-layer bitrates, generates EXL2 weights, inspects the compiled output, and publishes it as a derived artifact. Target BPW, output-head BPW, optional calibration data, row count, and sample length are configurable. `.txt` and `.jsonl` calibration inputs are converted to Parquet inside the job workspace; `.parquet` can be used directly. If no corpus is supplied, ExLlamaV2 uses its built-in calibration corpus.

The engine requires an NVIDIA CUDA GPU and an installed isolated ExLlamaV2 CUDA runtime. Settings can download CUDA PyTorch and converter source after the user confirms. On Windows, setup also installs CUDA Toolkit 12.6 and Visual Studio 2022 C++ Build Tools through winget when those components are missing; Windows may request administrator approval. CPU-only operation is unavailable.

## How this folder fits

The engine reports the workflow unavailable unless a supported NVIDIA CUDA device and its runtime are detected. The parent module owns shared workflow contracts. This directory is not a standalone service.

## Direct contents

- `__init__.py` — empty scaffold
- `engine.py`

## Relationships and learning path

Start with the [Parent module guide](../README.md). The system and component use cases, actor boundaries, and relationship diagrams are in [../../../../docs/architecture/use-cases.md](../../../../docs/architecture/use-cases.md). The root [README](../../../../README.md) explains how the frontend, Java backend, Python engine, database, and local data root relate.
