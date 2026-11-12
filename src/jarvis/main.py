"""Punto de entrada: lee argumentos, carga la configuración y lanza la interfaz."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from rich.console import Console

from jarvis.core.application import build_application
from jarvis.core.config import load_settings
from jarvis.core.exceptions import ConfigError, JarvisError
from jarvis.core.logging import configure_logging
from jarvis.integrations.desktop_status import DesktopStatus
from jarvis.interfaces.approval import ConsoleApprover
from jarvis.interfaces.cli import TerminalUI


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jarvis", description="Asistente personal local.")
    parser.add_argument("--config", type=Path, help="fichero de configuración TOML")
    parser.add_argument(
        "--log-level",
        default="WARNING",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="nivel del log de aplicación (por stderr, en JSON)",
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

    TerminalUI(app, console).run(" ".join(args.mensaje) or None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
