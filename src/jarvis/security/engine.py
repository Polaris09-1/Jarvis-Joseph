"""Motor central de seguridad.

Es el único camino por el que una herramienta puede ejecutarse::

    evaluate -> (confirmación humana) -> revalidación -> ejecución -> auditoría

Principios que aplica:

* **Denegar ante la duda.** Cualquier error al evaluar, al consultar el estado
  de un recurso, al pedir confirmación o al auditar termina en denegación.
* **Lo aprobado es lo ejecutado.** La autorización está ligada a la huella de
  la operación y al estado de sus recursos; justo antes de ejecutar se vuelve
  a evaluar la política y se vuelve a leer el estado.
* **Sin registro no hay acción.** Si no se puede escribir en la auditoría
  antes de ejecutar, no se ejecuta.

El motor no sabe qué hace cada herramienta: recibe una :class:`Operation`
(qué se quiere hacer), una función ``state`` (cómo están ahora los recursos) y
una función ``action`` (hacerlo).
"""

from __future__ import annotations

import secrets
import threading
import time
from collections.abc import Callable, Collection, Sequence
from typing import Any, TypeVar

from jarvis.core.exceptions import AuditError, AuthorizationDenied, GrantError
from jarvis.core.logging import get_logger
from jarvis.security.approval import (
    ApprovalRequest,
    Approver,
    Grant,
    GrantStore,
    Manifest,
    ManifestItem,
)
from jarvis.security.audit import AuditLog
from jarvis.security.identity import Principal
from jarvis.security.operation import Operation
from jarvis.security.policy import Decision, Outcome, SecurityPolicy
from jarvis.security.risk import RiskLevel

log = get_logger("security.engine")
T = TypeVar("T")

StateFn = Callable[[], str]


def _no_state() -> str:
    return ""


class SecurityEngine:
    """Decide, pide confirmación, revalida, ejecuta y audita."""

    def __init__(
        self,
        policy: SecurityPolicy,
        audit: AuditLog,
        *,
        approver: Approver | None = None,
        grants: GrantStore | None = None,
        grant_ttl_s: float = 120.0,
        manifest_ttl_s: float = 300.0,
        max_manifest_items: int = 50,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._policy = policy
        self._audit = audit
        self._approver = approver
        self._clock = clock
        self._grants = grants or GrantStore(clock=clock)
        self._grant_ttl_s = grant_ttl_s
        self._manifest_ttl_s = manifest_ttl_s
        self._max_manifest_items = max_manifest_items
        self._manifests: dict[str, Manifest] = {}
        self._lock = threading.Lock()

    @property
    def policy(self) -> SecurityPolicy:
        return self._policy

    # -- evaluación ----------------------------------------------------------

    def evaluate(self, principal: Principal, operation: Operation) -> Decision:
        """Decisión de la política. Un fallo interno se convierte en denegación."""
        try:
            return self._policy.evaluate(principal, operation)
        except Exception as exc:
            log.error("fallo al evaluar la política", extra={"error": repr(exc)})
            return Decision(
                Outcome.DENY,
                RiskLevel.R4,
                "INTERNAL_ERROR",
                ("error interno al evaluar la política",),
            )

    # -- ejecución -----------------------------------------------------------

    def run(
        self,
        principal: Principal,
        operation: Operation,
        action: Callable[[], T],
        *,
        state: StateFn = _no_state,
        interactive: bool = True,
    ) -> T:
        """Ejecuta ``action`` solo si la operación está permitida y autorizada.

        Args:
            principal: quién lo pide.
            operation: qué pide, tal como se evaluará, aprobará y auditará.
            action: función que realiza la operación.
            state: devuelve una cadena que resume el estado actual de los
                recursos. Si cambia entre la aprobación y la ejecución, la
                autorización deja de valer.
            interactive: si es ``False`` no se pregunta al usuario; solo sirve
                una autorización ya emitida (por ejemplo, de un manifiesto).

        Raises:
            AuthorizationDenied: la operación no se ejecutó. ``code`` indica por qué.
            AuditError: no se pudo registrar la operación; tampoco se ejecutó.
            Exception: cualquier error de ``action`` se propaga tras auditarse.
        """
        decision = self.evaluate(principal, operation)
        self._record(
            "decision",
            principal,
            operation,
            outcome=decision.outcome.value,
            risk=decision.risk.name,
            code=decision.code,
            reasons=list(decision.reasons),
        )
        if decision.outcome is Outcome.DENY:
            raise AuthorizationDenied(decision.code, decision.reasons)

        grant_id: str | None = None
        if decision.outcome is Outcome.REQUIRE_APPROVAL:
            grant_id = self._authorize(principal, operation, decision, state, interactive)

        self._record("executing", principal, operation, risk=decision.risk.name, grant=grant_id)
        try:
            result = action()
        except Exception as exc:
            self._record_after("failed", principal, operation, error=f"{type(exc).__name__}: {exc}")
            raise
        self._record_after("executed", principal, operation, grant=grant_id)
        return result

    def _authorize(
        self,
        principal: Principal,
        operation: Operation,
        decision: Decision,
        state: StateFn,
        interactive: bool,
    ) -> str:
        """Obtiene y gasta una autorización. Devuelve su identificador."""
        token = self._read_state(principal, operation, state)

        if not self._grants.has_valid(principal, operation, state_token=token):
            if not interactive or self._approver is None:
                # Sin canal de confirmación solo vale una autorización previa;
                # si no la hay, _consume lanza con el motivo exacto.
                return self._consume(principal, operation, token, decision.risk).id
            request = ApprovalRequest(
                id=secrets.token_hex(8),
                principal=principal,
                operation=operation,
                risk=decision.risk,
                reasons=decision.reasons,
                expires_at=self._clock() + self._grant_ttl_s,
            )
            self._record("approval_requested", principal, operation, request=request.id)
            try:
                approved = self._approver.confirm(request)
            except Exception as exc:
                log.error("fallo del canal de confirmación", extra={"error": repr(exc)})
                approved = False
            if approved is not True:
                self._record("approval_rejected", principal, operation, request=request.id)
                raise AuthorizationDenied(
                    "APPROVAL_REJECTED", ("el usuario no aprobó la operación",)
                )
            if self._clock() >= request.expires_at:
                self._record("approval_expired", principal, operation, request=request.id)
                raise AuthorizationDenied("APPROVAL_EXPIRED", ("la confirmación llegó tarde",))
            issued = self._grants.issue(
                principal,
                operation,
                state_token=token,
                risk=decision.risk,
                ttl_s=self._grant_ttl_s,
            )
            self._record("approval_granted", principal, operation, grant=issued.id)

        # Revalidación: la política y el estado se comprueban otra vez justo antes de ejecutar.
        current = self.evaluate(principal, operation)
        if current.outcome is Outcome.DENY:
            self._record("revalidation_failed", principal, operation, code=current.code)
            raise AuthorizationDenied(current.code, current.reasons)
        fresh_token = self._read_state(principal, operation, state)
        return self._consume(principal, operation, fresh_token, current.risk).id

    def _consume(
        self, principal: Principal, operation: Operation, token: str, risk: RiskLevel
    ) -> Grant:
        try:
            return self._grants.consume(principal, operation, state_token=token, risk=risk)
        except GrantError as exc:
            code, _, reason = str(exc).partition(": ")
            self._record("grant_rejected", principal, operation, code=code)
            raise AuthorizationDenied(code, (reason,)) from exc

    def _read_state(self, principal: Principal, operation: Operation, state: StateFn) -> str:
        try:
            token = state()
        except Exception as exc:
            self._record("state_unavailable", principal, operation, error=type(exc).__name__)
            raise AuthorizationDenied(
                "STATE_UNAVAILABLE", ("no se pudo comprobar el estado del recurso",)
            ) from exc
        if not isinstance(token, str):
            raise AuthorizationDenied("STATE_UNAVAILABLE", ("estado del recurso no válido",))
        return token

    def record_rejection(self, principal: Principal, tool: str, code: str, detail: str) -> None:
        """Anota una petición que se rechazó antes de llegar a ser una operación
        (herramienta desconocida, argumentos inválidos, ruta fuera de la raíz)."""
        self._audit.record(
            "request_rejected",
            principal=self._principal_fields(principal),
            tool=tool,
            code=code,
            detail=detail[:300],
        )

    # -- lotes ---------------------------------------------------------------

    def create_manifest(
        self, principal: Principal, items: Sequence[tuple[Operation, StateFn]]
    ) -> Manifest:
        """Crea un lote cerrado. Cada operación se evalúa por separado.

        Los elementos denegados por la política aparecen en el manifiesto pero
        no se pueden aprobar; los que no necesitan confirmación, tampoco.

        Raises:
            GrantError: lote vacío o con más elementos de los permitidos.
        """
        if not items:
            raise GrantError("MANIFEST_EMPTY: el lote no contiene operaciones")
        if len(items) > self._max_manifest_items:
            raise GrantError(
                f"MANIFEST_TOO_LARGE: el lote supera {self._max_manifest_items} operaciones"
            )
        built: list[ManifestItem] = []
        for index, (operation, state) in enumerate(items, start=1):
            decision = self.evaluate(principal, operation)
            token = ""
            if decision.outcome is Outcome.REQUIRE_APPROVAL:
                try:
                    token = self._read_state(principal, operation, state)
                except AuthorizationDenied as exc:
                    decision = Decision(Outcome.DENY, decision.risk, exc.code, exc.reasons)
            built.append(ManifestItem(str(index), operation, decision, token))
        frozen = tuple(built)
        now = self._clock()
        manifest = Manifest(
            id=secrets.token_hex(8),
            binding=principal.binding,
            items=frozen,
            created_at=now,
            expires_at=now + self._manifest_ttl_s,
            digest=Manifest.compute_digest(frozen),
        )
        with self._lock:
            self._manifests[manifest.id] = manifest
        self._audit.record(
            "manifest_created",
            principal=self._principal_fields(principal),
            manifest=manifest.id,
            digest=manifest.digest,
            items=[
                {
                    "id": item.id,
                    "tool": item.operation.tool,
                    "fingerprint": item.operation.fingerprint,
                    "outcome": item.decision.outcome.value,
                    "risk": item.decision.risk.name,
                }
                for item in frozen
            ],
        )
        return manifest

    def resolve_manifest(
        self, principal: Principal, manifest_id: str, approved_ids: Collection[str]
    ) -> list[Grant]:
        """Aplica la respuesta del usuario a un lote: todo, parte o nada.

        Emite una autorización de un solo uso por cada elemento aprobado. El
        manifiesto queda cerrado: no se puede volver a resolver ni ampliar.

        Raises:
            GrantError: manifiesto inexistente, de otro agente o sesión, ya
                resuelto, caducado, alterado, o con identificadores que no
                existen o no son aprobables. En ese caso no se concede nada.
        """
        approved = frozenset(approved_ids)
        with self._lock:
            manifest = self._manifests.get(manifest_id)
            if manifest is None:
                raise GrantError("MANIFEST_UNKNOWN: el lote no existe")
            if manifest.binding != principal.binding:
                raise GrantError("MANIFEST_MISMATCH: el lote pertenece a otro agente o sesión")
            if manifest.status != "pending":
                raise GrantError("MANIFEST_CLOSED: el lote ya fue respondido")
            if self._clock() >= manifest.expires_at:
                manifest.status = "resolved"
                raise GrantError("MANIFEST_EXPIRED: el lote caducó")
            if Manifest.compute_digest(manifest.items) != manifest.digest:
                manifest.status = "resolved"
                raise GrantError("MANIFEST_TAMPERED: el lote fue alterado")
            approvable = {item.id for item in manifest.items if item.approvable}
            invalid = approved - approvable
            if invalid:
                raise GrantError(
                    f"MANIFEST_INVALID_ITEMS: no se pueden aprobar los elementos {sorted(invalid)}"
                )
            manifest.status = "resolved"
            manifest.approved = approved
        remaining = manifest.expires_at - self._clock()
        grants = [
            self._grants.issue(
                principal,
                item.operation,
                state_token=item.state_token,
                risk=item.decision.risk,
                ttl_s=remaining,
                manifest_id=manifest.id,
            )
            for item in manifest.items
            if item.id in approved
        ]
        self._audit.record(
            "manifest_resolved",
            principal=self._principal_fields(principal),
            manifest=manifest.id,
            approved=sorted(approved),
            rejected=sorted(approvable - approved),
        )
        return grants

    def ask_manifest(self, principal: Principal, manifest: Manifest) -> list[Grant]:
        """Presenta el lote al usuario y aplica su respuesta."""
        chosen: Collection[str] = ()
        if self._approver is not None:
            try:
                chosen = self._approver.confirm_manifest(manifest)
            except Exception as exc:
                log.error("fallo del canal de confirmación", extra={"error": repr(exc)})
        return self.resolve_manifest(principal, manifest.id, chosen)

    # -- revocación ----------------------------------------------------------

    def revoke(self, grant_id: str) -> bool:
        """Revoca una autorización concreta."""
        revoked = self._grants.revoke(grant_id)
        if revoked:
            self._audit.record("grant_revoked", grant=grant_id)
        return revoked

    def revoke_all(
        self,
        *,
        session_id: str | None = None,
        agent_id: str | None = None,
        manifest_id: str | None = None,
    ) -> int:
        """Revoca todas las autorizaciones vigentes de una sesión, agente o lote."""
        count = self._grants.revoke_where(
            session_id=session_id, agent_id=agent_id, manifest_id=manifest_id
        )
        if count:
            self._audit.record(
                "grants_revoked",
                session=session_id,
                agent=agent_id,
                manifest=manifest_id,
                count=count,
            )
        return count

    # -- auditoría -----------------------------------------------------------

    @staticmethod
    def _principal_fields(principal: Principal) -> dict[str, Any]:
        return {
            "user": principal.user,
            "session": principal.session_id,
            "agent": principal.agent_id,
            "parent": principal.parent_agent_id,
        }

    def _record(
        self, event: str, principal: Principal, operation: Operation, **fields: Any
    ) -> None:
        """Registra un evento. Si falla, la operación no continúa."""
        self._audit.record(
            event,
            principal=self._principal_fields(principal),
            tool=operation.tool,
            effect=operation.effect.value,
            fingerprint=operation.fingerprint,
            args=operation.audit_args(),
            resources=[[r.kind, r.ident] for r in operation.resources],
            **fields,
        )

    def _record_after(
        self, event: str, principal: Principal, operation: Operation, **fields: Any
    ) -> None:
        """Registra el resultado. La acción ya ocurrió: un fallo aquí solo se anota."""
        try:
            self._record(event, principal, operation, **fields)
        except AuditError as exc:
            log.error("no se pudo auditar el resultado", extra={"event": event, "error": str(exc)})
