"""Publicación del estado para la píldora de la barra."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any

import pytest

from jarvis.ai.model_client import ChatChunk
from jarvis.core.application import build_application
from jarvis.core.config import PathSettings, SecuritySettings, Settings
from jarvis.core.exceptions import ModelUnavailableError
from jarvis.integrations.desktop_status import STATES, DesktopStatus
from jarvis.interfaces.cli import TerminalUI


def test_writes_state_file_when_directory_exists(tmp_path: Path) -> None:
    directory = tmp_path / "jarvis"
    directory.mkdir(mode=0o700)
    status = DesktopStatus(directory)
    for state in STATES:
        assert status.set(state) is True
        assert (directory / "estado").read_text() == f"{state}\n"
    assert stat.S_IMODE((directory / "estado").stat().st_mode) == 0o600


def test_is_silent_when_the_pill_is_not_installed(tmp_path: Path) -> None:
    assert DesktopStatus(None).set("pensando") is False
    assert DesktopStatus(tmp_path / "no-existe").set("pensando") is False
    assert not (tmp_path / "no-existe").exists()  # nunca crea el directorio
    assert DesktopStatus.from_environment({}).set("reposo") is False
    enabled = DesktopStatus.from_environment({"XDG_RUNTIME_DIR": str(tmp_path)})
    (tmp_path / "jarvis").mkdir()
    assert enabled.set("reposo") is True


def test_never_follows_symlinks_and_rejects_unknown_states(tmp_path: Path) -> None:
    directory = tmp_path / "jarvis"
    directory.mkdir()
    victim = tmp_path / "victima.txt"
    victim.write_text("no tocar")
    os.symlink(victim, directory / "estado")
    assert DesktopStatus(directory).set("pensando") is False
    assert victim.read_text() == "no tocar"
    os.symlink(directory, tmp_path / "enlace")
    assert DesktopStatus(tmp_path / "enlace").set("pensando") is False
    with pytest.raises(ValueError, match="desconocido"):
        DesktopStatus(directory).set("durmiendo")


class RecordingStatus(DesktopStatus):
    def __init__(self) -> None:
        super().__init__(None)
        self.states: list[str] = []

    def set(self, state: str) -> bool:
        self.states.append(state)
        return True


class OneAnswerModel:
    def __init__(self, answer: Any) -> None:
        self.answer = answer

    def chat(self, messages: Any, *, tools: Any = None) -> Any:
        if isinstance(self.answer, BaseException):
            raise self.answer
        yield ChatChunk(content=self.answer)
        yield ChatChunk(done=True)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("Hola.", ["pensando", "respondiendo", "reposo"]),
        (ModelUnavailableError("x"), ["pensando", "error"]),
    ],
)
def test_terminal_ui_publishes_states(tmp_path: Path, answer: Any, expected: list[str]) -> None:
    home = tmp_path / "home"
    home.mkdir()
    status = RecordingStatus()
    settings = Settings(
        paths=PathSettings(data_dir=tmp_path / "d"), security=SecuritySettings(root=home)
    )
    app = build_application(settings, model=OneAnswerModel(answer), status=status)
    TerminalUI(app).respond("hola")
    assert status.states == expected
