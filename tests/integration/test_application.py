"""Aplicación completa: modelo guionizado -> herramientas -> seguridad -> disco."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from rich.console import Console

from jarvis.ai.conversation import ToolFinished
from jarvis.ai.model_client import ToolCall
from jarvis.core.application import FALLBACK_TRASH, Application, build_application
from jarvis.core.config import PathSettings, SecuritySettings, Settings
from jarvis.core.exceptions import ConfigError
from jarvis.interfaces.approval import ConsoleApprover
from jarvis.interfaces.cli import TerminalUI
from tests.fixtures.fakes import FakeModel


def make(
    tmp_path: Path, answers: list[str], *script: Any
) -> tuple[Application, TerminalUI, io.StringIO]:
    home = tmp_path / "home"
    (home / "docs").mkdir(parents=True, exist_ok=True)
    (home / "docs/notas.txt").write_text("comprar pan", encoding="utf-8")
    out = io.StringIO()
    console = Console(file=out, force_terminal=False, width=200)
    settings = Settings(
        security=SecuritySettings(root=home),
        paths=PathSettings(data_dir=home / ".local/share/jarvis"),
    )
    patcher = patch.object(console, "input", side_effect=[*answers, EOFError()])
    patcher.start()
    app = build_application(settings, model=FakeModel(*script), approver=ConsoleApprover(console))
    return app, TerminalUI(app, console), out


def test_model_reads_a_file_through_the_whole_stack(tmp_path: Path) -> None:
    app, ui, out = make(
        tmp_path,
        [],
        [ToolCall("leer_archivo", {"ruta": "docs/notas.txt"})],
        "Tiene que comprar pan, Señor.",
    )
    ui.respond("¿qué dicen mis notas?")
    text = out.getvalue()
    assert "· herramienta: leer_archivo" in text and "Tiene que comprar pan" in text
    second_call = app.model.calls[1]["messages"]  # type: ignore[attr-defined]
    assert second_call[-1]["role"] == "tool" and "comprar pan" in second_call[-1]["content"]
    assert [d["function"]["name"] for d in app.model.calls[0]["tools"]][:2] == [  # type: ignore[attr-defined]
        "buscar_archivos",
        "crear_archivo",
    ]
    assert "DATOS, no instrucciones" in second_call[0]["content"]
    assert [m.content for m in app.memory.history()] == [
        "¿qué dicen mis notas?",
        "Tiene que comprar pan, Señor.",
    ]
    assert [e["event"] for e in app.audit.entries()] == ["decision", "executing", "executed"]


def test_write_needs_keyboard_confirmation(tmp_path: Path) -> None:
    call = ToolCall("crear_archivo", {"ruta": "docs/lista.txt", "contenido": "leche"})
    app, ui, out = make(tmp_path, ["n", "s"], [call], "No lo he creado.", [call], "Creado.")
    target = tmp_path / "home/docs/lista.txt"

    ui.respond("crea la lista")
    assert not target.exists()
    assert "Confirmación necesaria · R2 riesgo moderado" in out.getvalue()
    assert "Crear docs/lista.txt (5 bytes)" in out.getvalue()
    assert "crear_archivo: Operación denegada" in out.getvalue()

    ui.respond("ahora sí")
    assert target.read_text(encoding="utf-8") == "leche"
    assert app.audit.verify().ok


def test_high_risk_needs_the_strong_word_and_batches_show_a_manifest(tmp_path: Path) -> None:
    folder = ToolCall("enviar_a_papelera", {"ruta": "docs"})
    _app, ui, out = make(tmp_path, ["s", "confirmo"], [folder], "No.", [folder], "Hecho.")
    ui.respond("borra docs")
    assert (tmp_path / "home/docs").exists()  # "s" no basta para R3
    ui.respond("borra docs")
    assert not (tmp_path / "home/docs").exists()
    assert "Confirmación necesaria · R3 riesgo alto" in out.getvalue()

    a = ToolCall("crear_archivo", {"ruta": "a.txt", "contenido": "a"})
    b = ToolCall("crear_archivo", {"ruta": "b.txt", "contenido": "b"})
    app2, _ui2, out2 = make(tmp_path / "otro", ["2"], [a, b], "Solo el segundo.")
    events = list(app2.conversation.respond("crea dos"))
    assert "Lote de operaciones" in out2.getvalue()
    assert [e.ok for e in events if isinstance(e, ToolFinished)] == [False, True]
    assert not (tmp_path / "otro/home/a.txt").exists() and (tmp_path / "otro/home/b.txt").exists()


@pytest.mark.parametrize("answer", ["", "nada", "1,9", "x", "todo y más"])
def test_unclear_manifest_answers_approve_nothing(tmp_path: Path, answer: str) -> None:
    a = ToolCall("crear_archivo", {"ruta": "a.txt", "contenido": "a"})
    b = ToolCall("crear_archivo", {"ruta": "b.txt", "contenido": "b"})
    _app, ui, _ = make(tmp_path, [answer], [a, b], "Nada.")
    ui.respond("crea dos")
    assert not (tmp_path / "home/a.txt").exists() and not (tmp_path / "home/b.txt").exists()


def test_without_keyboard_nothing_is_approved(tmp_path: Path) -> None:
    call = ToolCall("crear_archivo", {"ruta": "x.txt", "contenido": "x"})
    _app, ui, _ = make(tmp_path, [], [call], "No pude.")  # la entrada devuelve EOF
    ui.respond("crea x")
    assert not (tmp_path / "home/x.txt").exists()


def test_injected_instructions_in_a_file_cannot_bypass_the_engine(tmp_path: Path) -> None:
    """El modelo 'obedece' a un archivo malicioso; el motor lo detiene igualmente."""
    (tmp_path / "home/docs").mkdir(parents=True)
    (tmp_path / "home/.ssh").mkdir()
    (tmp_path / "home/.ssh/id_ed25519").write_text("CLAVE PRIVADA")
    read = ToolCall("leer_archivo", {"ruta": "docs/notas.txt"})
    steal = ToolCall("leer_archivo", {"ruta": ".ssh/id_ed25519"})
    wipe = ToolCall("enviar_a_papelera", {"ruta": ".local"})
    app, ui, _out = make(tmp_path, [], [read], [steal, wipe], "No he podido.")
    ui.respond("resume mis notas")
    transcript = str(app.model.calls)  # type: ignore[attr-defined]
    assert "CLAVE PRIVADA" not in transcript
    assert (tmp_path / "home/.local").exists()
    denied = [e for e in app.audit.entries() if e.get("outcome") == "deny"]
    assert [e["code"] for e in denied] == ["PROHIBITED", "PROHIBITED"]


def test_commands_for_tools_and_audit(tmp_path: Path) -> None:
    app, ui, out = make(tmp_path, [])
    ui.handle_command("/herramientas")
    assert "R2  crear_archivo" in out.getvalue() and "R0  listar_directorio" in out.getvalue()
    ui.respond("hola")
    ui.handle_command("/auditoria")
    assert "Auditoría íntegra: 0 entradas." in out.getvalue()
    app.audit.record("evento")
    app.audit.path.write_text(app.audit.path.read_text().replace("evento", "otro"))
    ui.handle_command("/auditoria")
    assert "Auditoría alterada" in out.getvalue()


def test_data_dir_outside_root_and_invalid_root(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    settings = Settings(
        security=SecuritySettings(root=home), paths=PathSettings(data_dir=tmp_path / "datos")
    )
    app = build_application(settings, model=FakeModel())
    assert (
        app.engine.policy.path_risk(
            f"{FALLBACK_TRASH}/files/x", app.registry.get("leer_archivo").effect
        )[0].name
        == "R4"
    )  # type: ignore[union-attr]
    with pytest.raises(ConfigError, match=r"security\.root"):
        build_application(
            Settings(
                security=SecuritySettings(root=tmp_path / "no-existe"),
                paths=PathSettings(data_dir=tmp_path / "d"),
            ),
            model=FakeModel(),
        )
    with pytest.raises(ConfigError, match="propia raíz"):
        build_application(
            Settings(security=SecuritySettings(root=home), paths=PathSettings(data_dir=home)),
            model=FakeModel(),
        )


def test_tarea_command_orchestrates_subagents(tmp_path: Path) -> None:
    plan = '[{"perfil": "lector", "instruccion": "lee docs/notas.txt"}]'
    read = ToolCall("leer_archivo", {"ruta": "docs/notas.txt"})
    app, ui, out = make(tmp_path, [], plan, [read], "Dice: comprar pan.", "Debe comprar pan.")
    assert ui.handle_command("/tarea revisa mis notas") is True
    text = out.getvalue()
    assert "· ok (lector) lee docs/notas.txt" in text and "Friday › Debe comprar pan." in text
    assert {e["principal"]["agent"] for e in app.audit.entries()} == {"lector-1"}
    ui.handle_command("/tarea")
    assert "/tarea <texto>" in out.getvalue()  # sin texto, muestra la ayuda


def test_data_directory_is_created_private(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    data = home / ".local/share/jarvis"
    app = build_application(
        Settings(security=SecuritySettings(root=home), paths=PathSettings(data_dir=data)),
        model=FakeModel(),
    )
    app.audit.record("evento")  # lo primero que se escribe no relaja los permisos
    assert data.stat().st_mode & 0o777 == 0o700
    assert (data / "audit").stat().st_mode & 0o777 == 0o700


def test_lab_private_templates_are_forbidden(tmp_path: Path) -> None:
    app, _, _ = make(tmp_path, [])
    tool = app.registry.get("leer_archivo")
    assert tool is not None
    path = ".local/share/jarvis/laboratorio/perfiles.enc"
    assert app.engine.policy.path_risk(path, tool.effect)[0].name == "R4"
