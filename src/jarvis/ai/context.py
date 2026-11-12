"""Ajuste del historial al tamaño de contexto del modelo.

Si la conversación no cabe en ``num_ctx``, Ollama la recorta sin avisar y puede
perder el mensaje de sistema. Aquí se descartan primero los turnos más
antiguos, de forma explícita.

La cuenta de tokens es una **estimación** (caracteres / 3): no usa el
tokenizador del modelo. Es deliberadamente pesimista para español.
"""

from __future__ import annotations

from collections.abc import Sequence

from jarvis.memory.models import Message

CHARS_PER_TOKEN = 3
MESSAGE_OVERHEAD_TOKENS = 4


def estimate_tokens(text: str) -> int:
    """Estimación aproximada de tokens de ``text``."""
    return len(text) // CHARS_PER_TOKEN + MESSAGE_OVERHEAD_TOKENS


def fit_history(
    system_prompt: str,
    history: Sequence[Message],
    user_text: str,
    *,
    num_ctx: int,
    reserve_tokens: int,
) -> list[Message]:
    """Devuelve el tramo final de ``history`` que cabe en el contexto.

    Siempre se conservan el prompt del sistema y el mensaje actual; se
    reserva ``reserve_tokens`` para la respuesta. Se eliminan mensajes desde
    el más antiguo y el resultado nunca empieza por una respuesta huérfana.
    """
    budget = num_ctx - reserve_tokens - estimate_tokens(system_prompt) - estimate_tokens(user_text)
    kept: list[Message] = []
    for message in reversed(history):
        cost = estimate_tokens(message.content)
        if cost > budget:
            break
        budget -= cost
        kept.append(message)
    kept.reverse()
    while kept and kept[0].role != "user":
        kept.pop(0)
    return kept
