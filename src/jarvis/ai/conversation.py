"""Motor de conversación: un turno del usuario de principio a fin.

Flujo de :meth:`ConversationEngine.respond`::

    prompt + historial + mensaje -> modelo (streaming)
        -> ¿pidió herramientas? -> ejecutor de herramientas -> modelo ... (máx. N rondas)
        -> respuesta final -> se guarda en el historial

El motor no sabe nada de permisos: entrega cada petición al ejecutor de
herramientas, que es quien pasa por el motor de seguridad. Las llamadas y los
resultados de herramientas son transitorios; en el historial solo quedan el
mensaje del usuario y la respuesta final.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from jarvis.ai.context import fit_history
from jarvis.ai.model_client import ModelClient, ToolCall
from jarvis.ai.prompts import PromptBuilder
from jarvis.ai.untrusted import wrap_tool_result
from jarvis.core.logging import get_logger
from jarvis.memory.manager import MemoryManager

log = get_logger("ai.conversation")


class ToolExecutor(Protocol):
    """Lo que el motor necesita para ofrecer y ejecutar herramientas."""

    def definitions(self) -> Sequence[Mapping[str, Any]]:
        """Esquemas de herramientas en el formato que espera el modelo."""
        ...

    def execute_many(self, calls: Sequence[tuple[Any, Any]]) -> Sequence[Mapping[str, Any]]:
        """Ejecuta (o deniega) las peticiones de una ronda, en orden.

        Recibe pares ``(nombre, argumentos)`` y devuelve un resultado
        ``{"ok": ...}`` por petición. Nunca lanza.
        """
        ...


@dataclass(frozen=True)
class TextDelta:
    """Fragmento de texto de la respuesta."""

    text: str


@dataclass(frozen=True)
class ToolStarted:
    """El modelo ha pedido una herramienta."""

    name: str
    arguments: Any


@dataclass(frozen=True)
class ToolFinished:
    """La herramienta terminó (o fue denegada)."""

    name: str
    ok: bool
    error: str | None = None


@dataclass(frozen=True)
class Completed:
    """Fin del turno, con el texto que se ha guardado en el historial."""

    text: str


Event = TextDelta | ToolStarted | ToolFinished | Completed


class ConversationEngine:
    """Coordina modelo, memoria y herramientas durante un turno."""

    def __init__(
        self,
        model: ModelClient,
        memory: MemoryManager,
        prompts: PromptBuilder,
        *,
        num_ctx: int,
        tools: ToolExecutor | None = None,
        max_tool_rounds: int = 3,
        reserve_tokens: int = 512,
    ) -> None:
        self._model = model
        self._memory = memory
        self._prompts = prompts
        self._num_ctx = num_ctx
        self._tools = tools
        self._max_tool_rounds = max_tool_rounds
        self._reserve_tokens = reserve_tokens

    def respond(self, user_text: str) -> Iterator[Event]:
        """Procesa un mensaje del usuario y va emitiendo eventos.

        Si el modelo falla (:class:`jarvis.core.exceptions.ModelError`), la
        excepción se propaga y **no** se guarda nada en el historial.
        """
        if re.fullmatch(r"[¿¡]?(?:(?:oye|hola)[ ,]+)?friday[.!?,]*", user_text.strip(), re.I):
            reply = "Aquí estoy, señor. ¿En qué puedo ayudarle?"
            yield TextDelta(reply)
            yield Completed(reply)
            return
        definitions = list(self._tools.definitions()) if self._tools else []
        memories = [record.text for record in self._memory.recall()]
        system = self._prompts.system_prompt(memories, with_tools=bool(definitions))
        history = fit_history(
            system,
            self._memory.history(),
            user_text,
            num_ctx=self._num_ctx,
            reserve_tokens=self._reserve_tokens,
        )
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system},
            *(message.to_dict() for message in history),
            {"role": "user", "content": user_text},
        ]

        final_text = ""
        for round_number in range(self._max_tool_rounds + 1):
            # En la última ronda no se ofrecen herramientas: el modelo debe responder.
            offer_tools = bool(definitions) and round_number < self._max_tool_rounds
            text = ""
            calls: list[ToolCall] = []
            for chunk in self._model.chat(messages, tools=definitions if offer_tools else None):
                if chunk.content:
                    text += chunk.content
                    yield TextDelta(chunk.content)
                calls.extend(chunk.tool_calls)  # pueden llegar en fragmentos intermedios
            final_text = text or final_text
            if not calls or not offer_tools or self._tools is None:
                break
            messages.append(
                {
                    "role": "assistant",
                    "content": text,
                    "tool_calls": [
                        {"function": {"name": call.name, "arguments": call.arguments}}
                        for call in calls
                    ],
                }
            )
            for call in calls:
                yield ToolStarted(call.name, call.arguments)
            results = self._tools.execute_many([(call.name, call.arguments) for call in calls])
            for call, result in zip(calls, results, strict=True):
                ok = bool(result.get("ok"))
                error = None if ok else str(result.get("error", "error desconocido"))
                yield ToolFinished(call.name, ok, error)
                messages.append(
                    {
                        "role": "tool",
                        "tool_name": call.name,
                        "content": wrap_tool_result(call.name, result),
                    }
                )

        self._memory.append_exchange(user_text, final_text)
        yield Completed(final_text)
