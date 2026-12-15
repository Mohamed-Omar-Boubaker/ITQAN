Fixtures are generated at test time (see `tests/tinygguf.py`); no model weights are committed.
Integration tests that need a real llama.cpp build read `LLMFORGE_LLAMA_CPP_DIR` and are skipped when it is unset.
`llama-quantize-help.txt` is captured output of `llama-quantize` (build 13141) used to test the help parser offline.
