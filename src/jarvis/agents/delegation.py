"""Delegación: de un perfil a una identidad con permisos atenuados."""

from __future__ import annotations

from jarvis.agents.agent import AgentProfile
from jarvis.security.identity import Principal


def derive_principal(parent: Principal, profile: AgentProfile, task_id: str) -> Principal:
    """Identidad del subagente que ejecutará una subtarea.

    Usa :meth:`Principal.derive`, que solo reduce: las herramientas son la
    intersección con las del padre, el riesgo máximo es el menor de ambos y los
    alcances deben estar contenidos en los del padre. Cada subtarea tiene un
    ``agent_id`` propio, de modo que sus autorizaciones no sirven a ninguna otra.

    Raises:
        ValueError: si el perfil pide un alcance que el padre no tiene.
    """
    return parent.derive(
        f"{profile.name}-{task_id}",
        allowed_tools=profile.allowed_tools,
        max_risk=profile.max_risk,
        scopes=profile.scopes,
        can_request_approval=profile.can_request_approval,
    )
