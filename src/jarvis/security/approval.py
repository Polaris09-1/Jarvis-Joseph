"""Autorizaciones: confirmaciones individuales y lotes mediante manifiestos.

Una :class:`Grant` es una autorización **de un solo uso** ligada a:

* usuario, sesión y agente que la pidieron,
* la huella de la operación (herramienta, efecto, argumentos y recursos),
* el estado de los recursos en el momento de aprobar (``state_token``).

Caduca sola, se puede revocar y deja de valer si cambia cualquiera de esos
datos. Vive solo en memoria: no sobrevive al proceso ni a la sesión.

Un :class:`Manifest` es una lista **cerrada** de operaciones presentada de una
vez. El usuario aprueba todas, algunas o ninguna; por cada elemento aprobado
se emite una ``Grant`` individual. Tras resolverse no admite cambios.
"""

from __future__ import annotations

import hashlib
import secrets
import threading
import time
from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from typing import Protocol

from jarvis.core.exceptions import GrantError
from jarvis.security.identity import Principal
from jarvis.security.operation import Operation
from jarvis.security.policy import Decision, Outcome
from jarvis.security.risk import RiskLevel


@dataclass(frozen=True)
class ApprovalRequest:
    """Lo que se le enseña al usuario para que decida."""

    id: str
    principal: Principal
    operation: Operation
    risk: RiskLevel
    reasons: tuple[str, ...]
    expires_at: float


@dataclass
class Grant:
    """Autorización de un solo uso."""

    id: str
    binding: tuple[str, str, str]
    fingerprint: str
    state_token: str
    risk: RiskLevel
    created_at: float
    expires_at: float
    manifest_id: str | None = None
    used_at: float | None = None
    revoked_at: float | None = None


@dataclass(frozen=True)
class ManifestItem:
    """Un elemento del lote, con la decisión de la política ya tomada."""

    id: str
    operation: Operation
    decision: Decision
    state_token: str

    @property
    def approvable(self) -> bool:
        """Solo se puede aprobar lo que la política deja a criterio del usuario."""
        return self.decision.outcome is Outcome.REQUIRE_APPROVAL


@dataclass
class Manifest:
    """Lote cerrado de operaciones pendiente de respuesta."""

    id: str
    binding: tuple[str, str, str]
    items: tuple[ManifestItem, ...]
    created_at: float
    expires_at: float
    digest: str
    status: str = "pending"  # pending | resolved
    approved: frozenset[str] = field(default_factory=frozenset)

    @staticmethod
    def compute_digest(items: tuple[ManifestItem, ...]) -> str:
        joined = "\n".join(
            f"{item.id}:{item.operation.fingerprint}:{item.state_token}" for item in items
        )
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()


class Approver(Protocol):
    """Canal por el que un humano responde. El modelo no tiene acceso a él."""

    def confirm(self, request: ApprovalRequest) -> bool:
        """``True`` solo si el usuario aprueba expresamente."""
        ...

    def confirm_manifest(self, manifest: Manifest) -> Collection[str]:
        """Identificadores de los elementos aprobados (puede ser vacío)."""
        ...


class DenyAllApprover:
    """Aprobador por defecto: sin interfaz de confirmación, todo se rechaza."""

    def confirm(self, request: ApprovalRequest) -> bool:
        return False

    def confirm_manifest(self, manifest: Manifest) -> Collection[str]:
        return ()


class GrantStore:
    """Autorizaciones vigentes. Seguro entre hilos."""

    def __init__(self, *, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._grants: dict[str, Grant] = {}

    def issue(
        self,
        principal: Principal,
        operation: Operation,
        *,
        state_token: str,
        risk: RiskLevel,
        ttl_s: float,
        manifest_id: str | None = None,
    ) -> Grant:
        """Emite una autorización para exactamente esta operación y este estado."""
        now = self._clock()
        grant = Grant(
            id=secrets.token_hex(8),
            binding=principal.binding,
            fingerprint=operation.fingerprint,
            state_token=state_token,
            risk=risk,
            created_at=now,
            expires_at=now + ttl_s,
            manifest_id=manifest_id,
        )
        with self._lock:
            self._grants[grant.id] = grant
        return grant

    def consume(
        self, principal: Principal, operation: Operation, *, state_token: str, risk: RiskLevel
    ) -> Grant:
        """Gasta la autorización que corresponde a la operación, si existe y vale.

        La comprobación y el marcado como usada son atómicos: dos hilos no
        pueden gastar la misma autorización.

        Raises:
            GrantError: con un código al inicio del mensaje — ``NO_GRANT``,
                ``GRANT_USED``, ``GRANT_REVOKED``, ``GRANT_EXPIRED``,
                ``STATE_CHANGED`` o ``RISK_INCREASED``.
        """
        now = self._clock()
        with self._lock:
            candidates = [
                grant
                for grant in self._grants.values()
                if grant.binding == principal.binding and grant.fingerprint == operation.fingerprint
            ]
            failure = ""
            for grant in sorted(candidates, key=lambda g: g.created_at, reverse=True):
                if grant.used_at is not None:
                    reason = "GRANT_USED: la autorización ya se utilizó"
                elif grant.revoked_at is not None:
                    reason = "GRANT_REVOKED: la autorización fue revocada"
                elif now >= grant.expires_at:
                    reason = "GRANT_EXPIRED: la autorización caducó"
                elif grant.state_token != state_token:
                    grant.revoked_at = now  # lo aprobado ya no es lo que hay
                    reason = "STATE_CHANGED: el recurso cambió después de la aprobación"
                elif risk > grant.risk:
                    grant.revoked_at = now
                    reason = "RISK_INCREASED: el riesgo es mayor que el aprobado"
                else:
                    grant.used_at = now
                    return grant
                # Se informa el motivo de la autorización más reciente.
                failure = failure or reason
            failure = failure or "NO_GRANT: no hay autorización para esta operación"
            raise GrantError(failure)

    def has_valid(self, principal: Principal, operation: Operation, *, state_token: str) -> bool:
        """Existe una autorización utilizable para la operación en su estado actual."""
        now = self._clock()
        with self._lock:
            return any(
                grant.binding == principal.binding
                and grant.fingerprint == operation.fingerprint
                and grant.state_token == state_token
                and grant.used_at is None
                and grant.revoked_at is None
                and now < grant.expires_at
                for grant in self._grants.values()
            )

    def revoke(self, grant_id: str) -> bool:
        """Revoca una autorización. Devuelve si estaba vigente."""
        now = self._clock()
        with self._lock:
            grant = self._grants.get(grant_id)
            if grant is None or grant.used_at is not None or grant.revoked_at is not None:
                return False
            grant.revoked_at = now
            return True

    def revoke_where(
        self,
        *,
        session_id: str | None = None,
        agent_id: str | None = None,
        manifest_id: str | None = None,
    ) -> int:
        """Revoca las autorizaciones vigentes que cumplan todos los filtros dados."""
        now = self._clock()
        count = 0
        with self._lock:
            for grant in self._grants.values():
                if grant.used_at is not None or grant.revoked_at is not None:
                    continue
                if now >= grant.expires_at:
                    continue
                if session_id is not None and grant.binding[1] != session_id:
                    continue
                if agent_id is not None and grant.binding[2] != agent_id:
                    continue
                if manifest_id is not None and grant.manifest_id != manifest_id:
                    continue
                grant.revoked_at = now
                count += 1
        return count

    def purge(self) -> int:
        """Elimina de la memoria las autorizaciones caducadas, usadas o revocadas."""
        now = self._clock()
        with self._lock:
            dead = [
                grant_id
                for grant_id, grant in self._grants.items()
                if grant.used_at is not None
                or grant.revoked_at is not None
                or now >= grant.expires_at
            ]
            for grant_id in dead:
                del self._grants[grant_id]
        return len(dead)
