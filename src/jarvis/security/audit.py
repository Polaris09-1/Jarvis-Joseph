"""Registro de auditoría: una línea JSON por evento, encadenada por hash.

Cada entrada incluye el hash de la anterior, de modo que modificar, insertar o
borrar una línea intermedia rompe la cadena y :meth:`AuditLog.verify` lo
detecta.

Qué **no** garantiza: quien pueda escribir el fichero (cualquier proceso del
mismo usuario) puede truncar el final o reescribir la cadena entera. Detecta
manipulación accidental o descuidada, no la de un atacante con la cuenta.

Si no se puede escribir, se lanza :class:`AuditError` y el motor de seguridad
no ejecuta la operación: sin registro no hay acción.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jarvis.core.exceptions import AuditError

GENESIS = "0" * 64


def _canonical(entry: dict[str, Any]) -> str:
    return json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _hash(entry: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(entry).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class AuditVerification:
    """Resultado de verificar la cadena."""

    ok: bool
    entries: int
    error: str | None = None


class AuditLog:
    """Registro de solo añadir en ``path`` (fichero ``0600``)."""

    def __init__(self, path: Path, *, clock: Callable[[], float] = time.time) -> None:
        self.path = path
        self._clock = clock
        self._lock = threading.Lock()

    def record(self, event: str, **fields: Any) -> str:
        """Añade un evento y devuelve su hash.

        Raises:
            AuditError: si el evento no se pudo escribir y sincronizar a disco.
        """
        with self._lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                fd = os.open(self.path, os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_CLOEXEC, 0o600)
            except OSError as exc:
                raise AuditError(f"no se pudo abrir el registro de auditoría: {exc}") from exc
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
                seq, previous = self._tail(fd)
                entry: dict[str, Any] = {
                    "seq": seq + 1,
                    "ts": round(self._clock(), 3),
                    "event": event,
                    **fields,
                    "prev": previous,
                }
                entry["hash"] = _hash(entry)
                os.write(fd, (_canonical(entry) + "\n").encode("utf-8"))
                os.fsync(fd)
                return str(entry["hash"])
            except (OSError, ValueError, TypeError) as exc:
                raise AuditError(f"no se pudo escribir en la auditoría: {exc}") from exc
            finally:
                os.close(fd)

    @staticmethod
    def _tail(fd: int) -> tuple[int, str]:
        """Número de secuencia y hash de la última entrada (o el génesis)."""
        size = os.fstat(fd).st_size
        if size == 0:
            return 0, GENESIS
        window = min(size, 65536)
        data = os.pread(fd, window, size - window)
        lines = [line for line in data.split(b"\n") if line.strip()]
        if not lines:
            return 0, GENESIS
        last = json.loads(lines[-1])
        return int(last["seq"]), str(last["hash"])

    def entries(self) -> list[dict[str, Any]]:
        """Todas las entradas, en orden. Lista vacía si el registro no existe."""
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        except OSError as exc:
            raise AuditError(f"no se pudo leer la auditoría: {exc}") from exc
        try:
            return [json.loads(line) for line in text.splitlines() if line.strip()]
        except json.JSONDecodeError as exc:
            raise AuditError(f"la auditoría contiene una línea ilegible: {exc}") from exc

    def verify(self) -> AuditVerification:
        """Comprueba la secuencia y la cadena de hashes completa."""
        try:
            entries = self.entries()
        except AuditError as exc:
            return AuditVerification(False, 0, str(exc))
        previous = GENESIS
        for index, entry in enumerate(entries, start=1):
            body = {key: value for key, value in entry.items() if key != "hash"}
            if entry.get("seq") != index:
                return AuditVerification(
                    False, len(entries), f"secuencia rota en la entrada {index}"
                )
            if entry.get("prev") != previous:
                return AuditVerification(False, len(entries), f"cadena rota en la entrada {index}")
            if entry.get("hash") != _hash(body):
                return AuditVerification(False, len(entries), f"entrada {index} modificada")
            previous = entry["hash"]
        return AuditVerification(True, len(entries))
