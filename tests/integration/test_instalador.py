"""Instalador de la integración de escritorio, ejecutado contra un HOME temporal.

Nunca toca la configuración real: cada prueba usa su propio directorio personal.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "integracion" / "instalar.sh"
INTEGRACION = REPO / "integracion"

LINKS = {
    ".config/jarvis/integracion": INTEGRACION,
    ".local/share/hola/extras/PildoraJarvis.qml": INTEGRACION / "quickshell/PildoraJarvis.qml",
    ".config/niri/extras.kdl": INTEGRACION / "niri/jarvis.kdl",
}
STATE = ".local/state/jarvis/instalacion.tsv"


def run(home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin", "TMPDIR": str(home)}
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def snapshot(home: Path) -> dict[str, str]:
    """Todo lo que hay bajo ``home``: ruta -> destino del enlace o contenido."""
    found = {}
    for path in sorted(home.rglob("*")):
        rel = str(path.relative_to(home))
        if path.is_symlink():
            found[rel] = f"-> {os.readlink(path)}"
        elif path.is_file():
            found[rel] = path.read_text()
    return found


@pytest.fixture
def home(tmp_path: Path) -> Path:
    directory = tmp_path / "home"
    directory.mkdir()
    return directory


def test_simulation_changes_nothing(home: Path) -> None:
    result = run(home, "--simular")
    assert result.returncode == 0
    assert result.stdout.count("[simulación] Enlazo") == 3
    assert snapshot(home) == {}
    assert (
        run(home, "quitar", "--simular").stdout.strip() == "No hay nada instalado por este script."
    )


def test_install_creates_links_and_records_them(home: Path) -> None:
    result = run(home)
    assert result.returncode == 0, result.stderr
    for rel, target in LINKS.items():
        assert os.readlink(home / rel) == str(target)
    state = (home / STATE).read_text().splitlines()
    assert len(state) == 3 and all(line.count("\t") == 2 for line in state)
    assert "jarvis" in (home / ".config/sincronizar-excluir.txt").read_text().splitlines()
    status = run(home, "estado").stdout
    assert status.count("instalado ") == 3


def test_install_is_idempotent(home: Path) -> None:
    run(home)
    before = snapshot(home)
    second = run(home)
    assert second.returncode == 0 and second.stdout.count("Ya instalado") == 3
    assert snapshot(home) == before
    excluded = (home / ".config/sincronizar-excluir.txt").read_text().splitlines()
    assert excluded.count("jarvis") == 1


def test_foreign_files_are_not_overwritten_without_force(home: Path) -> None:
    foreign = home / ".config/niri/extras.kdl"
    foreign.parent.mkdir(parents=True)
    foreign.write_text("// configuración mía\n")
    old_link = home / ".local/share/hola/extras/PildoraJarvis.qml"
    old_link.parent.mkdir(parents=True)
    old_link.symlink_to(
        "/home/joseph/jarvis/integracion/barra/PildoraJarvis.qml"
    )  # proyecto original

    result = run(home)
    assert result.returncode == 3
    assert result.stderr.count("CONFLICTO") == 2
    assert foreign.read_text() == "// configuración mía\n" and not foreign.is_symlink()
    assert os.readlink(old_link) == "/home/joseph/jarvis/integracion/barra/PildoraJarvis.qml"
    assert os.readlink(home / ".config/jarvis/integracion") == str(INTEGRACION)  # lo libre sí
    assert "ajeno" in run(home, "estado").stdout


def test_force_backs_up_and_uninstall_restores(home: Path) -> None:
    foreign = home / ".config/niri/extras.kdl"
    foreign.parent.mkdir(parents=True)
    foreign.write_text("// configuración mía\n")

    forced = run(home, "--forzar")
    assert forced.returncode == 0, forced.stderr
    assert os.readlink(foreign) == str(LINKS[".config/niri/extras.kdl"])
    backups = list(foreign.parent.glob("extras.kdl.copia-jarvis-*"))
    assert len(backups) == 1 and backups[0].read_text() == "// configuración mía\n"
    assert run(home, "--forzar").stdout.count("Ya instalado") == 3  # no crea más copias
    assert len(list(foreign.parent.glob("extras.kdl.copia-jarvis-*"))) == 1

    removed = run(home, "quitar")
    assert removed.returncode == 0, removed.stderr
    assert foreign.read_text() == "// configuración mía\n" and not foreign.is_symlink()
    assert not list(foreign.parent.glob("extras.kdl.copia-jarvis-*"))
    for rel in (".config/jarvis/integracion", ".local/share/hola/extras/PildoraJarvis.qml"):
        assert not (home / rel).exists() and not (home / rel).is_symlink()
    assert not (home / STATE).exists()
    assert run(home, "quitar").stdout.strip() == "No hay nada instalado por este script."


def test_uninstall_only_removes_its_own_links(home: Path) -> None:
    run(home)
    repointed = home / ".config/niri/extras.kdl"
    repointed.unlink()
    repointed.symlink_to("/otra/parte/mi.kdl")  # el usuario lo cambió después
    unrelated = home / ".config/niri/config.kdl"
    unrelated.write_text("// principal\n")

    result = run(home, "quitar")
    assert "No toco" in result.stderr
    assert os.readlink(repointed) == "/otra/parte/mi.kdl"
    assert unrelated.read_text() == "// principal\n"
    assert not (home / ".config/jarvis/integracion").is_symlink()
    excluded = (home / ".config/sincronizar-excluir.txt").read_text().splitlines()
    assert "jarvis" in excluded  # la protección del repo público se conserva


def test_usage_errors(home: Path) -> None:
    assert run(home, "--borrar-todo").returncode == 2
    assert "instalar.sh" in run(home, "--help").stdout
    assert snapshot(home) == {}
