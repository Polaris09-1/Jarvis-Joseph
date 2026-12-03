"""Papelera controlada.

Borrar algo desde JARVIS significa moverlo aquí, nunca destruirlo. Cada
elemento guarda de dónde vino y cuándo, y se puede restaurar. Vaciar la
papelera no está implementado a propósito: la eliminación definitiva queda en
manos del usuario, fuera de JARVIS.

Estructura, dentro del directorio de datos de JARVIS::

    trash/files/<id>   el archivo o directorio retirado
    trash/info/<id>.json   {"id", "original", "trashed_at", "kind", "reason"}

La papelera debe estar en el mismo sistema de archivos que lo que se retira:
mover entre sistemas de archivos no es atómico y se rechaza.
"""

from __future__ import annotations

import json
import secrets
import stat
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass

from jarvis.core.exceptions import PathSecurityError, ToolExecutionError
from jarvis.tools.filesystem.safe_fs import SafeRoot


@dataclass(frozen=True)
class TrashRecord:
    """Un elemento de la papelera."""

    id: str
    original: str  # ruta relativa a la raíz de la que se retiró
    trashed_at: float
    kind: str  # "archivo" | "directorio"
    reason: str  # "retirado" | "version-anterior"


class Trash:
    """Papelera dentro de ``root``, en la ruta relativa ``location``."""

    def __init__(
        self, root: SafeRoot, location: str, *, clock: Callable[[], float] = time.time
    ) -> None:
        self._root = root
        self._files = f"{location}/files"
        self._info = f"{location}/info"
        self._clock = clock

    def _new_record(self, original: str, kind: str, reason: str) -> TrashRecord:
        self._root.ensure_dir(self._files)
        self._root.ensure_dir(self._info)
        now = self._clock()
        identifier = f"{time.strftime('%Y%m%d-%H%M%S', time.localtime(now))}-{secrets.token_hex(4)}"
        return TrashRecord(identifier, original, now, kind, reason)

    def _write_info(self, record: TrashRecord) -> None:
        payload = json.dumps(asdict(record), ensure_ascii=False, indent=2).encode("utf-8")
        self._root.create_file(f"{self._info}/{record.id}.json", payload, mode=0o600)

    def put(self, rel: str) -> TrashRecord:
        """Retira ``rel`` (archivo o directorio) a la papelera."""
        info = self._root.lstat(rel)
        if info is None:
            raise ToolExecutionError("La ruta indicada no existe.")
        kind = "directorio" if stat.S_ISDIR(info.st_mode) else "archivo"
        record = self._new_record(rel, kind, "retirado")
        self._write_info(record)
        try:
            self._root.move(rel, f"{self._files}/{record.id}")
        except (ToolExecutionError, PathSecurityError):
            self._root.remove_file(f"{self._info}/{record.id}.json")
            raise
        return record

    def reserve_version(self, rel: str) -> tuple[TrashRecord, str]:
        """Prepara un hueco para conservar la versión anterior de ``rel``.

        Devuelve el registro y la ruta donde debe quedar la copia; quien llama
        la crea (:meth:`SafeRoot.replace_file` con ``backup_to``) y, si la
        operación falla, llama a :meth:`discard`.
        """
        record = self._new_record(rel, "archivo", "version-anterior")
        self._write_info(record)
        return record, f"{self._files}/{record.id}"

    def discard(self, record: TrashRecord) -> None:
        """Anula un registro cuya operación no llegó a completarse."""
        if self._root.lstat(f"{self._files}/{record.id}") is None:
            self._root.remove_file(f"{self._info}/{record.id}.json")

    def list(self) -> list[TrashRecord]:
        """Elementos en la papelera, del más reciente al más antiguo."""
        records: list[TrashRecord] = []
        if self._root.lstat(self._info) is None:
            return records  # todavía no se ha retirado nada
        for entry in self._root.list_dir(self._info):
            if entry.is_dir or not entry.name.endswith(".json"):
                continue
            try:
                raw = json.loads(self._root.read_bytes(entry.rel, 65536))
                records.append(TrashRecord(**raw))
            except (ValueError, TypeError, ToolExecutionError):
                continue  # un fichero de información dañado no impide ver el resto
        return sorted(records, key=lambda record: record.trashed_at, reverse=True)

    def get(self, identifier: str) -> TrashRecord:
        """Registro por identificador.

        Raises:
            ToolExecutionError: si no existe.
        """
        for record in self.list():
            if record.id == identifier:
                return record
        raise ToolExecutionError("No hay ningún elemento con ese identificador en la papelera.")

    def restore(self, identifier: str) -> TrashRecord:
        """Devuelve un elemento a su ruta original. No sobrescribe nada."""
        record = self.get(identifier)
        self._root.move(f"{self._files}/{record.id}", record.original)
        self._root.remove_file(f"{self._info}/{record.id}.json")
        return record
