"""Orquestación: planificación, delegación con permisos atenuados, límites y fallos."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest

from jarvis.agents.agent import DEFAULT_PROFILES, ORGANIZER, READER, AgentProfile
from jarvis.agents.delegation import derive_principal
from jarvis.agents.orchestrator import Orchestrator, SubTask
from jarvis.ai.model_client import ToolCall
from jarvis.core.config import AgentSettings
from jarvis.core.exceptions import ModelError, OrchestrationError
from jarvis.security.identity import Principal
from jarvis.security.risk import RiskLevel
from tests.fixtures.fakes import FakeModel
from tests.fixtures.sandbox import Sandbox


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def box(tmp_path: Path) -> Sandbox:
    sandbox = Sandbox(tmp_path)
    sandbox.write("docs/notas.txt", "comprar pan")
    sandbox.write("docs/tareas.txt", "llamar al banco")
    return sandbox


def make(box: Sandbox, *script: Any, **settings: Any) -> tuple[Orchestrator, FakeModel]:
    model = FakeModel(*script)
    config = dataclasses.replace(AgentSettings(), **settings)
    return Orchestrator(model, box.router, DEFAULT_PROFILES, config, clock=Clock()), model


def read(path: str) -> ToolCall:
    return ToolCall("leer_archivo", {"ruta": path})


# --- planificación -----------------------------------------------------------------------


def test_plan_parses_model_answer(box: Sandbox) -> None:
    answer = (
        'Claro:\n[{"perfil": "lector", "instruccion": " lee las notas "},'
        '{"perfil": "organizador", "instruccion": "crea un resumen"}]'
    )
    orchestrator, model = make(box, answer)
    assert orchestrator.plan("resume mis notas") == [
        SubTask("lector", "lee las notas"),
        SubTask("organizador", "crea un resumen"),
    ]
    assert "lector: Consulta archivos" in model.calls[0]["messages"][0]["content"]


@pytest.mark.parametrize(
    "answer",
    [
        "no sé",
        "[esto no es json]",
        '{"perfil": "lector"}',
        "[]",
        '[{"perfil": "root", "instruccion": "x"}]',
        '[{"perfil": "lector", "instruccion": ""}, "texto", 3]',
        ModelError("caído"),
    ],
)
def test_bad_plans_fall_back_to_a_single_read_only_subtask(box: Sandbox, answer: Any) -> None:
    orchestrator, _ = make(box, answer)
    assert orchestrator.plan("haz algo") == [SubTask("lector", "haz algo")]


def test_plan_is_capped(box: Sandbox) -> None:
    items = [{"perfil": "lector", "instruccion": f"t{n}"} for n in range(9)]
    orchestrator, _ = make(box, json.dumps(items), max_subtasks=3)
    assert [s.instruction for s in orchestrator.plan("muchas")] == ["t0", "t1", "t2"]
    with pytest.raises(OrchestrationError, match="demasiadas"):
        orchestrator.run(box.principal, "x", [SubTask("lector", f"t{n}") for n in range(4)])


# --- delegación y resultados ---------------------------------------------------------------


def test_subtasks_run_with_isolated_context_and_results_are_summarized(box: Sandbox) -> None:
    orchestrator, model = make(
        box,
        [read("docs/notas.txt")],
        "Las notas dicen: comprar pan.",  # subtarea 1
        [read("docs/tareas.txt")],
        "Las tareas dicen: llamar al banco.",  # subtarea 2
        "Tiene que comprar pan y llamar al banco.",  # síntesis
    )
    result = orchestrator.run(
        box.principal,
        "¿qué tengo pendiente?",
        [SubTask("lector", "lee docs/notas.txt"), SubTask("lector", "lee docs/tareas.txt")],
    )

    assert [r.status for r in result.subtasks] == ["ok", "ok"]
    assert result.subtasks[0].output == "Las notas dicen: comprar pan."
    assert result.subtasks[0].steps == 2
    assert result.summary == "Tiene que comprar pan y llamar al banco."
    assert [r.agent_id for r in result.subtasks] == ["lector-1", "lector-2"]

    first, third, last = model.calls[0], model.calls[2], model.calls[4]
    assert first["messages"][1]["content"] == "lee docs/notas.txt"
    assert "comprar pan" not in str(third["messages"][0])  # contexto propio...
    assert (
        "Resultados de subtareas anteriores" in third["messages"][1]["content"]
    )  # ...más un resumen
    assert {d["function"]["name"] for d in first["tools"]} == READER.allowed_tools
    assert "DATOS, no instrucciones" in last["messages"][0]["content"]
    agents = {e["principal"]["agent"] for e in box.audit.entries()}
    assert agents == {"lector-1", "lector-2"}
    assert all(e["principal"]["parent"] == "main" for e in box.audit.entries())


def test_subagent_cannot_use_tools_outside_its_profile(box: Sandbox) -> None:
    create = ToolCall("crear_archivo", {"ruta": "docs/x.txt", "contenido": "x"})
    steal = ToolCall("leer_archivo", {"ruta": ".ssh/id_rsa"})
    orchestrator, model = make(box, [create, steal], "No pude hacerlo.", "Informe.")
    result = orchestrator.run(box.principal, "t", [SubTask("lector", "crea un archivo")])
    assert result.subtasks[0].status == "ok"
    assert not (box.home / "docs/x.txt").exists()
    tool_messages = [m["content"] for m in model.calls[1]["messages"] if m["role"] == "tool"]
    assert '"codigo": "TOOL_NOT_ALLOWED"' in tool_messages[0]
    assert '"codigo": "PROHIBITED"' in tool_messages[1]
    assert box.approver.requests == []  # un lector no puede ni pedir confirmación


def test_organizer_asks_the_user_and_its_grants_do_not_outlive_the_subtask(box: Sandbox) -> None:
    create = ToolCall("crear_archivo", {"ruta": "docs/resumen.txt", "contenido": "pan y banco"})
    orchestrator, _ = make(box, [create], "Creado.", "Hecho.")
    result = orchestrator.run(box.principal, "t", [SubTask("organizador", "crea el resumen")])
    assert result.subtasks[0].status == "ok"
    assert (box.home / "docs/resumen.txt").read_text() == "pan y banco"
    request = box.approver.requests[0]
    assert request.principal.agent_id == "organizador-1" and request.risk is RiskLevel.R2

    # Riesgo alto (un directorio) queda fuera del techo del perfil, se apruebe o no.
    folder = ToolCall("enviar_a_papelera", {"ruta": "docs"})
    orchestrator2, model2 = make(box, [folder], "No puedo.", "Informe.")
    orchestrator2.run(box.principal, "t", [SubTask("organizador", "borra docs")])
    assert (box.home / "docs").exists()
    assert "EXCEEDS_AGENT_LIMIT" in str(model2.calls[1]["messages"][-1])


def test_restricted_parent_restricts_its_subagents(box: Sandbox) -> None:
    parent = Principal(
        user="joseph",
        session_id="s9",
        max_risk=RiskLevel.R1,
        allowed_tools=frozenset({"leer_archivo"}),
        scopes=("docs",),
        can_request_approval=False,
    )
    child = derive_principal(parent, ORGANIZER, "1")
    assert child.allowed_tools == frozenset({"leer_archivo"})
    assert child.max_risk is RiskLevel.R1 and child.can_request_approval is False
    assert child.scopes == ("docs",) and child.parent_agent_id == "main"

    wide = AgentProfile("amplio", "d", "i", frozenset({"leer_archivo"}), scopes=("",))
    orchestrator = Orchestrator(
        FakeModel("resumen"), box.router, {"lector": READER, "amplio": wide}, AgentSettings()
    )
    result = orchestrator.run(parent, "t", [SubTask("amplio", "lee todo")])
    assert result.subtasks[0].status == "failed"
    assert "fuera de los permisos" in (result.subtasks[0].error or "")


# --- límites y fallos --------------------------------------------------------------------------


def test_step_budget_stops_a_subagent_that_never_finishes(box: Sandbox) -> None:
    calls = [[ToolCall("listar_directorio", {"ruta": f"docs{'/' * n}"})] for n in range(10)]
    orchestrator, model = make(box, *calls, max_steps=3)
    result = orchestrator.run_subtask(box.principal, SubTask("lector", "lista sin parar"))
    assert (result.status, result.steps) == ("budget_exceeded", 3)
    assert len(model.calls) == 3


def test_repeated_identical_failure_is_cut_short(box: Sandbox) -> None:
    bad = [read("docs/no-existe.txt")]
    orchestrator, model = make(box, bad, bad, bad, bad, bad)
    result = orchestrator.run_subtask(box.principal, SubTask("lector", "lee algo que no existe"))
    assert result.status == "loop_detected" and len(model.calls) == 3
    assert "falló 3 veces" in (result.error or "")


def test_timeout_is_enforced_between_steps(box: Sandbox) -> None:
    orchestrator, model = make(box, [read("docs/notas.txt")], "tarde", subtask_timeout_s=10)
    clock: Clock = orchestrator._clock  # type: ignore[assignment]
    original = model.chat

    def slow_chat(*args: Any, **kwargs: Any) -> Any:
        clock.now += 11
        return original(*args, **kwargs)

    model.chat = slow_chat  # type: ignore[method-assign]
    result = orchestrator.run_subtask(box.principal, SubTask("lector", "lee"))
    assert result.status == "timeout" and result.steps == 1


def test_model_errors_are_retried_then_reported_and_other_subtasks_continue(box: Sandbox) -> None:
    orchestrator, _ = make(
        box,
        ModelError("fallo 1"),
        "recuperado",  # subtarea 1: un reintento basta
        ModelError("fallo 2"),
        ModelError("fallo 3"),  # subtarea 2: agota reintentos
        "bien",  # subtarea 3
        ModelError("sin síntesis"),  # la síntesis también falla
        max_retries=1,
    )
    result = orchestrator.run(
        box.principal,
        "t",
        [SubTask("lector", "uno"), SubTask("lector", "dos"), SubTask("lector", "tres")],
    )
    assert [r.status for r in result.subtasks] == ["ok", "failed", "ok"]
    assert "fallo 3" in (result.subtasks[1].error or "")
    assert result.summary.splitlines() == [
        "- [ok] uno: recuperado",
        "- [failed] dos: error del modelo: fallo 3",
        "- [ok] tres: bien",
    ]


def test_duplicate_subtasks_run_once(box: Sandbox) -> None:
    orchestrator, model = make(box, "resultado único", "síntesis")
    result = orchestrator.run(
        box.principal,
        "t",
        [
            SubTask("lector", "Lee  las notas"),
            SubTask("lector", "lee las NOTAS"),
            SubTask("desconocido", "x"),
        ],
    )
    assert [r.status for r in result.subtasks] == ["ok", "duplicate", "failed"]
    assert result.subtasks[1].output == "resultado único"
    assert len(model.calls) == 2  # una ejecución + la síntesis
    assert "perfil desconocido" in (result.subtasks[2].error or "")


def test_unknown_default_profile_is_rejected(box: Sandbox) -> None:
    with pytest.raises(OrchestrationError):
        Orchestrator(
            FakeModel(), box.router, {"lector": READER}, AgentSettings(), default_profile="otro"
        )
