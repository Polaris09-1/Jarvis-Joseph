"""SafeRoot y papelera: confinamiento, enlaces, montajes, carreras y escritura."""

from __future__ import annotations

import errno
import os
import stat
import threading
from pathlib import Path
from unittest.mock import patch

import pytest

from jarvis.core.exceptions import PathSecurityError, ToolExecutionError
from jarvis.tools.filesystem import safe_fs
from jarvis.tools.filesystem.safe_fs import SafeRoot
from jarvis.tools.filesystem.trash import Trash


@pytest.fixture
def home(tmp_path: Path) -> Path:
    root = tmp_path / "home"
    (root / "docs/sub").mkdir(parents=True)
    (root / "docs/notas.txt").write_text("hola mundo", encoding="utf-8")
    (root / "docs/sub/b.txt").write_text("b", encoding="utf-8")
    (tmp_path / "fuera").mkdir()
    (tmp_path / "fuera/secreto.txt").write_text("privado", encoding="utf-8")
    return root


@pytest.fixture
def fs(home: Path) -> SafeRoot:
    return SafeRoot(home)


# --- normalización de rutas ---------------------------------------------------------------


def test_relative_accepts_home_forms(fs: SafeRoot, home: Path) -> None:
    assert fs.relative("~") == "" and fs.relative("") == ""
    assert fs.relative("~/docs/notas.txt") == "docs/notas.txt"
    assert fs.relative("docs/./notas.txt") == "docs/notas.txt"
    assert fs.relative(str(home / "docs")) == "docs"
    assert fs.absolute("docs") == str(home / "docs") and fs.absolute("") == str(home)


@pytest.mark.parametrize(
    "path", ["/etc/passwd", "../fuera", "docs/../../fuera", "a\x00b", "~/../fuera", "/"]
)
def test_relative_rejects_escapes(fs: SafeRoot, path: str) -> None:
    with pytest.raises(PathSecurityError):
        fs.relative(path)


def test_root_must_be_a_directory(tmp_path: Path) -> None:
    with pytest.raises(PathSecurityError):
        SafeRoot(tmp_path / "no-existe")


# --- lectura -------------------------------------------------------------------------------


def test_read_text_empty_and_limits(fs: SafeRoot, home: Path) -> None:
    assert fs.read_bytes("docs/notas.txt", 100) == b"hola mundo"
    (home / "vacio.txt").write_text("")
    assert fs.read_bytes("vacio.txt", 100) == b""
    (home / "justo.bin").write_bytes(b"x" * 100)
    assert len(fs.read_bytes("justo.bin", 100)) == 100
    (home / "grande.bin").write_bytes(b"x" * 101)
    with pytest.raises(ToolExecutionError, match="límite"):
        fs.read_bytes("grande.bin", 100)


def test_read_rejects_file_that_grows_during_read(fs: SafeRoot) -> None:
    real_read = os.read
    with (
        patch.object(safe_fs.os, "read", side_effect=lambda fd, n: real_read(fd, n) + b"x" * 200),
        pytest.raises(ToolExecutionError, match="límite"),
    ):
        fs.read_bytes("docs/notas.txt", 100)


def test_read_rejects_directories_missing_and_special_files(fs: SafeRoot, home: Path) -> None:
    with pytest.raises(ToolExecutionError, match="archivos normales"):
        fs.read_bytes("docs", 100)
    with pytest.raises(ToolExecutionError, match="no existe"):
        fs.read_bytes("docs/nada.txt", 100)
    with pytest.raises(ToolExecutionError, match="no existe"):
        fs.read_bytes("nada/x.txt", 100)
    os.mkfifo(home / "tuberia")
    with pytest.raises(ToolExecutionError, match="archivos normales"):
        fs.read_bytes("tuberia", 100)  # O_NONBLOCK: no se queda esperando
    with pytest.raises(ToolExecutionError, match="No es un directorio"):
        fs.read_bytes("docs/notas.txt/x", 100)


# --- enlaces simbólicos y duros ----------------------------------------------------------------


def test_symlinks_are_rejected_at_any_component(fs: SafeRoot, home: Path, tmp_path: Path) -> None:
    os.symlink(tmp_path / "fuera/secreto.txt", home / "enlace.txt")
    os.symlink(tmp_path / "fuera", home / "dir-enlace")
    os.symlink(home / "docs", home / "interno")  # incluso apuntando dentro de la raíz
    for rel in ("enlace.txt", "dir-enlace/secreto.txt", "interno/notas.txt"):
        with pytest.raises(PathSecurityError, match="enlaces simbólicos"):
            fs.read_bytes(rel, 100)
    with pytest.raises(PathSecurityError, match="enlaces simbólicos"):
        fs.list_dir("dir-enlace")
    for operation in (
        lambda: fs.create_file("dir-enlace/nuevo.txt", b"x"),
        lambda: fs.replace_file("enlace.txt", b"x"),
        lambda: fs.move("enlace.txt", "otro.txt"),
        lambda: fs.move("docs/notas.txt", "dir-enlace/n.txt"),
    ):
        with pytest.raises(PathSecurityError):
            operation()
    assert (tmp_path / "fuera/secreto.txt").read_text() == "privado"
    assert sorted(p.name for p in (tmp_path / "fuera").iterdir()) == ["secreto.txt"]


def test_hardlinked_files_are_rejected(fs: SafeRoot, home: Path, tmp_path: Path) -> None:
    os.link(tmp_path / "fuera/secreto.txt", home / "duro.txt")
    with pytest.raises(PathSecurityError, match="enlaces duros"):
        fs.read_bytes("duro.txt", 100)
    with pytest.raises(PathSecurityError, match="enlaces duros"):
        fs.info("duro.txt")
    with pytest.raises(PathSecurityError, match="enlaces duros"):
        fs.replace_file("duro.txt", b"pisado")
    with pytest.raises(PathSecurityError, match="enlaces duros"):
        fs.move("duro.txt", "otro.txt")
    assert (tmp_path / "fuera/secreto.txt").read_text() == "privado"
    assert SafeRoot(home, deny_hardlinks=False).read_bytes("duro.txt", 100) == b"privado"


def test_swapping_a_directory_for_a_symlink_mid_operation_does_not_escape(
    fs: SafeRoot, home: Path, tmp_path: Path
) -> None:
    """TOCTOU: el directorio se sustituye por un enlace después de validarlo."""
    real_open = os.open
    swapped = False

    def racing_open(path, flags, mode=0o777, *, dir_fd=None):  # type: ignore[no-untyped-def]
        nonlocal swapped
        if path == "sub" and not swapped:
            swapped = True
            os.rename(home / "docs/sub", home / "docs/sub-real")
            os.symlink(tmp_path / "fuera", home / "docs/sub")
        return real_open(path, flags, mode, dir_fd=dir_fd)

    with (
        patch.object(safe_fs.os, "open", side_effect=racing_open),
        pytest.raises(PathSecurityError, match="enlaces simbólicos"),
    ):
        fs.create_file("docs/sub/nuevo.txt", b"dato")
    assert swapped
    assert not (tmp_path / "fuera/nuevo.txt").exists()


def test_other_filesystems_are_rejected(fs: SafeRoot, home: Path) -> None:
    """Punto de montaje simulado: el directorio informa de otro ``st_dev``."""
    real_fstat = os.fstat
    sub_inode = (home / "docs/sub").stat().st_ino

    def fake_fstat(fd: int) -> os.stat_result:
        info = real_fstat(fd)
        if info.st_ino == sub_inode:
            values = list(info)
            values[stat.ST_DEV] = info.st_dev + 1
            return os.stat_result(values)
        return info

    with patch.object(safe_fs.os, "fstat", side_effect=fake_fstat):
        with pytest.raises(PathSecurityError, match="otro sistema de archivos"):
            fs.read_bytes("docs/sub/b.txt", 100)
        assert fs.read_bytes("docs/notas.txt", 100) == b"hola mundo"


# --- listados ---------------------------------------------------------------------------------


def test_list_dir_sorts_hides_and_filters(fs: SafeRoot, home: Path, tmp_path: Path) -> None:
    (home / "docs/.oculto").write_text("x")
    (home / "docs/Zeta.txt").write_text("x")
    os.symlink(tmp_path / "fuera", home / "docs/enlace")
    os.link(home / "docs/Zeta.txt", home / "docs/zeta-duro.txt")
    os.mkfifo(home / "docs/tuberia")
    assert [(e.name, e.is_dir) for e in fs.list_dir("docs")] == [
        ("notas.txt", False),
        ("sub", True),
    ]
    names = [e.name for e in fs.list_dir("docs", show_hidden=True)]
    assert names == [".oculto", "notas.txt", "sub"]
    hidden = fs.list_dir("docs", hide=lambda rel: rel == "docs/sub")
    assert [e.rel for e in hidden] == ["docs/notas.txt"]
    with pytest.raises(ToolExecutionError, match="No es un directorio"):
        fs.list_dir("docs/notas.txt")


def test_list_dir_survives_scan_errors(fs: SafeRoot) -> None:
    with patch.object(safe_fs.os, "scandir", side_effect=PermissionError("denegado")):
        assert fs.list_dir("docs") == []


def test_walk_skips_and_limits(fs: SafeRoot, home: Path, tmp_path: Path) -> None:
    os.symlink(tmp_path / "fuera", home / "docs/sub/enlace")
    assert sorted(e.rel for e in fs.walk("")) == [
        "docs",
        "docs/notas.txt",
        "docs/sub",
        "docs/sub/b.txt",
    ]
    assert sorted(e.rel for e in fs.walk("", skip=lambda rel: rel == "docs/sub")) == [
        "docs",
        "docs/notas.txt",
    ]
    with pytest.raises(ToolExecutionError, match="demasiados"):
        list(fs.walk("", max_entries=2))


# --- escritura ----------------------------------------------------------------------------------


def test_create_file_never_overwrites(fs: SafeRoot, home: Path) -> None:
    fs.create_file("docs/nuevo.txt", "contenido ñ".encode())
    assert (home / "docs/nuevo.txt").read_text(encoding="utf-8") == "contenido ñ"
    assert stat.S_IMODE((home / "docs/nuevo.txt").stat().st_mode) == 0o644
    with pytest.raises(ToolExecutionError, match="Ya existe"):
        fs.create_file("docs/nuevo.txt", b"otro")
    with pytest.raises(ToolExecutionError, match="Ya existe"):
        fs.create_file("docs/sub", b"otro")
    with pytest.raises(ToolExecutionError, match="no existe"):
        fs.create_file("no-hay/x.txt", b"x")
    assert (home / "docs/nuevo.txt").read_text(encoding="utf-8") == "contenido ñ"


def test_replace_file_is_atomic_and_keeps_mode(fs: SafeRoot, home: Path) -> None:
    target = home / "docs/notas.txt"
    target.chmod(0o600)
    fs.replace_file("docs/notas.txt", b"nuevo contenido")
    assert target.read_bytes() == b"nuevo contenido"
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert [p.name for p in (home / "docs").iterdir() if ".tmp" in p.name] == []
    with pytest.raises(ToolExecutionError, match="no existe"):
        fs.replace_file("docs/nada.txt", b"x")
    with pytest.raises(ToolExecutionError, match="archivos normales"):
        fs.replace_file("docs/sub", b"x")


def test_replace_file_failure_leaves_original_and_no_temp(fs: SafeRoot, home: Path) -> None:
    with (
        patch.object(safe_fs.os, "rename", side_effect=OSError(errno.EIO, "fallo")),
        pytest.raises(ToolExecutionError),
    ):
        fs.replace_file("docs/notas.txt", b"nuevo")
    assert (home / "docs/notas.txt").read_text() == "hola mundo"
    assert sorted(p.name for p in (home / "docs").iterdir()) == ["notas.txt", "sub"]


def test_replace_file_detects_change_since_approval(fs: SafeRoot, home: Path) -> None:
    token = fs.state_token("docs/notas.txt")
    (home / "docs/notas.txt").write_text("alguien lo cambió y ahora es más largo")
    with pytest.raises(ToolExecutionError, match="cambió"):
        fs.replace_file("docs/notas.txt", b"nuevo", expect=token)
    assert "alguien lo cambió" in (home / "docs/notas.txt").read_text()


def test_state_token_tracks_changes(fs: SafeRoot, home: Path) -> None:
    absent = fs.state_token("docs/x.txt")
    assert absent.endswith("=ausente") and fs.state_token("nada/x.txt").endswith("=ausente")
    first = fs.state_token("docs/notas.txt", "docs/x.txt")
    (home / "docs/x.txt").write_text("x")
    second = fs.state_token("docs/notas.txt", "docs/x.txt")
    os.replace(home / "docs/x.txt", home / "docs/notas.txt")  # mismo nombre, otro inodo
    third = fs.state_token("docs/notas.txt", "docs/x.txt")
    assert len({first, second, third}) == 3


def test_move_never_overwrites(fs: SafeRoot, home: Path) -> None:
    fs.move("docs/notas.txt", "docs/sub/movido.txt")
    assert (home / "docs/sub/movido.txt").read_text() == "hola mundo"
    assert not (home / "docs/notas.txt").exists()
    with pytest.raises(ToolExecutionError, match="Ya existe"):
        fs.move("docs/sub/movido.txt", "docs/sub/b.txt")
    assert (home / "docs/sub/b.txt").read_text() == "b"
    fs.move("docs/sub", "carpeta")  # los directorios también, sin recorrerlos
    assert (home / "carpeta/movido.txt").exists()
    with pytest.raises(ToolExecutionError, match="no existe"):
        fs.move("no-hay.txt", "x.txt")


def test_move_fallback_without_renameat2(fs: SafeRoot, home: Path) -> None:
    unsupported = OSError(errno.ENOSYS, "no disponible")
    with patch.object(safe_fs, "_renameat2", side_effect=unsupported):
        (home / "ocupado.txt").write_text("no tocar")
        with pytest.raises(ToolExecutionError, match="Ya existe"):
            fs.move("docs/notas.txt", "ocupado.txt")
        fs.move("docs/notas.txt", "libre.txt")
        assert (home / "libre.txt").read_text() == "hola mundo"
        assert (home / "ocupado.txt").read_text() == "no tocar"
        with pytest.raises(ToolExecutionError):  # un directorio no se puede mover sin garantías
            fs.move("docs/sub", "sub2")
    assert (home / "docs/sub").is_dir()


def test_concurrent_creates_have_exactly_one_winner(fs: SafeRoot, home: Path) -> None:
    results: list[str] = []
    barrier = threading.Barrier(8)

    def create(number: int) -> None:
        barrier.wait()
        try:
            fs.create_file("docs/carrera.txt", f"escritor {number}".encode())
            results.append("ok")
        except ToolExecutionError:
            results.append("existe")

    threads = [threading.Thread(target=create, args=(n,)) for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count("ok") == 1
    assert (home / "docs/carrera.txt").read_text().startswith("escritor ")


# --- papelera -----------------------------------------------------------------------------------


@pytest.fixture
def trash(fs: SafeRoot) -> Trash:
    return Trash(fs, ".local/share/jarvis/trash")


def test_trash_put_list_and_restore_file(fs: SafeRoot, trash: Trash, home: Path) -> None:
    record = trash.put("docs/notas.txt")
    assert not (home / "docs/notas.txt").exists()
    assert (record.original, record.kind, record.reason) == (
        "docs/notas.txt",
        "archivo",
        "retirado",
    )
    stored = home / ".local/share/jarvis/trash/files" / record.id
    assert stored.read_text() == "hola mundo"
    assert stat.S_IMODE((home / ".local/share/jarvis/trash").stat().st_mode) == 0o700
    assert [r.id for r in trash.list()] == [record.id]

    restored = trash.restore(record.id)
    assert restored.original == "docs/notas.txt"
    assert (home / "docs/notas.txt").read_text() == "hola mundo"
    assert trash.list() == []
    with pytest.raises(ToolExecutionError, match="papelera"):
        trash.restore(record.id)


def test_trash_handles_directories_and_same_name_twice(trash: Trash, home: Path) -> None:
    first = trash.put("docs/sub")
    assert first.kind == "directorio" and not (home / "docs/sub").exists()
    (home / "docs/sub").mkdir()
    second = trash.put("docs/sub")
    assert first.id != second.id and len(trash.list()) == 2
    with pytest.raises(ToolExecutionError, match="no existe"):
        trash.put("docs/sub")
    assert len(trash.list()) == 2  # un intento fallido no deja registros huérfanos


def test_restore_never_overwrites(trash: Trash, home: Path) -> None:
    record = trash.put("docs/notas.txt")
    (home / "docs/notas.txt").write_text("archivo nuevo")
    with pytest.raises(ToolExecutionError, match="Ya existe"):
        trash.restore(record.id)
    assert (home / "docs/notas.txt").read_text() == "archivo nuevo"
    assert [r.id for r in trash.list()] == [record.id]  # sigue en la papelera


def test_replace_keeps_previous_version_in_trash(fs: SafeRoot, trash: Trash, home: Path) -> None:
    record, backup = trash.reserve_version("docs/notas.txt")
    fs.replace_file("docs/notas.txt", b"version 2", backup_to=backup)
    assert (home / "docs/notas.txt").read_bytes() == b"version 2"
    assert (home / backup).read_text() == "hola mundo"
    assert (home / backup).stat().st_nlink == 1 and (home / "docs/notas.txt").stat().st_nlink == 1
    assert trash.get(record.id).reason == "version-anterior"

    failed, backup2 = trash.reserve_version("docs/notas.txt")
    with (
        patch.object(safe_fs.os, "link", side_effect=OSError(errno.EIO, "fallo")),
        pytest.raises(ToolExecutionError),
    ):
        fs.replace_file("docs/notas.txt", b"version 3", backup_to=backup2)
    trash.discard(failed)
    assert (home / "docs/notas.txt").read_bytes() == b"version 2"
    assert [r.id for r in trash.list()] == [record.id]


def test_failed_replace_after_backup_leaves_the_original_usable(
    fs: SafeRoot, trash: Trash, home: Path
) -> None:
    """Regresión: si falla el renombrado tras la copia, el original no queda con dos enlaces."""
    record, backup = trash.reserve_version("docs/notas.txt")
    with (
        patch.object(safe_fs.os, "rename", side_effect=OSError(errno.EIO, "fallo")),
        pytest.raises(ToolExecutionError),
    ):
        fs.replace_file("docs/notas.txt", b"nuevo", backup_to=backup)
    trash.discard(record)
    assert (home / "docs/notas.txt").stat().st_nlink == 1
    assert fs.read_bytes("docs/notas.txt", 100) == b"hola mundo"  # sigue siendo legible
    assert trash.list() == [] and not (home / backup).exists()


def test_walk_can_stop_quietly_at_the_limit(fs: SafeRoot, home: Path) -> None:
    for number in range(30):
        (home / f"docs/archivo-{number}.txt").write_text("x")
    partial = list(fs.walk("", max_entries=10, stop_quietly=True))
    assert len(partial) == 10
