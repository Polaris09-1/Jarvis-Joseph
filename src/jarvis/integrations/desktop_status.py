"""Estado de JARVIS para la píldora de la barra.

La píldora (``integracion/quickshell/PildoraJarvis.qml``) vigila el fichero
``$XDG_RUNTIME_DIR/jarvis/estado`` y cambia de aspecto según su contenido. Este
módulo solo escribe ese fichero; no depende de Quickshell ni lanza procesos.

Si el directorio no existe (la píldora no está instalada o la barra no ha
arrancado), no se hace nada. Un fallo al escribir nunca interrumpe a JARVIS.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

STATES = ("reposo", "escuchando", "pensando", "respondiendo", "error")


class DesktopStatus:
    """Publica el estado actual para la interfaz de escritorio."""

    def __init__(self, directory: Path | None) -> None:
        self._directory = directory

    @classmethod
    def from_environment(cls, env: Mapping[str, str] | None = None) -> DesktopStatus:
        """Usa ``$XDG_RUNTIME_DIR/jarvis``; sin esa variable queda desactivado."""
        runtime = (os.environ if env is None else env).get("XDG_RUNTIME_DIR")
        return cls(Path(runtime) / "jarvis" if runtime else None)

    def set(self, state: str) -> bool:
        """Escribe ``state``. Devuelve si se publicó.

        Raises:
            ValueError: si ``state`` no es uno de :data:`STATES` (error de programación).
        """
        if state not in STATES:
            raise ValueError(f"estado desconocido: {state!r}")
        if self._directory is None:
            return False
        try:
            if not self._directory.is_dir() or self._directory.is_symlink():
                return False
            flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW | os.O_CLOEXEC
            fd = os.open(self._directory / "estado", flags, 0o600)
            try:
                os.write(fd, f"{state}\n".encode())
            finally:
                os.close(fd)
        except OSError:
            return False
        return True
