"""Path safety: confine file access to the data root and sanitize file names."""
from __future__ import annotations

import re
from pathlib import Path

from .errors import EngineError

_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def resolve_within(root: Path, candidate: str | Path) -> Path:
    """Resolve `candidate` (following symlinks) and require it to live under `root`."""
    root_resolved = Path(root).resolve()
    raw = Path(candidate)
    resolved = (raw if raw.is_absolute() else root_resolved / raw).resolve()
    if resolved != root_resolved and not resolved.is_relative_to(root_resolved):
        raise EngineError("PATH_OUTSIDE_DATA_ROOT", "Path is outside the configured data directory.",
                          details={"path": str(candidate)}, status=400)
    return resolved


def sanitize_filename(name: str, *, required_suffix: str | None = None) -> str:
    """Return a safe single-component file name or raise."""
    if not name or name != name.strip() or name in {".", ".."}:
        raise EngineError("INVALID_FILENAME", "File name is empty or invalid.", details={"name": name})
    if _BAD_CHARS.search(name) or len(name) > 200 or name.endswith((".", " ")):
        raise EngineError("INVALID_FILENAME", "File name contains forbidden characters.", details={"name": name})
    if name.split(".")[0].upper() in _WINDOWS_RESERVED:
        raise EngineError("INVALID_FILENAME", "File name is reserved on Windows.", details={"name": name})
    if required_suffix and not name.lower().endswith(required_suffix.lower()):
        raise EngineError("INVALID_FILENAME", f"File name must end with {required_suffix}.", details={"name": name})
    return name
