# Informe de estado de la rama `improvement/full-audit`

- **Fecha del informe:** 2026-11-13
- **Autor:** Claude, parte Fable (la misma sesión que desarrolló la rama)
- **Objeto:** rama `improvement/full-audit` en `b848323`, frente a `main` en `86962da`
- **Modo:** solo lectura. Durante la revisión no se modificó ningún archivo, no se cambió de rama ni
  se fusionó nada.

> **Nota de publicación (2026-12-03).** Este es el informe que se entregó en el chat el
> 2026-11-13, con el mismo contenido. Cambios de forma al pasarlo a archivo: redacción en tercera
> persona, la tabla con la salida de la sonda que sustentaba la sección 3 (comprobada de nuevo el
> 2026-12-03 sobre `b848323`, mismo resultado) y la indicación de que las pruebas corrieron como
> root. Es una autoevaluación: lo escribió la misma sesión que hizo el desarrollo. La auditoría independiente del PR #2
> ([`../2026-12-03_PR2_integration-full-audit-obsidian.md`](../2026-12-03_PR2_integration-full-audit-obsidian.md)),
> posterior, revisó esta misma base de código y encontró bloqueadores (A1-A3: la confirmación no
> muestra el contenido, el marcado de Rich y los caracteres de control en la terminal, el
> presupuesto de contexto) que este informe no detectó o solo detectó en parte.

Etiquetas: **VERIFICADO** (ejecutado durante esta revisión), **SIN PRUEBA REAL** (implementado,
probado solo con sustitutos), **PARCIAL**, **PENDIENTE**.

## 1. Estado del repositorio

| Dato | Valor |
|---|---|
| Rama | `improvement/full-audit` |
| Último commit | `b848323` feat(ai): neutralize chat-template tokens and delimit tool results (2026-11-12) |
| Local frente a remoto | Idénticos, 0 commits por publicar |
| Commits desde el checkpoint anterior (`b848323`) | 0 |
| Árbol de trabajo | Limpio, también después de ejecutar las pruebas |
| `main` | `86962da` en local y en remoto, sin tocar |
| Rama frente a `main` | 23 commits; 95 archivos: 75 nuevos, 9 eliminados, 7 modificados, 4 movidos |

## 2. Desarrollo

**Implementado y VERIFICADO con pruebas automáticas:**

| Área | Dónde | Commit |
|---|---|---|
| Configuración TOML validada | `core/config.py` → `load_settings` | `b0f8f15` |
| Memoria atómica con bloqueo e importación de `memoria.json` | `memory/storage.py`, `memory/manager.py` | `607e94b` |
| Conversación con bucle de herramientas (3 rondas) | `ai/conversation.py` → `ConversationEngine.respond` | `d6790cf` |
| Motor de seguridad | `security/engine.py` → `SecurityEngine.run` | `5bdd812` |
| Diez herramientas de archivos | `tools/filesystem/tools.py` | `992bcaa` |
| Subagentes y `/tarea` | `agents/orchestrator.py` → `Orchestrator.run` | `6c5a2be`, `1183bf0` |
| Diagnóstico `--comprobar` | `core/diagnostics.py` → `run_diagnostics` | `c070729` |
| Saneado de resultados de herramientas | `ai/untrusted.py` → `neutralize`, `wrap_tool_result` | `b848323` |

**PARCIAL:**

- **Gestión de contexto:** `ai/context.py` recorta el historial, pero no cuenta los esquemas de las
  diez herramientas ni el tamaño de los resultados. `leer_archivo` puede devolver hasta 1 MB con
  un contexto de 4096 tokens.
- **Límites por turno:** hay tope de rondas, no de llamadas por ronda.
- **Revocación:** `SecurityEngine.revoke` y `revoke_all` existen; solo las usa el orquestador. No
  hay comando para el usuario.
- **Limpieza de autorizaciones:** `GrantStore.purge` no se llama nunca; las autorizaciones y
  manifiestos se acumulan en memoria durante la sesión.
- **Estado `escuchando` de la píldora:** definido, nadie lo publica porque no hay voz.

**Documentado pero sin código:** voz, visión, web, memoria semántica, control de ventanas y MCP.
Están en `docs/research/` y en `CONTEXTO_JARVIS.md` (secciones 8 a 10) como investigación;
`docs/development/estado.md` los lista como no implementados.

**Conexiones entre componentes (VERIFICADO en `tests/integration/test_application.py`):**
terminal → `build_application` → conversación → modelo. Las herramientas solo se alcanzan por
conversación u orquestador → `ToolRouter` → `SecurityEngine` → herramienta. La confirmación vuelve
del motor a la terminal por `ConsoleApprover`.

## 3. Seguridad

| Mecanismo | Estado | Evidencia |
|---|---|---|
| Motor central, único camino a las herramientas | VERIFICADO | `test_denied_request_never_reaches_the_tool` |
| Niveles R0–R4; R4 no se pregunta | VERIFICADO | `tests/security/test_policy.py` |
| Autorizaciones de un solo uso | VERIFICADO | 8 hilos, 1 éxito: `test_single_grant_cannot_be_spent_twice_concurrently` |
| Vinculación a usuario, sesión, agente, argumentos y recursos | VERIFICADO | `test_grant_is_bound_to_user_session_agent_and_arguments` |
| Revalidación antes de ejecutar | VERIFICADO | `test_resource_change_during_approval_invalidates_it` |
| Lotes cerrados | VERIFICADO | `test_manifest_is_closed_after_resolution` |
| Enlaces simbólicos, duros, montajes y TOCTOU | VERIFICADO con carreras simuladas | `tests/security/test_safe_fs.py` |
| Permisos de subagentes atenuados | VERIFICADO | `test_subagent_cannot_exceed_its_permissions` |
| Auditoría encadenada | VERIFICADO; no resiste a quien reescriba el fichero entero | `tests/security/test_audit.py` |
| Papelera y versión anterior | VERIFICADO; crece sin límite, no hay vaciado | `test_trash_and_restore` |

**Debilidades nuevas, confirmadas consultando `SecurityPolicy.path_risk` (sonda de solo lectura):**

| Ruta | Operación | Riesgo por la ruta | Riesgo efectivo | Decisión |
|---|---|---|---|---|
| `.config/jarvis/config.toml` | `modificar_archivo` | R3 | R3 | Confirmación reforzada |
| `Jarvis-Joseph/src/jarvis/security/policy.py` | `modificar_archivo` | R0 | R2 | Confirmación simple |
| `Jarvis-Joseph/integracion/bin/jarvis-lanzar` | `modificar_archivo` | R0 | R2 | Confirmación simple |
| `bin/copia-seguridad.sh` | `modificar_archivo` | R0 | R2 | Confirmación simple |
| `Documentos/contraseñas.txt` | `leer_archivo` | R0 | R1 | Se permite sin preguntar |

1. **JARVIS puede modificar su propio código y configuración.** El fichero de configuración, que
   contiene las listas de rutas protegidas, es R3 y se aprueba escribiendo `confirmo`. El código
   fuente del repositorio y los scripts de `integracion/bin` son R2: basta una `s`.
2. **Modificar un script ejecutable existente es R2.** `modificar_archivo` conserva los permisos,
   así que cambiar un script equivale a ejecutar código con una confirmación simple.
3. **Los nombres protegidos solo cubren términos en inglés.** `Documentos/contraseñas.txt` se lee
   sin confirmación. La protección es por nombre, no por contenido.

**Riesgos ya conocidos:** todo corre en un proceso; con la entrada redirigida, las confirmaciones se
pueden responder desde un script; `OLLAMA_HOST` puede apuntar a otra máquina y sacaría el contenido
de los archivos; queda una ventana mínima entre la última comprobación y el renombrado al modificar.

## 4. Pruebas

Ejecutado durante la revisión con Python 3.14.6, sin escribir en el repositorio:

| Comprobación | Resultado |
|---|---|
| `ruff check` | Sin avisos |
| `mypy` estricto, 43 archivos | Sin errores |
| `pytest` | 330 aprobadas, 0 fallos |
| Cobertura de ramas | 94 % global |

Módulos con menos cobertura: `interfaces/approval.py` 82 %, `main.py` 83 %, `memory/storage.py`
88 %. Los de seguridad están entre 94 % y 100 %. En Python 3.11 y 3.13 la suite pasó el
2026-11-12; no se repitió en esta revisión.

| Tipo | Qué comprueba de verdad |
|---|---|
| Real | Disco, descriptores, `renameat2`, bloqueos entre procesos, el `instalar.sh` real con `HOME` temporal, la biblioteca `ollama` sobre HTTP |
| Simulado | El servidor Ollama (`tests/fixtures/fake_ollama.py`), el modelo (`FakeModel` con respuestas guionizadas), el teclado, el reloj, el punto de montaje |

Las pruebas se ejecutaron como root dentro de un contenedor.

**Falta en el equipo físico (PENDIENTE):** Ollama con `qwen3.5:4b`, fiabilidad de las llamadas a
herramientas, comportamiento con 4096 tokens y todo el escritorio.

## 5. Integraciones

| Integración | Estado |
|---|---|
| Ollama y Qwen | SIN PRUEBA REAL. Cliente en `ai/model_client.py`; nunca habló con un Ollama de verdad |
| Terminal | VERIFICADO con entrada simulada |
| niri, Quickshell, tmux | SIN PRUEBA REAL. Solo se comprobó la sintaxis de los scripts; el QML y el KDL no se han ejecutado |
| Instalador | VERIFICADO contra directorios temporales |
| Diagnóstico | VERIFICADO contra el servidor falso |

**Configuración:** las dependencias no están fijadas (solo mínimos en `pyproject.toml`, sin fichero
de bloqueo) y no hay integración continua. `CONTEXTO_JARVIS.md` dice Python 3.14.9; la revisión se
hizo con 3.14.6.

## 6. Pendientes

**Antes de integrar en `main`:**

1. Corregir las tres debilidades de la sección 3.
2. Recortar los resultados de herramientas al contexto y limitar las llamadas por ronda.
3. Ejecutar `jarvis --comprobar` y una conversación con herramientas en el equipo real.
4. Probar el escritorio empezando por `integracion/instalar.sh --simular`.

**Bloqueos:** los puntos 3 y 4 solo se pueden hacer en el equipo del usuario; el entorno de
desarrollo no tenía Ollama ni escritorio.

**Deuda técnica:** dependencias sin fijar, sin CI, `purge` sin usar, sin comando de revocación,
papelera sin límite, cuenta de tokens estimada, y las dos investigaciones de `docs/research/` solo
se leyeron en parte.

## 7. Siguiente etapa propuesta

| Sesión | Trabajo |
|---|---|
| 1 | Endurecer la política |
| 2 | Presupuesto de contexto: lectura por tramos y tope de llamadas por ronda |
| 3 | Prueba real y una batería de evaluación del modelo ejecutable en el equipo del usuario |
| 4 | Corregir lo que falle en el escritorio |
| 5 | Decidir la fusión en `main` |

**Siguiente unidad recomendada: endurecer la política**, porque es un riesgo real que se puede
resolver sin el equipo físico.

- **Alcance:** el directorio de configuración y el propio repositorio pasan a R4 para escritura;
  modificar un archivo con permiso de ejecución sube a R3; se añaden nombres sensibles en español a
  la lista configurable.
- **Cómo probarla:** casos nuevos en `tests/security/test_policy.py` y de extremo a extremo en
  `tests/integration/test_filesystem_tools.py`, uno por cada ruta de la sonda.
- **Terminada cuando:** esas rutas dan el riesgo esperado, el modelo no puede escribir en la
  configuración ni en el código ni con confirmación, las 330 pruebas siguen pasando,
  `docs/security/seguridad.md` refleja el cambio y hay un commit por regla.

Decisión abierta para el usuario: si proteger el repositorio entero impide que JARVIS ayude a
programar en él. Propuesta: R4 por defecto, desactivable en la configuración.
