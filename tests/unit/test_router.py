"""Router: validación de peticiones, integración con el motor y resultados."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from jarvis.core.exceptions import AuditError
from jarvis.security.risk import RiskLevel
from jarvis.tools.base import ToolResult
from jarvis.tools.filesystem.tools import READ_ONLY_TOOLS
from jarvis.tools.registry import ToolRegistry
from tests.fixtures.sandbox import Sandbox


@pytest.fixture
def box(tmp_path: Path) -> Sandbox:
    sandbox = Sandbox(tmp_path)
    sandbox.write("docs/informe.txt", "datos")
    return sandbox


# --- validación de la petición (comportamiento del router original) -------------------------


@pytest.mark.parametrize("name", ["inventada", "rm", "", None, 7, ["leer_archivo"]])
def test_unknown_tool_is_rejected(box: Sandbox, name: Any) -> None:
    result = box.call(name, {})
    assert result == ToolResult(
        False, error="Herramienta desconocida o no autorizada.", code="UNKNOWN_TOOL"
    )


@pytest.mark.parametrize("arguments", ["ruta=x", ["x"], 3])
def test_arguments_must_be_a_dict(box: Sandbox, arguments: Any) -> None:
    result = box.router.execute(box.principal, "leer_archivo", arguments)
    assert result.error == "Los argumentos deben ser un diccionario."


def test_argument_keys_must_be_text(box: Sandbox) -> None:
    result = box.call("leer_archivo", {1: "x"})
    assert result.error == "Las claves de los argumentos deben ser texto."


def test_missing_and_extra_arguments(box: Sandbox) -> None:
    assert box.call("buscar_archivos", {}).error == "Faltan argumentos obligatorios: ['termino']"
    extra = box.call("buscar_archivos", {"termino": "x", "comando": "rm -rf", "otro": 1})
    assert extra.error == "Argumentos no permitidos: ['comando', 'otro']"


@pytest.mark.parametrize(
    ("tool", "arguments", "field"),
    [
        ("buscar_archivos", {"termino": "x", "limite": True}, "limite"),  # bool no es int
        ("buscar_archivos", {"termino": "x", "limite": "10"}, "limite"),
        ("buscar_archivos", {"termino": 5}, "termino"),
        ("listar_directorio", {"mostrar_ocultos": "sí"}, "mostrar_ocultos"),
        ("leer_archivo", {"ruta": None}, "ruta"),
    ],
)
def test_wrong_argument_types(box: Sandbox, tool: str, arguments: dict, field: str) -> None:
    result = box.call(tool, arguments)
    assert result.error == f"Tipo de argumento inválido: {field}."
    assert result.code == "INVALID_ARGUMENTS"


def test_rejected_requests_are_audited(box: Sandbox) -> None:
    box.call("inventada", {})
    box.call("leer_archivo", {"ruta": "/etc/passwd"})
    entries = [e for e in box.audit.entries() if e["event"] == "request_rejected"]
    assert [(e["tool"], e["code"]) for e in entries] == [
        ("inventada", "UNKNOWN_TOOL"),
        ("leer_archivo", "PATH_REJECTED"),
    ]
    assert entries[0]["principal"]["agent"] == "main"


# --- ejecución ---------------------------------------------------------------------------------


def test_authorized_request_runs_and_returns_structured_result(box: Sandbox) -> None:
    result = box.call("buscar_archivos", {"termino": "INFORME", "limite": 5})
    assert result.ok and result.code is None
    assert result.data == [
        {"nombre": "informe.txt", "tipo": "Archivo", "ruta": str(box.home / "docs/informe.txt")}
    ]
    assert result.to_dict() == {"ok": True, "resultado": result.data}
    assert box.events() == ["decision", "executing", "executed"]


def test_unexpected_tool_failure_is_contained(box: Sandbox) -> None:
    tool = box.registry.get("buscar_archivos")
    with patch.object(tool, "execute", side_effect=RuntimeError("detalle interno")):
        result = box.call("buscar_archivos", {"termino": "x"})
    assert result.to_dict() == {
        "ok": False,
        "error": "No se pudo ejecutar la herramienta.",
        "codigo": "INTERNAL_ERROR",
    }
    assert box.events()[-1] == "failed"


def test_denied_request_never_reaches_the_tool(box: Sandbox) -> None:
    box.write(".ssh/id_ed25519", "clave privada")
    tool = box.registry.get("leer_archivo")
    with patch.object(tool, "execute") as execute:
        result = box.call("leer_archivo", {"ruta": "~/.ssh/id_ed25519"})
    execute.assert_not_called()
    assert not result.ok and result.code == "PROHIBITED"
    assert "Operación denegada" in (result.error or "")


def test_audit_failure_denies_the_request(box: Sandbox) -> None:
    tool = box.registry.get("leer_archivo")
    with (
        patch.object(box.audit, "record", side_effect=AuditError("sin disco")),
        patch.object(tool, "execute") as execute,
    ):
        result = box.call("leer_archivo", {"ruta": "docs/informe.txt"})
    execute.assert_not_called()
    assert result.code == "AUDIT_UNAVAILABLE"


# --- registro y esquemas -------------------------------------------------------------------------


def test_registry_rejects_duplicates_and_lists_tools(box: Sandbox) -> None:
    assert box.registry.names() == sorted(
        [
            "buscar_archivos",
            "crear_archivo",
            "enviar_a_papelera",
            "informacion_archivo",
            "leer_archivo",
            "listar_directorio",
            "listar_papelera",
            "modificar_archivo",
            "mover_archivo",
            "restaurar_de_papelera",
        ]
    )
    with pytest.raises(ValueError, match="duplicada"):
        box.registry.register(box.registry.get("leer_archivo"))  # type: ignore[arg-type]
    assert ToolRegistry().get("leer_archivo") is None


def test_definitions_follow_ollama_format_and_agent_permissions(box: Sandbox) -> None:
    definitions = box.router.definitions(box.principal)
    assert len(definitions) == 10
    search = next(d for d in definitions if d["function"]["name"] == "buscar_archivos")
    parameters = search["function"]["parameters"]
    assert search["type"] == "function" and search["function"]["description"]
    assert parameters["required"] == ["termino"] and parameters["additionalProperties"] is False
    assert parameters["properties"]["limite"] == {
        "default": 50,
        "description": "Número máximo de resultados.",
        "type": "integer",
    }
    assert "title" not in str(definitions)

    reader = box.principal.derive("lector", allowed_tools=READ_ONLY_TOOLS)
    visible = {d["function"]["name"] for d in box.router.definitions(reader)}
    assert visible == READ_ONLY_TOOLS and "crear_archivo" not in visible
    bound = box.router.for_principal(reader)
    assert len(bound.definitions()) == len(READ_ONLY_TOOLS)
    assert reader.max_risk is RiskLevel.R1
