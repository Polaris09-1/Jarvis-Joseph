"""Modelos de datos de la memoria y su validación."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from jarvis.core.exceptions import MemoryValidationError

MAX_MEMORY_CHARS = 2000
MAX_MESSAGE_CHARS = 200_000
ROLES = ("user", "assistant")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass(frozen=True)
class MemoryRecord:
    """Algo que el usuario pidió recordar."""

    id: str
    text: str
    created_at: str
    source: str = "usuario"

    @classmethod
    def create(cls, text: str, source: str = "usuario") -> MemoryRecord:
        """Valida ``text`` y crea un recuerdo nuevo con identificador propio."""
        if not isinstance(text, str):
            raise MemoryValidationError("el recuerdo debe ser texto")
        clean = text.strip()
        if not clean:
            raise MemoryValidationError("el recuerdo está vacío")
        if len(clean) > MAX_MEMORY_CHARS:
            raise MemoryValidationError(f"el recuerdo supera {MAX_MEMORY_CHARS} caracteres")
        if "\x00" in clean:
            raise MemoryValidationError("el recuerdo contiene caracteres no permitidos")
        return cls(id=secrets.token_hex(6), text=clean, created_at=_now(), source=source)

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "text": self.text,
            "created_at": self.created_at,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> MemoryRecord:
        """Reconstruye un recuerdo leído de disco, rechazando formas inesperadas."""
        if not isinstance(raw, dict) or set(raw) != {"id", "text", "created_at", "source"}:
            raise MemoryValidationError("recuerdo con estructura inválida")
        if not all(isinstance(raw[key], str) and raw[key] for key in raw):
            raise MemoryValidationError("recuerdo con campos inválidos")
        return cls(**raw)


@dataclass(frozen=True)
class Message:
    """Un mensaje del historial conversacional (solo usuario y asistente)."""

    role: str
    content: str

    def __post_init__(self) -> None:
        if not isinstance(self.role, str) or self.role not in ROLES:
            raise MemoryValidationError(f"rol de mensaje no válido: {self.role!r}")
        if not isinstance(self.content, str) or len(self.content) > MAX_MESSAGE_CHARS:
            raise MemoryValidationError("contenido de mensaje no válido")

    def to_dict(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}

    @classmethod
    def from_dict(cls, raw: Any) -> Message:
        if not isinstance(raw, dict) or set(raw) != {"role", "content"}:
            raise MemoryValidationError("mensaje con estructura inválida")
        return cls(role=raw["role"], content=raw["content"])
