"""Pruebas de la configuración centralizada."""

from __future__ import annotations

import io
import json
import logging
from pathlib import Path

import pytest

from jarvis.core.config import Settings, load_settings
from jarvis.core.exceptions import ConfigError
from jarvis.core.logging import configure_logging, get_logger


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_defaults_when_default_file_is_missing(tmp_path: Path) -> None:
    settings = load_settings(env={"HOME": str(tmp_path)})
    assert isinstance(settings, Settings)
    assert settings.model.model == "qwen3.5:4b"
    # Los valores por defecto son los de la versión original de jarvis.py.
    assert settings.model.num_ctx == 4096
    assert settings.model.keep_alive == "30m"
    assert settings.persona.name == "Friday"
    assert settings.persona.address_user_as == "Señor"
    assert settings.conversation.max_history_messages == 30
    assert settings.paths.data_dir.name == "jarvis"
    assert settings.security.auto_allow_max_risk == "R1"
    # ...y las protecciones por defecto incluyen las de tools/files.py.
    assert {".ssh", ".gnupg", ".aws", ".azure", ".kube", ".git", "id_rsa"} <= set(
        settings.security.forbidden_components
    )
    assert settings.security.forbidden_suffixes == (".pem", ".key", ".p12", ".pfx")


def test_explicit_missing_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="no existe"):
        load_settings(tmp_path / "nope.toml", env={})


def test_file_values_and_env_overrides(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        """
        [model]
        model = "qwen3.5:9b"
        num_ctx = 4096
        temperature = 0.2

        [security]
        root = "/srv/datos"
        forbidden_paths = ["secretos"]

        [paths]
        data_dir = "/var/tmp/jarvis"
        """,
    )
    settings = load_settings(path, env={"JARVIS_MODEL": "otro:1b"})
    assert settings.model.model == "otro:1b"  # el entorno gana al fichero
    assert settings.model.num_ctx == 4096
    assert settings.model.temperature == 0.2
    assert settings.security.root == Path("/srv/datos")
    assert settings.security.forbidden_paths == ("secretos",)
    assert settings.paths.audit_log == Path("/var/tmp/jarvis/audit/audit.jsonl")


@pytest.mark.parametrize(
    ("text", "match"),
    [
        ("[model]\nmodelo = 'x'", "claves desconocidas"),
        ("[otra]\nx = 1", "claves desconocidas"),
        ("[model]\nnum_ctx = 'mucho'", "entero"),
        ("[model]\nnum_ctx = true", "entero"),
        ("[model]\nnum_ctx = 0", "mayor que cero"),
        ("[model]\nhost = 'ftp://localhost'", "http"),
        ("[security]\nauto_allow_max_risk = 'R2'", "R0' o 'R1"),
        ("[security]\nroot = 'relativa'", "absoluta"),
        ("[security]\nforbidden_paths = ['../fuera']", "ruta de política"),
        ("[security]\nforbidden_paths = 'no-lista'", "lista de cadenas"),
        ("[security]\ndeny_hardlinks = 1", "booleano"),
        ("model = 3", "tabla"),
        ("esto no es toml [", "no se pudo leer"),
    ],
)
def test_invalid_configuration_is_rejected(tmp_path: Path, text: str, match: str) -> None:
    with pytest.raises(ConfigError, match=match):
        load_settings(write(tmp_path, text), env={})


def test_ollama_host_without_scheme_is_accepted(tmp_path: Path) -> None:
    settings = load_settings(env={"OLLAMA_HOST": "127.0.0.1:11500"})
    assert settings.model.host == "http://127.0.0.1:11500"
    settings = load_settings(env={"OLLAMA_HOST": "x:1", "JARVIS_OLLAMA_HOST": "http://y:2"})
    assert settings.model.host == "http://y:2"


def test_json_logging_includes_extra_fields() -> None:
    stream = io.StringIO()
    configure_logging("INFO", stream)
    get_logger("prueba").info("hola", extra={"tool": "fs_read", "risk": "R1"})
    record = json.loads(stream.getvalue())
    assert record["msg"] == "hola"
    assert record["tool"] == "fs_read"
    assert record["logger"] == "jarvis.prueba"
    logging.getLogger("jarvis").handlers.clear()


def test_migrate_jarvis_only_in_memory(tmp_path: Path) -> None:
    source = '[persona]\nname = "JARVIS"\naddress_user_as = "Joseph"\n'
    path = write(tmp_path, source)
    config = load_settings(path, env={})
    assert config.persona.name == "Friday"
    assert config.persona.address_user_as == "Joseph"
    assert path.read_text() == source
    path.write_text(source.replace("JARVIS", "Polar"))
    assert load_settings(path, env={}).persona.name == "Polar"
