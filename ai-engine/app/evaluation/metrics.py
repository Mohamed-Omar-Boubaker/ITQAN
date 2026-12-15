"""Pure text metrics. Each is only meaningful for specific task types; callers must pick appropriately."""
from __future__ import annotations

import json
import re
import string
from collections import Counter
from typing import Any


def _norm(s: str) -> str:
    s = s.lower().strip()
    s = "".join(ch for ch in s if ch not in set(string.punctuation))
    return re.sub(r"\s+", " ", s)


def exact_match(pred: str, ref: str) -> float:
    return 1.0 if _norm(pred) == _norm(ref) else 0.0


def choice_accuracy(pred: str, ref: str) -> float:
    """Score A-D multiple-choice responses, including a short explanation after the choice.

    Prefer an explicit answer marker (using its final occurrence), then accept a
    choice letter at the start of the response. This avoids treating prose after
    a valid answer as part of the answer while avoiding guesses from arbitrary prose.
    """
    expected = ref.strip().upper()
    if expected not in {"A", "B", "C", "D"}:
        raise ValueError("choice_accuracy reference must be one of A, B, C, or D")
    text = re.sub(r"<think>.*?</think>", " ", pred, flags=re.IGNORECASE | re.DOTALL).strip()
    final_markers = re.findall(r"\bfinal\s+answer\s*(?::|is)?\s*[\[(]?\s*([A-D])\b", text, flags=re.IGNORECASE)
    initial = re.match(r"\s*[\[(]?\s*([A-D])\b", text, flags=re.IGNORECASE)
    markers = re.findall(r"\b(?:answer|option)\s*(?::|is)?\s*[\[(]?\s*([A-D])\b", text, flags=re.IGNORECASE)
    selected = (final_markers[-1] if final_markers else
                initial.group(1) if initial else
                markers[-1] if markers else "").upper()
    return float(selected == expected)


def token_f1(pred: str, ref: str) -> float:
    p, r = _norm(pred).split(), _norm(ref).split()
    if not p or not r:
        return 1.0 if p == r else 0.0
    common = sum((Counter(p) & Counter(r)).values())
    if common == 0:
        return 0.0
    prec, rec = common / len(p), common / len(r)
    return 2 * prec * rec / (prec + rec)


def json_valid(text: str, required_keys: list[str] | None = None) -> bool:
    """Structured-output success: parses as a JSON object and contains required keys."""
    try:
        obj: Any = json.loads(text)
    except (ValueError, TypeError):
        return False
    return isinstance(obj, dict) and all(k in obj for k in (required_keys or []))
