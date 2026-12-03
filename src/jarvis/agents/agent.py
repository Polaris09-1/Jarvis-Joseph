"""Perfiles de subagente.

Un subagente no es un proceso ni un modelo distinto: es el mismo modelo con
otro prompt, un subconjunto de herramientas, un techo de riesgo y un
presupuesto de pasos. El perfil es **declarativo**; los permisos efectivos los
calcula :func:`jarvis.agents.delegation.derive_principal` y nunca superan a
los del agente que delega.
"""

from __future__ import annotations

from dataclasses import dataclass

from jarvis.security.risk import RiskLevel
from jarvis.tools.filesystem.tools import READ_ONLY_TOOLS


@dataclass(frozen=True)
class AgentProfile:
    """Qué puede hacer un tipo de subagente y cómo se le instruye."""

    name: str
    description: str
    instructions: str
    allowed_tools: frozenset[str]
    max_risk: RiskLevel = RiskLevel.R1
    scopes: tuple[str, ...] | None = None  # None: los mismos que quien delega
    can_request_approval: bool = False
    max_steps: int = 6


READER = AgentProfile(
    name="lector",
    description="Consulta archivos: lista, busca y lee. No modifica nada.",
    instructions=(
        "Eres un subagente de solo lectura. Usa las herramientas para localizar y leer lo "
        "necesario y responde con un resumen breve de lo que encontraste. "
        "No puedes crear, modificar, mover ni borrar nada."
    ),
    allowed_tools=READ_ONLY_TOOLS,
)

ORGANIZER = AgentProfile(
    name="organizador",
    description="Crea, modifica y mueve archivos, y los envía a la papelera. Pide confirmación.",
    instructions=(
        "Eres un subagente que organiza archivos. Cada cambio necesita la confirmación del "
        "usuario; si se deniega, no insistas y explica qué quedó sin hacer."
    ),
    allowed_tools=READ_ONLY_TOOLS
    | {"crear_archivo", "modificar_archivo", "mover_archivo", "enviar_a_papelera"},
    max_risk=RiskLevel.R2,
    can_request_approval=True,
)

DEFAULT_PROFILES: dict[str, AgentProfile] = {READER.name: READER, ORGANIZER.name: ORGANIZER}
