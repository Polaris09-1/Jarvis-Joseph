"""Configuración centralizada.

Toda la configuración vive en dataclasses inmutables que se construyen desde un
fichero TOML. Las claves desconocidas y los tipos incorrectos se rechazan: un
error de escritura en la política de seguridad no debe pasar inadvertido.

Orden de precedencia: valores por defecto < fichero TOML < variables de entorno.
"""

from __future__ import annotations

import dataclasses
import os
import tomllib
import types
import typing
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeVar

from jarvis.core.exceptions import ConfigError

T = TypeVar("T")

DEFAULT_CONFIG_PATH = Path("~/.config/jarvis/config.toml")

# --- Política por defecto ----------------------------------------------------
# Las cinco primeras tuplas reproducen las protecciones de la versión original
# de tools/files.py (EXCLUDED_DIRS, PROTECTED_NAMES, PROTECTED_SUFFIXES y las
# comprobaciones por prefijo y subcadena). Se comparan sin distinguir mayúsculas
# contra CADA componente de la ruta y dan lugar a R4 (prohibido).
DEFAULT_FORBIDDEN_COMPONENTS = (
    ".ssh",
    ".gnupg",
    ".aws",
    ".azure",
    ".kube",
    ".cache",
    ".venv",
    ".git",
    "node_modules",
    ".env",
    "id_rsa",
    "id_ed25519",
    "credentials",
    "secrets",
)
DEFAULT_FORBIDDEN_PREFIXES = (".env.",)
DEFAULT_FORBIDDEN_SUBSTRINGS = ("credentials", "secret")
DEFAULT_FORBIDDEN_SUFFIXES = (".pem", ".key", ".p12", ".pfx")

# Rutas completas (relativas a la raíz) prohibidas, además de las anteriores.
DEFAULT_FORBIDDEN_PATHS = (
    ".password-store",
    ".pki",
    ".netrc",
    ".git-credentials",
    ".docker/config.json",
    ".config/gh",
    ".local/share/keyrings",
    ".mozilla",
    ".config/chromium",
    ".config/google-chrome",
    ".config/BraveSoftware",
)

# Rutas cuyo acceso, también de lectura, sube el riesgo a R3 como mínimo.
DEFAULT_SENSITIVE_PATHS = (
    ".config",
    ".local",
    ".bashrc",
    ".bash_profile",
    ".profile",
    ".zshrc",
    ".zprofile",
)


@dataclass(frozen=True)
class ModelSettings:
    """Conexión con Ollama."""

    host: str = "http://127.0.0.1:11434"
    model: str = "qwen3.5:4b"
    # Se fija siempre de forma explícita: sin él Ollama elige el contexto según
    # la VRAM. 4096 es el valor con el que se ha probado el proyecto.
    num_ctx: int = 4096
    timeout_s: float = 120.0
    connect_timeout_s: float = 5.0
    keep_alive: str = "30m"
    think: bool = False
    temperature: float | None = None
    max_retries: int = 2


@dataclass(frozen=True)
class SecuritySettings:
    """Política del motor de seguridad."""

    # Alcance de todas las herramientas de archivos.
    root: Path = field(default_factory=Path.home)
    # Riesgo máximo que se ejecuta sin confirmación. Nunca puede superar R1.
    auto_allow_max_risk: str = "R1"
    grant_ttl_s: float = 120.0
    manifest_ttl_s: float = 300.0
    forbidden_components: tuple[str, ...] = DEFAULT_FORBIDDEN_COMPONENTS
    forbidden_prefixes: tuple[str, ...] = DEFAULT_FORBIDDEN_PREFIXES
    forbidden_substrings: tuple[str, ...] = DEFAULT_FORBIDDEN_SUBSTRINGS
    forbidden_suffixes: tuple[str, ...] = DEFAULT_FORBIDDEN_SUFFIXES
    forbidden_paths: tuple[str, ...] = DEFAULT_FORBIDDEN_PATHS
    sensitive_paths: tuple[str, ...] = DEFAULT_SENSITIVE_PATHS
    deny_hardlinks: bool = True
    max_read_bytes: int = 1_000_000
    max_write_bytes: int = 1_000_000
    max_results: int = 200
    max_manifest_items: int = 50


@dataclass(frozen=True)
class PathSettings:
    """Dónde guarda JARVIS sus propios datos."""

    data_dir: Path = field(default_factory=lambda: Path.home() / ".local/share/jarvis")

    @property
    def audit_log(self) -> Path:
        return self.data_dir / "audit" / "audit.jsonl"

    @property
    def legacy_memory_file(self) -> Path:
        """Fichero único de la versión original; solo se lee para importarlo."""
        return self.data_dir / "memoria.json"

    @property
    def memory_file(self) -> Path:
        return self.data_dir / "recuerdos.json"

    @property
    def history_file(self) -> Path:
        return self.data_dir / "historial.json"

    @property
    def trash_dir(self) -> Path:
        return self.data_dir / "trash"


@dataclass(frozen=True)
class PersonaSettings:
    """Cómo se presenta el asistente."""

    name: str = "Friday"
    address_user_as: str = "Señor"


@dataclass(frozen=True)
class ConversationSettings:
    """Límites del bucle de conversación."""

    # Mensajes de usuario y asistente que se conservan entre sesiones.
    max_history_messages: int = 30
    # Rondas modelo -> herramientas -> modelo por cada mensaje del usuario.
    max_tool_rounds: int = 3


@dataclass(frozen=True)
class AgentSettings:
    """Límites de la orquestación de subagentes."""

    max_subtasks: int = 5
    max_steps: int = 6
    subtask_timeout_s: float = 180.0
    max_retries: int = 1


@dataclass(frozen=True)
class Settings:
    """Configuración completa de la aplicación."""

    model: ModelSettings = field(default_factory=ModelSettings)
    security: SecuritySettings = field(default_factory=SecuritySettings)
    paths: PathSettings = field(default_factory=PathSettings)
    persona: PersonaSettings = field(default_factory=PersonaSettings)
    conversation: ConversationSettings = field(default_factory=ConversationSettings)
    agents: AgentSettings = field(default_factory=AgentSettings)


def _coerce(name: str, annotation: Any, value: Any) -> Any:
    """Convierte ``value`` al tipo anotado o lanza :class:`ConfigError`."""
    origin = typing.get_origin(annotation)
    if origin in (typing.Union, types.UnionType):
        options = typing.get_args(annotation)
        if value is None and type(None) in options:
            return None
        for option in options:
            if option is type(None):
                continue
            try:
                return _coerce(name, option, value)
            except ConfigError:
                continue
        raise ConfigError(f"'{name}': valor {value!r} no admitido")
    if origin is tuple:
        if not isinstance(value, list | tuple) or not all(isinstance(v, str) for v in value):
            raise ConfigError(f"'{name}' debe ser una lista de cadenas")
        return tuple(value)
    if annotation is Path:
        if not isinstance(value, str) or not value:
            raise ConfigError(f"'{name}' debe ser una ruta")
        return Path(value).expanduser()
    if annotation is bool:
        if not isinstance(value, bool):
            raise ConfigError(f"'{name}' debe ser booleano")
        return value
    if annotation is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(f"'{name}' debe ser un entero")
        return value
    if annotation is float:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ConfigError(f"'{name}' debe ser un número")
        return float(value)
    if annotation is str:
        if not isinstance(value, str):
            raise ConfigError(f"'{name}' debe ser una cadena")
        return value
    raise ConfigError(f"'{name}': tipo de configuración no soportado")


def _build(cls: type[T], data: Mapping[str, Any], prefix: str) -> T:
    """Construye la dataclass ``cls`` rechazando claves desconocidas."""
    if not isinstance(data, Mapping):
        raise ConfigError(f"'{prefix}' debe ser una tabla")
    hints = typing.get_type_hints(cls)
    known = {f.name for f in dataclasses.fields(cls)}  # type: ignore[arg-type]
    unknown = sorted(set(data) - known)
    if unknown:
        raise ConfigError(f"claves desconocidas en '{prefix}': {', '.join(unknown)}")
    kwargs: dict[str, Any] = {}
    for key, value in data.items():
        annotation = hints[key]
        if dataclasses.is_dataclass(annotation):
            kwargs[key] = _build(annotation, value, f"{prefix}.{key}")  # type: ignore[arg-type]
        else:
            kwargs[key] = _coerce(f"{prefix}.{key}", annotation, value)
    return cls(**kwargs)


def _validate(settings: Settings) -> None:
    """Comprobaciones semánticas que los tipos no cubren."""
    sec, model = settings.security, settings.model
    if sec.auto_allow_max_risk not in ("R0", "R1"):
        raise ConfigError("security.auto_allow_max_risk solo admite 'R0' o 'R1'")
    if not sec.root.is_absolute():
        raise ConfigError("security.root debe ser una ruta absoluta")
    if not settings.paths.data_dir.is_absolute():
        raise ConfigError("paths.data_dir debe ser una ruta absoluta")
    positives = {
        "model.num_ctx": model.num_ctx,
        "model.timeout_s": model.timeout_s,
        "model.connect_timeout_s": model.connect_timeout_s,
        "security.grant_ttl_s": sec.grant_ttl_s,
        "security.manifest_ttl_s": sec.manifest_ttl_s,
        "security.max_read_bytes": sec.max_read_bytes,
        "security.max_write_bytes": sec.max_write_bytes,
        "security.max_results": sec.max_results,
        "security.max_manifest_items": sec.max_manifest_items,
        "conversation.max_history_messages": settings.conversation.max_history_messages,
        "conversation.max_tool_rounds": settings.conversation.max_tool_rounds,
        "agents.max_subtasks": settings.agents.max_subtasks,
        "agents.max_steps": settings.agents.max_steps,
        "agents.subtask_timeout_s": settings.agents.subtask_timeout_s,
    }
    for name, value in positives.items():
        if value <= 0:
            raise ConfigError(f"{name} debe ser mayor que cero")
    if model.max_retries < 0 or settings.agents.max_retries < 0:
        raise ConfigError("max_retries no puede ser negativo")
    if not model.host.startswith(("http://", "https://")):
        raise ConfigError("model.host debe empezar por http:// o https://")
    for rel in (*sec.forbidden_paths, *sec.sensitive_paths):  # rutas completas
        if rel.startswith("/") or ".." in Path(rel).parts:
            raise ConfigError(f"ruta de política no válida (debe ser relativa a root): {rel!r}")


def load_settings(path: Path | None = None, env: Mapping[str, str] | None = None) -> Settings:
    """Carga la configuración.

    Si ``path`` es ``None`` se usa ``JARVIS_CONFIG`` o la ruta por defecto; que el
    fichero por defecto no exista no es un error (se usan los valores por
    defecto), pero una ruta indicada explícitamente sí debe existir.
    """
    env = os.environ if env is None else env
    explicit = path is not None or "JARVIS_CONFIG" in env
    target = path or Path(env.get("JARVIS_CONFIG", str(DEFAULT_CONFIG_PATH)))
    target = target.expanduser()

    data: dict[str, Any] = {}
    if target.exists():
        try:
            with target.open("rb") as handle:
                data = tomllib.load(handle)
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise ConfigError(f"no se pudo leer {target}: {exc}") from exc
    elif explicit:
        raise ConfigError(f"no existe el fichero de configuración {target}")

    overrides = {
        "JARVIS_MODEL": ("model", "model"),
        "OLLAMA_HOST": ("model", "host"),  # la misma variable que usa Ollama
        "JARVIS_OLLAMA_HOST": ("model", "host"),
        "JARVIS_DATA_DIR": ("paths", "data_dir"),
    }
    for variable, (section, key) in overrides.items():
        if env.get(variable):
            data.setdefault(section, {})[key] = env[variable]

    # Ollama admite OLLAMA_HOST sin esquema ("127.0.0.1:11434"); se acepta igual.
    host = data.get("model", {}).get("host") if isinstance(data.get("model"), dict) else None
    if isinstance(host, str) and host and "://" not in host:
        data["model"]["host"] = f"http://{host}"

    # Conserva las preferencias personales de instalaciones anteriores.
    persona = data.get("persona")
    if isinstance(persona, dict) and str(persona.get("name")).strip().casefold() == "jarvis":
        persona["name"] = "Friday"

    settings = _build(Settings, data, "config")
    _validate(settings)
    return settings
