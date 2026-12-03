"""Cliente de modelos desacoplado del resto de JARVIS.

El motor de conversación solo conoce el protocolo :class:`ModelClient`. La
única implementación real es :class:`OllamaClient`; las pruebas usan clientes
falsos o un servidor HTTP local que imita a Ollama.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
import ollama

from jarvis.core.config import ModelSettings
from jarvis.core.exceptions import (
    ModelError,
    ModelNotFoundError,
    ModelStreamError,
    ModelTimeoutError,
    ModelUnavailableError,
)
from jarvis.core.logging import get_logger

log = get_logger("ai.model")


@dataclass(frozen=True)
class ToolCall:
    """Petición del modelo para ejecutar una herramienta. Es un dato no confiable."""

    name: str
    arguments: Any  # normalmente un dict; el router valida que lo sea


@dataclass(frozen=True)
class ChatChunk:
    """Fragmento de una respuesta en streaming."""

    content: str = ""
    thinking: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    done: bool = False


class ModelClient(Protocol):
    """Lo mínimo que el motor de conversación necesita de un modelo."""

    def chat(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
    ) -> Iterator[ChatChunk]:
        """Envía la conversación y devuelve la respuesta por fragmentos."""
        ...


def _get(obj: Any, key: str, default: Any = None) -> Any:
    """Lee ``key`` de un dict o de un objeto de respuesta de ``ollama``."""
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _parse_chunk(raw: Any) -> ChatChunk:
    message = _get(raw, "message") or {}
    calls = []
    for call in _get(message, "tool_calls") or ():
        function = _get(call, "function") or {}
        name = _get(function, "name")
        if isinstance(name, str) and name:
            calls.append(ToolCall(name=name, arguments=_get(function, "arguments")))
    return ChatChunk(
        content=_get(message, "content") or "",
        thinking=_get(message, "thinking") or "",
        tool_calls=tuple(calls),
        done=bool(_get(raw, "done", False)),
    )


class OllamaClient:
    """Cliente de Ollama con tiempos de espera, reintentos y errores propios.

    Los reintentos solo se hacen si todavía no se ha recibido ningún fragmento:
    una respuesta interrumpida a medias nunca se repite en silencio.
    """

    def __init__(
        self,
        settings: ModelSettings,
        *,
        client: Any | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._settings = settings
        self._sleep = sleep
        self._client = client or ollama.Client(
            host=settings.host,
            timeout=httpx.Timeout(settings.timeout_s, connect=settings.connect_timeout_s),
        )

    @property
    def model(self) -> str:
        return self._settings.model

    def chat(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
    ) -> Iterator[ChatChunk]:
        """Conversa en streaming.

        Raises:
            ModelUnavailableError: no se pudo conectar tras los reintentos.
            ModelNotFoundError: el modelo configurado no está instalado.
            ModelTimeoutError: el servidor dejó de responder.
            ModelStreamError: la respuesta se cortó después de empezar.
            ModelError: cualquier otro error devuelto por el servidor.
        """
        settings = self._settings
        options: dict[str, Any] = {"num_ctx": settings.num_ctx}
        if settings.temperature is not None:
            options["temperature"] = settings.temperature
        request: dict[str, Any] = {
            "model": settings.model,
            "messages": list(messages),
            "stream": True,
            "think": settings.think,
            "keep_alive": settings.keep_alive,
            "options": options,
        }
        if tools:
            request["tools"] = list(tools)

        attempt = 0
        while True:
            started = False
            finished = False
            try:
                for raw in self._client.chat(**request):
                    started = True
                    parsed = _parse_chunk(raw)
                    finished = finished or parsed.done
                    yield parsed
                if not finished:
                    # El servidor cerró la conexión sin enviar el fragmento final.
                    raise ModelStreamError("la respuesta terminó sin completarse")
                return
            except ollama.ResponseError as exc:
                if exc.status_code == 404:
                    raise ModelNotFoundError(
                        f"el modelo '{settings.model}' no está instalado en Ollama"
                    ) from exc
                raise ModelError(str(exc.error or exc)) from exc
            except httpx.TimeoutException as exc:
                if isinstance(exc, httpx.ConnectTimeout) and not started:
                    error: ModelError = ModelUnavailableError(
                        f"Ollama no responde en {settings.host}"
                    )
                else:
                    raise ModelTimeoutError(
                        f"Ollama no respondió en {settings.timeout_s:g} s"
                    ) from exc
            except (ConnectionError, httpx.TransportError) as exc:
                if started:
                    raise ModelStreamError("la respuesta se interrumpió a medias") from exc
                error = ModelUnavailableError(f"no se pudo conectar con Ollama en {settings.host}")
            if attempt >= settings.max_retries:
                raise error
            attempt += 1
            log.warning("reintentando conexión con Ollama", extra={"attempt": attempt})
            self._sleep(min(0.5 * 2 ** (attempt - 1), 4.0))

    def check(self) -> None:
        """Comprueba que el servidor responde y que el modelo está instalado.

        Raises:
            ModelUnavailableError, ModelNotFoundError, ModelTimeoutError, ModelError.
        """
        try:
            self._client.show(self._settings.model)
        except ollama.ResponseError as exc:
            if exc.status_code == 404:
                raise ModelNotFoundError(
                    f"el modelo '{self._settings.model}' no está instalado en Ollama"
                ) from exc
            raise ModelError(str(exc.error or exc)) from exc
        except httpx.TimeoutException as exc:
            raise ModelTimeoutError("Ollama no respondió a tiempo") from exc
        except (ConnectionError, httpx.TransportError) as exc:
            raise ModelUnavailableError(
                f"no se pudo conectar con Ollama en {self._settings.host}"
            ) from exc
