"""Acceso al sistema de archivos confinado a una raíz.

Todas las operaciones recorren la ruta **componente a componente con
descriptores de directorio** (``openat`` con ``O_NOFOLLOW``) y actúan sobre el
descriptor ya abierto, nunca sobre la ruta en texto. Consecuencias:

* ``..``, rutas absolutas ajenas y bytes nulos se rechazan antes de tocar el disco.
* Un enlace simbólico en cualquier componente (intermedio o final) hace fallar
  la apertura; sustituir un directorio por un enlace entre la comprobación y el
  uso no sirve, porque no hay una segunda resolución de la ruta (TOCTOU).
* Como nunca se sigue un enlace, la ruta que evalúa la política es exactamente
  la que se abre.
* Cruzar a otro sistema de archivos (punto de montaje) se rechaza comparando
  ``st_dev`` con el de la raíz.
* Solo se leen y escriben archivos regulares; los que tienen más de un enlace
  duro se rechazan (un enlace duro puede dar acceso a un archivo protegido con
  otro nombre).
* Crear usa ``O_EXCL``; modificar escribe un temporal y lo renombra; mover usa
  ``renameat2(RENAME_NOREPLACE)``. Ninguna sobrescribe por accidente.

Fuera de alcance: un proceso con los mismos permisos que modifique archivos a
la vez puede hacer que una operación falle o actúe sobre contenido recién
cambiado; no puede redirigirla fuera de la raíz. Esta clase no decide permisos:
eso es cosa de :mod:`jarvis.security`.
"""

from __future__ import annotations

import contextlib
import ctypes
import errno
import os
import secrets
import stat
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from jarvis.core.exceptions import PathSecurityError, ToolExecutionError

_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
_RENAME_NOREPLACE = 1
_MSG_SYMLINK = "No se permiten enlaces simbólicos."
_MSG_MISSING = "La ruta indicada no existe."
_MSG_HARDLINK = "No se permiten archivos con múltiples enlaces duros."
_MSG_MOUNT = "La ruta está en otro sistema de archivos."
_MSG_REGULAR = "Solo se permiten archivos normales."


@dataclass(frozen=True)
class Entry:
    """Elemento de un listado. ``rel`` es relativo a la raíz."""

    name: str
    rel: str
    is_dir: bool


def _split(rel: str) -> list[str]:
    return rel.split("/") if rel else []


def _join(base: str, name: str) -> str:
    return f"{base}/{name}" if base else name


def _renameat2(src_fd: int, src: str, dst_fd: int, dst: str) -> None:
    """``rename`` que falla si el destino existe (atómico en el núcleo)."""
    libc = ctypes.CDLL(None, use_errno=True)
    function = getattr(libc, "renameat2", None)
    if function is None:
        raise OSError(errno.ENOSYS, "renameat2 no disponible")
    result = function(src_fd, os.fsencode(src), dst_fd, os.fsencode(dst), _RENAME_NOREPLACE)
    if result != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


class SafeRoot:
    """Operaciones de archivo limitadas al directorio ``root``."""

    def __init__(self, root: Path, *, deny_hardlinks: bool = True) -> None:
        try:
            self.root = root.resolve(strict=True)
            fd = os.open(self.root, _DIR_FLAGS)
        except OSError as exc:
            raise PathSecurityError(f"la raíz {root} no es un directorio accesible") from exc
        try:
            self._device = os.fstat(fd).st_dev
        finally:
            os.close(fd)
        self._deny_hardlinks = deny_hardlinks

    # -- rutas ---------------------------------------------------------------

    def relative(self, user_path: str) -> str:
        """Convierte una ruta del usuario en ruta relativa a la raíz.

        Acepta ``~``, rutas absolutas dentro de la raíz y rutas relativas. No
        resuelve enlaces ni consulta el disco: la comprobación es léxica.

        Raises:
            PathSecurityError: ruta fuera de la raíz, con ``..`` o con ``\\0``.
        """
        if not isinstance(user_path, str) or "\x00" in user_path:
            raise PathSecurityError("La ruta no es válida.")
        text = user_path.strip() or "~"
        if text == "~":
            return ""
        if text.startswith("~/"):
            text = text[2:]
        path = Path(text)
        if path.is_absolute():
            try:
                path = path.relative_to(self.root)
            except ValueError:
                raise PathSecurityError(
                    "No puedes acceder fuera de tu directorio personal."
                ) from None
        if ".." in path.parts:
            raise PathSecurityError("La ruta no es válida.")
        return "/".join(part for part in path.parts if part != ".")

    def absolute(self, rel: str) -> str:
        """Ruta absoluta para mostrar al usuario."""
        return str(self.root / rel) if rel else str(self.root)

    # -- recorrido por descriptores ------------------------------------------

    @staticmethod
    def _check_name(name: str) -> None:
        if name in ("", ".", "..") or "/" in name or "\x00" in name:
            raise PathSecurityError("La ruta no es válida.")

    def _error(self, exc: OSError, dir_fd: int, name: str) -> Exception:
        """Traduce un fallo de apertura a un error propio y comprensible."""
        if exc.errno == errno.ELOOP:
            return PathSecurityError(_MSG_SYMLINK)
        if exc.errno == errno.ENOENT:
            return ToolExecutionError(_MSG_MISSING)
        if exc.errno == errno.ENOTDIR:
            with contextlib.suppress(OSError):
                if stat.S_ISLNK(os.stat(name, dir_fd=dir_fd, follow_symlinks=False).st_mode):
                    return PathSecurityError(_MSG_SYMLINK)
            return ToolExecutionError("No es un directorio.")
        if exc.errno in (errno.EACCES, errno.EPERM):
            return ToolExecutionError("Permiso denegado por el sistema.")
        return ToolExecutionError(f"Error del sistema de archivos: {exc.strerror}")

    @contextlib.contextmanager
    def open_dir(self, rel: str) -> Iterator[int]:
        """Descriptor del directorio ``rel``, abierto sin seguir enlaces."""
        fd = os.open(self.root, _DIR_FLAGS)
        try:
            for part in _split(rel):
                self._check_name(part)
                try:
                    child = os.open(part, _DIR_FLAGS, dir_fd=fd)
                except OSError as exc:
                    raise self._error(exc, fd, part) from exc
                os.close(fd)
                fd = child
                if os.fstat(fd).st_dev != self._device:
                    raise PathSecurityError(_MSG_MOUNT)
            yield fd
        finally:
            os.close(fd)

    @contextlib.contextmanager
    def open_parent(self, rel: str) -> Iterator[tuple[int, str]]:
        """Descriptor del directorio padre de ``rel`` y nombre del último componente."""
        parts = _split(rel)
        if not parts:
            raise PathSecurityError("La ruta no es válida.")
        self._check_name(parts[-1])
        with self.open_dir("/".join(parts[:-1])) as fd:
            yield fd, parts[-1]

    def lstat(self, rel: str) -> os.stat_result | None:
        """Metadatos de ``rel`` sin seguir enlaces, o ``None`` si no existe."""
        if rel == "":
            with self.open_dir("") as fd:
                return os.fstat(fd)
        try:
            with self.open_parent(rel) as (fd, name):
                return os.stat(name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            return None
        except ToolExecutionError as exc:
            if str(exc) == _MSG_MISSING:
                return None
            raise

    def state_token(self, *rels: str) -> str:
        """Resumen del estado de uno o varios recursos.

        Cambia si el elemento aparece, desaparece o se sustituye o modifica
        (inodo, tipo, tamaño, fecha de modificación o número de enlaces).
        """
        tokens = []
        for rel in rels:
            info = self.lstat(rel)
            if info is None:
                tokens.append(f"{rel}=ausente")
            else:
                tokens.append(
                    f"{rel}={info.st_dev}:{info.st_ino}:{info.st_mode}:{info.st_size}:"
                    f"{info.st_mtime_ns}:{info.st_nlink}"
                )
        return "|".join(tokens)

    # -- lectura -------------------------------------------------------------

    def _open_regular(self, rel: str) -> tuple[int, os.stat_result]:
        """Abre un archivo regular para lectura y valida su descriptor."""
        with self.open_parent(rel) as (dir_fd, name):
            try:
                fd = os.open(name, _FILE_FLAGS, dir_fd=dir_fd)
            except OSError as exc:
                raise self._error(exc, dir_fd, name) from exc
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise ToolExecutionError(_MSG_REGULAR)
            if info.st_dev != self._device:
                raise PathSecurityError(_MSG_MOUNT)
            if self._deny_hardlinks and info.st_nlink > 1:
                raise PathSecurityError(_MSG_HARDLINK)
        except BaseException:
            os.close(fd)
            raise
        return fd, info

    def info(self, rel: str) -> os.stat_result:
        """Metadatos de un archivo regular, tomados de su descriptor."""
        fd, info = self._open_regular(rel)
        os.close(fd)
        return info

    def read_bytes(self, rel: str, max_bytes: int) -> bytes:
        """Contenido de un archivo regular de como mucho ``max_bytes``.

        El límite se aplica a lo realmente leído, no al tamaño declarado: si el
        archivo crece durante la lectura, se rechaza igualmente.
        """
        fd, info = self._open_regular(rel)
        try:
            if info.st_size > max_bytes:
                raise ToolExecutionError(
                    f"El archivo supera el límite de lectura de {max_bytes} bytes."
                )
            data = bytearray()
            while len(data) <= max_bytes:
                block = os.read(fd, min(65536, max_bytes + 1 - len(data)))
                if not block:
                    break
                data.extend(block)
            if len(data) > max_bytes:
                raise ToolExecutionError(
                    f"El archivo supera el límite de lectura de {max_bytes} bytes."
                )
            return bytes(data)
        finally:
            os.close(fd)

    def _visible(self, entry: os.DirEntry[str]) -> bool | None:
        """``True`` directorio, ``False`` archivo regular utilizable, ``None`` se omite."""
        try:
            if entry.is_symlink():
                return None
            info = entry.stat(follow_symlinks=False)
        except OSError:
            return None
        if info.st_dev != self._device:
            return None
        if stat.S_ISDIR(info.st_mode):
            return True
        if stat.S_ISREG(info.st_mode) and not (self._deny_hardlinks and info.st_nlink > 1):
            return False
        return None

    def list_dir(
        self, rel: str, *, show_hidden: bool = False, hide: Callable[[str], bool] = lambda _: False
    ) -> list[Entry]:
        """Contenido directo de un directorio, ordenado por nombre.

        Omite enlaces simbólicos, elementos especiales, archivos con varios
        enlaces duros y todo aquello para lo que ``hide(rel)`` sea verdadero.
        """
        entries: list[Entry] = []
        with self.open_dir(rel) as fd:
            try:
                with os.scandir(fd) as iterator:
                    for entry in iterator:
                        if not show_hidden and entry.name.startswith("."):
                            continue
                        child = _join(rel, entry.name)
                        kind = self._visible(entry)
                        if kind is None or hide(child):
                            continue
                        entries.append(Entry(entry.name, child, kind))
            except OSError:
                return []
        return sorted(entries, key=lambda item: item.name.lower())

    def walk(
        self,
        rel: str,
        *,
        skip: Callable[[str], bool] = lambda _: False,
        max_entries: int = 50_000,
        stop_quietly: bool = False,
    ) -> Iterator[Entry]:
        """Recorre el árbol bajo ``rel`` sin seguir enlaces ni cruzar montajes.

        ``skip(rel)`` excluye un elemento y, si es un directorio, todo su
        contenido. Los directorios ilegibles se saltan.

        Raises:
            ToolExecutionError: si se superan ``max_entries`` elementos, salvo que
                ``stop_quietly`` sea verdadero; en ese caso el recorrido termina sin más.
        """
        pending = [rel]
        seen = 0
        while pending:
            current = pending.pop()
            try:
                children = self.list_dir(current, show_hidden=True, hide=skip)
            except (ToolExecutionError, PathSecurityError):
                continue
            for entry in children:
                seen += 1
                if seen > max_entries:
                    if stop_quietly:
                        return
                    raise ToolExecutionError("El directorio contiene demasiados elementos.")
                yield entry
                if entry.is_dir:
                    pending.append(entry.rel)

    # -- escritura -----------------------------------------------------------

    def _check_movable(self, dir_fd: int, name: str) -> os.stat_result:
        try:
            info = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
        except OSError as exc:
            raise self._error(exc, dir_fd, name) from exc
        if stat.S_ISLNK(info.st_mode):
            raise PathSecurityError(_MSG_SYMLINK)
        if info.st_dev != self._device:
            raise PathSecurityError(_MSG_MOUNT)
        if stat.S_ISREG(info.st_mode):
            if self._deny_hardlinks and info.st_nlink > 1:
                raise PathSecurityError(_MSG_HARDLINK)
        elif not stat.S_ISDIR(info.st_mode):
            raise ToolExecutionError(_MSG_REGULAR)
        return info

    @staticmethod
    def _write_all(fd: int, data: bytes) -> None:
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            view = view[written:]
        os.fsync(fd)

    def create_file(self, rel: str, data: bytes, *, mode: int = 0o644) -> None:
        """Crea un archivo nuevo. Falla si ya existe algo con ese nombre."""
        with self.open_parent(rel) as (dir_fd, name):
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
            try:
                fd = os.open(name, flags, mode, dir_fd=dir_fd)
            except FileExistsError:
                raise ToolExecutionError("Ya existe un elemento con ese nombre.") from None
            except OSError as exc:
                raise self._error(exc, dir_fd, name) from exc
            try:
                self._write_all(fd, data)
            except OSError as exc:
                with contextlib.suppress(OSError):
                    os.unlink(name, dir_fd=dir_fd)
                raise ToolExecutionError(f"No se pudo escribir el archivo: {exc.strerror}") from exc
            finally:
                os.close(fd)
            os.fsync(dir_fd)

    def replace_file(
        self,
        rel: str,
        data: bytes,
        *,
        expect: str | None = None,
        backup_to: str | None = None,
    ) -> None:
        """Sustituye el contenido de un archivo regular existente, de forma atómica.

        Se escribe un temporal en el mismo directorio y se renombra encima. Si
        ``expect`` se indica, debe coincidir con :meth:`state_token` justo antes
        del renombrado; si no, la operación se cancela sin tocar el original.
        Con ``backup_to``, la versión anterior se conserva en esa ruta (un
        enlace duro creado antes del renombrado), que no debe existir.
        """
        with self.open_parent(rel) as (dir_fd, name):
            info = self._check_movable(dir_fd, name)
            if not stat.S_ISREG(info.st_mode):
                raise ToolExecutionError(_MSG_REGULAR)
            temporary = f".{name}.jarvis-{secrets.token_hex(6)}.tmp"
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
            try:
                fd = os.open(temporary, flags, stat.S_IMODE(info.st_mode), dir_fd=dir_fd)
            except OSError as exc:
                raise self._error(exc, dir_fd, temporary) from exc
            backed_up = False
            try:
                try:
                    self._write_all(fd, data)
                finally:
                    os.close(fd)
                if expect is not None and self.state_token(rel) != expect:
                    raise ToolExecutionError(
                        "El archivo cambió mientras se preparaba la escritura."
                    )
                if backup_to is not None:
                    with self.open_parent(backup_to) as (backup_fd, backup_name):
                        os.link(
                            name,
                            backup_name,
                            src_dir_fd=dir_fd,
                            dst_dir_fd=backup_fd,
                            follow_symlinks=False,
                        )
                        backed_up = True
                        os.fsync(backup_fd)
                os.rename(temporary, name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
            except BaseException as exc:
                with contextlib.suppress(OSError):
                    os.unlink(temporary, dir_fd=dir_fd)
                if backed_up and backup_to is not None:
                    # El original sigue en su sitio: se deshace la copia para que no
                    # quede con dos enlaces duros (y, por tanto, bloqueado).
                    with (
                        contextlib.suppress(OSError, ToolExecutionError, PathSecurityError),
                        self.open_parent(backup_to) as (backup_fd, backup_name),
                    ):
                        os.unlink(backup_name, dir_fd=backup_fd)
                if isinstance(exc, OSError):
                    raise ToolExecutionError(
                        f"No se pudo escribir el archivo: {exc.strerror}"
                    ) from exc
                raise
            os.fsync(dir_fd)

    def move(self, source: str, destination: str) -> None:
        """Mueve o renombra un archivo o directorio. Nunca sobrescribe."""
        with (
            self.open_parent(source) as (src_fd, src_name),
            self.open_parent(destination) as (
                dst_fd,
                dst_name,
            ),
        ):
            info = self._check_movable(src_fd, src_name)
            try:
                _renameat2(src_fd, src_name, dst_fd, dst_name)
            except FileExistsError:
                raise ToolExecutionError("Ya existe un elemento en el destino.") from None
            except OSError as exc:
                if exc.errno == errno.EXDEV:
                    raise PathSecurityError(_MSG_MOUNT) from exc
                if exc.errno not in (errno.ENOSYS, errno.EINVAL) or not stat.S_ISREG(info.st_mode):
                    raise ToolExecutionError(f"No se pudo mover: {exc.strerror}") from exc
                # Sin renameat2: para archivos, enlazar (falla si el destino existe) y borrar.
                try:
                    os.link(
                        src_name,
                        dst_name,
                        src_dir_fd=src_fd,
                        dst_dir_fd=dst_fd,
                        follow_symlinks=False,
                    )
                except FileExistsError:
                    raise ToolExecutionError("Ya existe un elemento en el destino.") from None
                os.unlink(src_name, dir_fd=src_fd)
            os.fsync(dst_fd)
            os.fsync(src_fd)

    def ensure_dir(self, rel: str, *, mode: int = 0o700) -> None:
        """Crea ``rel`` y los directorios intermedios que falten, sin seguir enlaces."""
        fd = os.open(self.root, _DIR_FLAGS)
        try:
            for part in _split(rel):
                self._check_name(part)
                with contextlib.suppress(FileExistsError):
                    os.mkdir(part, mode, dir_fd=fd)
                try:
                    child = os.open(part, _DIR_FLAGS, dir_fd=fd)
                except OSError as exc:
                    raise self._error(exc, fd, part) from exc
                os.close(fd)
                fd = child
                if os.fstat(fd).st_dev != self._device:
                    raise PathSecurityError(_MSG_MOUNT)
        finally:
            os.close(fd)

    def remove_file(self, rel: str) -> None:
        """Elimina un archivo regular. Uso interno (metadatos de la papelera)."""
        with self.open_parent(rel) as (dir_fd, name):
            info = self._check_movable(dir_fd, name)
            if not stat.S_ISREG(info.st_mode):
                raise ToolExecutionError(_MSG_REGULAR)
            os.unlink(name, dir_fd=dir_fd)
