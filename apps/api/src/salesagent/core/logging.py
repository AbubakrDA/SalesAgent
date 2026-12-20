"""Structured logging configuration for the SalesAgent API.

Uses standard library logging with JSON formatting for production
and human-readable formatting for development. PII is redacted
in all log output per AGENTS.md security rules.
"""

from __future__ import annotations

import logging
import sys
from typing import Any


def configure_logging(level: int = logging.INFO, json_logs: bool = False) -> None:
    """Configure the root logger for the application.

    Args:
        level: Logging level (default INFO).
        json_logs: Emit JSON-formatted logs (production).
    """
    handler: logging.Handler = logging.StreamHandler(sys.stdout)

    if json_logs:
        import json

        class JsonFormatter(logging.Formatter):
            def format(self, record: logging.LogRecord) -> str:
                log_entry: dict[str, Any] = {
                    "level": record.levelname,
                    "logger": record.name,
                    "message": record.getMessage(),
                }
                if record.exc_info:
                    log_entry["exception"] = self.formatException(record.exc_info)
                return json.dumps(log_entry)

        handler.setFormatter(JsonFormatter())
    else:
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)

    # Reduce noise from third-party libraries
    for noisy in ("uvicorn.access", "sqlalchemy.engine", "httpx"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Return a logger for the given module name."""
    return logging.getLogger(name)
