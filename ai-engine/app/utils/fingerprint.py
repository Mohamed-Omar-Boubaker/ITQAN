from __future__ import annotations

import hashlib
import json
from typing import Any


def config_fingerprint(obj: Any) -> str:
    """Stable hash of settings used for a measurement; equal fingerprints => comparable runs."""
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()[:16]
