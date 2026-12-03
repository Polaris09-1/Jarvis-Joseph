"""Política de seguridad: clasifica el riesgo y decide.

La política es determinista y no ejecuta nada. Recibe quién pide la operación
(:class:`Principal`) y qué pide (:class:`Operation`) y devuelve una
:class:`Decision`. Reglas, por orden:

1. La herramienta debe estar permitida para el agente.
2. Cada recurso debe ser de un tipo conocido, tener una ruta válida y caer
   dentro del alcance del agente.
3. El riesgo es el máximo entre el riesgo base de la herramienta y el mínimo
   que imponen las rutas. Ninguna regla lo baja. Toda operación que modifica
   algo es como mínimo R2, declare lo que declare la herramienta.
4. R4 se deniega siempre. Lo que supere el techo del agente, también.
5. Hasta ``auto_allow_max_risk`` se permite sin preguntar; el resto necesita
   confirmación humana, si el agente puede pedirla.

Las comparaciones de nombres protegidos no distinguen mayúsculas, igual que
en la versión original de ``tools/files.py``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath

from jarvis.core.config import SecuritySettings
from jarvis.security.identity import Principal
from jarvis.security.operation import KNOWN_RESOURCE_KINDS, PATH, Operation
from jarvis.security.risk import Effect, RiskLevel

MUTATING_FLOOR = RiskLevel.R2


class Outcome(StrEnum):
    """Resultado de evaluar una operación."""

    ALLOW = "allow"
    REQUIRE_APPROVAL = "require_approval"
    DENY = "deny"


@dataclass(frozen=True)
class Decision:
    """Decisión de la política, con el motivo en un código estable y en texto."""

    outcome: Outcome
    risk: RiskLevel
    code: str
    reasons: tuple[str, ...] = ()


def _parts(rel_path: str) -> tuple[str, ...]:
    return tuple(rel_path.split("/")) if rel_path else ()


def _is_prefix(prefix: tuple[str, ...], parts: tuple[str, ...]) -> bool:
    return len(prefix) <= len(parts) and parts[: len(prefix)] == prefix


class SecurityPolicy:
    """Reglas de riesgo y decisión construidas desde la configuración."""

    def __init__(self, settings: SecuritySettings, *, internal_paths: Sequence[str] = ()) -> None:
        """
        Args:
            settings: sección ``[security]`` de la configuración.
            internal_paths: rutas (relativas a la raíz) donde JARVIS guarda sus
                propios datos (auditoría, memoria, papelera). Ninguna
                herramienta puede tocarlas.
        """
        self._auto_allow = RiskLevel.parse(settings.auto_allow_max_risk)
        if self._auto_allow > RiskLevel.R1:
            raise ValueError("auto_allow_max_risk no puede superar R1")
        self._components = frozenset(c.lower() for c in settings.forbidden_components)
        self._prefixes = tuple(p.lower() for p in settings.forbidden_prefixes)
        self._substrings = tuple(s.lower() for s in settings.forbidden_substrings)
        self._suffixes = frozenset(s.lower() for s in settings.forbidden_suffixes)
        self._forbidden_paths = tuple(
            _parts(p.lower().strip("/")) for p in (*settings.forbidden_paths, *internal_paths)
        )
        self._sensitive_paths = tuple(
            _parts(p.lower().strip("/")) for p in settings.sensitive_paths
        )

    # -- rutas ---------------------------------------------------------------

    @staticmethod
    def is_valid_path(rel_path: str) -> bool:
        """Ruta relativa bien formada: sin ``..``, ``.``, vacíos, ``\\0`` ni barra inicial."""
        if rel_path == "":
            return True
        if rel_path.startswith("/") or "\x00" in rel_path:
            return False
        return all(part not in ("", ".", "..") for part in rel_path.split("/"))

    def is_protected_name(self, name: str) -> bool:
        """El nombre de un componente está protegido (R4)."""
        lower = name.lower()
        return (
            lower in self._components
            or any(lower.startswith(prefix) for prefix in self._prefixes)
            or any(sub in lower for sub in self._substrings)
            or PurePosixPath(lower).suffix in self._suffixes
        )

    def path_risk(self, rel_path: str, effect: Effect) -> tuple[RiskLevel, str | None]:
        """Riesgo mínimo que impone ``rel_path`` y, si lo sube, el motivo."""
        if not self.is_valid_path(rel_path):
            return RiskLevel.R4, "ruta no válida"
        parts = _parts(rel_path.lower())
        if any(self.is_protected_name(part) for part in parts):
            return RiskLevel.R4, "la ruta contiene un nombre protegido"
        if any(_is_prefix(forbidden, parts) for forbidden in self._forbidden_paths):
            return RiskLevel.R4, "ruta protegida"
        if effect.mutating:
            if not parts:
                return RiskLevel.R4, "no se puede modificar la raíz"
            if any(_is_prefix(parts, forbidden) for forbidden in self._forbidden_paths):
                return RiskLevel.R4, "el directorio contiene rutas protegidas"
        if any(_is_prefix(sensitive, parts) for sensitive in self._sensitive_paths):
            return RiskLevel.R3, "zona sensible"
        if effect.mutating and any(_is_prefix(parts, s) for s in self._sensitive_paths):
            return RiskLevel.R3, "el directorio contiene zonas sensibles"
        return RiskLevel.R0, None

    # -- decisión ------------------------------------------------------------

    def evaluate(self, principal: Principal, operation: Operation) -> Decision:
        """Decide si ``principal`` puede ejecutar ``operation``."""
        if not principal.may_use(operation.tool):
            return Decision(
                Outcome.DENY,
                RiskLevel.R4,
                "TOOL_NOT_ALLOWED",
                (f"el agente '{principal.agent_id}' no puede usar '{operation.tool}'",),
            )

        risk = operation.base_risk
        reasons: list[str] = []
        if operation.effect.mutating and risk < MUTATING_FLOOR:
            risk = MUTATING_FLOOR
            reasons.append("las operaciones que modifican algo son como mínimo R2")

        for resource in operation.resources:
            if resource.kind not in KNOWN_RESOURCE_KINDS:
                return Decision(
                    Outcome.DENY,
                    RiskLevel.R4,
                    "UNKNOWN_RESOURCE",
                    (f"tipo de recurso desconocido: {resource.kind}",),
                )
            if resource.kind != PATH:
                continue
            floor, reason = self.path_risk(resource.ident, operation.effect)
            if floor > risk:
                risk = floor
            if reason:
                reasons.append(f"{resource.ident or '(raíz)'}: {reason}")
            if floor < RiskLevel.R4 and not principal.covers(resource.ident):
                return Decision(
                    Outcome.DENY,
                    risk,
                    "OUT_OF_SCOPE",
                    (f"'{resource.ident}' está fuera del alcance del agente",),
                )

        if risk >= RiskLevel.R4:
            return Decision(Outcome.DENY, RiskLevel.R4, "PROHIBITED", tuple(reasons))
        if risk > principal.max_risk:
            return Decision(
                Outcome.DENY,
                risk,
                "EXCEEDS_AGENT_LIMIT",
                (*reasons, f"{risk.name} supera el límite {principal.max_risk.name} del agente"),
            )
        if risk <= self._auto_allow:
            return Decision(Outcome.ALLOW, risk, "AUTO_ALLOWED", tuple(reasons))
        if not principal.can_request_approval:
            return Decision(
                Outcome.DENY,
                risk,
                "APPROVAL_UNAVAILABLE",
                (*reasons, "el agente no puede pedir confirmaciones"),
            )
        return Decision(Outcome.REQUIRE_APPROVAL, risk, "APPROVAL_REQUIRED", tuple(reasons))
