from __future__ import annotations

from pathlib import Path

from ..base.format_adapter import FormatAdapter
from ..base.model_info import ModelFormat, ModelInfo
from ..huggingface.hf_directory import build_model_info, probe_directory


class GptqAdapter(FormatAdapter):
    format = ModelFormat.GPTQ
    display_name = "GPTQ"

    def can_handle(self, path: Path) -> bool:
        return path.is_dir() and probe_directory(path).detected == ModelFormat.GPTQ

    def inspect(self, path: Path) -> ModelInfo:
        return build_model_info(probe_directory(path), ModelFormat.GPTQ)
