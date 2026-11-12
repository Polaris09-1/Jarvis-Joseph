"""Confirmación humana en la terminal.

Es el único canal por el que se aprueba una operación. El modelo no puede
escribir en él: las respuestas se leen del teclado, no de la conversación.
Ante cualquier respuesta dudosa, la operación se rechaza.
"""

from __future__ import annotations

from collections.abc import Collection

from rich.console import Console
from rich.panel import Panel

from jarvis.security.approval import ApprovalRequest, Manifest
from jarvis.security.identity import MAIN_AGENT
from jarvis.security.policy import Outcome
from jarvis.security.risk import RiskLevel

YES = {"s", "si", "sí", "y", "yes"}
STRONG_WORD = "confirmo"


class ConsoleApprover:
    """Pregunta al usuario antes de ejecutar operaciones de riesgo R2 o R3."""

    def __init__(self, console: Console) -> None:
        self._console = console

    def _ask(self, prompt: str) -> str:
        try:
            return self._console.input(prompt).strip().lower()
        except (EOFError, KeyboardInterrupt):
            self._console.print()
            return ""

    def _strong_confirmation(self) -> bool:
        answer = self._ask(
            f"[bold red]Riesgo alto.[/] Escribe [bold]{STRONG_WORD}[/] para autorizar: "
        )
        return answer == STRONG_WORD

    def confirm(self, request: ApprovalRequest) -> bool:
        """Muestra la operación exacta y devuelve ``True`` solo con un sí explícito."""
        lines = [f"[bold]{request.operation.summary}[/]"]
        if request.principal.agent_id != MAIN_AGENT:
            lines.append(f"Solicitado por el subagente: {request.principal.agent_id}")
        lines.extend(f"· {reason}" for reason in request.reasons)
        self._console.print(
            Panel(
                "\n".join(lines),
                title=f"Confirmación necesaria · {request.risk.name} {request.risk.label}",
                border_style="red" if request.risk >= RiskLevel.R3 else "yellow",
            )
        )
        if request.risk >= RiskLevel.R3:
            return self._strong_confirmation()
        return self._ask("¿Lo autorizas? [s/N] ") in YES

    def confirm_manifest(self, manifest: Manifest) -> Collection[str]:
        """Presenta un lote y devuelve los identificadores aprobados."""
        approvable: dict[str, RiskLevel] = {}
        lines = []
        for item in manifest.items:
            summary = item.operation.summary
            if item.approvable:
                approvable[item.id] = item.decision.risk
                lines.append(f"[bold]\\[{item.id}][/] {item.decision.risk.name}  {summary}")
            elif item.decision.outcome is Outcome.ALLOW:
                lines.append(f"[dim] ·  {summary} (no requiere confirmación)[/]")
            else:
                reason = "; ".join(item.decision.reasons) or item.decision.code
                lines.append(f"[dim] ✗  {summary} — denegada: {reason}[/]")
        self._console.print(
            Panel("\n".join(lines), title="Lote de operaciones", border_style="yellow")
        )
        answer = self._ask("Aprueba: [bold]todo[/], [bold]nada[/] o números separados por comas: ")
        if answer == "todo":
            chosen = set(approvable)
        elif answer in ("", "nada"):
            return []
        else:
            chosen = {part.strip() for part in answer.split(",") if part.strip()}
            if not chosen <= set(approvable):
                self._console.print("[red]Respuesta no válida: no se aprueba nada.[/]")
                return []
        if (
            any(approvable[item] >= RiskLevel.R3 for item in chosen)
            and not self._strong_confirmation()
        ):
            return []
        return sorted(chosen, key=int)
