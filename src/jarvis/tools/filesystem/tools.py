"""Herramientas de archivos.

Cada herramienta declara su efecto y su riesgo base; la política puede subirlo
según la ruta. Todas trabajan a través de :class:`SafeRoot` y ninguna decide
permisos por su cuenta.

==========================  ========  ==========  ================================
Herramienta                 Efecto    Riesgo      Notas
==========================  ========  ==========  ================================
``listar_directorio``       inspect   R0
``buscar_archivos``         inspect   R0          por nombre, no por contenido
``informacion_archivo``     inspect   R0
``listar_papelera``         inspect   R0
``leer_archivo``            read      R1          texto UTF-8, tamaño limitado
``crear_archivo``           create    R2          nunca sobrescribe
``modificar_archivo``       modify    R2          guarda la versión anterior
``mover_archivo``           move      R2 / R3     R3 si es un directorio
``enviar_a_papelera``       delete    R2 / R3     R3 si es un directorio
``restaurar_de_papelera``   move      R2          nunca sobrescribe
==========================  ========  ==========  ================================
"""

from __future__ import annotations

import stat
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any, ClassVar

from pydantic import Field

from jarvis.core.exceptions import PathSecurityError, ToolExecutionError, ToolValidationError
from jarvis.security.operation import PATH, Operation, Resource
from jarvis.security.policy import SecurityPolicy
from jarvis.security.risk import Effect, RiskLevel
from jarvis.tools.base import Tool, ToolArgs
from jarvis.tools.filesystem.safe_fs import Entry, SafeRoot
from jarvis.tools.filesystem.trash import Trash
from jarvis.tools.registry import ToolRegistry


@dataclass(frozen=True)
class FsContext:
    """Dependencias compartidas por las herramientas de archivos."""

    root: SafeRoot
    policy: SecurityPolicy
    trash: Trash
    max_read_bytes: int = 1_000_000
    max_write_bytes: int = 1_000_000
    max_results: int = 200
    max_scan: int = 200_000


class _FsTool(Tool):
    def __init__(self, context: FsContext) -> None:
        self.ctx = context

    def _operation(
        self, args: dict[str, Any], paths: list[str], summary: str, risk: RiskLevel | None = None
    ) -> Operation:
        return Operation.create(
            tool=self.name,
            effect=self.effect,
            base_risk=risk or self.base_risk,
            args=args,
            resources=[Resource(PATH, path) for path in paths],
            summary=summary,
        )

    def _forbidden(self, rel: str) -> bool:
        return self.ctx.policy.path_risk(rel, Effect.INSPECT)[0] >= RiskLevel.R4

    def _entry(self, entry: Entry) -> dict[str, str]:
        return {
            "nombre": entry.name,
            "tipo": "Carpeta" if entry.is_dir else "Archivo",
            "ruta": self.ctx.root.absolute(entry.rel),
        }

    def _is_dir(self, rel: str) -> bool:
        info = self.ctx.root.lstat(rel)
        return info is not None and stat.S_ISDIR(info.st_mode)

    def _refuse_protected_content(self, rel: str) -> None:
        """Un directorio con elementos protegidos dentro no se mueve ni se retira."""
        if not self._is_dir(rel):
            return
        for entry in self.ctx.root.walk(rel):
            if self._forbidden(entry.rel):
                raise PathSecurityError("El directorio contiene elementos protegidos.")

    def _content(self, text: str) -> bytes:
        data = text.encode("utf-8")
        if len(data) > self.ctx.max_write_bytes:
            raise ToolValidationError(
                f"El contenido supera el límite de escritura de {self.ctx.max_write_bytes} bytes."
            )
        return data


# --- consulta -----------------------------------------------------------------


class ListDirArgs(ToolArgs):
    ruta: str = Field("~", description="Directorio a listar; por defecto, el personal.")
    mostrar_ocultos: bool = Field(
        False, description="Incluir elementos cuyo nombre empieza por punto."
    )


class ListDirectory(_FsTool):
    name: ClassVar[str] = "listar_directorio"
    description: ClassVar[str] = "Lista los archivos y carpetas de un directorio."
    effect: ClassVar[Effect] = Effect.INSPECT
    base_risk: ClassVar[RiskLevel] = RiskLevel.R0
    args_model: ClassVar[type[ToolArgs]] = ListDirArgs

    def plan(self, args: ListDirArgs) -> Operation:
        rel = self.ctx.root.relative(args.ruta)
        return self._operation(
            {"ruta": rel, "mostrar_ocultos": args.mostrar_ocultos},
            [rel],
            f"Listar {rel or 'el directorio personal'}",
        )

    def execute(self, args: ListDirArgs) -> list[dict[str, str]]:
        rel = self.ctx.root.relative(args.ruta)
        entries = self.ctx.root.list_dir(
            rel, show_hidden=args.mostrar_ocultos, hide=self._forbidden
        )
        return [self._entry(entry) for entry in entries]


class FindArgs(ToolArgs):
    termino: str = Field(description="Texto que debe aparecer en el nombre.")
    ruta: str = Field("~", description="Directorio desde el que buscar.")
    limite: int = Field(50, description="Número máximo de resultados.")


class FindFiles(_FsTool):
    name: ClassVar[str] = "buscar_archivos"
    description: ClassVar[str] = (
        "Busca archivos y carpetas cuyo nombre contenga un texto, sin distinguir mayúsculas."
    )
    effect: ClassVar[Effect] = Effect.INSPECT
    base_risk: ClassVar[RiskLevel] = RiskLevel.R0
    args_model: ClassVar[type[ToolArgs]] = FindArgs

    def plan(self, args: FindArgs) -> Operation:
        if not args.termino.strip():
            raise ToolValidationError("Debes indicar un término de búsqueda.")
        rel = self.ctx.root.relative(args.ruta)
        return self._operation(
            {"termino": args.termino, "ruta": rel, "limite": args.limite},
            [rel],
            f"Buscar '{args.termino}' en {rel or 'el directorio personal'}",
        )

    def execute(self, args: FindArgs) -> list[dict[str, str]]:
        rel = self.ctx.root.relative(args.ruta)
        limit = max(1, min(args.limite, self.ctx.max_results))
        needle = args.termino.lower()
        start_floor = self.ctx.policy.path_risk(rel, Effect.INSPECT)[0]

        def skip(child: str) -> bool:
            # No se entra en zonas más sensibles que el punto de partida autorizado.
            return self.ctx.policy.path_risk(child, Effect.INSPECT)[0] > start_floor

        if not self._is_dir(rel):
            raise ToolExecutionError("No es un directorio.")
        found: list[dict[str, str]] = []
        # Una búsqueda devuelve lo encontrado hasta examinar max_scan elementos; no falla
        # por que el directorio sea grande.
        for entry in self.ctx.root.walk(
            rel, skip=skip, max_entries=self.ctx.max_scan, stop_quietly=True
        ):
            if needle in entry.name.lower():
                found.append(self._entry(entry))
                if len(found) >= limit:
                    break
        return found


class PathArgs(ToolArgs):
    ruta: str = Field(description="Ruta del archivo, absoluta o relativa al directorio personal.")


class FileInfo(_FsTool):
    name: ClassVar[str] = "informacion_archivo"
    description: ClassVar[str] = "Devuelve nombre, extensión y tamaño de un archivo."
    effect: ClassVar[Effect] = Effect.INSPECT
    base_risk: ClassVar[RiskLevel] = RiskLevel.R0
    args_model: ClassVar[type[ToolArgs]] = PathArgs

    def plan(self, args: PathArgs) -> Operation:
        rel = self.ctx.root.relative(args.ruta)
        return self._operation({"ruta": rel}, [rel], f"Consultar información de {rel}")

    def execute(self, args: PathArgs) -> dict[str, Any]:
        rel = self.ctx.root.relative(args.ruta)
        info = self.ctx.root.info(rel)
        name = PurePosixPath(rel).name
        return {
            "nombre": name,
            "ruta": self.ctx.root.absolute(rel),
            "extension": PurePosixPath(name).suffix,
            "tamaño_bytes": info.st_size,
            "tamaño_mb": round(info.st_size / (1024 * 1024), 2),
        }


class ReadFile(_FsTool):
    name: ClassVar[str] = "leer_archivo"
    description: ClassVar[str] = "Lee el contenido de un archivo de texto pequeño."
    effect: ClassVar[Effect] = Effect.READ
    base_risk: ClassVar[RiskLevel] = RiskLevel.R1
    args_model: ClassVar[type[ToolArgs]] = PathArgs

    def plan(self, args: PathArgs) -> Operation:
        rel = self.ctx.root.relative(args.ruta)
        return self._operation({"ruta": rel}, [rel], f"Leer {rel}")

    def execute(self, args: PathArgs) -> str:
        data = self.ctx.root.read_bytes(self.ctx.root.relative(args.ruta), self.ctx.max_read_bytes)
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            raise ToolExecutionError("Este archivo no es texto UTF-8 legible.") from None


class NoArgs(ToolArgs):
    pass


class ListTrash(_FsTool):
    name: ClassVar[str] = "listar_papelera"
    description: ClassVar[str] = "Muestra los elementos que hay en la papelera de JARVIS."
    effect: ClassVar[Effect] = Effect.INSPECT
    base_risk: ClassVar[RiskLevel] = RiskLevel.R0
    args_model: ClassVar[type[ToolArgs]] = NoArgs

    def plan(self, args: NoArgs) -> Operation:
        return self._operation({}, [], "Listar la papelera")

    def execute(self, args: NoArgs) -> list[dict[str, Any]]:
        return [
            {
                "identificador": r.id,
                "ruta_original": self.ctx.root.absolute(r.original),
                "tipo": r.kind,
                "motivo": r.reason,
            }
            for r in self.ctx.trash.list()
        ]


# --- modificación -------------------------------------------------------------


class WriteArgs(ToolArgs):
    ruta: str = Field(description="Ruta del archivo.")
    contenido: str = Field(description="Texto completo que tendrá el archivo.")


class CreateFile(_FsTool):
    name: ClassVar[str] = "crear_archivo"
    description: ClassVar[str] = (
        "Crea un archivo de texto nuevo. Falla si ya existe; el directorio debe existir."
    )
    effect: ClassVar[Effect] = Effect.CREATE
    base_risk: ClassVar[RiskLevel] = RiskLevel.R2
    args_model: ClassVar[type[ToolArgs]] = WriteArgs

    def plan(self, args: WriteArgs) -> Operation:
        rel = self.ctx.root.relative(args.ruta)
        size = len(self._content(args.contenido))
        return self._operation(
            {"ruta": rel, "contenido": args.contenido}, [rel], f"Crear {rel} ({size} bytes)"
        )

    def state(self, args: WriteArgs) -> str:
        return self.ctx.root.state_token(self.ctx.root.relative(args.ruta))

    def execute(self, args: WriteArgs) -> dict[str, Any]:
        rel = self.ctx.root.relative(args.ruta)
        data = self._content(args.contenido)
        self.ctx.root.create_file(rel, data)
        return {"ruta": self.ctx.root.absolute(rel), "bytes": len(data)}


class ModifyFile(_FsTool):
    name: ClassVar[str] = "modificar_archivo"
    description: ClassVar[str] = (
        "Sustituye el contenido completo de un archivo de texto existente. "
        "La versión anterior queda en la papelera."
    )
    effect: ClassVar[Effect] = Effect.MODIFY
    base_risk: ClassVar[RiskLevel] = RiskLevel.R2
    args_model: ClassVar[type[ToolArgs]] = WriteArgs

    def plan(self, args: WriteArgs) -> Operation:
        rel = self.ctx.root.relative(args.ruta)
        size = len(self._content(args.contenido))
        return self._operation(
            {"ruta": rel, "contenido": args.contenido},
            [rel],
            f"Modificar {rel} ({size} bytes; la versión anterior va a la papelera)",
        )

    def state(self, args: WriteArgs) -> str:
        return self.ctx.root.state_token(self.ctx.root.relative(args.ruta))

    def execute(self, args: WriteArgs) -> dict[str, Any]:
        rel = self.ctx.root.relative(args.ruta)
        data = self._content(args.contenido)
        expected = self.ctx.root.state_token(rel)
        record, backup = self.ctx.trash.reserve_version(rel)
        try:
            self.ctx.root.replace_file(rel, data, expect=expected, backup_to=backup)
        except BaseException:
            self.ctx.trash.discard(record)
            raise
        return {
            "ruta": self.ctx.root.absolute(rel),
            "bytes": len(data),
            "version_anterior": record.id,
        }


class MoveArgs(ToolArgs):
    origen: str = Field(description="Ruta actual del archivo o carpeta.")
    destino: str = Field(description="Ruta nueva. No debe existir.")


class MoveFile(_FsTool):
    name: ClassVar[str] = "mover_archivo"
    description: ClassVar[str] = "Mueve o renombra un archivo o carpeta. Nunca sobrescribe."
    effect: ClassVar[Effect] = Effect.MOVE
    base_risk: ClassVar[RiskLevel] = RiskLevel.R2
    args_model: ClassVar[type[ToolArgs]] = MoveArgs

    def _paths(self, args: MoveArgs) -> tuple[str, str]:
        return self.ctx.root.relative(args.origen), self.ctx.root.relative(args.destino)

    def plan(self, args: MoveArgs) -> Operation:
        source, destination = self._paths(args)
        is_dir = self._is_dir(source)
        return self._operation(
            {"origen": source, "destino": destination},
            [source, destination],
            f"Mover {'la carpeta ' if is_dir else ''}{source} a {destination}",
            RiskLevel.R3 if is_dir else None,
        )

    def state(self, args: MoveArgs) -> str:
        return self.ctx.root.state_token(*self._paths(args))

    def execute(self, args: MoveArgs) -> dict[str, str]:
        source, destination = self._paths(args)
        self._refuse_protected_content(source)
        self.ctx.root.move(source, destination)
        return {
            "origen": self.ctx.root.absolute(source),
            "destino": self.ctx.root.absolute(destination),
        }


class TrashFile(_FsTool):
    name: ClassVar[str] = "enviar_a_papelera"
    description: ClassVar[str] = (
        "Retira un archivo o carpeta a la papelera de JARVIS. Se puede restaurar."
    )
    effect: ClassVar[Effect] = Effect.DELETE
    base_risk: ClassVar[RiskLevel] = RiskLevel.R2
    args_model: ClassVar[type[ToolArgs]] = PathArgs

    def plan(self, args: PathArgs) -> Operation:
        rel = self.ctx.root.relative(args.ruta)
        is_dir = self._is_dir(rel)
        return self._operation(
            {"ruta": rel},
            [rel],
            f"Enviar a la papelera {'la carpeta ' if is_dir else ''}{rel}",
            RiskLevel.R3 if is_dir else None,
        )

    def state(self, args: PathArgs) -> str:
        return self.ctx.root.state_token(self.ctx.root.relative(args.ruta))

    def execute(self, args: PathArgs) -> dict[str, str]:
        rel = self.ctx.root.relative(args.ruta)
        self._refuse_protected_content(rel)
        record = self.ctx.trash.put(rel)
        return {"identificador": record.id, "ruta_original": self.ctx.root.absolute(rel)}


class RestoreArgs(ToolArgs):
    identificador: str = Field(
        description="Identificador del elemento, tal como aparece en listar_papelera."
    )


class RestoreFromTrash(_FsTool):
    name: ClassVar[str] = "restaurar_de_papelera"
    description: ClassVar[str] = (
        "Devuelve un elemento de la papelera a su ruta original. Nunca sobrescribe."
    )
    effect: ClassVar[Effect] = Effect.MOVE
    base_risk: ClassVar[RiskLevel] = RiskLevel.R2
    args_model: ClassVar[type[ToolArgs]] = RestoreArgs

    def plan(self, args: RestoreArgs) -> Operation:
        record = self.ctx.trash.get(args.identificador)
        return self._operation(
            {"identificador": record.id},
            [record.original],
            f"Restaurar {record.original} desde la papelera",
        )

    def state(self, args: RestoreArgs) -> str:
        record = self.ctx.trash.get(args.identificador)
        return self.ctx.root.state_token(record.original)

    def execute(self, args: RestoreArgs) -> dict[str, str]:
        record = self.ctx.trash.restore(args.identificador)
        return {"ruta": self.ctx.root.absolute(record.original)}


FILESYSTEM_TOOLS: tuple[type[_FsTool], ...] = (
    ListDirectory,
    FindFiles,
    FileInfo,
    ReadFile,
    ListTrash,
    CreateFile,
    ModifyFile,
    MoveFile,
    TrashFile,
    RestoreFromTrash,
)

READ_ONLY_TOOLS = frozenset(tool.name for tool in FILESYSTEM_TOOLS if not tool.effect.mutating)


def register_filesystem_tools(registry: ToolRegistry, context: FsContext) -> None:
    """Registra todas las herramientas de archivos."""
    for tool_class in FILESYSTEM_TOOLS:
        registry.register(tool_class(context))
