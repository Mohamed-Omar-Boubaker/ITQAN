from __future__ import annotations

from pathlib import Path
from typing import Any

from .detect import LlamaCppToolchain


def build_args(tc: LlamaCppToolchain, model_dir: Path, output_file: Path, cfg: dict[str, Any]) -> list[str]:
    assert tc.convert_script is not None and tc.converter_python is not None
    return [str(tc.converter_python), str(tc.convert_script), str(model_dir), "--outfile", str(output_file),
            "--outtype", str(cfg.get("outtype", "f16"))]
