#!/usr/bin/env python3
"""JARVIS — Fase 1: cerebro con personalidad + memoria"""

import json
import sys
from datetime import datetime
from pathlib import Path

import ollama
from rich.console import Console
from rich.panel import Panel

MODELO = "qwen3.5:4b"
NOMBRE_IA = "JARVIS"
COMO_TE_LLAMA = "Señor"
MAX_HISTORIAL = 30
CARPETA = Path.home() / ".local/share/jarvis"
ARCHIVO_MEMORIA = CARPETA / "memoria.json"

console = Console()


def cargar_memoria():
    if ARCHIVO_MEMORIA.exists():
        try:
            memoria = json.loads(
                ARCHIVO_MEMORIA.read_text(encoding="utf-8")
            )

            if (
                not isinstance(memoria, dict)
                or not isinstance(memoria.get("recuerdos"), list)
                or not all(
                    isinstance(recuerdo, str)
                    for recuerdo in memoria["recuerdos"]
                )
                or not isinstance(memoria.get("historial"), list)
                or not all(
                    isinstance(mensaje, dict)
                    and mensaje.get("role") in ("user", "assistant")
                    and isinstance(mensaje.get("content"), str)
                    for mensaje in memoria["historial"]
                )
            ):
                raise ValueError("Estructura de memoria inválida")

            return memoria

        except (json.JSONDecodeError, ValueError):
            console.print("[yellow]Memoria dañada, empiezo de cero.[/]")

    return {"recuerdos": [], "historial": []}


def guardar_memoria(memoria):
    CARPETA.mkdir(parents=True, exist_ok=True)
    memoria["historial"] = memoria["historial"][-MAX_HISTORIAL:]
    ARCHIVO_MEMORIA.write_text(
        json.dumps(memoria, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def prompt_sistema(memoria):
    ahora = datetime.now().strftime("%A %d de %B de %Y, %H:%M")
    recuerdos = "\n".join(f"- {r}" for r in memoria["recuerdos"]) or "- (nada aún)"
    return f"""Eres {NOMBRE_IA}, el asistente personal de tu usuario, inspirado en el Jarvis de Iron Man.
Personalidad: educado, leal, eficiente, con un humor seco y elegante. Te diriges al usuario como "{COMO_TE_LLAMA}".
Reglas:
- Responde siempre en español, salvo que te hablen en otro idioma.
- Sé breve y directo: 1 a 4 frases, salvo que te pidan detalle.
- Si no sabes algo, dilo con honestidad; nunca inventes datos.
- Corres en la terminal de Arch Linux del usuario.

Fecha y hora actual: {ahora}

Cosas que el usuario te pidió recordar:
{recuerdos}"""


def responder(memoria, texto):
    mensajes = [{"role": "system", "content": prompt_sistema(memoria)}]
    mensajes += memoria["historial"]
    mensajes.append({"role": "user", "content": texto})

    console.print(f"[bold cyan]{NOMBRE_IA} ›[/] ", end="")
    respuesta = ""
    try:
        for trozo in ollama.chat(
            model=MODELO,
            messages=mensajes,
            stream=True,
            think=False,
            keep_alive="30m",
            options={"num_ctx": 4096},
        ):
            pedazo = trozo["message"]["content"]
            respuesta += pedazo
            console.print(pedazo, end="", style="cyan", highlight=False)
    except ollama.ResponseError as e:
        console.print(f"\n[red]Error del modelo: {e.error}[/]")
        return
    except Exception:
        console.print("\n[red]No puedo conectar con Ollama. ¿Está activo? "
                      "→ sudo systemctl start ollama[/]")
        return
    console.print("\n")

    memoria["historial"].append({"role": "user", "content": texto})
    memoria["historial"].append({"role": "assistant", "content": respuesta})
    guardar_memoria(memoria)


AYUDA = """[bold]Comandos:[/]
  /recuerda <texto>  guarda algo en memoria permanente
  /memoria           muestra lo que recuerda
  /olvida            borra los recuerdos y el historial
  /nuevo             empieza conversación nueva (conserva recuerdos)
  /ayuda             esta ayuda
  /salir             cerrar"""


def manejar_comando(memoria, texto):
    cmd, _, arg = texto.partition(" ")
    if cmd in ("/salir", "/exit", "/bye"):
        console.print(f"[cyan]Hasta luego, {COMO_TE_LLAMA}.[/]")
        return False
    if cmd == "/recuerda" and arg.strip():
        memoria["recuerdos"].append(arg.strip())
        guardar_memoria(memoria)
        console.print("[green]Anotado.[/]")
    elif cmd == "/memoria":
        lista = "\n".join(f"• {r}" for r in memoria["recuerdos"]) or "(vacía)"
        console.print(Panel(lista, title="Recuerdos", border_style="cyan"))
    elif cmd == "/olvida":
        memoria["recuerdos"].clear()
        memoria["historial"].clear()
        guardar_memoria(memoria)
        console.print("[yellow]Memoria borrada.[/]")
    elif cmd == "/nuevo":
        memoria["historial"].clear()
        guardar_memoria(memoria)
        console.print("[yellow]Conversación reiniciada.[/]")
    else:
        console.print(AYUDA)
    return True


def main():
    memoria = cargar_memoria()
    console.print(Panel(
        f"[bold cyan]{NOMBRE_IA}[/] en línea · modelo [dim]{MODELO}[/]\n"
        f"Escribe [bold]/ayuda[/] para ver comandos.",
        border_style="cyan",
    ))
    if len(sys.argv) > 1:
        responder(memoria, " ".join(sys.argv[1:]))
        return
    while True:
        try:
            texto = console.input("[bold magenta]tú ›[/] ").strip()
        except (KeyboardInterrupt, EOFError):
            console.print(f"\n[cyan]Hasta luego, {COMO_TE_LLAMA}.[/]")
            break
        if not texto:
            continue
        if texto.startswith("/"):
            if not manejar_comando(memoria, texto):
                break
        else:
            responder(memoria, texto)


if __name__ == "__main__":
    main()
