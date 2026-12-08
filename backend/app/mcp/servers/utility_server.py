"""Utility MCP Server — safe calculations, unit conversions, statistics.

Exposes deterministic utility operations through MCP.
Uses ast-based safe math evaluation — never ``eval()``.
"""

from __future__ import annotations

import ast
import math
import operator
import statistics as stats_module
from typing import Any

from fastmcp import FastMCP

mcp = FastMCP("utility-server")

# ── Safe math evaluator ─────────────────────────────────────────────────────

SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

SAFE_FUNCTIONS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "pi": math.pi,
    "e": math.e,
    "ceil": math.ceil,
    "floor": math.floor,
}


def _safe_eval(node: ast.AST) -> float:
    """Recursively evaluate an AST node using only safe operations."""
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    elif isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return float(node.value)
        raise ValueError(f"Unsupported constant type: {type(node.value)}")
    elif isinstance(node, ast.BinOp):
        op = SAFE_OPERATORS.get(type(node.op))
        if op is None:
            raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
        left = _safe_eval(node.left)
        right = _safe_eval(node.right)
        # Guard against huge exponents
        if isinstance(node.op, ast.Pow) and right > 1000:
            raise ValueError("Exponent too large (max 1000)")
        return op(left, right)
    elif isinstance(node, ast.UnaryOp):
        op = SAFE_OPERATORS.get(type(node.op))
        if op is None:
            raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
        return op(_safe_eval(node.operand))
    elif isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id in SAFE_FUNCTIONS:
            func = SAFE_FUNCTIONS[node.func.id]
            if callable(func):
                args = [_safe_eval(a) for a in node.args]
                return func(*args)
            else:
                return func  # Constants like pi, e
        raise ValueError(f"Unsupported function: {getattr(node.func, 'id', '?')}")
    elif isinstance(node, ast.Name):
        if node.id in SAFE_FUNCTIONS:
            val = SAFE_FUNCTIONS[node.id]
            if not callable(val):
                return val
        raise ValueError(f"Unknown variable: {node.id}")
    else:
        raise ValueError(f"Unsupported expression type: {type(node).__name__}")


# ── Unit conversion tables ──────────────────────────────────────────────────

# All conversions go through a base unit per category
UNIT_CONVERSIONS: dict[str, dict[str, float]] = {
    # Length → meters
    "m": {"base": "length", "factor": 1.0},
    "km": {"base": "length", "factor": 1000.0},
    "cm": {"base": "length", "factor": 0.01},
    "mm": {"base": "length", "factor": 0.001},
    "mi": {"base": "length", "factor": 1609.344},
    "ft": {"base": "length", "factor": 0.3048},
    "in": {"base": "length", "factor": 0.0254},
    "yd": {"base": "length", "factor": 0.9144},
    # Weight → kilograms
    "kg": {"base": "weight", "factor": 1.0},
    "g": {"base": "weight", "factor": 0.001},
    "mg": {"base": "weight", "factor": 0.000001},
    "lb": {"base": "weight", "factor": 0.453592},
    "oz": {"base": "weight", "factor": 0.0283495},
    "ton": {"base": "weight", "factor": 907.185},
    # Temperature handled separately
    "celsius": {"base": "temperature", "factor": 0},
    "fahrenheit": {"base": "temperature", "factor": 0},
    "kelvin": {"base": "temperature", "factor": 0},
    # Time → seconds
    "s": {"base": "time", "factor": 1.0},
    "ms": {"base": "time", "factor": 0.001},
    "min": {"base": "time", "factor": 60.0},
    "h": {"base": "time", "factor": 3600.0},
    "day": {"base": "time", "factor": 86400.0},
}


def _convert_temperature(value: float, from_u: str, to_u: str) -> float:
    # Normalize to Celsius first
    if from_u == "fahrenheit":
        celsius = (value - 32) * 5 / 9
    elif from_u == "kelvin":
        celsius = value - 273.15
    else:
        celsius = value

    # Convert from Celsius to target
    if to_u == "fahrenheit":
        return celsius * 9 / 5 + 32
    elif to_u == "kelvin":
        return celsius + 273.15
    return celsius


# ── MCP Tools ───────────────────────────────────────────────────────────────


@mcp.tool()
def calculate(expression: str) -> dict[str, Any]:
    """Evaluate a mathematical expression safely.

    Supports: +, -, *, /, //, %, **, sqrt, log, log10, sin, cos, tan,
    abs, round, min, max, ceil, floor, pi, e.

    Args:
        expression: A mathematical expression string (e.g. "sqrt(144) + 2 * pi")

    Returns:
        dict with 'expression', 'result', and 'type' keys.
    """
    try:
        tree = ast.parse(expression.strip(), mode="eval")
        result = _safe_eval(tree)
        return {
            "expression": expression,
            "result": result,
            "type": "number",
        }
    except Exception as exc:
        return {
            "expression": expression,
            "result": None,
            "error": str(exc),
            "type": "error",
        }


@mcp.tool()
def convert_units(value: float, from_unit: str, to_unit: str) -> dict[str, Any]:
    """Convert a value between supported units.

    Supported categories: length, weight, temperature, time.

    Args:
        value: The numeric value to convert.
        from_unit: Source unit (e.g. "km", "lb", "celsius").
        to_unit: Target unit (e.g. "mi", "kg", "fahrenheit").

    Returns:
        dict with 'value', 'from_unit', 'to_unit', 'result'.
    """
    from_u = from_unit.lower().strip()
    to_u = to_unit.lower().strip()

    from_info = UNIT_CONVERSIONS.get(from_u)
    to_info = UNIT_CONVERSIONS.get(to_u)

    if not from_info or not to_info:
        return {"error": f"Unsupported unit. Supported: {list(UNIT_CONVERSIONS.keys())}"}

    if from_info["base"] != to_info["base"]:
        return {"error": f"Cannot convert between {from_info['base']} and {to_info['base']}"}

    if from_info["base"] == "temperature":
        result = _convert_temperature(value, from_u, to_u)
    else:
        # Convert: value → base unit → target unit
        base_value = value * from_info["factor"]
        result = base_value / to_info["factor"]

    return {
        "value": value,
        "from_unit": from_unit,
        "to_unit": to_unit,
        "result": round(result, 6),
    }


@mcp.tool()
def calculate_statistics(values: list[float]) -> dict[str, Any]:
    """Calculate descriptive statistics for a list of numbers.

    Args:
        values: List of numeric values.

    Returns:
        dict with count, mean, median, mode, stdev, min, max, sum, variance.
    """
    if not values:
        return {"error": "Empty value list"}

    result = {
        "count": len(values),
        "sum": sum(values),
        "mean": stats_module.mean(values),
        "median": stats_module.median(values),
        "min": min(values),
        "max": max(values),
    }

    if len(values) >= 2:
        result["stdev"] = round(stats_module.stdev(values), 6)
        result["variance"] = round(stats_module.variance(values), 6)

    try:
        result["mode"] = stats_module.mode(values)
    except stats_module.StatisticsError:
        result["mode"] = None

    return result


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8101)
