# Estado del proyecto

Base modular con [laboratorio experimental](../research/LABORATORIO.md). Este documento separa tres cosas que no deben confundirse: lo que
está implementado y probado, lo que está implementado pero no se ha podido verificar en un
entorno real, y lo que no existe todavía.

## Implementado y cubierto por pruebas automáticas

| Área | Qué hay | Pruebas |
|---|---|---|
| Estructura | Paquete `src/jarvis/`, `pyproject.toml`, ruff, mypy estricto, pytest | `scripts/check.sh` |
| Configuración | TOML validado, valores por defecto, variables de entorno | `tests/unit/test_config.py` |
| Memoria | Recuerdos e historial separados; escritura atómica, bloqueo, suma de integridad; cuarentena de ficheros dañados; importación de `memoria.json` | `tests/unit/test_memory.py` |
| Cliente de modelo | Streaming, tiempos de espera, reintentos, errores diferenciados, peticiones de herramienta en cualquier fragmento | `tests/integration/test_ollama_client.py` (servidor falso) |
| Conversación | Prompt, recorte de contexto, bucle de herramientas con límite de rondas | `tests/unit/test_conversation.py` |
| Política | Riesgo R0-R4, rutas protegidas y sensibles, techo por agente | `tests/security/test_policy.py` |
| Autorizaciones | Un solo uso; ligadas a usuario, sesión, agente, huella y estado; caducidad y revocación; lotes cerrados | `tests/security/test_engine.py` |
| Auditoría | Registro encadenado y verificación | `tests/security/test_audit.py` |
| Acceso a archivos | Descriptores sin seguir enlaces; enlaces duros, montajes, carreras; escritura atómica; papelera | `tests/security/test_safe_fs.py` |
| Contenido no confiable | Neutralización de tokens de plantilla y envoltorio con identificador aleatorio para resultados de herramientas | `tests/security/test_untrusted.py` |
| Herramientas | Diez herramientas de archivos a través del router y el motor | `tests/unit/test_router.py`, `tests/integration/test_filesystem_tools.py` |
| Aplicación | Modelo guionizado → herramientas → confirmación por teclado → disco | `tests/integration/test_application.py` |
| Subagentes | Perfiles, permisos atenuados, presupuestos, duplicados, fallos | `tests/integration/test_orchestrator.py` |
| Terminal | Comandos, bucle, mensajes de error, estado para la píldora | `tests/unit/test_cli.py`, `tests/unit/test_desktop_status.py` |
| Instalador de escritorio | Simulación, idempotencia, conflictos, copia de seguridad, desinstalación | `tests/integration/test_instalador.py` (HOME temporal) |
| Diagnóstico | `jarvis --comprobar` | `tests/integration/test_diagnostics.py` |
| Laboratorio | Beta, Markov, Kalman, Wilson, captura, perfiles y conexiones | `tests/unit/test_lab.py` y pruebas de integración |
| Panel y voz | Consultas, catálogo, consentimiento, flujo de chat, filtro y salida WAV | `tests/unit/test_panel.py`, `tests/unit/test_tts_stream.py` y Cargo |

420 pruebas en Linux con Python 3.12. Los periféricos se simulan.
Las pruebas con modelos reales se documentan aparte en el laboratorio.

El nombre Friday se probó por texto con Qt. El detector de voz se comprobó con entradas simuladas. Ver [validación pendiente](../../CONTINUAR_EN_CODEX.md).

## Implementado pero no verificado en un entorno real

| Qué | Por qué no se verificó | Cómo verificarlo |
|---|---|---|
| Conversación con Ollama y `qwen3.5:4b` | No había Ollama en el entorno de desarrollo; se usó un servidor HTTP que imita su API | `jarvis --comprobar` y después una conversación normal |
| Que el modelo use bien las herramientas | Depende del modelo real | `jarvis --comprobar` da una muestra; hace falta una batería de casos para medir fiabilidad |
| Que 4096 tokens de contexto basten con diez esquemas de herramientas | No medido | Conversaciones largas con herramientas; revisar con `ollama ps` |
| Píldora de Quickshell con las rutas nuevas | Sin Quickshell | `integracion/instalar.sh --simular`, luego instalar y reiniciar la barra |
| Ausencia de terminal al iniciar Niri (`niri/jarvis.kdl`) | Sin niri | `niri validate` tras instalar |
| Foco de la superficie y selector de ventanas | Qt probado fuera de Wayland | Clic, Escape y alternar ventanas |
| Cambio de estado de la píldora desde Friday | Solo se comprobó que el fichero se escribe | Conversar con la píldora visible |

## No implementado

| Capacidad | Nota |
|---|---|
| Escucha permanente y transcripción | Investigado en `docs/research/` |
| Visión continua, pantalla y OCR | Investigado |
| Navegación web y análisis de documentos | — |
| Memoria semántica (búsqueda por significado, relaciones) | La memoria actual es una lista de textos |
| Herramientas de memoria para el modelo | Los recuerdos se gestionan con comandos del usuario |
| Control de ventanas y aplicaciones | — |
| MCP | — |
| Motor de seguridad en un proceso separado | Hoy todo corre en un proceso |
| Persistencia de autorizaciones entre sesiones | Decisión deliberada: no sobreviven al proceso |
| Vaciado de la papelera o borrado definitivo | Decisión deliberada |
| Batería de evaluación del modelo (tool calling, inyección) | Pendiente; necesita Ollama real |

## Pendiente inmediato

Sigue [la lista de integración local](../../CONTINUAR_EN_CODEX.md). Valida primero la barra y los dispositivos. Ollama es opcional para los experimentos.
