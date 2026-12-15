"""Argument construction for llama-quantize. Arguments come from allowlisted typed fields only."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .detect import LlamaCppToolchain

PROGRESS_RE = re.compile(r"\[\s*(\d+)\s*/\s*(\d+)\s*\]")

# option key -> CLI flag (only exposed when detected in the installed llama-quantize help text)
BOOL_FLAGS = {
    "allow_requantize": "--allow-requantize",
    "leave_output_tensor": "--leave-output-tensor",
    "pure": "--pure",
    "keep_split": "--keep-split",
}
VALUE_FLAGS = {
    "output_tensor_type": "--output-tensor-type",
    "token_embedding_type": "--token-embedding-type",
    "imatrix_path": "--imatrix",
}


def build_args(tc: LlamaCppToolchain, input_path: Path, output_file: Path, quant_type: str, cfg: dict[str, Any]) -> list[str]:
    assert tc.quantize is not None
    args = [str(tc.quantize)]
    for key, flag in BOOL_FLAGS.items():
        if cfg.get(key):
            args.append(flag)
    for key, flag in VALUE_FLAGS.items():
        if cfg.get(key):
            args += [flag, str(cfg[key])]
    args += [str(input_path), str(output_file), quant_type]
    if cfg.get("threads"):
        args.append(str(cfg["threads"]))
    return args
