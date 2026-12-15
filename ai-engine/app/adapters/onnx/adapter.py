from __future__ import annotations

import importlib.util
from pathlib import Path

from ..base.format_adapter import FormatAdapter
from ..base.model_info import ModelFileInfo, ModelFormat, ModelInfo
from ..huggingface.hf_directory import probe_directory


class OnnxAdapter(FormatAdapter):
    format = ModelFormat.ONNX
    display_name = "ONNX"

    def can_handle(self, path: Path) -> bool:
        if path.is_file():
            return path.suffix.lower() == ".onnx"
        return path.is_dir() and probe_directory(path).detected == ModelFormat.ONNX

    def inspect(self, path: Path) -> ModelInfo:
        files = [path] if path.is_file() else sorted(path.glob("*.onnx"))
        data_files = sorted(p for p in (path.parent if path.is_file() else path).glob("*.onnx_data")) + \
            sorted(p for p in (path.parent if path.is_file() else path).glob("*.onnx.data"))
        allf = files + data_files
        info = ModelInfo(format=ModelFormat.ONNX, root_path=str(path), primary_path=str(files[0] if files else path),
                         is_directory=path.is_dir(), name=path.stem if path.is_file() else path.name,
                         files=[ModelFileInfo(relative_path=p.name, size_bytes=p.stat().st_size) for p in allf],
                         total_size_bytes=sum(p.stat().st_size for p in allf))
        root = path if path.is_dir() else path.parent
        info.config_present = (root / "config.json").exists()
        info.tokenizer_present = any((root / n).exists() for n in ("tokenizer.json", "tokenizer.model"))
        info.metadata["genai_config_present"] = (root / "genai_config.json").exists()
        if importlib.util.find_spec("onnx") and files:
            try:
                import onnx  # optional extra
                m = onnx.load(str(files[0]), load_external_data=False)
                info.metadata.update(ir_version=m.ir_version, producer=m.producer_name,
                                     opsets={o.domain or "ai.onnx": o.version for o in m.opset_import})
            except Exception as e:  # corrupt or unsupported proto: report, do not crash
                info.add("warning", "ONNX_PARSE_FAILED", f"Could not parse ONNX graph: {e}")
        else:
            info.add("info", "ONNX_PACKAGE_MISSING", "Install the 'onnx' extra for graph-level metadata (opset, IR version).")
        return info
