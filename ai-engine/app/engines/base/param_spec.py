"""Typed, allowlisted parameter specs. They drive both server-side validation and the dynamic UI forms.
Unknown keys are rejected, so users can never smuggle arbitrary command-line text."""
from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ParamType(str, Enum):
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    ENUM = "enum"
    STRING = "string"
    PATH = "path"          # must resolve inside the data root


class ParamOption(BaseModel):
    value: str
    label: str
    description: str | None = None


class ParamSpec(BaseModel):
    key: str
    label: str
    type: ParamType
    description: str | None = None
    default: Any = None
    required: bool = False
    minimum: float | None = None
    maximum: float | None = None
    options: list[ParamOption] = Field(default_factory=list)
    advanced: bool = False
    group: str = "general"
    visible_when: dict[str, Any] | None = None   # e.g. {"allow_requantize": true}


def validate_params(specs: list[ParamSpec], values: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Return (clean values with defaults applied, error messages)."""
    by_key = {s.key: s for s in specs}
    errors: list[str] = []
    clean: dict[str, Any] = {}
    for k in values:
        if k not in by_key:
            errors.append(f"Unknown parameter '{k}' (not supported by this operation/engine).")
    for s in specs:
        present = s.key in values and values[s.key] is not None and values[s.key] != ""
        v = values.get(s.key) if present else s.default
        if v is None:
            if s.required:
                errors.append(f"'{s.label}' is required.")
            continue
        try:
            clean[s.key] = _coerce(s, v)
        except ValueError as e:
            errors.append(f"'{s.label}': {e}")
    return clean, errors


def _coerce(s: ParamSpec, v: Any) -> Any:
    if s.type is ParamType.BOOLEAN:
        if isinstance(v, bool):
            return v
        raise ValueError("must be true or false")
    if s.type in (ParamType.INTEGER, ParamType.NUMBER):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError("must be a number")
        if s.type is ParamType.INTEGER and int(v) != v:
            raise ValueError("must be a whole number")
        if s.minimum is not None and v < s.minimum:
            raise ValueError(f"must be at least {s.minimum:g}")
        if s.maximum is not None and v > s.maximum:
            raise ValueError(f"must be at most {s.maximum:g}")
        return int(v) if s.type is ParamType.INTEGER else float(v)
    if s.type is ParamType.ENUM:
        allowed = {o.value for o in s.options}
        if v not in allowed:
            raise ValueError(f"must be one of: {', '.join(sorted(allowed)) or '(none available)'}")
        return v
    if not isinstance(v, str) or "\x00" in v:
        raise ValueError("must be text")
    return v
