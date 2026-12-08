"""Validate and normalise model-proposed tool arguments against the tool's JSON schema.

The model is untrusted input: before anything runs, arguments must match the
schema the MCP server published (required fields, types, no unknown fields).
Numbers are normalised (LLMs often send ``2025.0`` for an integer).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

MAX_STRING_LENGTH = 20_000

_TYPES: dict[str, type | tuple[type, ...]] = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}


@dataclass
class ValidationResult:
    valid: bool
    arguments: dict[str, Any]
    errors: list[str] = field(default_factory=list)


def _allowed_types(prop: dict[str, Any]) -> set[str]:
    if "type" in prop:
        t = prop["type"]
        return set(t) if isinstance(t, list) else {t}
    return {o.get("type") for o in prop.get("anyOf", []) if o.get("type")}


def _coerce(value: Any, types: set[str]) -> Any:
    if value is None and "null" in types:
        return None
    if "integer" in types and isinstance(value, float) and value.is_integer():
        return int(value)
    if "integer" in types and isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value)
    if "number" in types and isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return value
    if isinstance(value, str):
        return value.replace("\x00", "")[:MAX_STRING_LENGTH]
    return value


def validate_arguments(arguments: dict[str, Any], schema: dict[str, Any]) -> ValidationResult:
    properties: dict[str, Any] = schema.get("properties", {})
    errors: list[str] = []
    clean: dict[str, Any] = {}

    for name in schema.get("required", []):
        if name not in arguments:
            errors.append(f"Missing required argument '{name}'")

    for name, value in arguments.items():
        if name not in properties:
            errors.append(f"Unknown argument '{name}'")
            continue
        types = _allowed_types(properties[name])
        value = _coerce(value, types)
        if types and value is not None:
            ok = any(
                isinstance(value, _TYPES[t]) and not (t in ("integer", "number")
                                                      and isinstance(value, bool))
                for t in types if t in _TYPES
            )
            if not ok:
                errors.append(f"Argument '{name}' must be {' or '.join(sorted(types))}")
        clean[name] = value

    return ValidationResult(valid=not errors, arguments=clean, errors=errors)
