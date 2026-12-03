"""Entorno aislado para probar herramientas de principio a fin.

Crea un directorio personal falso con el motor de seguridad, la auditoría, la
papelera y el router reales. Nada toca el sistema del usuario.
"""

from __future__ import annotations

from collections.abc import Collection
from pathlib import Path
from typing import Any

from jarvis.core.config import SecuritySettings
from jarvis.security.approval import ApprovalRequest, Manifest
from jarvis.security.audit import AuditLog
from jarvis.security.engine import SecurityEngine
from jarvis.security.identity import Principal
from jarvis.security.policy import SecurityPolicy
from jarvis.tools.base import ToolResult
from jarvis.tools.filesystem.safe_fs import SafeRoot
from jarvis.tools.filesystem.tools import FsContext, register_filesystem_tools
from jarvis.tools.filesystem.trash import Trash
from jarvis.tools.registry import ToolRegistry
from jarvis.tools.router import ToolRouter

DATA = ".local/share/jarvis"


class RecordingApprover:
    """Responde lo configurado y recuerda lo que se le preguntó."""

    def __init__(self) -> None:
        self.answer: Any = True
        self.manifest_answer: Collection[str] | str = "all"
        self.requests: list[ApprovalRequest] = []
        self.manifests: list[Manifest] = []

    def confirm(self, request: ApprovalRequest) -> Any:
        self.requests.append(request)
        return self.answer

    def confirm_manifest(self, manifest: Manifest) -> Collection[str]:
        self.manifests.append(manifest)
        if self.manifest_answer == "all":
            return [item.id for item in manifest.items if item.approvable]
        return list(self.manifest_answer)


class Sandbox:
    """Directorio personal falso con todos los componentes reales conectados."""

    def __init__(self, tmp_path: Path, **security: Any) -> None:
        self.home = tmp_path / "home"
        (self.home / DATA).mkdir(parents=True)
        self.outside = tmp_path / "fuera"
        self.outside.mkdir()
        self.settings = SecuritySettings(root=self.home, **security)
        self.approver = RecordingApprover()
        self.audit = AuditLog(self.home / DATA / "audit" / "audit.jsonl")
        self.policy = SecurityPolicy(self.settings, internal_paths=[DATA])
        self.engine = SecurityEngine(self.policy, self.audit, approver=self.approver)
        self.root = SafeRoot(self.home)
        self.trash = Trash(self.root, f"{DATA}/trash")
        self.registry = ToolRegistry()
        register_filesystem_tools(
            self.registry,
            FsContext(
                self.root,
                self.policy,
                self.trash,
                max_read_bytes=self.settings.max_read_bytes,
                max_write_bytes=self.settings.max_write_bytes,
                max_results=self.settings.max_results,
            ),
        )
        self.router = ToolRouter(self.registry, self.engine)
        self.principal = Principal(user="joseph", session_id="s1")

    def write(self, rel: str, content: str = "contenido") -> Path:
        path = self.home / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def call(
        self, name: Any, arguments: Any = None, principal: Principal | None = None
    ) -> ToolResult:
        return self.router.execute(
            principal or self.principal, name, {} if arguments is None else arguments
        )

    def events(self) -> list[str]:
        return [entry["event"] for entry in self.audit.entries()]
