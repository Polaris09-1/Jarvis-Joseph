"""Riesgo, identidad, operación y política."""

from __future__ import annotations

import dataclasses

import pytest

from jarvis.core.config import SecuritySettings
from jarvis.security.identity import Principal, new_session_id
from jarvis.security.operation import MEMORY, PATH, Operation, Resource
from jarvis.security.policy import Outcome, SecurityPolicy
from jarvis.security.risk import Effect, RiskLevel

MAIN = Principal(user="joseph", session_id="s1")


def op(
    tool: str = "leer_archivo",
    effect: Effect = Effect.READ,
    risk: RiskLevel = RiskLevel.R1,
    path: str | None = "Documentos/notas.txt",
    **args: object,
) -> Operation:
    resources = [Resource(PATH, path)] if path is not None else []
    return Operation.create(
        tool=tool, effect=effect, base_risk=risk, args={"ruta": path, **args}, resources=resources
    )


@pytest.fixture
def policy() -> SecurityPolicy:
    return SecurityPolicy(SecuritySettings(), internal_paths=[".local/share/jarvis"])


# --- riesgo --------------------------------------------------------------------------


def test_risk_levels_are_ordered_and_parse() -> None:
    assert RiskLevel.R0 < RiskLevel.R1 < RiskLevel.R2 < RiskLevel.R3 < RiskLevel.R4
    assert RiskLevel.parse("r2") is RiskLevel.R2 and RiskLevel.parse(3) is RiskLevel.R3
    assert RiskLevel.R4.label == "prohibido"
    for bad in ("R9", "alto", True):
        with pytest.raises(ValueError):
            RiskLevel.parse(bad)  # type: ignore[arg-type]
    assert not Effect.READ.mutating and not Effect.INSPECT.mutating
    assert all(e.mutating for e in (Effect.CREATE, Effect.MODIFY, Effect.MOVE, Effect.DELETE))


# --- operación ------------------------------------------------------------------------


def test_fingerprint_changes_with_any_relevant_parameter() -> None:
    base = op(contenido="hola")
    assert base.fingerprint == op(contenido="hola").fingerprint
    different = [
        op(contenido="adiós"),
        op(path="Documentos/otro.txt", contenido="hola"),
        op(tool="crear_archivo", contenido="hola"),
        op(effect=Effect.MODIFY, contenido="hola"),
        op(contenido="hola", extra=1),
    ]
    assert len({base.fingerprint, *(o.fingerprint for o in different)}) == 6


def test_operation_is_isolated_from_later_changes_to_the_arguments() -> None:
    args = {"ruta": "a.txt", "lista": [1, 2]}
    operation = Operation.create(tool="t", effect=Effect.READ, base_risk=RiskLevel.R1, args=args)
    before = operation.fingerprint
    args["lista"].append(3)  # type: ignore[attr-defined]
    args["ruta"] = "b.txt"
    assert operation.args == {"ruta": "a.txt", "lista": [1, 2]}
    assert operation.fingerprint == before
    with pytest.raises(dataclasses.FrozenInstanceError):
        operation.tool = "otra"  # type: ignore[misc]


def test_audit_args_replace_long_text_with_its_hash() -> None:
    operation = op(contenido="x" * 5000, corto="visible")
    safe = operation.audit_args()
    assert safe["corto"] == "visible"
    assert safe["contenido"]["chars"] == 5000 and len(safe["contenido"]["sha256"]) == 64


def test_non_serializable_arguments_are_rejected() -> None:
    with pytest.raises(TypeError):
        Operation.create(tool="t", effect=Effect.READ, base_risk=RiskLevel.R0, args={"x": object()})


# --- identidad -------------------------------------------------------------------------


def test_subagent_permissions_can_only_shrink() -> None:
    parent = Principal(
        user="joseph",
        session_id="s1",
        max_risk=RiskLevel.R2,
        allowed_tools=frozenset({"leer_archivo", "listar_directorio"}),
        scopes=("Documentos",),
    )
    child = parent.derive(
        "investigador",
        allowed_tools=frozenset({"leer_archivo", "crear_archivo"}),
        max_risk=RiskLevel.R3,
        can_request_approval=True,
    )
    assert child.allowed_tools == frozenset({"leer_archivo"})  # intersección
    assert child.max_risk is RiskLevel.R2  # no supera al padre
    assert child.parent_agent_id == "main" and child.session_id == "s1"
    assert child.scopes == ("Documentos",)
    assert child.binding != parent.binding

    default = MAIN.derive("lector", allowed_tools=frozenset({"leer_archivo"}))
    assert default.max_risk is RiskLevel.R1 and default.can_request_approval is False

    with pytest.raises(ValueError, match="fuera de los permisos"):
        parent.derive("x", allowed_tools=frozenset(), scopes=("Descargas",))
    with pytest.raises(ValueError, match="identificador propio"):
        parent.derive("main", allowed_tools=frozenset())
    narrowed = parent.derive("y", allowed_tools=frozenset(), scopes=("Documentos/trabajo",))
    assert narrowed.covers("Documentos/trabajo/a.txt") and not narrowed.covers("Documentos/a.txt")
    assert not narrowed.covers("Documentos/trabajo2")


def test_principal_invariants() -> None:
    with pytest.raises(ValueError, match="R4"):
        Principal(user="j", session_id="s", max_risk=RiskLevel.R4)
    with pytest.raises(ValueError, match="lista explícita"):
        Principal(user="j", session_id="s", agent_id="sub")
    with pytest.raises(ValueError, match="alcance"):
        Principal(user="j", session_id="s", scopes=("../fuera",))
    with pytest.raises(ValueError):
        Principal(user="", session_id="s")
    assert len(new_session_id()) == 32 and new_session_id() != new_session_id()


# --- política: clasificación de rutas ---------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        ".ssh/id_ed25519",
        ".SSH/config",
        "proyectos/app/.git/config",
        "proyectos/.env",
        "proyectos/.env.local",
        "copias/id_rsa",
        "docs/mis-credentials.txt",
        "Secretos/plan.txt",
        "claves/servidor.pem",
        "claves/SERVIDOR.KEY",
        "x/cert.p12",
        ".gnupg",
        ".aws/config",
        ".cache/x",
        "app/node_modules/pkg/index.js",
        ".venv/bin/python",
        ".mozilla/firefox/perfil/logins.json",
        ".config/gh/hosts.yml",
        ".local/share/keyrings/x",
        ".local/share/jarvis/audit/audit.jsonl",
        ".LOCAL/share/jarvis/recuerdos.json",
        "../fuera",
        "a/../b",
        "/etc/passwd",
        "a//b",
        "a/./b",
        "a\x00b",
    ],
)
def test_protected_and_invalid_paths_are_prohibited(policy: SecurityPolicy, path: str) -> None:
    for effect in (Effect.INSPECT, Effect.READ, Effect.MODIFY):
        decision = policy.evaluate(MAIN, op(effect=effect, path=path))
        assert decision.outcome is Outcome.DENY and decision.risk is RiskLevel.R4, (path, effect)
        assert decision.code == "PROHIBITED"


def test_sensitive_areas_raise_reads_to_r3(policy: SecurityPolicy) -> None:
    for path in (".config/niri/config.kdl", ".bashrc", ".local/bin/script", ".CONFIG/x"):
        decision = policy.evaluate(MAIN, op(path=path))
        assert (decision.outcome, decision.risk) == (Outcome.REQUIRE_APPROVAL, RiskLevel.R3), path


def test_directory_operations_over_protected_content(policy: SecurityPolicy) -> None:
    # Mover o retirar un directorio que contiene rutas protegidas está prohibido...
    for path in ("", ".config", ".local", ".local/share"):
        decision = policy.evaluate(MAIN, op("mover", Effect.MOVE, RiskLevel.R2, path))
        assert decision.outcome is Outcome.DENY and decision.risk is RiskLevel.R4, path
    # ...pero listar la raíz es informativo.
    listing = policy.evaluate(MAIN, op("listar_directorio", Effect.INSPECT, RiskLevel.R0, ""))
    assert (listing.outcome, listing.risk) == (Outcome.ALLOW, RiskLevel.R0)


# --- política: decisión ------------------------------------------------------------------


def test_decision_matrix_for_main_agent(policy: SecurityPolicy) -> None:
    cases = [
        (op("listar_directorio", Effect.INSPECT, RiskLevel.R0), Outcome.ALLOW, RiskLevel.R0),
        (op("leer_archivo", Effect.READ, RiskLevel.R1), Outcome.ALLOW, RiskLevel.R1),
        (op("crear_archivo", Effect.CREATE, RiskLevel.R2), Outcome.REQUIRE_APPROVAL, RiskLevel.R2),
        (op("mover", Effect.MOVE, RiskLevel.R3), Outcome.REQUIRE_APPROVAL, RiskLevel.R3),
        (op("x", Effect.READ, RiskLevel.R4), Outcome.DENY, RiskLevel.R4),
    ]
    for operation, outcome, risk in cases:
        decision = policy.evaluate(MAIN, operation)
        assert (decision.outcome, decision.risk) == (outcome, risk), operation.tool


def test_mutating_operations_are_never_auto_allowed(policy: SecurityPolicy) -> None:
    lying_tool = op("crear_archivo", Effect.CREATE, RiskLevel.R0)
    decision = policy.evaluate(MAIN, lying_tool)
    assert (decision.outcome, decision.risk) == (Outcome.REQUIRE_APPROVAL, RiskLevel.R2)


def test_auto_allow_can_be_lowered_but_never_raised() -> None:
    strict = SecurityPolicy(SecuritySettings(auto_allow_max_risk="R0"))
    assert strict.evaluate(MAIN, op()).outcome is Outcome.REQUIRE_APPROVAL
    with pytest.raises(ValueError):
        SecurityPolicy(SecuritySettings(auto_allow_max_risk="R2"))


def test_subagent_limits(policy: SecurityPolicy) -> None:
    reader = MAIN.derive(
        "lector", allowed_tools=frozenset({"leer_archivo", "crear_archivo"}), scopes=("Documentos",)
    )
    assert policy.evaluate(reader, op()).outcome is Outcome.ALLOW
    assert policy.evaluate(reader, op("listar_directorio")).code == "TOOL_NOT_ALLOWED"
    assert policy.evaluate(reader, op(path="Descargas/x.txt")).code == "OUT_OF_SCOPE"
    assert (
        policy.evaluate(reader, op("crear_archivo", Effect.CREATE, RiskLevel.R2)).code
        == "EXCEEDS_AGENT_LIMIT"
    )
    writer = MAIN.derive(
        "escritor", allowed_tools=frozenset({"crear_archivo"}), max_risk=RiskLevel.R2
    )
    assert (
        policy.evaluate(writer, op("crear_archivo", Effect.CREATE, RiskLevel.R2)).code
        == "APPROVAL_UNAVAILABLE"
    )


def test_unknown_resource_kinds_are_denied_and_memory_has_no_path_rules(
    policy: SecurityPolicy,
) -> None:
    strange = Operation.create(
        tool="t",
        effect=Effect.READ,
        base_risk=RiskLevel.R0,
        args={},
        resources=[Resource("socket", "x")],
    )
    assert policy.evaluate(MAIN, strange).code == "UNKNOWN_RESOURCE"
    memory = Operation.create(
        tool="recordar",
        effect=Effect.CREATE,
        base_risk=RiskLevel.R2,
        args={"texto": "x"},
        resources=[Resource(MEMORY, "recuerdos")],
    )
    assert policy.evaluate(MAIN, memory).outcome is Outcome.REQUIRE_APPROVAL
