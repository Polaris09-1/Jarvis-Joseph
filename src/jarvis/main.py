"""Punto de entrada: lee argumentos, carga la configuración y lanza la interfaz."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from rich.console import Console

from jarvis.core.config import load_settings
from jarvis.core.exceptions import ConfigError, JarvisError
from jarvis.core.logging import configure_logging


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jarvis", description="Asistente personal local.")
    parser.add_argument("--voz", action="store_true", help="leer respuestas en voz alta")
    parser.add_argument("--config", type=Path, help="fichero de configuración TOML")
    parser.add_argument(
        "--log-level",
        default="WARNING",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="nivel del log de aplicación (por stderr, en JSON)",
    )
    parser.add_argument(
        "--comprobar",
        action="store_true",
        help="comprueba datos, auditoría, memoria y conexión con el modelo, y termina",
    )
    parser.add_argument(
        "--lab", nargs=argparse.REMAINDER, help="laboratorio local, ver --lab --help"
    )
    parser.add_argument(
        "mensaje",
        nargs="*",
        help="si se indica, responde a este mensaje y termina",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecuta JARVIS. Devuelve el código de salida del proceso."""
    args = _parser().parse_args(sys.argv[1:] if argv is None else argv)
    configure_logging(args.log_level)
    console = Console()

    def warn_corruption(path: Path, moved: Path | None) -> None:
        console.print(
            f"[yellow]{path.name} estaba dañado: lo he apartado en "
            f"{moved.name if moved else '?'} y empiezo de cero.[/]"
        )

    try:
        settings = load_settings(args.config)
        if args.lab is not None:
            from jarvis.lab.cli import run

            return run(args.lab, settings.paths.data_dir)
        # El laboratorio se inicia sin importar Ollama ni inicializar sus clientes HTTP.
        from jarvis.core.application import build_application
        from jarvis.core.diagnostics import run_diagnostics
        from jarvis.integrations.desktop_status import DesktopStatus
        from jarvis.interfaces.approval import ConsoleApprover
        from jarvis.interfaces.cli import TerminalUI

        app = build_application(
            settings,
            approver=ConsoleApprover(console),
            on_memory_corruption=warn_corruption,
            status=DesktopStatus.from_environment(),
        )
    except ConfigError as exc:
        console.print(f"[red]Configuración no válida: {exc}[/]")
        return 2
    except JarvisError as exc:
        console.print(f"[red]No se pudo iniciar: {exc}[/]")
        return 1

    if args.comprobar:
        checks = run_diagnostics(app)
        for check in checks:
            mark = "[green]✓[/]" if check.ok else "[red]✗[/]"
            console.print(f"{mark} [bold]{check.name}[/]: {check.detail}", highlight=False)
        return 0 if all(check.ok for check in checks) else 1

    TerminalUI(app, console, voice=args.voz).run(" ".join(args.mensaje) or None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
