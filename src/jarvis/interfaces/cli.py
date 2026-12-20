"""Interfaz de terminal de JARVIS.

Solo presenta: lee lo que escribe el usuario, muestra la respuesta y traduce
los comandos ``/...`` a llamadas a la memoria. La conversación, la memoria y
el modelo viven en sus propios módulos.
"""

from __future__ import annotations

import subprocess

from rich.console import Console
from rich.panel import Panel

from jarvis.ai.conversation import TextDelta, ToolFinished, ToolStarted
from jarvis.core.application import Application
from jarvis.core.exceptions import (
    JarvisError,
    MemoryStoreError,
    MemoryValidationError,
    ModelError,
    ModelNotFoundError,
    ModelUnavailableError,
)
from jarvis.lab.speech import GREETING, Narration, Speaker, spoken

AYUDA = """[bold]Comandos:[/]
  /recuerda <texto>  guarda algo en memoria permanente
  /memoria           muestra lo que recuerda
  /olvida            borra los recuerdos y el historial
  /nuevo             empieza conversación nueva (conserva recuerdos)
  /tarea <texto>     divide una tarea en subtareas y las delega en subagentes
  /herramientas      lista las herramientas disponibles y su riesgo
  /auditoria         verifica el registro de auditoría
  /lab               predicción, identidad y conexiones locales
  /voz               activar, desactivar o probar voz en español
  /ayuda             esta ayuda
  /salir             cerrar"""


class TerminalUI:
    """Bucle de conversación en la terminal."""

    def __init__(
        self, app: Application, console: Console | None = None, *, voice: bool = False
    ) -> None:
        self.app = app
        self.console = console or Console()
        self._speaker = Speaker(app.settings.paths.data_dir) if voice else None
        self._name = app.settings.persona.name
        self._address = app.settings.persona.address_user_as

    # -- arranque ------------------------------------------------------------

    def run(self, message: str | None = None) -> None:
        """Muestra la cabecera y atiende un mensaje único o el bucle interactivo."""
        self.console.print(
            Panel(
                f"[bold cyan]{self._name}[/] en línea · modelo "
                f"[dim]{self.app.settings.model.model}[/]\n"
                f"Escribe [bold]/ayuda[/] para ver comandos.",
                border_style="cyan",
            )
        )
        if self.app.legacy_import:
            imported = self.app.legacy_import
            self.console.print(
                f"[dim]Importados {imported.memories} recuerdos y {imported.messages} mensajes "
                f"de memoria.json (el fichero original no se ha modificado).[/]"
            )
        if message:
            self.respond(message)
            return
        while True:
            try:
                text = self.console.input("[bold magenta]tú ›[/] ").strip()
            except (KeyboardInterrupt, EOFError):
                self.console.print(f"\n[cyan]Hasta luego, {self._address}.[/]")
                break
            if not text:
                continue
            if text.startswith("/"):
                if not self.handle_command(text):
                    break
            else:
                self.respond(text)

    # -- conversación --------------------------------------------------------

    def respond(self, text: str) -> None:
        """Envía ``text`` al modelo y muestra la respuesta según llega."""
        self.console.print(f"[bold cyan]{self._name} ›[/] ", end="")
        status = self.app.status
        status.set("pensando")
        error = None
        try:
            with Narration(self._speaker) as reader:
                error = self._stream_answer(text, reader)
                if error:
                    reader.cancel()
        except ValueError as exc:
            self.console.print(str(exc), markup=False)
        except KeyboardInterrupt:
            self.console.print("Lectura interrumpida.")
        if error:
            status.set("error")
            self.console.print(f"\n[red]{error}[/]")
            return
        status.set("reposo")
        self.console.print("\n")

    def _say(self, speaker: Speaker, text: str) -> None:
        try:
            if spoken(text):
                speaker.say(text)
        except KeyboardInterrupt:
            self.console.print("Lectura interrumpida.")
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            self.console.print(f"Voz no disponible. {exc}", markup=False)

    def _stream_answer(self, text: str, reader: Narration) -> str | None:
        """Muestra la respuesta. Devuelve un mensaje de error, o ``None`` si todo fue bien."""
        answering = False
        try:
            for event in self.app.conversation.respond(text):
                if isinstance(event, TextDelta):
                    if not answering:
                        answering = True
                        self.app.status.set("respondiendo")
                    reader.feed(event.text)
                    self.console.print(event.text, end="", style="cyan", highlight=False)
                elif isinstance(event, ToolStarted):
                    self.console.print(f"\n[dim]· herramienta: {event.name}[/]", highlight=False)
                elif isinstance(event, ToolFinished) and not event.ok:
                    self.console.print(f"[dim]· {event.name}: {event.error}[/]", highlight=False)
        except ModelUnavailableError:
            return "No puedo conectar con Ollama. ¿Está activo? → sudo systemctl start ollama"
        except ModelNotFoundError as exc:
            return f"Error del modelo: {exc} → ollama pull {self.app.settings.model.model}"
        except ModelError as exc:
            return f"Error del modelo: {exc}"
        except MemoryStoreError as exc:
            return f"No pude guardar la conversación: {exc}"
        return None

    # -- comandos ------------------------------------------------------------

    def handle_command(self, text: str) -> bool:
        """Ejecuta un comando ``/...``. Devuelve ``False`` si hay que salir."""
        command, _, argument = text.partition(" ")
        memory = self.app.memory
        try:
            if command in ("/salir", "/exit", "/bye"):
                self.console.print(f"[cyan]Hasta luego, {self._address}.[/]")
                return False
            if command == "/recuerda" and argument.strip():
                memory.remember(argument)
                self.console.print("[green]Anotado.[/]")
            elif command == "/voz":
                mode = argument.strip().casefold()
                if mode == "activar":
                    self._speaker = Speaker(self.app.settings.paths.data_dir)
                    self.console.print("Las respuestas se leerán en voz alta durante esta sesión.")
                elif mode == "desactivar":
                    self._speaker = None
                    self.console.print("Voz desactivada.")
                elif mode == "probar":
                    speaker = self._speaker or Speaker(self.app.settings.paths.data_dir)
                    self._say(speaker, GREETING)
                else:
                    state = "activa" if self._speaker else "inactiva"
                    self.console.print(f"Voz {state}. Usa /voz activar, desactivar o probar.")
            elif command == "/lab":
                from jarvis.lab.cli import run

                run(argument.split(), self.app.settings.paths.data_dir)
            elif command == "/memoria":
                lines = "\n".join(f"• {record.text}" for record in memory.recall()) or "(vacía)"
                self.console.print(Panel(lines, title="Recuerdos", border_style="cyan"))
            elif command == "/olvida":
                memory.forget_all()
                memory.clear_history()
                self.console.print("[yellow]Memoria borrada.[/]")
            elif command == "/nuevo":
                memory.clear_history()
                self.console.print("[yellow]Conversación reiniciada.[/]")
            elif command == "/tarea" and argument.strip():
                self._run_task(argument.strip())
            elif command == "/herramientas":
                self._show_tools()
            elif command == "/auditoria":
                self._verify_audit()
            else:
                self.console.print(AYUDA)
        except MemoryValidationError as exc:
            self.console.print(f"[red]No puedo guardar eso: {exc}.[/]")
        except MemoryStoreError as exc:
            self.console.print(f"[red]Error de memoria: {exc}[/]")
        return True

    def _show_tools(self) -> None:
        lines = []
        for name in self.app.registry.names():
            tool = self.app.registry.get(name)
            if tool is not None:
                lines.append(f"{tool.base_risk.name}  [bold]{name}[/]  {tool.description}")
        self.console.print(
            Panel(
                "\n".join(lines),
                title="Herramientas (R0-R1 sin confirmación · R2-R3 con confirmación)",
                border_style="cyan",
            )
        )

    def _verify_audit(self) -> None:
        result = self.app.audit.verify()
        if result.ok:
            self.console.print(f"[green]Auditoría íntegra: {result.entries} entradas.[/]")
        else:
            self.console.print(f"[red]Auditoría alterada: {result.error}.[/]")

    def _run_task(self, task: str) -> None:
        """Orquesta una tarea y muestra el estado de cada subtarea y el resumen."""
        try:
            result = self.app.orchestrator.run(self.app.principal, task)
        except JarvisError as exc:
            self.console.print(f"[red]No se pudo completar la tarea: {exc}[/]")
            return
        for item in result.subtasks:
            color = "green" if item.status == "ok" else "yellow"
            detail = f" — {item.error}" if item.error else ""
            self.console.print(
                f"[{color}]· {item.status}[/] [dim]({item.task.profile})[/] "
                f"{item.task.instruction}{detail}",
                highlight=False,
            )
        self.console.print(f"[bold cyan]{self._name} ›[/] {result.summary}\n", highlight=False)
