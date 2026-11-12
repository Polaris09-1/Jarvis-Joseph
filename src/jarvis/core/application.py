"""Composición de la aplicación.

Único lugar donde se crean y conectan los componentes. Ningún módulo construye
sus dependencias por su cuenta: las recibe ya hechas, lo que permite
sustituirlas en las pruebas.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from jarvis.ai.conversation import ConversationEngine
from jarvis.ai.model_client import ModelClient, OllamaClient
from jarvis.ai.prompts import PromptBuilder
from jarvis.core.config import Settings
from jarvis.memory.manager import LegacyImport, MemoryManager


@dataclass
class Application:
    """Componentes ya conectados, listos para que una interfaz los use."""

    settings: Settings
    memory: MemoryManager
    model: ModelClient
    conversation: ConversationEngine
    legacy_import: LegacyImport | None = None


def build_application(
    settings: Settings,
    *,
    model: ModelClient | None = None,
    on_memory_corruption: Callable[[Path, Path | None], None] | None = None,
) -> Application:
    """Crea la aplicación a partir de la configuración.

    Args:
        settings: configuración ya validada.
        model: cliente de modelo alternativo (pruebas); por defecto, Ollama.
        on_memory_corruption: aviso cuando un fichero de memoria dañado se aparta.
    """
    memory = MemoryManager(
        settings.paths.memory_file,
        settings.paths.history_file,
        max_history_messages=settings.conversation.max_history_messages,
        on_corruption=on_memory_corruption,
    )
    legacy_import = memory.import_legacy(settings.paths.legacy_memory_file)
    client = model or OllamaClient(settings.model)
    conversation = ConversationEngine(
        client,
        memory,
        PromptBuilder(settings.persona),
        num_ctx=settings.model.num_ctx,
        max_tool_rounds=settings.conversation.max_tool_rounds,
    )
    return Application(
        settings=settings,
        memory=memory,
        model=client,
        conversation=conversation,
        legacy_import=legacy_import,
    )
