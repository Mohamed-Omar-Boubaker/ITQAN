from __future__ import annotations

from pathlib import Path

from ..base.format_adapter import FormatAdapter
from ..base.model_info import ModelFileInfo, ModelFormat, ModelInfo
from ..huggingface.hf_directory import build_model_info, probe_directory

_EXT = {".bin", ".pt", ".pth"}


class PytorchBinAdapter(FormatAdapter):
    """Inspect-only. PyTorch pickles are never unpickled here (arbitrary-code-execution risk)."""
    format = ModelFormat.PYTORCH_BIN
    display_name = "PyTorch checkpoint (.bin/.pt)"

    def can_handle(self, path: Path) -> bool:
        if path.is_file():
            return path.suffix.lower() in _EXT
        return path.is_dir() and probe_directory(path).detected == ModelFormat.PYTORCH_BIN

    def inspect(self, path: Path) -> ModelInfo:
        if path.is_dir():
            info = build_model_info(probe_directory(path), ModelFormat.PYTORCH_BIN)
        else:
            size = path.stat().st_size
            info = ModelInfo(format=ModelFormat.PYTORCH_BIN, root_path=str(path), primary_path=str(path), is_directory=False,
                             name=path.stem, total_size_bytes=size, files=[ModelFileInfo(relative_path=path.name, size_bytes=size)])
        info.add("warning", "PICKLE_NOT_INSPECTED",
                 "PyTorch checkpoints are pickle files; LLMForge does not unpickle them. Prefer Safetensors. Parameter count is unavailable.")
        return info
