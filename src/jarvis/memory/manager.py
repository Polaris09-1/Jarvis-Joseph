"""Administrador de memoria.

Separa dos cosas que la versión original guardaba juntas en ``memoria.json``:

* **Recuerdos** (``recuerdos.json``): lo que el usuario pidió recordar. Persisten
  hasta que se borran.
* **Historial** (``historial.json``): los últimos mensajes de usuario y
  asistente. Las llamadas a herramientas no se guardan.

El resto del programa solo habla con :class:`MemoryManager`; nadie más toca
los ficheros.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jarvis.core.exceptions import MemoryCorruptionError, MemoryValidationError
from jarvis.core.logging import get_logger
from jarvis.memory.models import MemoryRecord, Message
from jarvis.memory.storage import JsonFileStorage

log = get_logger("memory")

MEMORY_SCHEMA = "jarvis.recuerdos"
HISTORY_SCHEMA = "jarvis.historial"


@dataclass(frozen=True)
class LegacyImport:
    """Resultado de importar el ``memoria.json`` de la versión original."""

    memories: int
    messages: int


class MemoryManager:
    """Operaciones controladas sobre recuerdos e historial."""

    def __init__(
        self,
        memory_file: Path,
        history_file: Path,
        *,
        max_history_messages: int = 30,
        on_corruption: Callable[[Path, Path | None], None] | None = None,
    ) -> None:
        self._memories = JsonFileStorage(memory_file, schema=MEMORY_SCHEMA)
        self._history = JsonFileStorage(history_file, schema=HISTORY_SCHEMA)
        self._max_history = max_history_messages
        self._on_corruption = on_corruption

    # -- lectura tolerante a daños ---------------------------------------------

    def _load(self, storage: JsonFileStorage, parse: Callable[[Any], Any]) -> list[Any]:
        """Lee y valida una lista. Si está dañada, la aparta y empieza vacía."""
        try:
            raw = storage.read()
            if raw is None:
                return []
            if not isinstance(raw, list):
                raise MemoryCorruptionError(f"{storage.path} no contiene una lista")
            return [parse(item) for item in raw]
        except (MemoryCorruptionError, MemoryValidationError, TypeError) as exc:
            moved = storage.quarantine()
            log.warning(
                "fichero de memoria dañado",
                extra={"path": str(storage.path), "moved_to": str(moved), "error": str(exc)},
            )
            if self._on_corruption:
                self._on_corruption(storage.path, moved)
            return []

    # -- recuerdos -----------------------------------------------------------

    def recall(self) -> list[MemoryRecord]:
        """Todos los recuerdos, del más antiguo al más reciente."""
        return self._load(self._memories, MemoryRecord.from_dict)

    def remember(self, text: str, source: str = "usuario") -> MemoryRecord:
        """Guarda un recuerdo. Si ya existe uno con el mismo texto, lo devuelve.

        Raises:
            MemoryValidationError: texto vacío, demasiado largo o no válido.
        """
        record = MemoryRecord.create(text, source)
        with self._memories.transaction():
            current = self.recall()
            for existing in current:
                if existing.text == record.text:
                    return existing
            self._memories.write([item.to_dict() for item in (*current, record)])
        return record

    def forget(self, record_id: str) -> bool:
        """Borra un recuerdo por identificador. Devuelve si existía."""
        with self._memories.transaction():
            current = self.recall()
            remaining = [item for item in current if item.id != record_id]
            if len(remaining) == len(current):
                return False
            self._memories.write([item.to_dict() for item in remaining])
        return True

    def forget_all(self) -> None:
        """Borra todos los recuerdos."""
        with self._memories.transaction():
            self._memories.write([])

    # -- historial -----------------------------------------------------------

    def history(self) -> list[Message]:
        """Mensajes conservados de la conversación."""
        return self._load(self._history, Message.from_dict)

    def append_exchange(self, user_text: str, assistant_text: str) -> None:
        """Añade una pregunta y su respuesta final, y recorta al máximo configurado."""
        new = [Message("user", user_text), Message("assistant", assistant_text)]
        with self._history.transaction():
            messages = [*self.history(), *new][-self._max_history :]
            self._history.write([item.to_dict() for item in messages])

    def clear_history(self) -> None:
        """Empieza una conversación nueva conservando los recuerdos."""
        with self._history.transaction():
            self._history.write([])

    # -- importación de la versión original ------------------------------------

    def import_legacy(self, legacy_file: Path) -> LegacyImport | None:
        """Importa ``memoria.json`` la primera vez, sin modificarlo.

        Solo actúa si todavía no existe ninguno de los ficheros nuevos y el
        antiguo tiene exactamente el formato que validaba la versión original
        (``{"recuerdos": [str], "historial": [{"role", "content"}]}``).
        Devuelve ``None`` si no había nada que importar.
        """
        if self._memories.path.exists() or self._history.path.exists():
            return None
        try:
            legacy = json.loads(legacy_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            log.warning("memoria antigua ilegible; no se importa", extra={"error": str(exc)})
            return None
        try:
            if not isinstance(legacy, dict):
                raise MemoryValidationError("no es un objeto")
            texts = legacy.get("recuerdos")
            raw_history = legacy.get("historial")
            if not isinstance(texts, list) or not all(isinstance(t, str) for t in texts):
                raise MemoryValidationError("'recuerdos' debe ser una lista de textos")
            if not isinstance(raw_history, list) or not all(
                isinstance(m, dict) for m in raw_history
            ):
                raise MemoryValidationError("'historial' debe ser una lista de mensajes")
            messages = [
                Message(role=item.get("role"), content=item.get("content")) for item in raw_history
            ][-self._max_history :]
        except MemoryValidationError as exc:
            log.warning(
                "memoria antigua con formato inválido; no se importa", extra={"error": str(exc)}
            )
            return None
        # Los recuerdos antiguos se conservan tal cual (sin el límite de longitud
        # de los nuevos); solo se descartan vacíos y repetidos.
        records: list[MemoryRecord] = []
        for text in dict.fromkeys(t.strip() for t in texts if t.strip()):
            base = MemoryRecord.create("x", source="memoria.json")
            records.append(MemoryRecord(base.id, text, base.created_at, base.source))
        with self._memories.transaction():
            self._memories.write([item.to_dict() for item in records])
        with self._history.transaction():
            self._history.write([item.to_dict() for item in messages])
        return LegacyImport(memories=len(records), messages=len(messages))
