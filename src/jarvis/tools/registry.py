"""Registro de herramientas: la lista permitida.

Lo que no está registrado no existe para el modelo ni para el router.
"""

from __future__ import annotations

from typing import Any

from jarvis.security.identity import Principal
from jarvis.tools.base import Tool


class ToolRegistry:
    """Herramientas disponibles, por nombre."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Añade una herramienta.

        Raises:
            ValueError: si ya hay otra con el mismo nombre.
        """
        if tool.name in self._tools:
            raise ValueError(f"herramienta duplicada: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)

    def definitions(self, principal: Principal) -> list[dict[str, Any]]:
        """Esquemas de las herramientas que ``principal`` puede usar."""
        return [
            tool.definition()
            for name, tool in sorted(self._tools.items())
            if principal.may_use(name)
        ]
