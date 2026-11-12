"""Composición de la aplicación.

Único lugar donde se crean y conectan los componentes. Ningún módulo construye
sus dependencias por su cuenta: las recibe ya hechas, lo que permite
sustituirlas en las pruebas.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from jarvis.agents.agent import DEFAULT_PROFILES
from jarvis.agents.orchestrator import Orchestrator
from jarvis.ai.conversation import ConversationEngine
from jarvis.ai.model_client import ModelClient, OllamaClient
from jarvis.ai.prompts import PromptBuilder
from jarvis.core.config import Settings
from jarvis.core.exceptions import ConfigError, PathSecurityError
from jarvis.integrations.desktop_status import DesktopStatus
from jarvis.memory.manager import LegacyImport, MemoryManager
from jarvis.security.approval import Approver
from jarvis.security.audit import AuditLog
from jarvis.security.engine import SecurityEngine
from jarvis.security.identity import Principal, current_user, new_session_id
from jarvis.security.policy import SecurityPolicy
from jarvis.tools.filesystem.safe_fs import SafeRoot
from jarvis.tools.filesystem.tools import FsContext, register_filesystem_tools
from jarvis.tools.filesystem.trash import Trash
from jarvis.tools.registry import ToolRegistry
from jarvis.tools.router import ToolRouter

# Papelera alternativa cuando los datos de JARVIS no están dentro de la raíz.
FALLBACK_TRASH = ".jarvis-papelera"


@dataclass
class Application:
    """Componentes ya conectados, listos para que una interfaz los use."""

    settings: Settings
    memory: MemoryManager
    model: ModelClient
    conversation: ConversationEngine
    principal: Principal
    engine: SecurityEngine
    audit: AuditLog
    registry: ToolRegistry
    router: ToolRouter
    orchestrator: Orchestrator
    status: DesktopStatus
    legacy_import: LegacyImport | None = None


def _internal_layout(root: Path, data_dir: Path) -> tuple[list[str], str]:
    """Rutas internas de JARVIS (relativas a la raíz) y ubicación de la papelera.

    Si el directorio de datos está dentro de la raíz, queda entero fuera del
    alcance de las herramientas y la papelera vive en él. Si no, la papelera se
    coloca en un directorio propio dentro de la raíz, porque mover a la
    papelera debe ser un renombrado dentro del mismo sistema de archivos.
    """
    try:
        relative = data_dir.resolve().relative_to(root).as_posix()
    except ValueError:
        return [FALLBACK_TRASH], FALLBACK_TRASH
    if relative in ("", "."):
        raise ConfigError("paths.data_dir no puede ser la propia raíz de seguridad")
    return [relative], f"{relative}/trash"


def build_application(
    settings: Settings,
    *,
    model: ModelClient | None = None,
    approver: Approver | None = None,
    on_memory_corruption: Callable[[Path, Path | None], None] | None = None,
    status: DesktopStatus | None = None,
) -> Application:
    """Crea la aplicación a partir de la configuración.

    Args:
        settings: configuración ya validada.
        model: cliente de modelo alternativo (pruebas); por defecto, Ollama.
        approver: canal de confirmación humana. Sin él, toda operación que
            requiera confirmación se deniega.
        on_memory_corruption: aviso cuando un fichero de memoria dañado se aparta.
        status: publicador de estado para el escritorio; por defecto, desactivado.

    Raises:
        ConfigError: la raíz de seguridad no existe o no es utilizable.
    """
    try:
        # Si no existe se crea privado; si ya existe, sus permisos no se tocan.
        settings.paths.data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    except OSError as exc:
        raise ConfigError(f"paths.data_dir no es utilizable: {exc}") from exc
    memory = MemoryManager(
        settings.paths.memory_file,
        settings.paths.history_file,
        max_history_messages=settings.conversation.max_history_messages,
        on_corruption=on_memory_corruption,
    )
    legacy_import = memory.import_legacy(settings.paths.legacy_memory_file)

    # Seguridad: política, auditoría y motor.
    try:
        root = SafeRoot(settings.security.root, deny_hardlinks=settings.security.deny_hardlinks)
    except PathSecurityError as exc:
        raise ConfigError(f"security.root no es utilizable: {exc}") from exc
    internal_paths, trash_location = _internal_layout(root.root, settings.paths.data_dir)
    policy = SecurityPolicy(settings.security, internal_paths=internal_paths)
    audit = AuditLog(settings.paths.audit_log)
    engine = SecurityEngine(
        policy,
        audit,
        approver=approver,
        grant_ttl_s=settings.security.grant_ttl_s,
        manifest_ttl_s=settings.security.manifest_ttl_s,
        max_manifest_items=settings.security.max_manifest_items,
    )

    # Herramientas: registro y router conectados al motor.
    registry = ToolRegistry()
    register_filesystem_tools(
        registry,
        FsContext(
            root=root,
            policy=policy,
            trash=Trash(root, trash_location),
            max_read_bytes=settings.security.max_read_bytes,
            max_write_bytes=settings.security.max_write_bytes,
            max_results=settings.security.max_results,
        ),
    )
    router = ToolRouter(registry, engine)
    principal = Principal(user=current_user(), session_id=new_session_id())

    client = model or OllamaClient(settings.model)
    conversation = ConversationEngine(
        client,
        memory,
        PromptBuilder(settings.persona),
        num_ctx=settings.model.num_ctx,
        tools=router.for_principal(principal),
        max_tool_rounds=settings.conversation.max_tool_rounds,
    )
    return Application(
        settings=settings,
        memory=memory,
        model=client,
        conversation=conversation,
        principal=principal,
        engine=engine,
        audit=audit,
        registry=registry,
        router=router,
        orchestrator=Orchestrator(client, router, DEFAULT_PROFILES, settings.agents),
        status=status or DesktopStatus(None),
        legacy_import=legacy_import,
    )
