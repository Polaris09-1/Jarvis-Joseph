"""Diagnóstico del entorno (`jarvis --comprobar`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from jarvis.ai.model_client import OllamaClient, ToolCall
from jarvis.core.application import Application, build_application
from jarvis.core.config import ModelSettings, PathSettings, SecuritySettings, Settings
from jarvis.core.diagnostics import run_diagnostics
from jarvis.core.exceptions import ModelUnavailableError
from jarvis.main import main
from tests.fixtures.fake_ollama import chunk, running_fake_ollama, tool_call
from tests.fixtures.fakes import FakeModel


class CheckableModel(FakeModel):
    def __init__(self, *script: Any, error: Exception | None = None) -> None:
        super().__init__(*script)
        self.error = error

    def check(self) -> None:
        if self.error:
            raise self.error


def make(tmp_path: Path, model: Any) -> Application:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    settings = Settings(
        security=SecuritySettings(root=home),
        paths=PathSettings(data_dir=home / ".local/share/jarvis"),
    )
    return build_application(settings, model=model)


def by_name(app: Application) -> dict[str, tuple[bool, str]]:
    return {c.name: (c.ok, c.detail) for c in run_diagnostics(app)}


def test_all_checks_pass_when_model_calls_a_tool(tmp_path: Path) -> None:
    app = make(tmp_path, CheckableModel([ToolCall("listar_directorio", {})]))
    app.memory.remember("dato")
    result = by_name(app)
    assert all(ok for ok, _ in result.values()), result
    assert result["Memoria"][1] == "1 recuerdos, 0 mensajes de historial"
    assert result["Herramientas"][1] == "10 registradas"
    assert "pidió 'listar_directorio'" in result["Llamada a herramientas"][1]
    assert app.audit.entries() == []  # el diagnóstico no ejecuta ninguna herramienta
    assert app.model.calls[0]["tools"]  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        ("Aquí tienes la lista...", "respondió con texto"),
        ([ToolCall("ejecutar_shell", {"cmd": "ls"})], "herramienta inexistente: ejecutar_shell"),
    ],
)
def test_tool_calling_problems_are_reported(tmp_path: Path, script: Any, expected: str) -> None:
    ok, detail = by_name(make(tmp_path, CheckableModel(script)))["Llamada a herramientas"]
    assert not ok and expected in detail


def test_unreachable_server_is_reported_and_tool_probe_is_skipped(tmp_path: Path) -> None:
    model = CheckableModel(error=ModelUnavailableError("no se pudo conectar con Ollama"))
    result = by_name(make(tmp_path, model))
    assert result["Servidor de modelos"] == (False, "no se pudo conectar con Ollama")
    assert "Llamada a herramientas" not in result
    assert model.calls == []


def test_damaged_audit_and_open_data_directory_are_reported(tmp_path: Path) -> None:
    app = make(tmp_path, CheckableModel("x"))
    app.audit.record("evento")
    app.audit.path.write_text(app.audit.path.read_text().replace("evento", "otro"))
    app.settings.paths.data_dir.chmod(0o755)
    result = by_name(app)
    assert result["Auditoría"][0] is False and "modificada" in result["Auditoría"][1]
    assert (
        result["Directorio de datos"][0] is False
        and "chmod 700" in result["Directorio de datos"][1]
    )


def test_real_client_against_fake_server(tmp_path: Path) -> None:
    with running_fake_ollama() as fake:
        fake.reply(chunk("", tool_calls=[tool_call("listar_directorio", {})]), chunk("", done=True))
        client = OllamaClient(ModelSettings(host=fake.host, max_retries=0, timeout_s=5))
        result = by_name(make(tmp_path, client))
        assert result["Servidor de modelos"][0] and result["Llamada a herramientas"][0]
        assert [r["path"] for r in fake.requests] == ["/api/show", "/api/chat"]


def write_config(tmp_path: Path, host: str) -> str:
    home = tmp_path / "home"
    home.mkdir()
    config = tmp_path / "config.toml"
    config.write_text(
        f'[model]\nhost = "{host}"\nmax_retries = 0\nconnect_timeout_s = 0.5\n'
        f'[security]\nroot = "{home}"\n[paths]\ndata_dir = "{home}/.local/share/jarvis"\n'
    )
    return str(config)


def test_command_line_flag_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with running_fake_ollama() as fake:
        fake.reply(
            chunk("", tool_calls=[tool_call("leer_archivo", {"ruta": "x"})]), chunk("", done=True)
        )
        config = write_config(tmp_path, fake.host)
        assert main(["--config", config, "--comprobar"]) == 0
        assert "✓ Llamada a herramientas" in capsys.readouterr().out
    assert main(["--config", config, "--comprobar"]) == 1  # servidor apagado
    output = capsys.readouterr().out
    assert "✗ Servidor de modelos" in output and "✓ Auditoría" in output
