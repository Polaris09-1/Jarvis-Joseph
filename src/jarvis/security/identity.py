"""Identidad de quien pide una operación.

Un :class:`Principal` une usuario, sesión y agente. Los subagentes se crean
solo con :meth:`Principal.derive`, que únicamente puede **reducir** permisos.
"""

from __future__ import annotations

import getpass
import secrets
from dataclasses import dataclass

from jarvis.security.risk import RiskLevel

MAIN_AGENT = "main"


def new_session_id() -> str:
    """Identificador de sesión impredecible."""
    return secrets.token_hex(16)


def current_user() -> str:
    """Usuario del sistema que ejecuta el proceso."""
    try:
        return getpass.getuser()
    except (KeyError, OSError):
        return "desconocido"


def _within(scope: str, parent: str) -> bool:
    """``scope`` está dentro de ``parent`` (rutas relativas; ``""`` es toda la raíz)."""
    if parent == "":
        return True
    return scope == parent or scope.startswith(parent + "/")


@dataclass(frozen=True)
class Principal:
    """Quién actúa y con qué techo de permisos.

    Attributes:
        user: usuario del sistema operativo.
        session_id: sesión de conversación; las autorizaciones no sobreviven a ella.
        agent_id: ``"main"`` o el identificador de un subagente.
        parent_agent_id: agente que delegó, si lo hay.
        max_risk: riesgo máximo que este agente puede llegar a ejecutar, con o
            sin confirmación. Nunca puede ser R4.
        allowed_tools: herramientas utilizables; ``None`` significa todas las
            registradas y solo es válido para el agente principal.
        scopes: prefijos de ruta (relativos a la raíz) que puede tocar.
        can_request_approval: si puede pedir confirmación humana.
    """

    user: str
    session_id: str
    agent_id: str = MAIN_AGENT
    parent_agent_id: str | None = None
    max_risk: RiskLevel = RiskLevel.R3
    allowed_tools: frozenset[str] | None = None
    scopes: tuple[str, ...] = ("",)
    can_request_approval: bool = True

    def __post_init__(self) -> None:
        if not self.user or not self.session_id or not self.agent_id:
            raise ValueError("user, session_id y agent_id son obligatorios")
        if self.max_risk >= RiskLevel.R4:
            raise ValueError("ningún agente puede tener R4 como techo")
        if self.agent_id != MAIN_AGENT and self.allowed_tools is None:
            raise ValueError("un subagente necesita una lista explícita de herramientas")
        for scope in self.scopes:
            if scope.startswith("/") or ".." in scope.split("/") or scope.endswith("/"):
                raise ValueError(f"alcance no válido: {scope!r}")

    @property
    def binding(self) -> tuple[str, str, str]:
        """Tupla a la que se vinculan las autorizaciones."""
        return (self.user, self.session_id, self.agent_id)

    def may_use(self, tool: str) -> bool:
        return self.allowed_tools is None or tool in self.allowed_tools

    def covers(self, rel_path: str) -> bool:
        """``rel_path`` cae dentro de alguno de los alcances del agente."""
        return any(_within(rel_path, scope) for scope in self.scopes)

    def derive(
        self,
        agent_id: str,
        *,
        allowed_tools: frozenset[str],
        max_risk: RiskLevel = RiskLevel.R1,
        scopes: tuple[str, ...] | None = None,
        can_request_approval: bool = False,
    ) -> Principal:
        """Crea la identidad de un subagente con permisos atenuados.

        El resultado nunca supera al agente que delega: las herramientas se
        intersecan, el techo de riesgo es el mínimo de ambos y los alcances
        deben estar contenidos en los del padre. Por defecto un subagente solo
        lee (R1) y no puede pedir confirmaciones.

        Raises:
            ValueError: si se pide un alcance fuera de los del padre.
        """
        if agent_id == MAIN_AGENT or agent_id == self.agent_id:
            raise ValueError("el subagente necesita un identificador propio")
        tools = allowed_tools if self.allowed_tools is None else allowed_tools & self.allowed_tools
        wanted = self.scopes if scopes is None else scopes
        for scope in wanted:
            if not self.covers(scope):
                raise ValueError(f"alcance {scope!r} fuera de los permisos del agente que delega")
        return Principal(
            user=self.user,
            session_id=self.session_id,
            agent_id=agent_id,
            parent_agent_id=self.agent_id,
            max_risk=min(max_risk, self.max_risk),
            allowed_tools=frozenset(tools),
            scopes=tuple(wanted),
            can_request_approval=can_request_approval and self.can_request_approval,
        )
