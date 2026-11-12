"""Dobles de prueba compartidos."""

from __future__ import annotations

import copy
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from jarvis.ai.model_client import ChatChunk, ToolCall


class FakeModel:
    """Cliente de modelo con respuestas guionizadas.

    Cada elemento del guion es una respuesta completa: una cadena, una lista de
    fragmentos (cadenas o ``ToolCall``) o una excepción que se lanzará.
    """

    def __init__(self, *script: Any) -> None:
        self.script = list(script)
        self.calls: list[dict[str, Any]] = []

    def chat(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
    ) -> Iterator[ChatChunk]:
        self.calls.append({"messages": copy.deepcopy(list(messages)), "tools": tools})
        step = self.script.pop(0) if self.script else ""
        parts = step if isinstance(step, list) else [step]
        for part in parts:
            if isinstance(part, BaseException):
                raise part
            if isinstance(part, ToolCall):
                yield ChatChunk(tool_calls=(part,))
            else:
                yield ChatChunk(content=part)
        yield ChatChunk(done=True)
