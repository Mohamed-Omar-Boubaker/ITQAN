"""Detect the installed llama.cpp toolchain: binaries, version, quantization types, option flags,
converter script, supported HF architectures. Everything is read from the real tools."""
from __future__ import annotations

import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from ...capabilities.architecture_support import parse_converter_architectures, parse_converter_outtypes
from ...core.process_runner import run_capture
from ...core.settings import Settings

_TYPE_LINE = re.compile(r"^\s*(?:(\d+)\s+or\s+)?([A-Z][A-Z0-9_]+)\s*:\s*(.*)$")
_FLAG = re.compile(r"(--[a-z][a-z0-9-]*)")
_VERSION = re.compile(r"^version:\s*(.+)$", re.MULTILINE)
CONVERTER_MODULES = ("torch", "transformers", "numpy", "yaml", "tqdm")  # + "gguf" unless gguf-py ships beside the script


@dataclass
class QuantType:
    name: str
    type_id: int | None
    description: str


@dataclass
class LlamaCppToolchain:
    quantize: Path | None = None
    cli: Path | None = None
    server: Path | None = None
    imatrix: Path | None = None
    bench: Path | None = None
    perplexity: Path | None = None
    convert_script: Path | None = None
    converter_python: Path | None = None
    version: str | None = None
    quant_types: list[QuantType] = field(default_factory=list)
    quantize_flags: set[str] = field(default_factory=set)
    supports_copy: bool = False
    converter_architectures: set[str] = field(default_factory=set)
    converter_outtypes: list[str] = field(default_factory=list)
    converter_missing_modules: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def parse_quantize_help(text: str) -> tuple[list[QuantType], set[str], bool]:
    types: list[QuantType] = []
    copy = False
    in_list = False
    for line in text.splitlines():
        if "allowed quantization types" in line.lower():
            in_list = True
            continue
        if not in_list:
            continue
        m = _TYPE_LINE.match(line)
        if not m:
            continue
        tid, name, desc = m.groups()
        if name == "COPY":
            copy = True
            continue
        types.append(QuantType(name, int(tid) if tid else None, desc.strip()))
    return types, set(_FLAG.findall(text)), copy


def _find(name: str, search_dirs: list[Path]) -> Path | None:
    path = os.pathsep.join(str(d) for d in search_dirs) if search_dirs else None
    found = shutil.which(name, path=path)
    return Path(found).resolve() if found else None


def detect(settings: Settings) -> LlamaCppToolchain:
    tc = LlamaCppToolchain()
    base = settings.llama_cpp_dir
    dirs: list[Path] = []
    if base:
        dirs = [base, base / "bin", base / "build" / "bin", base / "build" / "bin" / "Release"]
    for attr, exe in (("quantize", "llama-quantize"), ("cli", "llama-cli"), ("server", "llama-server"),
                      ("imatrix", "llama-imatrix"),
                      ("bench", "llama-bench"), ("perplexity", "llama-perplexity")):
        setattr(tc, attr, _find(exe, dirs))
    if tc.quantize is None:
        tc.problems.append("llama-quantize not found. Set LLMFORGE_LLAMA_CPP_DIR to a llama.cpp release/build folder.")
    else:
        _, help_text = run_capture([str(tc.quantize)], timeout_s=20)  # no args => prints usage
        tc.quant_types, tc.quantize_flags, tc.supports_copy = parse_quantize_help(help_text)
        if not tc.quant_types:
            tc.problems.append("Could not read the supported quantization types from llama-quantize.")
    for probe in (tc.cli, tc.server):
        if probe:
            _, out = run_capture([str(probe), "--version"], timeout_s=20)
            m = _VERSION.search(out)
            if m:
                tc.version = m.group(1).strip()
                break
    if tc.version is None and tc.quantize:
        tc.problems.append("Could not determine llama.cpp version (llama-cli/llama-server --version).")

    # --- HF -> GGUF converter ---
    cands: list[Path] = []
    if settings.llama_cpp_convert_script:
        cands.append(settings.llama_cpp_convert_script)
    if base:
        cands += [base / "convert_hf_to_gguf.py", base.parent / "convert_hf_to_gguf.py", base / "llama.cpp" / "convert_hf_to_gguf.py"]
    tc.convert_script = next((c.resolve() for c in cands if c.is_file()), None)
    if tc.convert_script:
        text = tc.convert_script.read_text(encoding="utf-8", errors="replace")
        conv_pkg = tc.convert_script.parent / "conversion"      # newer llama.cpp keeps model registrations here
        if conv_pkg.is_dir():
            text += "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in sorted(conv_pkg.glob("*.py")))
        modules = CONVERTER_MODULES if (tc.convert_script.parent / "gguf-py").is_dir() else (*CONVERTER_MODULES, "gguf")
        tc.converter_architectures = parse_converter_architectures(text)
        tc.converter_outtypes = parse_converter_outtypes(text)
        py = settings.converter_python or Path(sys.executable)
        tc.converter_python = py
        code = "import importlib.util as u,sys;print(','.join(m for m in sys.argv[1:] if u.find_spec(m) is None))"
        rc, out = run_capture([str(py), "-c", code, *modules], timeout_s=30)
        tc.converter_missing_modules = [m for m in out.strip().split(",") if m] if rc == 0 else list(modules)
    return tc
