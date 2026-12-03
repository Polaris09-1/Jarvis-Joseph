"""Niveles de riesgo y tipos de efecto de una operación."""

from __future__ import annotations

from enum import IntEnum, StrEnum


class RiskLevel(IntEnum):
    """Escala de riesgo R0-R4.

    El orden numérico es significativo: una regla nunca puede bajar el riesgo
    que otra regla ya ha asignado, solo subirlo.
    """

    R0 = 0  # informativo: metadatos, listados
    R1 = 1  # bajo: lectura de contenido no sensible
    R2 = 2  # moderado: cambios recuperables dentro del alcance
    R3 = 3  # alto: zonas sensibles u operaciones sobre directorios completos
    R4 = 4  # prohibido: no se puede aprobar con una confirmación normal

    @classmethod
    def parse(cls, value: str | int | RiskLevel) -> RiskLevel:
        """Acepta ``"R2"``, ``2`` o un :class:`RiskLevel`."""
        if isinstance(value, RiskLevel):
            return value
        if isinstance(value, bool):
            raise ValueError(f"nivel de riesgo no válido: {value!r}")
        if isinstance(value, int):
            return cls(value)
        try:
            return cls[value.strip().upper()]
        except KeyError as exc:
            raise ValueError(f"nivel de riesgo no válido: {value!r}") from exc

    @property
    def label(self) -> str:
        return _LABELS[self]


_LABELS = {
    RiskLevel.R0: "informativo",
    RiskLevel.R1: "riesgo bajo",
    RiskLevel.R2: "riesgo moderado",
    RiskLevel.R3: "riesgo alto",
    RiskLevel.R4: "prohibido",
}


class Effect(StrEnum):
    """Qué le hace una operación a sus recursos."""

    INSPECT = "inspect"  # metadatos: listar, buscar por nombre
    READ = "read"  # leer contenido
    CREATE = "create"  # crear algo que no existía
    MODIFY = "modify"  # cambiar algo existente
    MOVE = "move"  # cambiar de sitio o de nombre
    DELETE = "delete"  # retirar (a la papelera controlada)

    @property
    def mutating(self) -> bool:
        """Verdadero si la operación cambia el estado del sistema."""
        return self not in (Effect.INSPECT, Effect.READ)
