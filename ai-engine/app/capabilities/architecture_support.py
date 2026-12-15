"""Derive what the *installed* llama.cpp converter supports by reading its script — nothing is hardcoded."""
from __future__ import annotations

import re

_REGISTER_RE = re.compile(r"@(?:ModelBase|Model|TextModel)\.register\(([^)]*)\)", re.DOTALL)
_STR_RE = re.compile(r"""["']([A-Za-z0-9_]+)["']""")
_OUTTYPE_RE = re.compile(r"""["']--outtype["'].*?choices\s*=\s*\[(.*?)\]""", re.DOTALL)


def parse_converter_architectures(script_text: str) -> set[str]:
    archs: set[str] = set()
    for m in _REGISTER_RE.finditer(script_text):
        archs.update(_STR_RE.findall(m.group(1)))
    return archs


def parse_converter_outtypes(script_text: str) -> list[str]:
    m = _OUTTYPE_RE.search(script_text)
    return _STR_RE.findall(m.group(1)) if m else []
