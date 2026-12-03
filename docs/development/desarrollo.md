# Desarrollo

## Preparar el entorno

```bash
python -m venv .venv
```

```bash
.venv/bin/pip install -e ".[dev]"
```

## Comprobaciones

```bash
scripts/check.sh
```

Ejecuta, en este orden, `ruff check`, `mypy` (modo estricto sobre todo `src/jarvis`) y `pytest`.
Los argumentos extra pasan a pytest: `scripts/check.sh tests/security -k manifest`.

## Pruebas

| Carpeta | Qué prueba | Cómo |
|---|---|---|
| `tests/unit/` | Configuración, memoria, conversación, router, terminal, estado de escritorio | Componentes sueltos con dobles |
| `tests/security/` | Política, auditoría, motor, autorizaciones, acceso a archivos | Incluye carreras, enlaces y puntos de montaje simulados |
| `tests/integration/` | Cliente de Ollama, herramientas de archivos, aplicación, orquestador, instalador | Varios componentes reales juntos |
| `tests/fixtures/` | Servidor Ollama falso, modelo guionizado, entorno aislado | — |

Reglas que cumplen todas:

- No necesitan Ollama ni red externa. El cliente se prueba contra un servidor HTTP local.
- Solo escriben en directorios temporales. Las herramientas se prueban sobre un directorio
  personal falso (`tests/fixtures/sandbox.py`); el instalador, con `HOME` temporal.
- No dependen del orden ni del reloj real para caducidades (reloj inyectado).

Lo que **no** cubren: un Ollama y un modelo reales, y niri, Quickshell, tmux y Alacritty.

## Añadir una herramienta

1. Crea una clase que herede de `Tool` (`tools/base.py`) con `name`, `description`, `effect`,
   `base_risk` y un modelo de argumentos que herede de `ToolArgs`.
2. Implementa `plan` (qué recursos toca, sin tocarlos), `state` (si modifica algo) y `execute`.
3. Regístrala en `core/application.py`.
4. Si el perfil de algún subagente debe poder usarla, añádela a ese perfil.
5. Escribe pruebas a través del router, no llamando a `execute` directamente: lo que hay que
   demostrar es que pasa por el motor.

No hace falta tocar el router ni el motor. Si la herramienta trabaja con algo que no es una ruta,
añade su tipo de recurso a `security/operation.py` y la regla correspondiente en la política; un
tipo desconocido se deniega.

## Convenciones

- Identificadores de código en inglés; nombres de herramientas, mensajes al usuario y
  documentación en español.
- Tipos en todo el código de `src/`; docstrings que explican el porqué.
- Las excepciones propias están en `core/exceptions.py`, una rama por subsistema.
- El log de aplicación (JSON por stderr, `--log-level`) es para depurar. El registro de seguridad
  es la auditoría, que es otra cosa.
- Un commit por unidad verificable, con las comprobaciones pasando.
