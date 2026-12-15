from __future__ import annotations

from pathlib import Path

from ..base.format_adapter import FormatAdapter
from ..base.model_info import ModelFileInfo, ModelFormat, ModelInfo
from ..huggingface.hf_directory import build_model_info, probe_directory
from .reader import SafetensorsError, read_header


class SafetensorsAdapter(FormatAdapter):
    format = ModelFormat.SAFETENSORS
    display_name = "Safetensors"

    def can_handle(self, path: Path) -> bool:
        if path.is_file():
            return path.suffix.lower() == ".safetensors"
        return path.is_dir() and probe_directory(path).detected == ModelFormat.SAFETENSORS

    def inspect(self, path: Path) -> ModelInfo:
        if path.is_dir():
            return build_model_info(probe_directory(path), ModelFormat.SAFETENSORS)
        info = ModelInfo(format=ModelFormat.SAFETENSORS, root_path=str(path), primary_path=str(path), is_directory=False,
                         name=path.stem, config_present=False, tokenizer_present=False)
        try:
            h = read_header(path)
        except (SafetensorsError, OSError) as e:
            info.complete = False
            info.add("error", "SAFETENSORS_INVALID", str(e))
            return info
        counts = h.element_counts_by_dtype()
        info.parameter_count = sum(counts.values()) or None
        info.parameter_count_source = "tensor_shapes" if counts else "unavailable"
        info.precision = max(counts, key=counts.get) if counts else None
        info.total_size_bytes = h.file_size
        info.files = [ModelFileInfo(relative_path=path.name, size_bytes=h.file_size)]
        if h.truncated:
            info.complete = False
            info.add("error", "TRUNCATED", "File is shorter than its header declares.")
        info.add("warning", "BARE_SAFETENSORS", "A lone .safetensors file has no config/tokenizer; import the full model directory to enable conversion.")
        return info
