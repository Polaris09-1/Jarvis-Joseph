"""Logging estructurado en JSON por línea.

El log de aplicación sirve para depurar; el registro de seguridad es otro
componente (:mod:`jarvis.security.audit`) con garantías distintas.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import IO, Any

_RESERVED = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    """Serializa cada registro como un objeto JSON en una línea."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in _RESERVED and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "WARNING", stream: IO[str] | None = None) -> None:
    """Configura el logger raíz ``jarvis``. Es idempotente."""
    logger = logging.getLogger("jarvis")
    logger.setLevel(level.upper())
    logger.handlers.clear()
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.propagate = False


def get_logger(name: str) -> logging.Logger:
    """Devuelve un logger hijo de ``jarvis``."""
    return logging.getLogger(f"jarvis.{name}")
