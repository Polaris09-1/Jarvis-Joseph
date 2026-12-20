"""Interfaz de terminal: comandos, bucle y mensajes de error.

Sustituye a la antigua tests/test_jarvis.py conservando los comportamientos
que protegía (comandos, bucle principal, errores del modelo).
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from rich.console import Console

from jarvis.core.application import Application, build_application
from jarvis.core.config import PathSettings, SecuritySettings, Settings
from jarvis.core.exceptions import ModelError, ModelNotFoundError, ModelUnavailableError
from jarvis.interfaces.cli import TerminalUI
from jarvis.main import main
from tests.fixtures.fakes import FakeModel


def make_app(tmp_path: Path, *script: Any) -> Application:
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    settings = Settings(
        paths=PathSettings(data_dir=tmp_path / "datos"), security=SecuritySettings(root=home)
    )
    return build_application(settings, model=FakeModel(*script))


def make_ui(app: Application) -> tuple[TerminalUI, io.StringIO]:
    out = io.StringIO()
    return TerminalUI(app, Console(file=out, force_terminal=False, width=200)), out


# --- comandos -------------------------------------------------------------------------


def test_recuerda_saves_text(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    ui, out = make_ui(app)
    assert ui.handle_command("/recuerda   mi color favorito es el azul ") is True
    assert [r.text for r in app.memory.recall()] == ["mi color favorito es el azul"]
    assert "Anotado." in out.getvalue()


@pytest.mark.parametrize("command", ["/recuerda", "/recuerda    "])
def test_recuerda_without_text_shows_help_and_saves_nothing(tmp_path: Path, command: str) -> None:
    app = make_app(tmp_path)
    ui, out = make_ui(app)
    assert ui.handle_command(command) is True
    assert app.memory.recall() == []
    assert "Comandos:" in out.getvalue()


def test_recuerda_rejects_invalid_text_without_crashing(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    ui, out = make_ui(app)
    assert ui.handle_command("/recuerda " + "x" * 3000) is True
    assert app.memory.recall() == []
    assert "No puedo guardar eso" in out.getvalue()


def test_olvida_clears_memories_and_history(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    app.memory.remember("dato")
    app.memory.append_exchange("hola", "buenas")
    ui, out = make_ui(app)
    assert ui.handle_command("/olvida") is True
    assert app.memory.recall() == [] and app.memory.history() == []
    assert "Memoria borrada." in out.getvalue()


def test_nuevo_clears_history_and_keeps_memories(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    app.memory.remember("dato")
    app.memory.append_exchange("hola", "buenas")
    ui, out = make_ui(app)
    assert ui.handle_command("/nuevo") is True
    assert [r.text for r in app.memory.recall()] == ["dato"]
    assert app.memory.history() == []
    assert "Conversación reiniciada." in out.getvalue()


@pytest.mark.parametrize("command", ["/salir", "/exit", "/bye"])
def test_salir_returns_false(tmp_path: Path, command: str) -> None:
    ui, out = make_ui(make_app(tmp_path))
    assert ui.handle_command(command) is False
    assert "Hasta luego, Señor." in out.getvalue()


def test_memoria_shows_memories_without_changing_them(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    app.memory.remember("uno")
    app.memory.remember("dos")
    ui, out = make_ui(app)
    assert ui.handle_command("/memoria") is True
    assert "• uno" in out.getvalue() and "• dos" in out.getvalue()
    assert [r.text for r in app.memory.recall()] == ["uno", "dos"]
    ui2, out2 = make_ui(make_app(tmp_path / "otro"))
    ui2.handle_command("/memoria")
    assert "(vacía)" in out2.getvalue()


def test_unknown_command_shows_help(tmp_path: Path) -> None:
    ui, out = make_ui(make_app(tmp_path))
    assert ui.handle_command("/inventado") is True
    assert "/recuerda <texto>" in out.getvalue()


# --- respuestas --------------------------------------------------------------------------


def test_respond_prints_stream_and_stores_exchange(tmp_path: Path) -> None:
    app = make_app(tmp_path, ["Buenos ", "días."])
    ui, out = make_ui(app)
    ui.respond("hola")
    assert "Friday › Buenos días." in out.getvalue()
    assert [m.content for m in app.memory.history()] == ["hola", "Buenos días."]


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (ModelUnavailableError("x"), "No puedo conectar con Ollama. ¿Está activo?"),
        (ModelNotFoundError("el modelo 'qwen3.5:4b' no está instalado"), "ollama pull qwen3.5:4b"),
        (ModelError("sin memoria"), "Error del modelo: sin memoria"),
    ],
)
def test_respond_reports_model_errors_and_stores_nothing(
    tmp_path: Path, error: ModelError, expected: str
) -> None:
    app = make_app(tmp_path, error)
    ui, out = make_ui(app)
    ui.respond("hola")
    assert expected in out.getvalue()
    assert app.memory.history() == []


# --- bucle principal ---------------------------------------------------------------------


def run_with_inputs(tmp_path: Path, inputs: list[Any], *script: Any) -> tuple[Application, str]:
    app = make_app(tmp_path, *script)
    ui, out = make_ui(app)
    with patch.object(ui.console, "input", side_effect=inputs):
        ui.run()
    return app, out.getvalue()


def test_single_message_is_answered_and_loop_is_not_entered(tmp_path: Path) -> None:
    app = make_app(tmp_path, "Respuesta única.")
    ui, out = make_ui(app)
    with patch.object(ui.console, "input", side_effect=AssertionError("no debe pedir entrada")):
        ui.run("qué hora es")
    assert "en línea · modelo qwen3.5:4b" in out.getvalue()
    assert [m.content for m in app.memory.history()] == ["qué hora es", "Respuesta única."]


def test_loop_processes_message_then_exit_command(tmp_path: Path) -> None:
    app, output = run_with_inputs(tmp_path, ["hola", "/salir"], "Buenas.")
    assert [m.content for m in app.memory.history()] == ["hola", "Buenas."]
    assert "Hasta luego, Señor." in output


def test_loop_ignores_empty_messages(tmp_path: Path) -> None:
    app, _ = run_with_inputs(tmp_path, ["", "   ", "/salir"])
    assert app.memory.history() == []
    assert app.model.calls == []  # type: ignore[attr-defined]


def test_loop_continues_after_commands(tmp_path: Path) -> None:
    app, output = run_with_inputs(tmp_path, ["/recuerda algo", "/memoria", "/salir"])
    assert [r.text for r in app.memory.recall()] == ["algo"]
    assert "• algo" in output


@pytest.mark.parametrize("interrupt", [KeyboardInterrupt, EOFError])
def test_loop_handles_terminal_interrupts(tmp_path: Path, interrupt: type[BaseException]) -> None:
    _, output = run_with_inputs(tmp_path, [interrupt()])
    assert "Hasta luego, Señor." in output


# --- arranque ----------------------------------------------------------------------------


def test_legacy_memory_is_imported_on_first_start(tmp_path: Path) -> None:
    data = tmp_path / "datos"
    data.mkdir()
    (data / "memoria.json").write_text(
        '{"recuerdos": ["viejo"], "historial": [{"role": "user", "content": "hola"}, '
        '{"role": "assistant", "content": "buenas"}]}',
        encoding="utf-8",
    )
    app = make_app(tmp_path)
    assert app.legacy_import is not None and app.legacy_import.memories == 1
    ui, out = make_ui(app)
    with patch.object(ui.console, "input", side_effect=["/salir"]):
        ui.run()
    assert "Importados 1 recuerdos y 2 mensajes" in out.getvalue()
    assert make_app(tmp_path).legacy_import is None


def test_main_reports_invalid_configuration(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "config.toml"
    config.write_text("[model]\nnum_ctx = 'x'\n", encoding="utf-8")
    assert main(["--config", str(config)]) == 2
    assert "Configuración no válida" in capsys.readouterr().out
    assert main(["--config", str(tmp_path / "no-existe.toml")]) == 2


def test_lab_never_calls_conversation(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    app = make_app(tmp_path)
    ui, _ = make_ui(app)
    assert ui.handle_command("/lab eventos 1101")
    assert '"siguiente"' in capsys.readouterr().out
    assert app.memory.history() == []
    assert not app.model.calls  # type: ignore[attr-defined]
