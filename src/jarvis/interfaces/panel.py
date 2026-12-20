"""Puente privado para la barra. Mensajes JSON por tuberías del proceso hijo."""

from __future__ import annotations

import io
import json
import re
import secrets
import subprocess
import sys
from collections.abc import Collection
from contextlib import redirect_stderr, redirect_stdout
from typing import TextIO

from jarvis.ai.conversation import TextDelta
from jarvis.core.application import Application, build_application
from jarvis.core.config import load_settings
from jarvis.core.exceptions import JarvisError, ModelUnavailableError
from jarvis.interfaces import project_docs
from jarvis.lab import cli, links, senses, speech, storage
from jarvis.security.approval import ApprovalRequest, Manifest

HELP = """Escribe para conversar con el modelo configurado. Comandos locales:
 /llamar  ·  Di Friday tras confirmar una toma de 3 segundos.
 /proyecto  ·  /buscar Kalman  ·  /doc 1
 /lab hablar Buenas noches, señor.
 /lab eventos 110101
 /lab tendencia 60 24 31 39 46 53
 /lab registrar MiAlias
 /lab reconocer --modo cara
 /lab reconocer --modo voz
 /lab perfiles  ·  /lab borrar MiAlias
 /lab wifi UUID  ·  /lab bt MAC
 /memoria  ·  /recuerda texto  ·  /nuevo
 /herramientas  ·  /auditoria  ·  /tarea texto
 /olvida borra historial y recuerdos con confirmación."""
ALLOWED = {
    "estado",
    "eventos",
    "tendencia",
    "tasa",
    "hablar",
    "wifi",
    "bt",
    "registrar",
    "reconocer",
    "borrar",
    "perfiles",
}


class Bridge:
    def __init__(self, source: TextIO, sink: TextIO):
        self.source = source
        self.sink = sink
        self.speaker: speech.Speaker | None = None

    def send(self, kind: str, text: str = "", token: str = "") -> None:
        print(json.dumps({"kind": kind, "text": text, "token": token}), file=self.sink, flush=True)

    def prompt(self, kind: str, detail: str) -> str:
        token = secrets.token_hex(16)
        self.send(kind, detail, token)
        line = self.source.readline(16384)
        if not line.endswith("\n"):
            raise EOFError
        answer = json.loads(line)
        if (
            not isinstance(answer, dict)
            or answer.get("kind") != "reply"
            or answer.get("token") != token
            or not isinstance(answer.get("text"), str)
        ):
            raise EOFError
        return str(answer["text"])

    def authorize(self, detail: str) -> None:
        if self.prompt("confirm", detail + "\nEscribe confirmo para autorizar.") != "confirmo":
            raise ValueError("Cancelado.")

    def confirm(self, request: ApprovalRequest) -> bool:
        detail = f"{request.risk.name} · {request.operation.summary}\n" + "\n".join(request.reasons)
        try:
            self.authorize(detail)
            return True
        except (ValueError, EOFError):
            return False

    def confirm_manifest(self, manifest: Manifest) -> Collection[str]:
        # Ninguna aprobación masiva implícita desde la barra.
        self.send("notice", "El panel no autoriza operaciones por lotes.")
        return []

    def speak(self, app: Application, text: str) -> None:
        if not speech.spoken(text):
            return
        self.send("state", "respondiendo")
        if self.speaker is None:
            self.speaker = speech.Speaker(app.settings.paths.data_dir)
        self.speaker.say(text)

    def lab(self, app: Application, command: str) -> None:
        args_list = command.split()
        if not args_list or args_list[0] not in ALLOWED:
            self.send("message", HELP)
            return
        result = io.StringIO()
        with redirect_stdout(result), redirect_stderr(result):
            try:
                args = cli.parser().parse_args(args_list)
            except SystemExit:
                self.send("notice", result.getvalue()[:2000])
                return
            root = app.settings.paths.data_dir
            if args.cmd == "hablar":
                self.speak(app, " ".join(args.texto) or speech.GREETING)
                print("Lectura terminada.")
            elif args.cmd in ("registrar", "reconocer", "borrar", "perfiles"):
                folder = storage.private(root)

                def take(detail: str) -> str:
                    reply = self.prompt("capture", detail.replace("Enter", "Capturar"))
                    if reply != "capturar":
                        raise ValueError("Captura cancelada.")
                    self.send("state", "escuchando" if detail.startswith("voz") else "pensando")
                    return reply

                with storage.locked(folder):
                    cli.profiles(
                        args,
                        folder,
                        authorize=self.authorize,
                        ask=take,
                        password_input=lambda msg: self.prompt("secret", msg),
                    )
            elif args.cmd in ("wifi", "bt") and args.address:
                self.authorize(
                    f"Cambiar conexión {args.cmd} a {args.address!a}. "
                    "Puede interrumpir tu conexión actual."
                )
                links.connect(args.cmd, args.address)
                print("Conexión verificada.")
            else:
                cli.execute(args, root)
        message = result.getvalue().strip()[:12000]
        if args.cmd == "eventos":
            stats = json.loads(message)
            message = (
                f"Próximo evento · {stats['siguiente']:.1%} según la frecuencia "
                f"ajustada con {stats['n']} observaciones.\n"
                f"Según el último estado · {stats['siguiente_markov']:.1%}.\n"
                f"Brier (menor es mejor) · frecuencia {stats['brier']:.3f}, "
                f"Markov {stats['brier_markov']:.3f}, referencia fija {stats['brier_fijo']:.3f}."
            )
            message = re.sub(r"(?<=\d)\.(?=\d)", ",", message).replace("%", " %")
        self.send("message", message or "Sin resultados.")

    def request(self, app: Application, query: str, voice: bool) -> None:
        if not voice:
            self.speaker = None
        cmd, _, arg = query.partition(" ")
        if cmd == "/llamar":
            detail = (
                "¿Activar el micrófono durante 3 segundos? Al pulsar Capturar, "
                "di Friday. No se guarda audio ni se autorizan acciones."
            )
            if self.prompt("capture", detail) != "capturar":
                raise EOFError
            self.send("state", "escuchando")
            if not senses.hear_name(storage.private(app.settings.paths.data_dir)):
                self.send("notice", "No detecté el nombre Friday.")
                return
            query = "Friday"
            cmd = query
        if cmd == "/lab":
            self.lab(app, arg)
            return
        if cmd in ("/proyecto", "/doc", "/buscar"):
            msg = project_docs.show(cmd, arg)
        elif cmd == "/memoria":
            msg = "\n".join(r.text for r in app.memory.recall()) or "Sin recuerdos."
        elif cmd == "/recuerda" and arg.strip():
            app.memory.remember(arg.strip())
            msg = "Recuerdo guardado."
        elif cmd == "/nuevo":
            app.memory.clear_history()
            self.send("clear")
            msg = "Conversación nueva."
        elif cmd == "/olvida":
            self.authorize("Borrar recuerdos e historial. Los perfiles se conservan.")
            app.memory.forget_all()
            app.memory.clear_history()
            self.send("clear")
            msg = "Historial y recuerdos borrados."
        elif cmd == "/herramientas":
            msg = "\n".join(
                f"{t.name} · {t.description}"
                for name in app.registry.names()
                if (t := app.registry.get(name)) is not None
            )
        elif cmd == "/auditoria":
            check = app.audit.verify()
            msg = f"Auditoría íntegra · {check.entries} registros" if check.ok else str(check.error)
        elif cmd == "/tarea" and arg.strip():
            msg = app.orchestrator.run(app.principal, arg).summary
        elif cmd.startswith("/"):
            msg = HELP
        else:
            if voice and self.speaker is None:
                self.speaker = speech.Speaker(app.settings.paths.data_dir)
            answering = False
            with speech.Narration(self.speaker if voice else None) as reader:
                for event in app.conversation.respond(query):
                    if isinstance(event, TextDelta):
                        if not answering:
                            self.send("state", "respondiendo")
                            answering = True
                        self.send("delta", event.text)
                        reader.feed(event.text)
            return
        self.send("message", msg[:12000])

    def serve(self, app: Application) -> None:
        self.send("ready")
        for line in self.source:
            try:
                if len(line) > 16384:
                    raise ValueError("Mensaje demasiado largo.")
                item = json.loads(line)
                if not isinstance(item, dict) or item.get("kind") != "request":
                    raise ValueError("Solicitud no válida.")
                text = item.get("text")
                if not isinstance(text, str) or not text.strip() or len(text) > 4000:
                    raise ValueError("Escribe entre 1 y 4000 caracteres.")
                self.send("state", "pensando")
                self.request(app, text.strip(), item.get("voice") is True)
            except ModelUnavailableError:
                self.send(
                    "error", "Modelo de chat sin conexión. Voz y laboratorio siguen disponibles."
                )
            except EOFError:
                self.send("notice", "Operación cancelada.")
            except (JarvisError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
                self.send("error", str(exc)[:1000])
            except Exception as exc:
                self.send("error", f"Error local ({type(exc).__name__}).")
            finally:
                self.send("done")


def main() -> None:
    panel = Bridge(sys.stdin, sys.stdout)
    try:
        app = build_application(load_settings(), approver=panel)
        panel.serve(app)
    except BrokenPipeError:
        return
    except Exception as exc:
        panel.send("error", f"No se inició el panel ({type(exc).__name__}). Revisa la instalación.")


if __name__ == "__main__":
    main()
