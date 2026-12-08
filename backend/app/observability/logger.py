"""Structured logging with secret redaction."""

from __future__ import annotations

import logging
import re
import sys

# Patterns to redact from log output
REDACT_PATTERNS = [
    (
        re.compile(r"(password|secret|token|api_key|apikey|authorization)\s*[=:]\s*\S+", re.I),
        r"\1=***REDACTED***",
    ),
    (re.compile(r"Bearer\s+\S+", re.I), "Bearer ***REDACTED***"),
    (re.compile(r"(sk-|AIza|ghp_|ghu_)\S+"), "***REDACTED***"),
]


class RedactingFormatter(logging.Formatter):
    """Logging formatter that redacts secrets and sensitive data."""

    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        for pattern, replacement in REDACT_PATTERNS:
            message = pattern.sub(replacement, message)
        return message


def setup_logging(level: str = "INFO", json_format: bool = False) -> None:
    """Configure structured logging for the application."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Remove existing handlers
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    formatter = RedactingFormatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    root.addHandler(handler)

    # Quiet noisy libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
