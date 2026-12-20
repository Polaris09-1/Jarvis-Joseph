# Friday

La asistente se llama **Friday**. Escribe «Friday» para llamarla sin servidor de chat. Para probar su voz femenina en español latino pulsa **Probar voz**. Con `/llamar` y una confirmación puedes probar el detector de nombre durante tres segundos.

Se conservan las rutas de datos y el alias `jarvis` para que sigan funcionando los perfiles, la memoria y los enlaces de instalaciones anteriores. El comando principal es `friday`.

[Proyecto y catálogo](docs/JARVIS/README.md) · [Continuar en Codex](CONTINUAR_EN_CODEX.md) · [Panel y voz](JARVIS.md)

En Arch con la barra hola, ejecuta `bash scripts/preparar_panel.sh --simular` y luego `bash scripts/preparar_panel.sh`. Recarga hola y pulsa la píldora.

Asistente personal local con chat opcional sobre [Ollama](https://ollama.com). Conversa en la barra o en la terminal, recuerda lo
que le pides y puede consultar y modificar archivos de tu directorio personal **solo a través de
un motor central de seguridad** que clasifica cada operación por riesgo, pide confirmación cuando
hace falta y deja registro de todo.

> **Nuevo laboratorio local.** [Guía de inicio en Arch y experimentos](docs/research/LABORATORIO.md).
> Incluye pronósticos, identificación tentativa por cara y voz, Wi-Fi y Bluetooth.
> Funciona bajo demanda sin arrancar el servidor Ollama. Falta validar los periféricos físicos.
>
> Para prepararlo en una copia de esta rama ejecuta `bash scripts/preparar_lab.sh`.
> Después prueba `.venv-lab/bin/friday --lab eventos 101101`.

## Qué hace hoy

- Conversación en streaming con un modelo local (por defecto `qwen3.5:4b`).
- Recuerdos persistentes e historial de conversación, en ficheros separados.
- Diez herramientas de archivos, cada una con su nivel de riesgo.
- Confirmación por teclado para todo lo que modifica algo; papelera en lugar de borrado.
- Registro de auditoría encadenado.
- Delegación de tareas en subagentes con permisos reducidos (`/tarea`).
- Panel de Quickshell para Niri, voz en español por frases, filtro de audio opcional en Rust y consulta local de documentos.

## Requisitos

- Linux. Se usan llamadas propias de Linux (`O_NOFOLLOW`, `renameat2`, `flock`).
- Python 3.11 o superior. Esta entrega se probó en Python 3.12.
- Solo para el chat generativo, Ollama en marcha con el modelo descargado, por ejemplo `ollama pull qwen3.5:4b`.

## Instalación

```bash
python -m venv .venv
```

```bash
.venv/bin/pip install -e ".[dev]"
```

Dependencias de ejecución: `ollama`, `rich`, `httpx` y `pydantic` (las dos últimas ya las trae
`ollama`). No se instala nada fuera del entorno virtual.

## Uso

```bash
.venv/bin/friday
```

```bash
.venv/bin/friday "¿qué hay en mi carpeta Documentos?"
```

También `python -m jarvis`. Con un mensaje como argumento, responde y termina.

Antes del primer uso, comprueba el entorno:

```bash
.venv/bin/friday --comprobar
```

Revisa el directorio de datos, la auditoría, la memoria y la conexión con Ollama y, si responde,
pide al modelo que use una herramienta para ver si lo hace (una sola muestra; no ejecuta nada).
Termina con código 0 si todo está bien y 1 si algo falla.

| Comando | Qué hace |
|---|---|
| `/recuerda <texto>` | Guarda algo en la memoria permanente |
| `/memoria` | Muestra lo que recuerda |
| `/olvida` | Borra recuerdos e historial |
| `/nuevo` | Conversación nueva (conserva los recuerdos) |
| `/tarea <texto>` | Divide una tarea en subtareas y las delega en subagentes |
| `/herramientas` | Lista las herramientas y su riesgo |
| `/auditoria` | Verifica la integridad del registro de auditoría |
| `/lab` | Muestra los comandos del laboratorio local |
| `/ayuda`, `/salir` | Ayuda y salida |

## Herramientas disponibles

| Herramienta | Riesgo | Confirmación | Qué hace |
|---|---|---|---|
| `listar_directorio` | R0 | no | Lista un directorio |
| `buscar_archivos` | R0 | no | Busca por nombre |
| `informacion_archivo` | R0 | no | Nombre, extensión y tamaño |
| `listar_papelera` | R0 | no | Elementos en la papelera de Friday |
| `leer_archivo` | R1 | no | Lee texto UTF-8 (límite de tamaño) |
| `crear_archivo` | R2 | sí | Crea un archivo; nunca sobrescribe |
| `modificar_archivo` | R2 | sí | Sustituye el contenido; guarda la versión anterior en la papelera |
| `mover_archivo` | R2 / R3 | sí | Mueve o renombra; nunca sobrescribe. R3 si es una carpeta |
| `enviar_a_papelera` | R2 / R3 | sí | Retira a la papelera. R3 si es una carpeta |
| `restaurar_de_papelera` | R2 | sí | Devuelve un elemento a su sitio; nunca sobrescribe |

La ruta puede subir el riesgo: `.config`, `.local` y los ficheros de arranque del shell son R3
también para leer; claves, credenciales, `.env`, `.git`, perfiles de navegador y los datos de
Friday son R4 (prohibido, no se puede aprobar). No hay herramienta de shell ni de borrado
definitivo. Detalle en [docs/security/seguridad.md](docs/security/seguridad.md).

## Configuración

Todo tiene un valor por defecto. Para cambiar algo, copia
[`config/jarvis.example.toml`](config/jarvis.example.toml) a `~/.config/jarvis/config.toml` (o
indica otro fichero con `--config` o `JARVIS_CONFIG`). Las claves desconocidas se rechazan al
arrancar.

| Variable de entorno | Efecto |
|---|---|
| `JARVIS_CONFIG` | Ruta del fichero de configuración |
| `JARVIS_MODEL` | Modelo de Ollama |
| `OLLAMA_HOST` / `JARVIS_OLLAMA_HOST` | Dirección del servidor |
| `JARVIS_DATA_DIR` | Directorio de datos |

Datos, por defecto en `~/.local/share/jarvis/`:

| Fichero | Contenido |
|---|---|
| `recuerdos.json` | Lo que pediste recordar |
| `historial.json` | Últimos mensajes de la conversación |
| `audit/audit.jsonl` | Registro de auditoría |
| `trash/` | Papelera |
| `memoria.json` | Formato de la versión original. Se importa la primera vez y **no se modifica** |

## Estructura

```
src/jarvis/
├── main.py            argumentos y arranque
├── core/              configuración, excepciones, logging, composición de la aplicación
├── ai/                cliente de Ollama, prompt, contexto, motor de conversación
├── memory/            recuerdos e historial (almacenamiento atómico)
├── security/          riesgo, identidad, política, autorizaciones, auditoría, motor
├── tools/             contrato, registro, router y herramientas de archivos
├── agents/            perfiles de subagente, delegación y orquestador
├── integrations/      estado para la píldora del escritorio
└── interfaces/        panel, catálogo, terminal y diálogo de confirmación
tests/                 unit/ · integration/ · security/ · fixtures/
integracion/           niri/ · quickshell/ · bin/ · instalar.sh
docs/                  architecture/ · security/ · development/ · research/
config/                ejemplo de configuración
```

Más detalle en [docs/architecture/arquitectura.md](docs/architecture/arquitectura.md).

## Pruebas

```bash
scripts/check.sh
```

Ejecuta `ruff`, `mypy` (estricto) y `pytest`: 420 pruebas. Ninguna necesita Ollama, red ni
escribe fuera de directorios temporales. Ver
[docs/development/desarrollo.md](docs/development/desarrollo.md).

## Integración de escritorio

Opcional. Ver [JARVIS.md](JARVIS.md). El instalador no sobrescribe nada ajeno y tiene modo de
simulación:

```bash
integracion/instalar.sh --simular
```

## Limitaciones conocidas

- **No se ha probado contra un Ollama real en el entorno donde se desarrolló esta versión.** El
  cliente se prueba contra un servidor HTTP local que imita su API. La fiabilidad con la que
  `qwen3.5:4b` llama a las herramientas no está medida.
- Se verificó el panel en Qt sin pantalla y el instalador con un directorio personal temporal. Falta la prueba de la barra real, Niri y los periféricos.
- Las autorizaciones viven en memoria: no sobreviven al proceso.
- La auditoría detecta cambios en el fichero, pero no protege frente a quien pueda reescribirlo
  entero (cualquier programa con tu usuario).
- La cuenta de tokens para recortar el historial es una estimación, no el tokenizador del modelo.
- Los enlaces simbólicos se rechazan siempre, también los legítimos: una carpeta de tu directorio
  personal que sea un enlace a otro disco no es accesible.
- La memoria es una lista de textos; no hay búsqueda semántica.
- Los subagentes se ejecutan en serie y la calidad del plan depende del modelo.
- La cámara y el micrófono solo se usan en tomas explícitas del laboratorio.
  Sin escucha continua, transcripción, navegación web, shell ni dictado de voz.

## Documentación

- [Arquitectura](docs/architecture/arquitectura.md)
- [Seguridad](docs/security/seguridad.md)
- [Desarrollo](docs/development/desarrollo.md)
- [Estado: implementado, sin verificar y pendiente](docs/development/estado.md)
- [Integración de escritorio](JARVIS.md)
- [Contexto del proyecto](CONTEXTO_JARVIS.md)
- [Investigaciones](docs/research/)
- [Avisos de terceros](THIRD_PARTY_NOTICES.md)
