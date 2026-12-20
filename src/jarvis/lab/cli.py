"""Acciones locales del operador separadas del historial y del router del modelo."""

from __future__ import annotations

import argparse
import getpass
import importlib
import json
import os
import re
import subprocess
import sys
import warnings
from collections.abc import Callable, Sequence
from pathlib import Path

from . import identity, links, probability, senses, storage


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="friday --lab", description="Laboratorio local de Friday")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("instalar-nombre", help="Instalar el detector del nombre Friday")
    sub.add_parser("instalar-voz", help="Descargar y verificar la voz en español")
    talk = sub.add_parser("hablar", help="Sintetizar una frase sin Ollama")
    talk.add_argument("texto", nargs="*")
    talk.add_argument("--wav", action="store_true", help="WAV a stdout en vez de altavoces")
    binary = sub.add_parser("eventos", help="Pronóstico binario y puntuación de Brier")
    binary.add_argument("bits", help="Serie cronológica, por ejemplo 001011")
    test = sub.add_parser("tasa", help="Intervalo de Wilson de una tasa de error")
    test.add_argument("errores", type=int)
    test.add_argument("total", type=int)
    trend = sub.add_parser("tendencia", help="Kalman de un paso con intervalo regular")
    trend.add_argument("umbral", type=float)
    trend.add_argument("valores", type=float, nargs="+")
    trend.add_argument("--dt", type=float, default=1.0)
    trend.add_argument("--q", type=float, default=0.02)
    trend.add_argument("--varianza", type=float, default=1.0)
    for cmd in ("estado", "modelos", "perfiles", "borrar", "registrar", "reconocer", "wifi", "bt"):
        action = sub.add_parser(cmd)
        if cmd in ("wifi", "bt"):
            action.add_argument("address", nargs="?", help="UUID de Wi-Fi o MAC Bluetooth")
        if cmd in ("borrar", "registrar"):
            action.add_argument("alias")
        if cmd in ("registrar", "reconocer"):
            action.add_argument("--modo", choices=["cara", "voz", "ambos"], default="ambos")
            action.add_argument("--camara", type=int, default=0)
            action.add_argument("--microfono", type=int)
    return p


def status(root: Path) -> None:
    print("Cámaras V4L2:", [p.name for p in Path("/dev").glob("video[0-9]*")])
    for name in ["nmcli", "bluetoothctl"]:
        print(name, "instalado" if os.access("/usr/bin/" + name, os.X_OK) else "ausente")
    for package in ["cv2", "numpy", "sherpa_onnx", "cryptography", "sounddevice"]:
        try:
            mod = importlib.import_module(package)
            print(package, getattr(mod, "__version__", "disponible"))
            if package == "sounddevice":
                for i, d in enumerate(mod.query_devices()):
                    if d["max_input_channels"]:
                        print("Entrada", i, ascii(d["name"]))
        except Exception as exc:
            print(package, "sin acceso", type(exc).__name__)
    for key in storage.MODELS:
        try:
            storage.model(root / "laboratorio", key)
            print(key, "verificado")
        except ValueError as exc:
            print(exc)


def confirm(detail: str) -> None:
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ValueError("Usa una terminal interactiva local.")
    print(detail, file=sys.stderr)
    if input("Escribe confirmo para continuar: ").strip() != "confirmo":
        raise ValueError("Operación cancelada.")


def profiles(
    args: argparse.Namespace,
    directory: Path,
    *,
    authorize: Callable[[str], None] | None = None,
    ask: Callable[[str], str] | None = None,
    password_input: Callable[[str], str] | None = None,
) -> None:
    approve = authorize or confirm
    secret = password_input or getpass.getpass
    prompt = ask or input
    path = directory / "perfiles.enc"
    enroll = args.cmd == "registrar"
    if args.cmd in ("registrar", "borrar") and not re.fullmatch(r"[\w-]{1,40}", args.alias):
        raise ValueError("Alias de 1 a 40 letras, cifras, guion o guion bajo.")
    if not enroll and not path.exists():
        raise ValueError("Primero registra una persona.")
    if args.cmd in ("registrar", "reconocer"):
        if args.camara < 0 or (args.microfono is not None and args.microfono < 0):
            raise ValueError("Índice negativo.")
        kinds = ["cara", "voz"] if args.modo == "ambos" else [args.modo]
        for key in storage.MODELS:
            if ("voz" if key == "voz" else "cara") in kinds:
                storage.model(directory, key)
        approve(
            f"{args.cmd} · {args.modo}. Solo con consentimiento de los presentes. "
            "Capturas temporales. El registro guarda plantillas cifradas."
        )
    else:
        approve(args.cmd + " " + getattr(args, "alias", ""))
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = secret("Frase de los perfiles (mínimo 12 caracteres): ")
        if not path.exists() and password != secret("Repite la frase: "):
            raise ValueError("Las frases no coinciden.")
    people = storage.read(path, password)
    if args.cmd == "perfiles":
        for alias, profile in people.items():
            print(alias, ", ".join(profile))
        return
    if args.cmd == "borrar":
        if args.alias not in people:
            raise ValueError("Perfil inexistente.")
        del people[args.alias]
        storage.write(path, password, people)
        print("Perfil retirado.")
        return
    if enroll and args.alias in people:
        raise ValueError("El alias ya existe. Bórralo explícitamente para volver a registrarlo.")
    if not enroll and any(not any(k in profile for profile in people.values()) for k in kinds):
        raise ValueError("Faltan perfiles para el modo elegido. Usa --modo cara o --modo voz.")
    templates = {}
    matches = {}
    for kind in kinds:
        samples = []
        for i in range(3 if enroll else 1):
            visual = kind == "cara"
            hint = (
                "Mira a la cámara con ligeros cambios de ángulo."
                if visual
                else ("Habla 4 s a partir de Enter. Usa una frase distinta y una sola voz.")
            )
            prompt(f"{kind} · toma {i + 1}. {hint} Pulsa Enter para iniciar. ")
            samples.append(
                senses.capture(directory, kind, args.camara if visual else args.microfono)
            )
        if enroll:
            templates[kind] = identity.template(samples, kind)
        else:
            result = identity.identify(samples[0], people, kind)
            matches[kind] = result
            print(kind, result.reason, result.alias or "—", f"coseno {result.score:.3f}")
    if enroll:
        people[args.alias] = templates
        storage.write(path, password, people)
        print("Registro local terminado.")
    elif len(matches) == 2:
        print(identity.agreement(matches["cara"], matches["voz"]))


def execute(args: argparse.Namespace, root: Path) -> None:
    if args.cmd == "instalar-nombre":
        from . import call_name

        with storage.locked(storage.private(root)):
            call_name.files(root / "laboratorio", download=True)
        print("Detector de Friday verificado.")
        return
    if args.cmd in ("instalar-voz", "hablar"):
        from . import speech

        if args.cmd == "instalar-voz":
            with storage.locked(storage.private(root)):
                speech.files(root, download=True)
            print("Voz en español verificada.")
            return
        message = " ".join(args.texto) or speech.GREETING
        speaker = speech.Speaker(root)
        if args.wav:
            if sys.stdout.isatty():
                raise ValueError("Redirige --wav a un archivo o una tubería.")
            sys.stdout.buffer.write(speech.wav(speaker.render(message)))
        else:
            speaker.say(message)
    elif args.cmd == "eventos":
        if not re.fullmatch("[01]+", args.bits):
            raise ValueError("La secuencia solo puede contener 0 y 1.")
        print(json.dumps(probability.evaluate(map(int, args.bits)), indent=2))
    elif args.cmd == "tasa":
        interval = probability.wilson(args.errores, args.total)
        print(json.dumps({"tasa": args.errores / args.total, "ic95": interval}, indent=2))
    elif args.cmd == "tendencia":
        print(
            json.dumps(
                probability.forecast(args.valores, args.umbral, args.dt, args.q, args.varianza),
                indent=2,
                allow_nan=False,
            )
        )
    elif args.cmd == "estado":
        status(root)
    elif args.cmd in ("wifi", "bt"):
        if args.address:
            confirm(f"Activar {args.cmd} {args.address!a}. Puede interrumpir otra conexión.")
            links.connect(args.cmd, args.address)
            print("Conexión verificada.")
        else:
            known = links.wifi() if args.cmd == "wifi" else links.bluetooth()
            print("Guardados o emparejados:", len(known))
            for uid, name in known.items():
                print(ascii(uid), ascii(name))
    else:
        directory = storage.private(root)
        with storage.locked(directory):
            if args.cmd == "modelos":
                for key in storage.MODELS:
                    storage.model(directory, key, download=True)
                    print(key, "verificado")
            else:
                profiles(args, directory)


def run(argv: Sequence[str], root: Path) -> int:
    try:
        execute(parser().parse_args(argv or ["--help"]), root)
        return 0
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        print("Cancelado. Se requiere una terminal con entrada privada.", file=sys.stderr)
        return 1
    except ImportError:
        print("Instala el extra sensores.", file=sys.stderr)
        return 1
    except (OSError, ValueError, OverflowError, subprocess.TimeoutExpired) as exc:
        print("Laboratorio:", exc, file=sys.stderr)
        return 1
