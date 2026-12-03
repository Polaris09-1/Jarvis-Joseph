"""Diagnóstico del entorno (``jarvis --comprobar``).

Comprueba, sin modificar nada del usuario, que JARVIS puede funcionar: datos,
auditoría, memoria, servidor de modelos y, si responde, que el modelo es capaz
de pedir una herramienta. Esta última comprobación es **una sola muestra**:
indica si el *tool calling* funciona, no con qué fiabilidad.
"""

from __future__ import annotations

import stat
from dataclasses import dataclass

from jarvis.core.application import Application
from jarvis.core.exceptions import JarvisError, ModelError

PROBE_PROMPT = (
    "Usa la herramienta listar_directorio para listar el directorio personal. "
    "No respondas con texto: llama a la herramienta."
)


@dataclass(frozen=True)
class Check:
    """Resultado de una comprobación."""

    name: str
    ok: bool
    detail: str


def _data_dir(app: Application) -> Check:
    path = app.settings.paths.data_dir
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except OSError as exc:
        return Check("Directorio de datos", False, f"{path}: {exc.strerror}")
    if mode & 0o077:
        return Check(
            "Directorio de datos",
            False,
            f"{path} es accesible por otros usuarios (permisos {mode:o}); recomendado: chmod 700",
        )
    return Check("Directorio de datos", True, f"{path} (permisos {mode:o})")


def _audit(app: Application) -> Check:
    result = app.audit.verify()
    if result.ok:
        return Check("Auditoría", True, f"íntegra, {result.entries} entradas")
    return Check("Auditoría", False, result.error or "no verificable")


def _memory(app: Application) -> Check:
    try:
        memories, messages = len(app.memory.recall()), len(app.memory.history())
    except JarvisError as exc:
        return Check("Memoria", False, str(exc))
    return Check("Memoria", True, f"{memories} recuerdos, {messages} mensajes de historial")


def _model_server(app: Application) -> Check:
    model = app.settings.model
    check = getattr(app.model, "check", None)
    if check is None:
        return Check("Servidor de modelos", True, "cliente sin comprobación propia")
    try:
        check()
    except ModelError as exc:
        return Check("Servidor de modelos", False, str(exc))
    return Check(
        "Servidor de modelos", True, f"{model.host} responde y '{model.model}' está instalado"
    )


def _tool_calling(app: Application) -> Check:
    """Pide al modelo que use una herramienta y mira si lo hace. No ejecuta nada."""
    definitions = app.router.definitions(app.principal)
    known = set(app.registry.names())
    requested: list[str] = []
    text = ""
    try:
        for chunk in app.model.chat([{"role": "user", "content": PROBE_PROMPT}], tools=definitions):
            text += chunk.content
            requested.extend(call.name for call in chunk.tool_calls)
    except ModelError as exc:
        return Check("Llamada a herramientas", False, str(exc))
    valid = [name for name in requested if name in known]
    if valid:
        return Check("Llamada a herramientas", True, f"el modelo pidió '{valid[0]}' (una muestra)")
    if requested:
        return Check(
            "Llamada a herramientas",
            False,
            f"el modelo pidió una herramienta inexistente: {requested[0]}",
        )
    return Check(
        "Llamada a herramientas",
        False,
        "el modelo respondió con texto y no pidió ninguna herramienta (una muestra)",
    )


def run_diagnostics(app: Application) -> list[Check]:
    """Ejecuta todas las comprobaciones. Nunca lanza."""
    model = app.settings.model
    checks = [
        Check("Configuración", True, f"modelo {model.model}, contexto {model.num_ctx} tokens"),
        Check("Alcance de archivos", True, str(app.settings.security.root)),
        _data_dir(app),
        _audit(app),
        _memory(app),
        Check("Herramientas", True, f"{len(app.registry.names())} registradas"),
    ]
    server = _model_server(app)
    checks.append(server)
    if server.ok:
        checks.append(_tool_calling(app))
    return checks
