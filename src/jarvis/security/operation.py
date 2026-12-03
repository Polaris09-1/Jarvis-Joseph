"""Descripción inmutable de lo que una herramienta quiere hacer.

Una :class:`Operation` es lo que el motor de seguridad evalúa, lo que el
usuario aprueba y lo que queda en la auditoría. Su ``fingerprint`` cubre la
herramienta, el efecto, los argumentos y los recursos: si cualquiera de ellos
cambia, es otra operación y una autorización anterior deja de servir.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from jarvis.security.risk import Effect, RiskLevel

PATH = "path"
MEMORY = "memory"
KNOWN_RESOURCE_KINDS = frozenset({PATH, MEMORY})

_AUDIT_MAX_STRING = 200


@dataclass(frozen=True)
class Resource:
    """Algo sobre lo que actúa la operación.

    Para ``kind == "path"``, ``ident`` es la ruta relativa a la raíz de
    seguridad, con ``/`` como separador y ``""`` para la propia raíz.
    """

    kind: str
    ident: str


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class Operation:
    """Operación identificada, lista para evaluarse."""

    tool: str
    effect: Effect
    base_risk: RiskLevel
    args_json: str
    resources: tuple[Resource, ...]
    summary: str
    fingerprint: str

    @classmethod
    def create(
        cls,
        *,
        tool: str,
        effect: Effect,
        base_risk: RiskLevel,
        args: Mapping[str, Any],
        resources: Sequence[Resource] = (),
        summary: str = "",
    ) -> Operation:
        """Construye la operación y calcula su huella.

        Los argumentos se copian en forma canónica: modificar después el
        diccionario original no altera la operación.

        Raises:
            TypeError, ValueError: si los argumentos no son serializables a JSON.
        """
        args_json = _canonical(dict(args))
        resource_tuple = tuple(resources)
        digest = hashlib.sha256(
            _canonical(
                [tool, effect.value, args_json, [[r.kind, r.ident] for r in resource_tuple]]
            ).encode("utf-8")
        ).hexdigest()
        return cls(
            tool=tool,
            effect=effect,
            base_risk=base_risk,
            args_json=args_json,
            resources=resource_tuple,
            summary=summary or tool,
            fingerprint=digest,
        )

    @property
    def args(self) -> dict[str, Any]:
        """Copia de los argumentos."""
        loaded: dict[str, Any] = json.loads(self.args_json)
        return loaded

    def audit_args(self) -> dict[str, Any]:
        """Argumentos para la auditoría: los textos largos se sustituyen por su huella.

        Así el registro no acumula el contenido de los archivos que se escriben.
        """
        safe: dict[str, Any] = {}
        for key, value in self.args.items():
            if isinstance(value, str) and len(value) > _AUDIT_MAX_STRING:
                safe[key] = {
                    "sha256": hashlib.sha256(value.encode("utf-8")).hexdigest(),
                    "chars": len(value),
                }
            else:
                safe[key] = value
        return safe
