"""Contrato de una herramienta.

Una herramienta separa tres cosas que el motor de seguridad necesita por
separado:

* :meth:`Tool.plan` — **qué** se va a hacer, sin hacerlo: devuelve la
  :class:`~jarvis.security.operation.Operation` con argumentos normalizados y
  recursos afectados.
* :meth:`Tool.state` — cómo están **ahora** esos recursos, para detectar
  cambios entre la aprobación y la ejecución.
* :meth:`Tool.execute` — hacerlo. Solo lo llama el router, a través del motor.

Los argumentos se declaran con un modelo pydantic estricto: tipos exactos (un
``bool`` no vale como ``int``) y ningún campo desconocido.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict

from jarvis.security.operation import Operation
from jarvis.security.risk import Effect, RiskLevel


class ToolArgs(BaseModel):
    """Base de los modelos de argumentos."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


@dataclass(frozen=True)
class ToolResult:
    """Resultado estructurado de una petición de herramienta."""

    ok: bool
    data: Any = None
    error: str | None = None
    code: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Forma que recibe el modelo (compatible con el router original)."""
        if self.ok:
            return {"ok": True, "resultado": self.data}
        return {"ok": False, "error": self.error or "Error desconocido.", "codigo": self.code}


def _strip_titles(schema: Any) -> Any:
    """Quita los ``title`` que añade pydantic: ocupan contexto y no aportan nada."""
    if isinstance(schema, dict):
        return {key: _strip_titles(value) for key, value in schema.items() if key != "title"}
    if isinstance(schema, list):
        return [_strip_titles(item) for item in schema]
    return schema


class Tool(ABC):
    """Herramienta que el modelo puede solicitar."""

    name: ClassVar[str]
    description: ClassVar[str]
    effect: ClassVar[Effect]
    base_risk: ClassVar[RiskLevel]
    args_model: ClassVar[type[ToolArgs]]

    @abstractmethod
    def plan(self, args: Any) -> Operation:
        """Describe la operación sin ejecutarla.

        Raises:
            PathSecurityError, ToolValidationError: si la petición es inválida.
        """

    def state(self, args: Any) -> str:
        """Estado actual de los recursos afectados. Por defecto, sin estado."""
        return ""

    @abstractmethod
    def execute(self, args: Any) -> Any:
        """Realiza la operación y devuelve un resultado serializable a JSON."""

    def definition(self) -> dict[str, Any]:
        """Esquema de la herramienta en el formato de *tool calling* de Ollama."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": _strip_titles(self.args_model.model_json_schema()),
            },
        }
