# External dependencies (and exactly what was tested)

| Dependency | Needed for | Tested version | Notes |
|---|---|---|---|
| llama.cpp release binaries (`llama-quantize`, `llama-cli`, `llama-server`, plus any available benchmark tools) | quantize, inference/evaluation, benchmark, perplexity | **b13141** was exercised in Linux CPU tests; Windows version is selected from the official latest release by the setup script and recorded beside the installed tools | Run `deployment\windows\setup-llamacpp.ps1`; it installs the official Windows x64 CPU archive under the data root and sets `LLMFORGE_LLAMA_CPP_DIR`. GPU-specific builds remain a manual choice. |
| llama.cpp **source** (`convert_hf_to_gguf.py`, `conversion/`, `gguf-py/`) | Hugging Face → GGUF | **b13141** | Set `LLMFORGE_LLAMA_CPP_CONVERT_SCRIPT`. Must be the same checkout as the binaries' version. |
| A Python with **torch + transformers + numpy + pyyaml + tqdm** | running the converter | torch 2.15.0 (CPU), transformers 5.27.0 | Set `LLMFORGE_CONVERTER_PYTHON`. Kept separate from the engine's own venv. CPU-only torch is enough: on Windows `pip install torch --index-url https://download.pytorch.org/whl/cpu`. |
| Ollama (optional) | Ollama screens, Ollama benchmarks, `ollama create` | **not tested against a real Ollama** | `LLMFORGE_OLLAMA_HOST`, `LLMFORGE_OLLAMA_EXE`. |
| Internet | Hugging Face downloads, Ollama pulls | – | Every other workflow is offline once files are on disk. |
| `LLMFORGE_HF_TOKEN` (optional) | gated/private Hub repos | – | Sent only as an Authorization header; never logged or returned by the API. |

The converter reads which architectures it supports from the installed script (`@ModelBase.register(...)` in `convert_hf_to_gguf.py` and `conversion/*.py`), so the compatibility matrix follows whatever llama.cpp version you install.

## Verified end-to-end chain
`Hub preview → explicit byte-size confirmation → verified download → inspect → convert_hf_to_gguf.py (F16) → llama-quantize → validated, checksummed, atomically published GGUF`. The Hub itself was a local fake serving real bytes; every later stage used the real tools.
