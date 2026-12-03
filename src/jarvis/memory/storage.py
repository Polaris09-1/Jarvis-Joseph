"""Almacenamiento de un documento JSON con garantías básicas de integridad.

Garantías:

* **Escritura atómica**: se escribe en un temporal del mismo directorio, se
  sincroniza a disco y se renombra sobre el destino. Un corte a mitad deja el
  fichero anterior intacto, nunca uno a medias.
* **Concurrencia**: las operaciones de leer-modificar-escribir se hacen dentro
  de :meth:`JsonFileStorage.transaction`, que toma un bloqueo exclusivo entre
  procesos (``flock``) y entre hilos.
* **Integridad**: el documento lleva esquema, versión y una suma SHA-256 de los
  datos. Si no cuadra, se lanza :class:`MemoryCorruptionError`; el fichero
  dañado se puede apartar con :meth:`JsonFileStorage.quarantine`, nunca se pisa.
* **Privacidad**: directorio ``0700`` y fichero ``0600``.

No protege frente a otro programa que escriba el fichero sin usar el bloqueo.
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from jarvis.core.exceptions import MemoryCorruptionError, MemoryStoreError


def _checksum(data: Any) -> str:
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class JsonFileStorage:
    """Un documento JSON versionado en ``path``."""

    def __init__(self, path: Path, *, schema: str, version: int = 1) -> None:
        self.path = path
        self.schema = schema
        self.version = version
        self._lock_path = path.with_name(path.name + ".lock")
        self._thread_lock = threading.RLock()

    # -- lectura -------------------------------------------------------------

    def read(self) -> Any | None:
        """Devuelve los datos, o ``None`` si el fichero no existe.

        Raises:
            MemoryCorruptionError: JSON inválido, esquema inesperado o suma incorrecta.
            MemoryStoreError: el fichero existe pero no se puede leer.
        """
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except (OSError, UnicodeDecodeError) as exc:
            raise MemoryStoreError(f"no se pudo leer {self.path}: {exc}") from exc
        try:
            document = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise MemoryCorruptionError(f"{self.path} no contiene JSON válido") from exc
        if (
            not isinstance(document, dict)
            or document.get("schema") != self.schema
            or document.get("version") != self.version
            or "data" not in document
        ):
            raise MemoryCorruptionError(f"{self.path} no tiene el formato esperado")
        if document.get("checksum") != _checksum(document["data"]):
            raise MemoryCorruptionError(f"{self.path} no supera la verificación de integridad")
        return document["data"]

    # -- escritura -----------------------------------------------------------

    def write(self, data: Any) -> None:
        """Sustituye el contenido de forma atómica."""
        document = {
            "schema": self.schema,
            "version": self.version,
            "checksum": _checksum(data),
            "data": data,
        }
        payload = json.dumps(document, ensure_ascii=False, indent=2).encode("utf-8")
        directory = self.path.parent
        temporary = directory / f".{self.path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
        try:
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, self.path)
            except BaseException:
                with contextlib.suppress(OSError):
                    os.unlink(temporary)
                raise
            dir_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError as exc:
            raise MemoryStoreError(f"no se pudo escribir {self.path}: {exc}") from exc

    @contextlib.contextmanager
    def transaction(self) -> Iterator[None]:
        """Bloqueo exclusivo para una secuencia leer-modificar-escribir."""
        with self._thread_lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                lock_fd = os.open(self._lock_path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
            except OSError as exc:
                raise MemoryStoreError(f"no se pudo bloquear {self.path}: {exc}") from exc
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX)
                yield
            finally:
                os.close(lock_fd)  # cerrar el descriptor libera el flock

    def quarantine(self) -> Path | None:
        """Aparta un fichero dañado para no perderlo. Devuelve la nueva ruta."""
        if not self.path.exists():
            return None
        target = self.path.with_name(f"{self.path.name}.corrupto-{time.strftime('%Y%m%d-%H%M%S')}")
        counter = 0
        while target.exists():
            counter += 1
            target = target.with_name(f"{target.name}.{counter}")
        try:
            os.replace(self.path, target)
        except OSError as exc:
            raise MemoryStoreError(f"no se pudo apartar {self.path}: {exc}") from exc
        return target
