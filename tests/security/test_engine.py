"""Motor de seguridad: autorización, confirmación, revalidación, lotes y auditoría."""

from __future__ import annotations

import threading
from collections.abc import Collection
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from jarvis.core.config import SecuritySettings
from jarvis.core.exceptions import AuditError, AuthorizationDenied, GrantError
from jarvis.security.approval import ApprovalRequest, GrantStore, Manifest
from jarvis.security.audit import AuditLog
from jarvis.security.engine import SecurityEngine
from jarvis.security.identity import Principal
from jarvis.security.operation import PATH, Operation, Resource
from jarvis.security.policy import SecurityPolicy
from jarvis.security.risk import Effect, RiskLevel

MAIN = Principal(user="joseph", session_id="s1")


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class ScriptedApprover:
    """Aprobador de prueba: responde lo que se le indique y anota lo que vio."""

    def __init__(self, answer: Any = True, manifest_answer: Collection[str] = ()) -> None:
        self.answer = answer
        self.manifest_answer = manifest_answer
        self.requests: list[ApprovalRequest] = []
        self.side_effect: Any = None

    def confirm(self, request: ApprovalRequest) -> Any:
        self.requests.append(request)
        if self.side_effect:
            self.side_effect()
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer

    def confirm_manifest(self, manifest: Manifest) -> Collection[str]:
        return self.manifest_answer


class Harness:
    def __init__(self, tmp_path: Path, approver: ScriptedApprover | None = None) -> None:
        self.clock = Clock()
        self.audit = AuditLog(tmp_path / "audit.jsonl", clock=self.clock)
        self.approver = approver
        self.engine = SecurityEngine(
            SecurityPolicy(SecuritySettings()),
            self.audit,
            approver=approver,
            clock=self.clock,
            grant_ttl_s=60,
            manifest_ttl_s=300,
            max_manifest_items=5,
        )
        self.executed: list[str] = []
        self.state = "v1"

    def run(self, operation: Operation, principal: Principal = MAIN, **kwargs: Any) -> str:
        def action() -> str:
            self.executed.append(operation.tool)
            return "hecho"

        return self.engine.run(principal, operation, action, state=lambda: self.state, **kwargs)

    def events(self) -> list[str]:
        return [entry["event"] for entry in self.audit.entries()]


def read_op(path: str = "Documentos/notas.txt") -> Operation:
    return Operation.create(
        tool="leer_archivo",
        effect=Effect.READ,
        base_risk=RiskLevel.R1,
        args={"ruta": path},
        resources=[Resource(PATH, path)],
    )


def write_op(path: str = "Documentos/nuevo.txt", content: str = "hola") -> Operation:
    return Operation.create(
        tool="crear_archivo",
        effect=Effect.CREATE,
        base_risk=RiskLevel.R2,
        args={"ruta": path, "contenido": content},
        resources=[Resource(PATH, path)],
    )


def denied(code: str) -> Any:
    return pytest.raises(AuthorizationDenied, check=lambda exc: exc.code == code)


# --- decisiones sin confirmación -------------------------------------------------------


def test_low_risk_runs_without_asking_and_is_audited(tmp_path: Path) -> None:
    approver = ScriptedApprover()
    h = Harness(tmp_path, approver)
    assert h.run(read_op()) == "hecho"
    assert approver.requests == []
    assert h.events() == ["decision", "executing", "executed"]
    entry = h.audit.entries()[0]
    assert entry["principal"] == {
        "user": "joseph",
        "session": "s1",
        "agent": "main",
        "parent": None,
    }
    assert (entry["tool"], entry["outcome"], entry["risk"]) == ("leer_archivo", "allow", "R1")
    assert entry["resources"] == [["path", "Documentos/notas.txt"]]
    assert h.audit.verify().ok


def test_prohibited_operation_is_denied_even_if_user_would_approve(tmp_path: Path) -> None:
    approver = ScriptedApprover(answer=True)
    h = Harness(tmp_path, approver)
    with denied("PROHIBITED"):
        h.run(read_op(".ssh/id_ed25519"))
    assert h.executed == [] and approver.requests == []  # R4 ni siquiera se pregunta
    assert h.events() == ["decision"]


def test_policy_failure_denies(tmp_path: Path) -> None:
    h = Harness(tmp_path, ScriptedApprover())
    with (
        patch.object(h.engine.policy, "evaluate", side_effect=RuntimeError("bug")),
        denied("INTERNAL_ERROR"),
    ):
        h.run(read_op())
    assert h.executed == []


def test_audit_failure_prevents_execution(tmp_path: Path) -> None:
    h = Harness(tmp_path, ScriptedApprover())
    with (
        patch.object(h.audit, "record", side_effect=AuditError("sin disco")),
        pytest.raises(AuditError),
    ):
        h.run(read_op())
    assert h.executed == []


def test_action_failure_is_audited_and_propagated(tmp_path: Path) -> None:
    h = Harness(tmp_path)

    def broken() -> None:
        raise OSError("disco lleno")

    with pytest.raises(OSError, match="disco lleno"):
        h.engine.run(MAIN, read_op(), broken)
    assert h.events() == ["decision", "executing", "failed"]
    assert "OSError: disco lleno" in h.audit.entries()[-1]["error"]


# --- confirmación individual -------------------------------------------------------------


def test_approved_operation_runs_once_and_grant_is_single_use(tmp_path: Path) -> None:
    approver = ScriptedApprover(answer=True)
    h = Harness(tmp_path, approver)
    assert h.run(write_op()) == "hecho"
    assert len(approver.requests) == 1
    request = approver.requests[0]
    assert request.risk is RiskLevel.R2 and request.operation.tool == "crear_archivo"
    assert h.events() == [
        "decision",
        "approval_requested",
        "approval_granted",
        "executing",
        "executed",
    ]
    # Repetir la misma operación exige una confirmación nueva.
    h.run(write_op())
    assert len(approver.requests) == 2 and h.executed == ["crear_archivo"] * 2


@pytest.mark.parametrize("answer", [False, None, "sí", 1, RuntimeError("canal roto")])
def test_anything_but_explicit_true_is_a_rejection(tmp_path: Path, answer: Any) -> None:
    h = Harness(tmp_path, ScriptedApprover(answer=answer))
    with denied("APPROVAL_REJECTED"):
        h.run(write_op())
    assert h.executed == []
    assert h.events() == ["decision", "approval_requested", "approval_rejected"]


def test_without_approver_or_non_interactive_nothing_is_asked(tmp_path: Path) -> None:
    h = Harness(tmp_path, approver=None)
    with denied("NO_GRANT"):
        h.run(write_op())
    approver = ScriptedApprover(answer=True)
    h2 = Harness(tmp_path / "b", approver)
    with denied("NO_GRANT"):
        h2.run(write_op(), interactive=False)
    assert approver.requests == [] and h.executed == [] and h2.executed == []


def test_late_confirmation_is_rejected(tmp_path: Path) -> None:
    approver = ScriptedApprover(answer=True)
    h = Harness(tmp_path, approver)
    approver.side_effect = lambda: setattr(h.clock, "now", h.clock.now + 61)
    with denied("APPROVAL_EXPIRED"):
        h.run(write_op())
    assert h.executed == []


# --- revalidación --------------------------------------------------------------------------


def test_resource_change_during_approval_invalidates_it(tmp_path: Path) -> None:
    approver = ScriptedApprover(answer=True)
    h = Harness(tmp_path, approver)
    approver.side_effect = lambda: setattr(h, "state", "v2")  # el recurso cambia mientras se decide
    with denied("STATE_CHANGED"):
        h.run(write_op())
    assert h.executed == []
    assert "grant_rejected" in h.events()


def test_policy_change_between_approval_and_execution_is_enforced(tmp_path: Path) -> None:
    approver = ScriptedApprover(answer=True)
    h = Harness(tmp_path, approver)
    stricter = SecurityPolicy(SecuritySettings(forbidden_paths=("Documentos",)))
    approver.side_effect = lambda: setattr(h.engine, "_policy", stricter)
    with denied("PROHIBITED"):
        h.run(write_op())
    assert h.executed == [] and "revalidation_failed" in h.events()


def test_state_check_failure_denies(tmp_path: Path) -> None:
    h = Harness(tmp_path, ScriptedApprover(answer=True))

    def broken_state() -> str:
        raise OSError("no se puede leer")

    with denied("STATE_UNAVAILABLE"):
        h.engine.run(MAIN, write_op(), lambda: "x", state=broken_state)


# --- vinculación de autorizaciones ------------------------------------------------------------


def grant_for(h: Harness, operation: Operation, principal: Principal = MAIN) -> None:
    manifest = h.engine.create_manifest(principal, [(operation, lambda: h.state)])
    h.engine.resolve_manifest(principal, manifest.id, ["1"])


def test_grant_is_bound_to_user_session_agent_and_arguments(tmp_path: Path) -> None:
    h = Harness(tmp_path)
    grant_for(h, write_op(content="hola"))
    other_session = Principal(user="joseph", session_id="s2")
    other_user = Principal(user="invitado", session_id="s1")
    subagent = MAIN.derive(
        "sub",
        allowed_tools=frozenset({"crear_archivo"}),
        max_risk=RiskLevel.R2,
        can_request_approval=True,
    )
    for principal in (other_session, other_user, subagent):
        with denied("NO_GRANT"):
            h.run(write_op(content="hola"), principal, interactive=False)
    for changed in (write_op(content="otro texto"), write_op(path="Documentos/otro.txt")):
        with denied("NO_GRANT"):
            h.run(changed, interactive=False)
    assert h.executed == []
    assert h.run(write_op(content="hola"), interactive=False) == "hecho"  # la original sí


def test_expired_revoked_and_used_grants_are_rejected(tmp_path: Path) -> None:
    h = Harness(tmp_path)
    grant_for(h, write_op("a.txt"))
    h.clock.now += 301
    with denied("GRANT_EXPIRED"):
        h.run(write_op("a.txt"), interactive=False)

    grant_for(h, write_op("b.txt"))
    assert h.engine.revoke_all(session_id="s1") == 1
    with denied("GRANT_REVOKED"):
        h.run(write_op("b.txt"), interactive=False)
    assert h.engine.revoke_all(session_id="s1") == 0

    grant_for(h, write_op("c.txt"))
    h.run(write_op("c.txt"), interactive=False)
    with denied("GRANT_USED"):
        h.run(write_op("c.txt"), interactive=False)
    assert h.executed == ["crear_archivo"]
    assert "grants_revoked" in h.events()


def test_single_grant_cannot_be_spent_twice_concurrently(tmp_path: Path) -> None:
    store = GrantStore()
    operation = write_op()
    store.issue(MAIN, operation, state_token="v1", risk=RiskLevel.R2, ttl_s=60)
    results: list[str] = []
    barrier = threading.Barrier(8)

    def spend() -> None:
        barrier.wait()
        try:
            store.consume(MAIN, operation, state_token="v1", risk=RiskLevel.R2)
            results.append("ok")
        except GrantError:
            results.append("no")

    threads = [threading.Thread(target=spend) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count("ok") == 1


def test_grant_store_revoke_purge_and_risk_increase() -> None:
    clock = Clock()
    store = GrantStore(clock=clock)
    operation = write_op()
    grant = store.issue(MAIN, operation, state_token="v1", risk=RiskLevel.R2, ttl_s=10)
    with pytest.raises(GrantError, match="RISK_INCREASED"):
        store.consume(MAIN, operation, state_token="v1", risk=RiskLevel.R3)
    assert store.revoke(grant.id) is False  # ya quedó invalidada
    second = store.issue(MAIN, operation, state_token="v1", risk=RiskLevel.R2, ttl_s=10)
    assert store.has_valid(MAIN, operation, state_token="v1")
    assert not store.has_valid(MAIN, operation, state_token="v2")
    assert store.revoke(second.id) is True and store.revoke("no-existe") is False
    assert store.purge() == 2


# --- lotes ---------------------------------------------------------------------------------


def batch(h: Harness) -> tuple[Manifest, list[Operation]]:
    operations = [write_op("a.txt"), write_op("b.txt"), read_op("c.txt"), write_op(".ssh/x")]
    manifest = h.engine.create_manifest(MAIN, [(op, lambda: h.state) for op in operations])
    return manifest, operations


def test_manifest_evaluates_each_item_individually(tmp_path: Path) -> None:
    h = Harness(tmp_path)
    manifest, _ = batch(h)
    assert [(i.id, i.decision.outcome.value, i.approvable) for i in manifest.items] == [
        ("1", "require_approval", True),
        ("2", "require_approval", True),
        ("3", "allow", False),
        ("4", "deny", False),
    ]
    assert h.events() == ["manifest_created"]


def test_manifest_partial_approval(tmp_path: Path) -> None:
    h = Harness(tmp_path)
    manifest, operations = batch(h)
    grants = h.engine.resolve_manifest(MAIN, manifest.id, ["2"])
    assert len(grants) == 1 and grants[0].manifest_id == manifest.id
    with denied("NO_GRANT"):
        h.run(operations[0], interactive=False)  # no aprobada
    assert h.run(operations[1], interactive=False) == "hecho"  # aprobada
    assert h.run(operations[2], interactive=False) == "hecho"  # no necesitaba aprobación
    with denied("PROHIBITED"):
        h.run(operations[3], interactive=False)
    resolved = next(e for e in h.audit.entries() if e["event"] == "manifest_resolved")
    assert resolved["approved"] == ["2"] and resolved["rejected"] == ["1"]


def test_manifest_approve_all_and_none(tmp_path: Path) -> None:
    h = Harness(tmp_path)
    manifest, operations = batch(h)
    assert len(h.engine.resolve_manifest(MAIN, manifest.id, ["1", "2"])) == 2
    assert h.run(operations[0], interactive=False) == h.run(operations[1], interactive=False)

    manifest2, operations2 = batch(h)
    assert h.engine.resolve_manifest(MAIN, manifest2.id, []) == []
    with denied("GRANT_USED"):  # la única autorización que hubo ya se gastó
        h.run(operations2[0], interactive=False)


def test_manifest_is_closed_after_resolution(tmp_path: Path) -> None:
    h = Harness(tmp_path)
    manifest, _ = batch(h)
    h.engine.resolve_manifest(MAIN, manifest.id, ["1"])
    with pytest.raises(GrantError, match="MANIFEST_CLOSED"):
        h.engine.resolve_manifest(MAIN, manifest.id, ["2"])  # no se amplía después
    with pytest.raises(AttributeError):
        manifest.items.append(None)  # type: ignore[attr-defined]


def test_manifest_rejects_unknown_or_non_approvable_items_without_granting(tmp_path: Path) -> None:
    h = Harness(tmp_path)
    manifest, operations = batch(h)
    for bad in (["1", "9"], ["3"], ["4"]):
        with pytest.raises(GrantError, match="MANIFEST_INVALID_ITEMS"):
            h.engine.resolve_manifest(MAIN, manifest.id, bad)
    with denied("NO_GRANT"):
        h.run(operations[0], interactive=False)


def test_manifest_binding_expiry_tampering_and_size(tmp_path: Path) -> None:
    h = Harness(tmp_path)
    manifest, _ = batch(h)
    with pytest.raises(GrantError, match="MANIFEST_MISMATCH"):
        h.engine.resolve_manifest(Principal(user="joseph", session_id="s2"), manifest.id, ["1"])
    with pytest.raises(GrantError, match="MANIFEST_UNKNOWN"):
        h.engine.resolve_manifest(MAIN, "no-existe", ["1"])

    object.__setattr__(manifest, "items", (*manifest.items, manifest.items[0]))
    with pytest.raises(GrantError, match="MANIFEST_TAMPERED"):
        h.engine.resolve_manifest(MAIN, manifest.id, ["1"])

    late, _ = batch(h)
    h.clock.now += 301
    with pytest.raises(GrantError, match="MANIFEST_EXPIRED"):
        h.engine.resolve_manifest(MAIN, late.id, ["1"])

    with pytest.raises(GrantError, match="MANIFEST_EMPTY"):
        h.engine.create_manifest(MAIN, [])
    with pytest.raises(GrantError, match="MANIFEST_TOO_LARGE"):
        h.engine.create_manifest(MAIN, [(write_op(f"{n}.txt"), lambda: "") for n in range(6)])


def test_manifest_items_are_revalidated_individually(tmp_path: Path) -> None:
    h = Harness(tmp_path)
    states = {"a.txt": "v1", "b.txt": "v1"}
    operations = [write_op("a.txt"), write_op("b.txt")]
    manifest = h.engine.create_manifest(
        MAIN, [(op, lambda op=op: states[op.args["ruta"]]) for op in operations]
    )
    h.engine.resolve_manifest(MAIN, manifest.id, ["1", "2"])
    states["a.txt"] = "v2"  # solo cambia el primero

    def run(op: Operation) -> str:
        return h.engine.run(
            MAIN, op, lambda: "hecho", state=lambda: states[op.args["ruta"]], interactive=False
        )

    with denied("STATE_CHANGED"):
        run(operations[0])
    assert run(operations[1]) == "hecho"


def test_ask_manifest_uses_the_approver_and_survives_its_failure(tmp_path: Path) -> None:
    approver = ScriptedApprover(manifest_answer=["1"])
    h = Harness(tmp_path, approver)
    manifest, _ = batch(h)
    assert len(h.engine.ask_manifest(MAIN, manifest)) == 1

    manifest2, _ = batch(h)
    with patch.object(approver, "confirm_manifest", side_effect=RuntimeError("roto")):
        assert h.engine.ask_manifest(MAIN, manifest2) == []
    assert h.engine.revoke_all(manifest_id=manifest.id) == 1
    assert h.audit.verify().ok
