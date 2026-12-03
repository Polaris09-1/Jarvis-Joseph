"""Router de herramientas, conectado al motor de seguridad.

Camino único de una petición del modelo::

    nombre registrado -> argumentos válidos -> plan (Operation)
        -> SecurityEngine.run (política, confirmación, revalidación, auditoría)
        -> Tool.execute -> ToolResult

El router nunca llama a ``Tool.execute`` directamente y nunca lanza: todo
fallo se devuelve como :class:`ToolResult` con un código estable.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from pydantic import ValidationError

from jarvis.core.exceptions import (
    AuditError,
    AuthorizationDenied,
    GrantError,
    PathSecurityError,
    ToolExecutionError,
    ToolValidationError,
)
from jarvis.core.logging import get_logger
from jarvis.security.engine import SecurityEngine
from jarvis.security.identity import Principal
from jarvis.security.operation import Operation
from jarvis.security.policy import Outcome
from jarvis.tools.base import Tool, ToolResult
from jarvis.tools.registry import ToolRegistry

log = get_logger("tools.router")

Prepared = tuple[Tool, Any, Operation]


def _validation_message(error: ValidationError) -> str:
    """Mensaje breve a partir de los errores de pydantic."""
    errors = error.errors()
    missing = sorted(str(e["loc"][0]) for e in errors if e["type"] == "missing" and e["loc"])
    if missing:
        return f"Faltan argumentos obligatorios: {missing}"
    extra = sorted(str(e["loc"][0]) for e in errors if e["type"] == "extra_forbidden" and e["loc"])
    if extra:
        return f"Argumentos no permitidos: {extra}"
    field = errors[0]["loc"][0] if errors and errors[0]["loc"] else "?"
    return f"Tipo de argumento inválido: {field}."


def _state_reader(tool: Tool, args: Any) -> Callable[[], str]:
    """Función que lee el estado actual de los recursos de una petición concreta."""

    def read() -> str:
        return tool.state(args)

    return read


class ToolRouter:
    """Valida, autoriza y ejecuta peticiones de herramientas."""

    def __init__(self, registry: ToolRegistry, engine: SecurityEngine) -> None:
        self._registry = registry
        self._engine = engine

    @property
    def engine(self) -> SecurityEngine:
        """Motor de seguridad por el que pasan todas las ejecuciones."""
        return self._engine

    def definitions(self, principal: Principal) -> list[dict[str, Any]]:
        """Herramientas que se ofrecen al modelo cuando actúa como ``principal``."""
        return self._registry.definitions(principal)

    # -- una petición --------------------------------------------------------

    def execute(
        self, principal: Principal, name: Any, arguments: Any, *, interactive: bool = True
    ) -> ToolResult:
        """Atiende una petición. Nunca lanza."""
        prepared = self._prepare(principal, name, arguments)
        if isinstance(prepared, ToolResult):
            return prepared
        return self._run(principal, prepared, interactive=interactive)

    def _prepare(self, principal: Principal, name: Any, arguments: Any) -> Prepared | ToolResult:
        """Resuelve la herramienta, valida los argumentos y planifica la operación."""
        tool = self._registry.get(name) if isinstance(name, str) else None
        if tool is None:
            return self._reject(
                principal, name, "UNKNOWN_TOOL", "Herramienta desconocida o no autorizada."
            )
        if not isinstance(arguments, dict):
            return self._reject(
                principal, name, "INVALID_ARGUMENTS", "Los argumentos deben ser un diccionario."
            )
        if not all(isinstance(key, str) for key in arguments):
            return self._reject(
                principal,
                name,
                "INVALID_ARGUMENTS",
                "Las claves de los argumentos deben ser texto.",
            )
        try:
            args = tool.args_model.model_validate(arguments)
        except ValidationError as exc:
            return self._reject(principal, name, "INVALID_ARGUMENTS", _validation_message(exc))
        try:
            operation = tool.plan(args)
        except PathSecurityError as exc:
            return self._reject(principal, name, "PATH_REJECTED", str(exc))
        except (ToolValidationError, ToolExecutionError) as exc:
            return self._reject(principal, name, "INVALID_ARGUMENTS", str(exc))
        except Exception as exc:
            log.error("fallo al planificar", extra={"tool": name, "error": repr(exc)})
            return self._reject(
                principal, name, "INTERNAL_ERROR", "No se pudo ejecutar la herramienta."
            )
        return tool, args, operation

    def _reject(self, principal: Principal, name: Any, code: str, message: str) -> ToolResult:
        """Petición que no llega a ser una operación: se anota y se devuelve el error."""
        try:
            self._engine.record_rejection(principal, str(name)[:100], code, message)
        except AuditError as exc:
            log.error("no se pudo auditar un rechazo", extra={"error": str(exc)})
        return ToolResult(False, error=message, code=code)

    def _run(self, principal: Principal, prepared: Prepared, *, interactive: bool) -> ToolResult:
        tool, args, operation = prepared
        try:
            data = self._engine.run(
                principal,
                operation,
                lambda: tool.execute(args),
                state=lambda: tool.state(args),
                interactive=interactive,
            )
        except AuthorizationDenied as exc:
            detail = "; ".join(exc.reasons) or exc.code
            return ToolResult(False, error=f"Operación denegada: {detail}.", code=exc.code)
        except AuditError:
            return ToolResult(
                False,
                error="Operación denegada: no se pudo registrar en la auditoría.",
                code="AUDIT_UNAVAILABLE",
            )
        except PathSecurityError as exc:
            return ToolResult(False, error=str(exc), code="PATH_REJECTED")
        except ToolExecutionError as exc:
            return ToolResult(False, error=str(exc), code="TOOL_ERROR")
        except Exception as exc:
            log.error("fallo al ejecutar", extra={"tool": tool.name, "error": repr(exc)})
            return ToolResult(
                False, error="No se pudo ejecutar la herramienta.", code="INTERNAL_ERROR"
            )
        return ToolResult(True, data=data)

    # -- varias peticiones ---------------------------------------------------

    def execute_many(
        self, principal: Principal, calls: Sequence[tuple[Any, Any]]
    ) -> list[ToolResult]:
        """Atiende varias peticiones del mismo turno.

        Si dos o más necesitan confirmación, se presentan juntas en un
        manifiesto cerrado: el usuario aprueba todas, algunas o ninguna, y cada
        una se revalida por separado al ejecutarse. En otro caso se tratan una
        a una. El orden de los resultados es el de las peticiones.
        """
        prepared = [self._prepare(principal, name, arguments) for name, arguments in calls]
        planned = [item for item in prepared if not isinstance(item, ToolResult)]
        needs_approval = [
            item
            for item in planned
            if self._engine.evaluate(principal, item[2]).outcome is Outcome.REQUIRE_APPROVAL
        ]
        batch = len(needs_approval) >= 2
        if batch:
            try:
                manifest = self._engine.create_manifest(
                    principal,
                    [(op, _state_reader(tool, args)) for tool, args, op in planned],
                )
                self._engine.ask_manifest(principal, manifest)
            except (GrantError, AuditError) as exc:
                log.warning("lote rechazado", extra={"error": str(exc)})
                # Sin manifiesto válido no hay autorizaciones: lo que requiera
                # confirmación se denegará individualmente más abajo.
        results: list[ToolResult] = []
        for item in prepared:
            if isinstance(item, ToolResult):
                results.append(item)
                continue
            result = self._run(principal, item, interactive=not batch)
            if batch and result.code == "NO_GRANT":
                result = ToolResult(
                    False, error="Operación no aprobada por el usuario.", code="NOT_APPROVED"
                )
            results.append(result)
        return results

    def for_principal(self, principal: Principal) -> BoundTools:
        """Vista del router fijada a un agente, para el motor de conversación."""
        return BoundTools(self, principal)


class BoundTools:
    """Herramientas tal como las ve un agente concreto."""

    def __init__(self, router: ToolRouter, principal: Principal) -> None:
        self._router = router
        self.principal = principal

    def definitions(self) -> Sequence[Mapping[str, Any]]:
        return self._router.definitions(self.principal)

    def execute_many(self, calls: Sequence[tuple[Any, Any]]) -> list[dict[str, Any]]:
        return [result.to_dict() for result in self._router.execute_many(self.principal, calls)]
