# External dependencies (and exactly what was tested)

| Dependency | Needed for | Tested version | Notes |
|---|---|---|---|
| llama.cpp release binaries (`llama-quantize`, `llama-cli`, `llama-server`, plus any available benchmark tools) | quantize, inference/evaluation, benchmark, perplexity | Windows CPU build selected from the official release API and recorded beside the tools | Prepared on first app launch by `deployment\windows\prepare-llmforge-tools.ps1`; it sets `LLMFORGE_LLAMA_CPP_DIR`. |
| llama.cpp **source** (`convert_hf_to_gguf.py`, `conversion/`, `gguf-py/`) | Hugging Face → GGUF | Same release tag as the installed binary | Prepared on first app launch; the script and Python path are written to `config.env`. |
| ONNX + ONNX Runtime CPU packages | single-file ONNX dynamic weight quantization | Installed from compatible Windows Python wheels on first launch | `prepare-llmforge-tools.ps1` installs them into the AI engine virtual environment. CUDA is not required. |
| GPTQModel + CPU-only PyTorch | GPTQ and AWQ calibration-based quantization | User-installed on demand from Settings into `<data>\tools\gptqmodel-env` | Requires explicit confirmation, internet and several GB of disk; isolated from the AI/converter environments. CPU is supported; model-size/RAM can make execution slow or infeasible. |
| ExLlamaV2 converter + CUDA PyTorch + CUDA build tools | EXL2 conversion | Installed on demand from Settings on NVIDIA CUDA systems | Real EXL2 conversion is implemented. After confirmation, the isolated setup downloads CUDA PyTorch and official converter source; when missing, it also installs CUDA Toolkit 12.6 and Visual Studio 2022 C++ Build Tools via winget, then builds the CUDA extension. Windows may request administrator approval. CPU-only conversion is not possible. |
| Isolated converter Python with **torch + transformers + numpy + pyyaml + tqdm** | running the converter | torch 2.11.0+cpu, transformers 4.57.6 on this Windows machine | Prepared automatically in `<data>\tools\llama-converter-env`; no manual `LLMFORGE_CONVERTER_PYTHON` setup is needed. |
| Ollama (optional) | Ollama screens, Ollama benchmarks, `ollama create` | 0.40.21; Qwen3-0.6B benchmark completed once (two measured repetitions) | `LLMFORGE_OLLAMA_HOST`, `LLMFORGE_OLLAMA_EXE`. Broader pull/show/cancel acceptance remains. |
| Internet | Hugging Face downloads, Ollama pulls | – | Every other workflow is offline once files are on disk. |
| `LLMFORGE_HF_TOKEN` (optional) | gated/private Hub repos | – | Sent only as an Authorization header; never logged or returned by the API. |

The converter reads which architectures it supports from the installed script (`@ModelBase.register(...)` in `convert_hf_to_gguf.py` and `conversion/*.py`), so the compatibility matrix follows whatever llama.cpp version you install.

## Verified end-to-end chain
`Hub preview → explicit byte-size confirmation → verified download → inspect → convert_hf_to_gguf.py (F16) → llama-quantize → validated, checksummed, atomically published GGUF`. The Hub itself was a local fake serving real bytes; every later stage used the real tools.
