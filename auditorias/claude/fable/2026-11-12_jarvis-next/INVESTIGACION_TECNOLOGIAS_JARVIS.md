# INVESTIGACIÓN DE TECNOLOGÍAS — JARVIS-NEXT

**Fecha de la investigación:** 12 de noviembre de 2026
**Estado:** completa en lo que no depende del repositorio privado. **Pendiente:** contrastar con `docs/investigaciones/INVESTIGACION_ECOSISTEMA_JARVIS.md` e `INVESTIGACION_ASTRYX_JARVIS.md`, que no he podido leer (sin acceso a `Polaris09-1/Jarvis-Joseph`).

## 0. Cómo leer este documento

Cada afirmación lleva una marca de procedencia:

| Marca | Significado |
|---|---|
| **[V]** | Verificado en esta sesión en fuente primaria: clon superficial del repositorio oficial (LICENSE, README, docs, `pyproject.toml`, fecha del último commit) el 2026-11-12. |
| **[S]** | Fuente secundaria (prensa, blogs, agregadores). Puede ser inexacta; se indica cuando las fuentes se contradicen. |
| **[C]** | Conocimiento previo mío, **no reverificado** en esta sesión. Tratar como punto de partida. |
| **[H]** | Hipótesis que hay que medir en tu máquina antes de decidir. |
| **[R]** | Recomendación. |

Limitaciones del método, para que sepas qué no cubre:

- La red de esta sesión solo permitió GitHub y búsqueda web. **No pude abrir** `docs.openclaw.ai`, `astryx.atmeta.com`, `ollama.com`, Hugging Face ni InfoQ. Lo compensé leyendo la documentación que vive dentro de los repositorios.
- **No ejecuté ningún modelo ni benchmark.** Toda cifra de latencia, VRAM o calidad es de terceros o estimación; ninguna está medida en una RTX 4050.
- "Última actividad" es la fecha del último commit en la rama por defecto. La columna "etiqueta" es la última etiqueta de versión visible; algunos proyectos no etiquetan en git.

---

## 1. Entorno base: hechos que condicionan todo lo demás

### 1.1 Ollama

| Dato | Valor | Marca |
|---|---|---|
| Repositorio | https://github.com/ollama/ollama — MIT, último commit 2026-11-10, última etiqueta `v0.40.16` | [V] |
| Biblioteca Python | https://github.com/ollama/ollama-python — MIT, `v0.6.3`, último commit 2026-10-16 | [V] |
| **Contexto por defecto** | **4k tokens con menos de 24 GiB de VRAM** (32k entre 24–48, 256k desde 48). Se cambia con `OLLAMA_CONTEXT_LENGTH` o `num_ctx`. La propia doc dice que agentes y búsqueda web necesitan "al menos 64000". | [V] `docs/context-length.mdx` |
| Concurrencia | `OLLAMA_NUM_PARALLEL` por defecto **1**; `OLLAMA_MAX_LOADED_MODELS` por defecto 3 × nº de GPU; `OLLAMA_MAX_QUEUE` 512. La RAM necesaria escala con `NUM_PARALLEL × CONTEXT_LENGTH`. | [V] `docs/faq.mdx` |
| Permanencia en memoria | `keep_alive` por petición (o `OLLAMA_KEEP_ALIVE`); `0` descarga, `-1` mantiene. | [V] |
| Caché KV | `OLLAMA_KV_CACHE_TYPE` (por defecto `f16`); Flash Attention automático donde se soporta. | [V] |
| Capacidades documentadas | tool calling, salidas estructuradas, *thinking* (campo separado, niveles descubribles con `/api/show`), visión, embeddings, streaming. | [V] `docs/capabilities/` |
| TTS integrado | Existe desde v0.40.9 (modelo `phonon`), pero **solo en inglés**. No sirve para JARVIS en español. | [V] `docs/capabilities/speech.mdx` |

**Consecuencia directa [V→R]:** con 6 GB de VRAM, Ollama usa 4k de contexto salvo que se le diga otra cosa. Un prompt con personalidad + esquemas de herramientas + memoria + historial supera 4k con facilidad y el exceso se trunca. JARVIS-NEXT debe fijar `num_ctx` explícitamente y vigilar con `ollama ps` que el modelo siga "100% GPU". Comprobar si `jarvis.py` ya lo hace es uno de los puntos de la auditoría pendiente.

**Riesgo local [C]:** la API de Ollama en `127.0.0.1:11434` no tiene autenticación; cualquier proceso del usuario puede usarla. No es un problema grave en un portátil personal, pero confirma que "local" no equivale a "aislado".

### 1.2 `qwen3.5:4b`

| Dato | Valor | Marca |
|---|---|---|
| Familia | Qwen3.5 Small (0.8B, 2B, 4B, 9B), publicada el 2-3 de marzo de 2026, Apache 2.0, multimodal nativa | [S] varias fuentes coincidentes |
| Tamaño en Ollama | ≈3,3 GB (Q4_K_M) + proyector de visión ≈676 MB; 4,21B parámetros; ventana nominal 256K | [S] resumen de la ficha de ollama.com (no pude abrirla) |
| Etiquetas en Ollama | `tools`, `vision`, `thinking` | [S] |
| Memoria estimada en 4 bits | 4B ≈ 3 GB; 9B ≈ 6 GB | [S] Artificial Analysis |
| Fiabilidad de tool calling | **No hay dato oficial ni benchmark independiente que haya encontrado.** Solo testimonios. | sin verificar |

Lectura para JARVIS [H]:

- El 4B cabe entero en la GPU con contexto de 8k–16k y deja ≈1 GB libre. Es el único modelo de la familia que da conversación, herramientas y visión **sin cambiar de modelo**, y cambiar de modelo cuesta segundos de carga.
- El 9B no cabe entero en 6 GB con contexto útil: habrá descarga parcial a CPU y caída fuerte de tokens/s. Solo tiene sentido como "razonador bajo demanda" si la medición lo justifica.
- La ventana de 256K es nominal. En 6 GB el límite real lo pone la caché KV, no el modelo.
- Un modelo de 4B es **mucho más fácil de secuestrar por prompt injection** que uno grande. La documentación de OpenClaw lo dice sin rodeos: "Do not use older/weaker/smaller tiers for tool-enabled agents or untrusted inboxes" [V]. La arquitectura tiene que asumir que el modelo será engañado alguna vez.

### 1.3 Alternativas de modelo que merece la pena medir

| Modelo | Por qué mirarlo | Dudas | Marca |
|---|---|---|---|
| `qwen3.5:9b` | Mejor razonamiento (índice AA 32 frente a 27 del 4B) | No cabe entero en 6 GB | [S]/[H] |
| `gemma4:e4b` / `e2b` | Texto+imagen, pensado para dispositivos | Las fuentes se contradicen en tamaños (9,6 GB frente a 19–20 GB para e4b) y en a qué apunta la etiqueta por defecto. No pude confirmar tool calling en Ollama. | [S] contradictorio |
| `qwen3.5:2b` | Enrutador/clasificador rápido, resúmenes de memoria en segundo plano | Calidad | [H] |
| Modelos "decision" de Ollama (`nimble`, desde v0.35.0) | Clasificación sí/no y puntuación de criterios: candidatos para detectar intención o riesgo | No los he probado; licencias y tamaños sin verificar | [V] existen en la doc; resto sin verificar |
| LLM en la nube (opcional) | Tareas largas de investigación o programación | Coste por uso, privacidad, dependencia de red. No doy precios porque no los he verificado. | [R] solo con consentimiento explícito por tarea |

### 1.4 Python

- No he podido confirmar que exista "Python 3.14.9"; python.org no fue accesible y la búsqueda no devolvió la versión de mantenimiento actual. Python 3.14.0 salió el 7 de octubre de 2025 [S]. Comprueba `python --version` en el equipo.
- El retraso de las dependencias con 3.14 es real: **CrewAI declara `requires-python = ">=3.10, <3.14"`** [V]. No he verificado ruedas de `onnxruntime`, `ctranslate2` o `torch` para 3.14.
- **[R]** El núcleo debe depender de poco (stdlib, `ollama`, `pydantic`) y los procesos de voz y visión deben poder usar su propio intérprete (p. ej. 3.12/3.13 gestionado con `uv`), sin obligar al núcleo a bajar de versión.

### 1.5 Escritorio: niri y Quickshell

| Dato | Valor | Marca |
|---|---|---|
| niri | Clonado desde https://github.com/YaLTeR/niri; su documentación y tu README enlazan a `niri-wm/niri` — GPL-3.0, etiqueta `v26.04`, último commit 2026-11-10 | [V] |
| IPC | Socket Unix en `$NIRI_SOCKET`, JSON por línea; `niri msg --json`; flujo de eventos con estado completo inicial y actualizaciones | [V] `docs/wiki/IPC.md` |
| Captura | Portal + PipeWire (`xdg-desktop-portal-gnome`), o `ext-image-copy-capture` / `wlr-screencopy`. Regla `block-out-from "screencast"` para ocultar ventanas (gestores de contraseñas) | [V] `Screencasting.md` |
| Entrada sintética | niri implementa `virtual-keyboard` y `wlr-virtual-pointer` | [V] `Security-Model.md` |
| Accesibilidad | Soporte básico de lectores de pantalla (Orca) desde 25.08 vía AccessKit | [V] |
| libei / portal RemoteDesktop | No aparece en la documentación revisada | sin verificar |
| Quickshell | https://quickshell.org — LGPL-3.0, `v0.3.2`, último commit del espejo en GitHub 2026-10-21 | [V] |

**Modelo de seguridad de niri [V], clave para el diseño.** niri asume que todo programa sin sandbox es de confianza. Cualquier proceso con acceso al socket Wayland puede grabar la pantalla, leer el portapapeles, inyectar teclado y ratón y crear superficies a pantalla completa. Cualquier proceso con acceso al socket IPC de niri puede lanzar un cliente que haga todo eso. Para clientes no confiables, niri exige un sandbox que quite el socket IPC, impida el acceso a D-Bus y use un socket Wayland filtrado (`security-context-v1`).

Traducción a JARVIS: el proceso que habla con niri tiene, de hecho, control total de la sesión. Los procesos que tocan contenido no confiable (analizar documentos, páginas web) **no deben heredar** `WAYLAND_DISPLAY`, `NIRI_SOCKET` ni el bus de sesión.

**Tu escritorio actual** (repositorio público `Polaris09-1/niri-kde`, leído el 2026-11-12) [V]: cada pieza de la interfaz es una instancia independiente de Quickshell (`~/.config/quickshell/<módulo>/shell.qml`), los colores salen de `matugen`, hay un agente polkit propio y pantalla de bloqueo con PAM, y el compositor está configurado para no despertar la GPU NVIDIA. Tres consecuencias:

1. La interfaz natural de JARVIS es **un módulo más de Quickshell**, no una aplicación web.
2. El agente polkit propio ya es un canal de confirmación fuerte reutilizable para acciones sensibles.
3. Si el escritorio corre en la gráfica integrada, los 6 GB de la RTX quedan casi íntegros para inferencia, pero mantener un modelo cargado mantiene la NVIDIA despierta y eso consume batería. Hay que decidir una política de descarga en batería.

---

## 2. OpenClaw

Leí la documentación dentro del repositorio oficial (commit `cb8c849`, 2026-11-12). No instalé ni ejecuté nada.

### 2.1 Ficha

| Campo | Valor | Marca |
|---|---|---|
| URL / repo | https://github.com/openclaw/openclaw | [V] |
| Licencia | MIT, "Copyright (c) 2026 OpenClaw Foundation" | [V] `LICENSE` |
| Versión | `2026.11.3` (versionado por fecha, varias versiones al mes) | [V] `package.json`, `CHANGELOG.md` |
| Actividad | Último commit 2026-11-12; 127.779 commits; ≈394k estrellas | [V] página del repo |
| Lenguaje | TypeScript; workspace `pnpm`; apps nativas en Swift | [V]/[S] |
| Requisitos | Node `>=24.16.0 <25 || >=26.1.0`; Docker u otro backend solo si se activa el sandbox | [V] |
| Origen | Warelay → Clawdbot → Moltbot → OpenClaw; partes adaptadas de Pi / pi-mono (MIT, Mario Zechner) | [V] `VISION.md`, `THIRD_PARTY_NOTICES.md` |

### 2.2 Cómo funciona realmente

| Área | Funcionamiento | Marca |
|---|---|---|
| Arquitectura | Un **Gateway** de larga vida por máquina es el plano de control: posee las conexiones de mensajería, las sesiones, las herramientas y los eventos. Los clientes (CLI, web, app macOS) y los "nodos" (móviles, equipos) se conectan por **WebSocket** (por defecto `127.0.0.1:18789`). | [V] `concepts/architecture.md` |
| Protocolo | Tramas JSON `req`/`res`/`event`; primera trama `connect`; esquemas en TypeBox de los que se genera JSON Schema y modelos Swift; claves de idempotencia obligatorias en métodos con efectos (`send`, `agent`). | [V] |
| Emparejamiento | Identidad de dispositivo y firma de un nonce en cada conexión; los dispositivos nuevos requieren aprobación. | [V] |
| Herramientas | Política por capas (perfil, proveedor, global, por agente, sandbox). "`deny` always wins"; si `allow` no está vacío, lo demás queda bloqueado. Grupos (`group:fs`, `group:runtime`…). | [V] `sandbox-vs-tool-policy-vs-elevated.md` |
| Límite reconocido | "Tool policy filters tool availability by name; it does not inspect side effects inside `exec`." Si `exec` está permitido, negar `write` no hace el sistema de solo lectura. | [V] |
| Aprobaciones de ejecución | Lista de permitidos + pregunta al usuario; la aprobación queda ligada al `argv` exacto, el `cwd` y la identidad del ejecutable (ruta real y, si es escribible, hash), y se revalida antes de lanzar. | [V] `tools/exec-approvals.md` |
| Sandbox | Modos `off` / `non-main` / `all`; **por defecto `off`**. Backends `docker` (por defecto), `podman`, `ssh`, `openshell`, `crabbox`. El README lo resume: "Tools run on the host for the main session unless you configure sandboxing." | [V] |
| Memoria | Ficheros Markdown como fuente de verdad (`USER.md`, `MEMORY.md`, notas diarias `memory/AAAA-MM-DD.md`) + índice SQLite por agente con FTS5 (BM25), vectores, búsqueda híbrida y reordenación MMR. `sqlite-vec` es opcional y corre en un proceso aparte de solo lectura. Un barrido en segundo plano ("dreaming") destila notas diarias a `MEMORY.md`. | [V] `concepts/memory*.md` |
| Procedencia de memoria | Los ficheros de memoria escritos desde fuentes no confiables quedan **excluidos** del contexto automático ("memory provenance is untrusted"). | [V] |
| Subagentes | Cada uno corre en su propia sesión y **anuncia** el resultado al solicitante. Por defecto no reciben herramientas de sesión ni de mensajería. Límites: `maxChildrenPerAgent` 5 (rango 1–20), `maxConcurrent` 8, profundidad configurable. | [V] `tools/subagents.md` |
| Bucles | Tras tres errores idénticos (misma herramienta, argumentos y error) bloquea esa acción y da una oportunidad de cambiar de enfoque. Los detectores de historial deslizante vienen **desactivados** por defecto. | [V] `tools/loop-detection.md` |
| Skills | Directorios con `SKILL.md` (frontmatter YAML + instrucciones); precedencia por origen; mercado ClawHub. | [V] |
| Plugins | Canales, proveedores, herramientas, voz, etc. "Treat plugin installs like running code." | [V] `tools/plugin.md` |
| MCP | Servidores en `mcp.servers`; sus herramientas pasan por la misma política; las instrucciones del servidor se recortan a 2.000 caracteres. | [V] `tools/mcp.md` |
| Ficheros | Biblioteca `@openclaw/fs-safe` (MIT, `v0.28.0`): lecturas y escrituras acotadas a una raíz, reemplazo atómico. Se define como "a library guardrail … not a sandbox". | [V] |

### 2.3 Modelo de seguridad declarado

- **Un único límite de confianza por Gateway**: un operador o un equipo que confía mutuamente. Usuarios adversarios compartiendo un agente no es un caso soportado. [V] `security/trust-model.md`
- Dentro de un Gateway, `tools.sessions.visibility` vale `all` y `tools.agentToAgent.enabled` vale `true` por defecto: cualquier agente con herramientas y sin sandbox puede leer y escribir a las sesiones de los demás. [V]
- Las cadenas que **solo** consisten en prompt injection, sin saltarse política, autenticación o sandbox, se cierran como "no es vulnerabilidad por diseño". [V]
- La doc reconoce que atacantes adaptativos superan el 80% de éxito contra defensas de última generación y recomienda no dar herramientas a modelos pequeños con entradas no confiables. [V] `security/prompt-injection.md`

### 2.4 Historial de seguridad [S]

Las cifras siguientes vienen de prensa y blogs de proveedores de seguridad y **se contradicen entre sí**; hay que contrastarlas con los avisos de GitHub antes de citarlas:

- CVE-2026-25253: ejecución remota con un clic. Versiones anteriores a 2026.1.29 aceptaban un `gatewayUrl` desde la URL, abrían un WebSocket hacia él y enviaban el token guardado.
- Otros avisos citados: inyección de comandos (CVE-2026-24763), SSRF (CVE-2026-26322), path traversal con lectura de ficheros (CVE-2026-26329).
- ClawHub: la auditoría de Koi Security encontró 341 skills maliciosas de 2.857 (campaña "ClawHavoc"); recuentos posteriores hablan de 1.184 o más de 1.400. Unit 42 seguía encontrando skills maliciosas que pasaban la revisión automática entre febrero y mayo de 2026.

Lecciones aplicables aunque los números exactos varíen: (1) un plano de control por TCP en localhost es alcanzable desde el navegador; (2) un mercado de extensiones es una cadena de suministro; (3) el sandbox opcional y desactivado por defecto no protege a quien no lo configura.

### 2.5 Qué aprovechar

La reutilización directa de **código** no compensa: OpenClaw es TypeScript sobre Node 24 y JARVIS es Python. La licencia MIT lo permitiría conservando el aviso de copyright, y también obliga a conservarlo si se porta código de forma sustancial. Lo que se aprovecha son **diseños**, que no están sujetos a licencia.

| Componente | Problema que resuelve | Acoplamiento a OpenClaw | Veredicto para JARVIS-NEXT |
|---|---|---|---|
| Política de herramientas por capas con "deny gana" | Decidir qué herramientas existen para quién | Bajo (es un concepto) | **Adoptar la idea**, añadiendo lo que a OpenClaw le falta: decisión por argumentos y por efecto, no solo por nombre |
| Aprobación ligada a `argv` + `cwd` + identidad del ejecutable | Que lo aprobado sea exactamente lo ejecutado | Bajo | **Adoptar la idea** |
| Memoria: Markdown legible + SQLite FTS5 + vectores + híbrida | Recuerdo inspeccionable sin base de datos externa | Medio | **Adoptar el patrón** con SQLite como fuente de verdad (ver §6) |
| Procedencia y cuarentena de memoria | Envenenamiento de memoria | Bajo | **Adoptar la idea** |
| Subagentes con sesión propia que "anuncian" y sin herramientas de sesión | Delegar sin perder control | Alto en implementación | **Adoptar la idea**; implementar desde cero |
| Bloqueo tras 3 errores idénticos | Bucles | Bajo | **Adoptar**, y activar por defecto también el detector de repetición |
| "Agente lector" sin herramientas para contenido no confiable | Prompt injection | Bajo | **Adoptar** como patrón central |
| Formato `SKILL.md` | Instrucciones reutilizables | Bajo | **Considerar** el formato para recetas locales; **sin** mercado ni instalación remota |
| `openclaw sandbox explain`, `doctor`, auditoría | Explicar por qué se bloqueó algo | Medio | **Adoptar la idea** (`jarvis policy explain`) |
| Claves de idempotencia en acciones con efectos | Reintentos seguros | Bajo | **Adoptar** |
| Gateway WebSocket, canales de mensajería, nodos, apps | Asistente multi-canal y multi-dispositivo | Total | **No adoptar.** JARVIS es de un usuario en una máquina |
| ClawHub y plugins de terceros | Extensibilidad comunitaria | Total | **No adoptar** |
| Valores por defecto (sandbox `off`, agente-a-agente `true`, visibilidad `all`) | Comodidad | — | **Invertir**: denegar por defecto |

---

## 3. Astryx (Meta)

Leí el repositorio (último commit 2026-11-11). El sitio `astryx.atmeta.com` no fue accesible.

### 3.1 Ficha

| Campo | Valor | Marca |
|---|---|---|
| Qué es | Sistema de diseño y biblioteca de componentes React. **No** es un framework de agentes ni un modelo. | [V] README |
| Repo | https://github.com/meta/astryx (`facebook/astryx` redirige) — MIT, © 2026 Meta | [V] |
| Estado | "**Currently in Beta**"; `@astryxdesign/core` en `0.7.14`; sin etiquetas de versión en git; ≈25k estrellas, 299 issues abiertas | [V] |
| Requisitos | React **≥19** (`react` y `react-dom` como peer deps); la instalación indicada incluye también `@stylexjs/stylex` | [V] |
| Estilos | Autoría con StyleX; el consumidor importa CSS precompilado y puede sobrescribir con `className`; los temas son sobrescrituras de propiedades CSS personalizadas | [V] |
| Contenido | "150+ accessible components", siete temas, plantillas, CLI (docs de componentes, andamiaje, codemods, `swizzle`) | [V] README |
| Plataformas nativas | `@astryxdesign/native` es "Experimental. Canary only." | [V] |
| "Agent-ready" | Se refiere a **agentes de programación** que escriben interfaz con la CLI y la documentación. No ofrece nada para agentes en tiempo de ejecución. | [V] |
| Servidor MCP | Varias notas de prensa lo afirman; **no aparece** en el README raíz ni en el de la CLI | [S] sin confirmar en el repo |
| Nº de componentes y temas | El README dice 150+ y siete; la prensa cita 90+, 150+, 180+ y siete o diez | contradictorio |
| Electron / Tauri / escritorio | No se menciona | [V] ausencia |

### 3.2 Evaluación para JARVIS

| Criterio | Valoración |
|---|---|
| ¿Aporta valor? | Solo si JARVIS tuviera una interfaz **web**. Para un panel de conversación, un indicador de estado y diálogos de confirmación, no. |
| Encaje con el escritorio | Malo. Tu interfaz es Quickshell/QML con *layer-shell*. Una app React necesita un navegador o un contenedor (Tauri/Electron) y sería una ventana normal de niri, no una isla de la barra ni una capa superpuesta. |
| Integración con Python | Indirecta: Python serviría una API local y React la consumiría. Añade una cadena de herramientas Node completa. |
| Rendimiento | Un WebView cuesta cientos de MB de RAM [C] en un equipo de 16 GB que ya comparte memoria con el modelo. Quickshell ya está en ejecución. |
| Temas | Los temas de Astryx son variables CSS, así que una plantilla de `matugen` podría generarlos. Viable, pero es un segundo sistema de temas que mantener. |
| Accesibilidad | Es un punto fuerte declarado de Astryx. En QML habría que cuidarla a mano. |
| Mantenimiento | Beta con versión 0.x y API sujeta a cambios; exige React 19. |
| Conflictos con niri/Quickshell | Ninguno técnico; simplemente no se integran. |

**Veredicto [R]: descartar Astryx para la interfaz principal.** Reconsiderarlo solo si más adelante se quiere un panel web de administración (explorar memoria, revisar el registro de auditoría, editar permisos), que es un caso de formularios y tablas donde sí encaja. Ideas que sí se pueden tomar ya: tokens de diseño como variables alimentadas por `matugen`, y convenciones estrictas de nombres para que un asistente de código genere QML coherente.

---

## 4. Voz

### 4.1 Componentes evaluados

| Componente | Repo | Licencia | Etiqueta / último commit | Notas | Marca |
|---|---|---|---|---|---|
| **sherpa-onnx** | k2-fsa/sherpa-onnx | Apache-2.0 | `v2.0.1` / 2026-11-11 | Un solo runtime ONNX para STT, TTS, VAD, palabra clave, identificación y verificación de hablante, diarización, mejora de voz. API Python. Sin PyTorch. | [V] |
| faster-whisper | SYSTRAN/faster-whisper | MIT | `v1.2.1` / 2026-11-11 | Whisper sobre CTranslate2 (`ctranslate2>=4,<5`) | [V] |
| whisper.cpp | ggml-org/whisper.cpp | MIT | `v1.9.5` / 2026-11-10 | C/C++, CPU y CUDA | [V] |
| Whisper original | openai/whisper | MIT | `v20250625` / 2026-08-31 | Referencia; más lento | [V] |
| NVIDIA NeMo (Parakeet, Canary) | NVIDIA/NeMo | Apache-2.0 | — / 2026-11-12 | Parakeet TDT 0.6B v3 cubre 25 idiomas europeos, español incluido [S]; se puede ejecutar vía sherpa-onnx en ONNX INT8 (≈630–680 MB) [S] | [V] repo, [S] modelo |
| Moonshine | moonshine-ai/moonshine | MIT (código y modelos; los modelos antiguos no-streaming en otros idiomas siguen bajo licencia no comercial) | `v0.1.6` / 2026-11-05 | STT **en streaming** con español; también TTS con español | [V] |
| Kyutai STT / Unmute | kyutai-labs/* | MIT | 2026-01-26 / 2026-09-09 | Solo inglés y francés. Sin español. | [V] |
| **Silero VAD** | snakers4/silero-vad | MIT | `v6.2.3` / 2026-10-22 | <1 ms por trozo de 30 ms en un hilo de CPU | [V] |
| TEN VAD | TEN-framework/ten-vad | Apache-2.0 **con cláusulas añadidas de no competencia** | 2026-11-09 | Licencia no estándar | [V] |
| **openWakeWord** | dscripka/openWakeWord | Apache-2.0 (código) | `v0.6.0` / **2025-12-30** | Modelos preentrenados, entrenamiento propio, VAD integrado, "verificador" por voz como segundo filtro. Casi un año sin commits. Creo recordar que incluye un modelo "hey jarvis" y que los modelos preentrenados son CC BY-NC-SA [C]. | [V] / [C] |
| Piper | OHF-Voice/piper1-gpl | **GPL-3.0** | `v1.8.0` / 2026-11-11 | El repo original `rhasspy/piper` (MIT) dejó de moverse en 2025-08. El README actual dice "Looking for Maintainers". Las voces tienen licencias propias. | [V] |
| Kokoro-82M | hexgrad/kokoro | Apache-2.0 (código y pesos) | — / **2025-08-06** | 82M parámetros; español con `lang_code='e'`; usa espeak-ng. Sin commits en 15 meses. | [V] |
| Chatterbox | resemble-ai/chatterbox | MIT | `v0.1.2` / 2026-11-04 | Clonación de voz; necesita GPU [C] | [V] / [C] |
| Pipecat | pipecat-ai/pipecat | BSD-2 | 2026-11-11 | Framework de pipelines de voz, Python ≥3.11. Extras locales: `whisper`, `kokoro`, `piper`, `moonshine`, `ollama`, `silero`, `rnnoise`, `local` (PyAudio). | [V] `pyproject.toml` |
| LiveKit Agents | livekit/agents | Apache-2.0 | 2026-11-11 | Orientado a WebRTC y servidor | [V] |
| SpeechBrain | speechbrain/speechbrain | Apache-2.0 | `v1.1.2` / 2026-10-14 | Toolkit PyTorch; origen de ECAPA-TDNN de referencia | [V] |

### 4.2 Reconocimiento de voz en español

Los únicos números específicos de español que encontré son de un blog de un proveedor [S]: en FLEURS, Whisper large-v3 3,1% WER frente a 3,5% de Parakeet v3. Parakeet es mucho más rápido. No encontré datos de Moonshine en español.

**[R]** Poner el STT detrás de una interfaz y medir tres candidatos con **tu voz, tu micrófono y tu acento**:

1. Parakeet TDT v3 (INT8) en CPU mediante sherpa-onnx, por segmentos delimitados por el VAD.
2. Moonshine en streaming, español, en CPU.
3. faster-whisper `large-v3-turbo` en GPU, solo para saber cuánta VRAM le quita al LLM.

Hipótesis de partida [H]: la opción 1 o la 2 en CPU, para no competir por VRAM con el modelo de lenguaje.

### 4.3 Síntesis en español

No hay un ganador claro y el estado de mantenimiento es mediocre en los dos candidatos ligeros (Piper busca mantenedores; Kokoro lleva 15 meses parado). **[R]** Probar de oído Piper (voces `es_ES`/`es_MX`) y Kokoro en español, ambos en CPU, ambos ejecutables también a través de sherpa-onnx [C]. El TTS de Ollama queda fuera por ser solo inglés [V].

Nota de licencia: Piper es GPL-3.0 y espeak-ng también [C]. Para uso personal no hay obligación alguna. Si JARVIS-NEXT se publica, lo limpio es ejecutar el TTS como proceso separado y no distribuirlo dentro del proyecto.

### 4.4 Arquitectura de voz recomendada

```mermaid
flowchart LR
    MIC[Micrófono] --> AEC[PipeWire: cancelación de eco y ruido]
    AEC --> VAD[Silero VAD]
    VAD --> WW{Modo}
    WW -- palabra de inicio --> KWS[openWakeWord]
    WW -- pulsar para hablar / conversación abierta --> SEG[Segmentador de turnos]
    KWS --> SEG
    SEG --> STT[STT]
    SEG --> SPK[Embedding de hablante]
    STT --> CORE[(Núcleo JARVIS)]
    SPK --> CORE
    CORE -- texto en streaming --> SPLIT[Divisor por frases]
    SPLIT --> TTS[TTS]
    TTS --> OUT[Altavoces]
    OUT -. referencia .-> AEC
    VAD -. voz durante la respuesta .-> BARGE[Interrupción: cancelar TTS y generación]
    BARGE --> CORE
```

- **Cancelación de eco y ruido:** el módulo de cancelación de eco de PipeWire (WebRTC) crea una fuente virtual ya limpia [C]. Sin AEC, JARVIS se oye a sí mismo y la interrupción por voz no funciona con altavoces. Con auriculares el problema desaparece.
- **Modos de privacidad:** (a) pulsar para hablar, (b) palabra de inicio, (c) conversación abierta durante una ventana de tiempo tras cada turno. Nunca se envía audio al STT fuera de esas condiciones. El audio vive en un búfer circular en RAM y no se guarda.
- **Baja latencia:** STT por segmentos cortos, LLM con *thinking* desactivado en turnos de voz, TTS frase a frase mientras el LLM sigue generando.
- **Interrupción:** voz detectada durante la reproducción → se corta el audio, se cancela la generación y se anota en el historial qué parte llegó a decirse.
- **Dispositivos y reconexión:** escuchar eventos de PipeWire; ante un fallo, el proceso de voz se reinicia solo sin tumbar el núcleo.
- **Framework:** Pipecat cubre todo esto y soporta los componentes locales [V]. **[R]** Empezar con un pipeline propio y pequeño sobre `asyncio`, imitando sus conceptos (tramas, interrupción), y pasar a Pipecat si el pipeline propio se complica. Es una decisión abierta (ver `DECISIONES_TECNICAS_JARVIS.md`).

Conversación dúplex de extremo a extremo (tipo Moshi/Unmute): hoy sin español [V]. Fuera de alcance.

### 4.5 Reconocer tu voz: cuatro cosas distintas

| Nivel | Qué es | Tecnología | Para qué sirve en JARVIS |
|---|---|---|---|
| 0. Contenido | Qué se ha dicho | STT | Todo |
| 1. Hablante probable | "Suena como Joseph" | Embedding + similitud coseno | Personalizar, ignorar voces ajenas, etiquetar turnos |
| 2. Verificación | "Supera el umbral calibrado con suficiente audio" | Lo mismo, con umbral estricto y mínimo de 2–3 s de voz | **Señal** que permite órdenes de riesgo bajo o medio |
| 3. Autorización | "Esta acción sensible está permitida" | **Fuera de la voz**: confirmación en pantalla, polkit/PAM | Acciones sensibles |

Modelos de embedding de hablante:

| Modelo | Fuente | Datos | Marca |
|---|---|---|---|
| ECAPA-TDNN | SpeechBrain (Apache-2.0) | 14,66M parámetros; 0,89% EER en VoxCeleb1-O según el artículo de CAM++ | [S] |
| CAM++ | 3D-Speaker (Apache-2.0, último commit 2025-12-08) | 7,18M parámetros; 0,73% EER, cifras de sus autores | [S] |
| ResNet / otros | WeSpeaker (Apache-2.0, `v1.2.0`, 2026-09-22) | Exportables a ONNX | [V] repo |
| ReDimNet2 | artículo de 2026 | 0,287% EER con 12,3M parámetros | [S] |

sherpa-onnx ejecuta modelos de 3D-Speaker, WeSpeaker y NeMo en CPU sin PyTorch [C]. **[R]** Empezar por CAM++ o ECAPA vía sherpa-onnx; las diferencias de EER en VoxCeleb importan menos que calibrar el umbral con tus propias grabaciones y con voces de impostores.

**Antifalsificación.** AASIST (clovaai/aasist, MIT) lleva **sin commits desde 2022-01** [V]. La literatura muestra que un verificador convencional es vulnerable (29,3% de EER ante ataques de falsificación en el reto SASV [S]) y que los detectores generalizan mal a ataques no vistos [C]. No encontré una solución libre, mantenida y fiable contra reproducción de grabaciones ni contra voz sintética. Por eso la regla es estructural: **la voz nunca autoriza por sí sola**. Mitigaciones baratas:

- Las acciones sensibles exigen confirmación por otro canal (diálogo de Quickshell con teclado, o polkit).
- Sesión bloqueada → solo órdenes inocuas.
- Descartar audio que coincide con lo que el propio equipo está reproduciendo (la referencia del AEC lo permite).
- Límite de intentos y registro de cada verificación fallida.
- Opcional: frase de desafío aleatoria para riesgo medio.

**Datos biométricos.** Consentimiento explícito en el alta; guardar solo los embeddings, cifrados y con permisos `0600`; las grabaciones de alta se borran tras generar el embedding salvo que pidas conservarlas; orden "olvida mi voz" que borra todo; nada sale de la máquina; **no se guardan embeddings de otras personas**.

---

## 5. Visión

### 5.1 Componentes evaluados

| Componente | Repo | Licencia | Etiqueta / último commit | Notas | Marca |
|---|---|---|---|---|---|
| OpenCV | opencv/opencv | Apache-2.0 | 2026-11-11 | Captura, preprocesado, detección de movimiento | [V] |
| Ultralytics YOLO | ultralytics/ultralytics | **AGPL-3.0** (o licencia Enterprise de pago) | 2026-11-12 | El README usa YOLO26 y anuncia YOLO27 | [V] |
| **RF-DETR** | roboflow/rf-detr | **Apache-2.0** (Nano, Small, Medium, Large y Seg; los tamaños Atto/Femto/Pico/XL van en `rfdetr[plus]` con otra licencia) | `1.12.0` / 2026-11-12 | RF-DETR-N: 48,4 AP COCO, 30,5M parámetros, 384×384, 2,3 ms según su propia tabla (hardware de referencia de los autores, no una 4050) | [V] README |
| YOLOX | Megvii-BaseDetection/YOLOX | Apache-2.0 | `0.3.0` / 2025-06-08 | Permisivo pero parado | [V] |
| Tesseract | tesseract-ocr/tesseract | Apache-2.0 | 2026-11-11 | OCR clásico, rápido en texto de pantalla limpio [C] | [V] |
| RapidOCR | RapidAI/RapidOCR | Apache-2.0 | `v5.0.0a5` (alfa) / 2026-11-11 | Modelos PP-OCR sobre ONNX Runtime, sin PaddlePaddle [C] | [V] |
| PaddleOCR | PaddlePaddle/PaddleOCR | Apache-2.0 | `v3.7.0` / 2026-09-16 | Más pesado (PaddlePaddle) | [V] |
| VLM local | `qwen3.5:4b` | Apache-2.0 [S] | — | El mismo modelo de conversación ya ve imágenes | [S] |

Sobre AGPL: para uso personal y privado no impone nada. Si JARVIS-NEXT se publica o se ofrece como servicio con Ultralytics integrado, el conjunto quedaría bajo AGPL. **[R]** Usar RF-DETR para no heredar esa restricción.

### 5.2 Cuatro funciones que no deben mezclarse

| Función | Qué hace | ¿En alcance? |
|---|---|---|
| Detección de persona | "Hay una persona en la imagen" | Sí |
| Seguimiento | "Es la misma persona que hace un segundo" (identificador anónimo y efímero) | Sí, experimental |
| Reconocimiento | "Esta persona es Joseph" | Solo el propietario, con alta voluntaria; aplazado |
| Identificación biométrica | "¿Quién es este desconocido?" | **No. Nunca para terceros.** |

### 5.3 Arquitectura eficiente

```mermaid
flowchart TD
    OFF[Cámara apagada por defecto] -->|activación explícita + indicador visible| T1
    T1[Nivel 1: movimiento/presencia, 1-2 fps, CPU] -->|cambio relevante| T2
    T2[Nivel 2: detector RF-DETR Nano, hasta 5 fps, solo mientras hay actividad] -->|pregunta del usuario o evento| T3
    T3[Nivel 3: VLM sobre un fotograma, bajo demanda]
    T1 -->|sin cambios| T1
    SCR[Pantalla: captura bajo demanda] --> OCR[OCR + árbol de accesibilidad]
    OCR --> T3
```

- **Cámara:** apagada salvo activación explícita; indicador en la barra además del LED; proceso de visión que solo existe mientras está activada; los fotogramas no se guardan salvo petición.
- **Vídeo:** casi nunca hace falta procesar todos los fotogramas. Movimiento barato en CPU, detector solo cuando algo cambia, VLM solo cuando hay una pregunta.
- **Pantalla:** tres fuentes de coste creciente: (1) estado de niri por IPC (qué ventana, qué app, qué título) [V]; (2) árbol de accesibilidad AT-SPI cuando la app lo expone [C]; (3) captura + OCR o VLM. Respetar las ventanas marcadas con `block-out-from` [V].
- **VRAM [H]:** el detector Nano ocupa unos cientos de MB; convive con el LLM solo si el contexto es moderado. Alternativa: detector en CPU a pocos fps.

---

## 6. Memoria

### 6.1 Alternativas

| Opción | Repo / estado | Licencia | Encaje | Marca |
|---|---|---|---|---|
| **SQLite + FTS5** | Incluido en Python | Dominio público | Un fichero, sin servicio, transacciones, copias triviales | [C] |
| sqlite-vec | asg017/sqlite-vec — "pre-v1, so expect breaking changes"; `v0.1.10-alpha.4`; último commit **2026-05-17** | MIT / Apache-2.0 | Vectores dentro de SQLite. Mantenimiento lento: tratar como opcional | [V] |
| Vectores con NumPy | — | — | Fuerza bruta sobre decenas de miles de vectores tarda milisegundos [C]; cero dependencias nuevas | [C] |
| LanceDB | lancedb/lancedb, 2026-11-11 | Apache-2.0 | Embebido; útil con millones de vectores | [V] |
| Qdrant | qdrant/qdrant, 2026-10-21 | Apache-2.0 | Servidor aparte; sobredimensionado | [V] |
| PostgreSQL + pgvector | — | — | Servicio que administrar y RAM permanente; solo si hubiera varios usuarios o máquinas | [C] |
| Mem0 | mem0ai/mem0, `v2.2.1`, 2026-11-06 | Apache-2.0 | Capa de memoria con extracción por LLM | [V] |
| Graphiti (Zep) | getzep/graphiti, `v0.31.2`, 2026-11-11 | Apache-2.0 | Grafo temporal; necesita base de grafos y muchas llamadas al LLM por escritura [C], caro con un 4B local | [V] / [C] |
| Letta | letta-ai/letta, `0.16.8`, 2026-10-18 | Apache-2.0 | Servidor de agentes con memoria | [V] |

### 6.2 Embeddings

| Modelo | Tamaño | Contexto | Licencia | Dato de calidad | Marca |
|---|---|---|---|---|---|
| `embeddinggemma` | ≈308M, ≈622 MB | 2.048 | — | 61,15 MTEB multilingüe v2 | [S] |
| `bge-m3` | ≈568M, ≈1,2 GB | 8.192 | MIT | Denso + disperso + multivector | [S] |
| `qwen3-embedding:0.6b` | ≈639 MB | 32K | Apache-2.0 | 64,33 MTEB multilingüe v2; una fuente le atribuye mucho más consumo de memoria en ejecución | [S] |

Ninguna fuente midió español de forma específica. **[R]** Elegir con una prueba pequeña sobre tus propias notas, con el modelo de embeddings en CPU para no desalojar al LLM de la GPU.

### 6.3 Recomendación

**[R]** SQLite como único almacén: tablas relacionales para hechos, episodios, tareas y relaciones; FTS5 para palabras clave; vectores como columna con búsqueda por fuerza bruta al principio y `sqlite-vec` solo si la medición lo pide; fusión híbrida de ambos rankings. Es, en esencia, el patrón que OpenClaw usa en producción [V], sin la parte de Markdown como fuente de verdad. El "grafo de conocimiento" se cubre con una tabla de relaciones; no hace falta una base de grafos. El diseño completo (esquema, política de escritura, procedencia, borrado, migración desde JSON) está en `ARQUITECTURA_JARVIS_NEXT.md` §7.

---

## 7. Control del ordenador

| Necesidad | Mecanismo en tu entorno | Notas | Marca |
|---|---|---|---|
| Ventanas y espacios | IPC de niri (JSON por socket) | Exponer un **subconjunto tipado** de acciones. La acción `spawn` equivale a ejecutar cualquier cosa y no debe pasar tal cual. | [V] |
| Abrir aplicaciones | Entradas `.desktop` resueltas por identificador | Nunca cadenas de comando generadas por el modelo | [C] |
| Información del sistema | `/proc`, `psutil`, D-Bus en lectura (UPower, NetworkManager, systemd), MPRIS, `wpctl` | Herramientas de solo lectura | [C] |
| Teclado sintético | `wtype` — MIT, `v0.5`, 2026-10-20, protocolo `virtual-keyboard` que niri implementa | Riesgo alto: escribe donde esté el foco | [V] |
| Ratón/teclado a bajo nivel | `ydotool` — **AGPL-3.0**, `v1.0.4`, 2025-12-22; necesita acceso a `/dev/uinput` | Más privilegio; evitar si `wtype` basta | [V] |
| Interacción semántica con GUI | AT-SPI | Depende de que cada app exponga accesibilidad | [C] |
| Aislar procesos | `bubblewrap` (`v0.13.1`, 2026-10-14), unidades transitorias de systemd con límites de memoria, CPU y tiempo, Landlock | Para analizadores de documentos y cualquier ejecución de terceros | [V] bwrap / [C] resto |
| Elevación | polkit, con tu agente propio | Canal de confirmación fuerte ya existente | [V] en tu repo público |
| Búsqueda web privada | SearXNG — AGPL-3.0, 2026-11-11 | Opcional, como servicio aparte | [V] |

### 7.1 MCP

| Dato | Valor | Marca |
|---|---|---|
| Especificación | Revisiones `2024-11-05`, `2025-03-26`, `2025-06-18`, `2025-11-25`, **`2026-07-28`** y `draft` | [V] |
| Cambios de 2026-07-28 | Núcleo sin estado (desaparecen el handshake `initialize` y la gestión de sesión); *tasks* pasa a extensión; validación de emisor en OAuth; política de ciclo de vida y obsolescencia | [S] |
| Gobernanza | Agentic AI Foundation (Linux Foundation) | [S] |
| Licencia | En transición de MIT a Apache-2.0; documentación en CC-BY-4.0 | [V] `LICENSE` |
| SDK Python | modelcontextprotocol/python-sdk — MIT, `v2.3.0`, 2026-11-05, Python ≥3.11 | [V] |

| A favor | En contra |
|---|---|
| Estándar con muchos servidores ya hechos | Cada servidor de terceros es código ajeno ejecutándose con tus permisos |
| Los servidores stdio son procesos separados: aislamiento natural | Las descripciones e instrucciones del servidor entran al prompt: vector de inyección ("tool poisoning") [C] |
| Herramientas con esquema | Cada esquema consume contexto, que con 6 GB es escaso |
| Permitiría exponer JARVIS a otros clientes | Cinco revisiones en veinte meses, con un cambio estructural en la última |

**[R]** MCP en el borde, no como bus interno. El contrato de herramientas de JARVIS es propio. Un adaptador cliente permite consumir servidores MCP elegidos a mano y fijados por versión; sus herramientas entran al mismo motor de permisos, etiquetadas como externas y denegadas por defecto.

---

## 8. Agentes y orquestación

| Opción | Repo | Licencia | Versión / actividad | Python | Observaciones | Marca |
|---|---|---|---|---|---|---|
| LangGraph | langchain-ai/langgraph | MIT | `1.2.20` / 2026-11-11 | ≥3.10 | Grafos con estado, puntos de control, interrupciones humanas | [V] |
| Pydantic AI | pydantic/pydantic-ai | MIT | `v2.68.0` / 2026-11-12 | ≥3.11 | Agentes tipados y salidas estructuradas; ligero | [V] |
| Microsoft Agent Framework | microsoft/agent-framework | MIT | `1.25.0` / 2026-11-11 | ≥3.11 | Sucesor oficial de Semantic Kernel | [V] |
| Semantic Kernel | microsoft/semantic-kernel | MIT | 2026-11-10 | 3.11–3.14 | Su README dice: "Semantic Kernel is now Microsoft Agent Framework". **No empezar nada nuevo aquí.** | [V] |
| CrewAI | crewAIInc/crewAI | MIT | 2026-11-11 | **≥3.10, <3.14** | Incompatible con un entorno 3.14 | [V] |
| smolagents | huggingface/smolagents | Apache-2.0 | `v1.26.0` / 2026-10-06 | — | Su modo principal ejecuta Python escrito por el modelo [C], lo contrario de lo que pides | [V] / [C] |
| OpenClaw | — | MIT | — | Node | Producto completo, no una biblioteca | [V] |
| Implementación propia | — | — | — | — | Un bucle con estado tipado y presupuestos | — |

Hechos que pesan en la decisión:

- Con una sola GPU y `OLLAMA_NUM_PARALLEL=1` [V], los agentes "en paralelo" se ejecutan en serie. La orquestación local es, sobre todo, cambiar de prompt y de herramientas entre pasos.
- Un modelo de 4B no sostiene jerarquías profundas de agentes [H].
- El control que pides (presupuestos, cancelación, trazas, límites de herramientas) es justo lo que hay que escribir a mano de todos modos para que pase por tu motor de permisos.

**[R]** Orquestador propio y pequeño. Un "subagente" es un perfil declarativo (prompt + subconjunto de herramientas + presupuesto + ámbito de memoria) que el mismo motor ejecuta con contexto aislado. Si más adelante hacen falta flujos largos reanudables, LangGraph es el candidato; para la capa de salidas tipadas, Pydantic AI.

---

## 9. Resumen de selección

| Función | Elección inicial | Alternativa a medir | Descartado y por qué |
|---|---|---|---|
| LLM principal | `qwen3.5:4b` en Ollama con `num_ctx` explícito | `gemma4:e4b`, `qwen3.5:9b` con descarga parcial | Varios modelos grandes residentes (no caben) |
| STT | Parakeet v3 vía sherpa-onnx en CPU | Moonshine streaming; faster-whisper turbo | Kyutai (sin español) |
| TTS | Piper o Kokoro en CPU, elegido de oído | Chatterbox en GPU | TTS de Ollama (solo inglés) |
| VAD | Silero VAD | — | TEN VAD (licencia con no competencia) |
| Palabra de inicio | openWakeWord | Palabra clave de sherpa-onnx | Servicios en la nube |
| Hablante | CAM++/ECAPA vía sherpa-onnx | ReDimNet | La voz como autenticación |
| Detección | RF-DETR Nano | YOLOX | Ultralytics si el proyecto se va a publicar (AGPL) |
| OCR | RapidOCR o Tesseract | PaddleOCR | — |
| Memoria | SQLite + FTS5 + vectores | sqlite-vec, LanceDB | Postgres, Qdrant, grafos dedicados |
| Embeddings | `embeddinggemma` o `bge-m3` en CPU | `qwen3-embedding:0.6b` | — |
| Herramientas | Registro propio + motor de permisos | MCP como adaptador | Shell libre; MCP como bus interno |
| Orquestación | Propia | LangGraph más adelante | CrewAI (<3.14), Semantic Kernel (sustituido), smolagents (ejecuta código del modelo) |
| Interfaz | Módulo Quickshell + CLI | Panel web opcional | Astryx como interfaz principal |

## 10. Lo que queda sin verificar

1. Todo lo relativo al código de JARVIS y a las dos investigaciones del repositorio.
2. Rendimiento real de cualquier modelo en la RTX 4050.
3. Fiabilidad de tool calling de `qwen3.5:4b`.
4. Calidad de STT y TTS en español con tu voz.
5. Ruedas de las dependencias de voz y visión para Python 3.14.
6. Fichas de modelos en ollama.com y Hugging Face (no accesibles desde esta sesión).
7. Las cifras de CVE y de skills maliciosas de OpenClaw (fuentes secundarias contradictorias).
8. Si Astryx incluye o no un servidor MCP.
9. Precios actuales de cualquier servicio en la nube.

## 11. Fuentes

Primarias (leídas en el repositorio el 2026-11-12):

- OpenClaw: https://github.com/openclaw/openclaw — `LICENSE`, `README.md`, `VISION.md`, `THIRD_PARTY_NOTICES.md`, `docs/concepts/architecture.md`, `docs/concepts/memory.md`, `docs/concepts/memory-builtin.md`, `docs/gateway/security/trust-model.md`, `docs/gateway/security/prompt-injection.md`, `docs/gateway/security/secure-file-operations.md`, `docs/gateway/sandbox-vs-tool-policy-vs-elevated.md`, `docs/gateway/sandboxing/modes-scope-and-backend.md`, `docs/gateway/local-models.md`, `docs/tools/subagents.md`, `docs/tools/exec-approvals.md`, `docs/tools/loop-detection.md`, `docs/tools/skills.md`, `docs/tools/plugin.md`, `docs/tools/mcp.md`
- Astryx: https://github.com/meta/astryx — `README.md`, `packages/core/package.json`, `packages/native/README.md`, `packages/cli/README.md`
- Ollama: https://github.com/ollama/ollama — `docs/faq.mdx`, `docs/context-length.mdx`, `docs/capabilities/*.mdx`
- niri: https://github.com/YaLTeR/niri — `docs/wiki/IPC.md`, `Security-Model.md`, `Screencasting.md`, `Accessibility.md`, `Important-Software.md`
- MCP: https://github.com/modelcontextprotocol/modelcontextprotocol y https://github.com/modelcontextprotocol/python-sdk
- Semantic Kernel: https://github.com/microsoft/semantic-kernel · Agent Framework: https://github.com/microsoft/agent-framework
- LangGraph: https://github.com/langchain-ai/langgraph · Pydantic AI: https://github.com/pydantic/pydantic-ai · CrewAI: https://github.com/crewAIInc/crewAI · smolagents: https://github.com/huggingface/smolagents
- Voz: https://github.com/k2-fsa/sherpa-onnx · https://github.com/SYSTRAN/faster-whisper · https://github.com/ggml-org/whisper.cpp · https://github.com/moonshine-ai/moonshine · https://github.com/snakers4/silero-vad · https://github.com/TEN-framework/ten-vad · https://github.com/dscripka/openWakeWord · https://github.com/OHF-Voice/piper1-gpl · https://github.com/hexgrad/kokoro · https://github.com/resemble-ai/chatterbox · https://github.com/pipecat-ai/pipecat · https://github.com/livekit/agents · https://github.com/speechbrain/speechbrain · https://github.com/wenet-e2e/wespeaker · https://github.com/modelscope/3D-Speaker · https://github.com/clovaai/aasist · https://github.com/kyutai-labs/delayed-streams-modeling
- Visión: https://github.com/roboflow/rf-detr · https://github.com/ultralytics/ultralytics · https://github.com/Megvii-BaseDetection/YOLOX · https://github.com/PaddlePaddle/PaddleOCR · https://github.com/RapidAI/RapidOCR · https://github.com/tesseract-ocr/tesseract · https://github.com/opencv/opencv
- Memoria: https://github.com/asg017/sqlite-vec · https://github.com/lancedb/lancedb · https://github.com/qdrant/qdrant · https://github.com/mem0ai/mem0 · https://github.com/getzep/graphiti · https://github.com/letta-ai/letta
- Sistema: https://github.com/quickshell-mirror/quickshell · https://github.com/atx/wtype · https://github.com/ReimuNotMoe/ydotool · https://github.com/containers/bubblewrap · https://github.com/searxng/searxng
- Tu escritorio: https://github.com/Polaris09-1/niri-kde

Secundarias:

- Astryx: [InfoQ](https://www.infoq.com/news/2026/09/meta-astryx-design-system/) · [Better Stack](https://betterstack.com/community/guides/ai/astryx-meta-design-system/) · [MarkTechPost](https://www.marktechpost.com/2026/07/21/meta-open-sources-astryx-an-agent-ready-react-design-system-with-150-accessible-components-seven-themes-and-a-cli/)
- OpenClaw: [Wikipedia](https://en.wikipedia.org/wiki/OpenClaw) · [Sangfor](https://www.sangfor.com/blog/cybersecurity/openclaw-ai-agent-security-risks-2026) · [Hive Security](https://hivesecurity.gitlab.io/blog/openclaw-ai-agent-security-crisis-2026/) · [Cyberdesserts](https://blog.cyberdesserts.com/openclaw-malicious-skills-security/) · [Particula](https://particula.tech/blog/openclaw-security-crisis-malicious-ai-agents)
- Qwen3.5: [Artificial Analysis](https://artificialanalysis.ai/articles/qwen3-5-small-models) · [ollama.com/library/qwen3.5:4b](https://ollama.com/library/qwen3.5:4b) · [Gigazine](https://gigazine.net/gsc_news/en/20260303-qwen-3-5-small)
- Gemma 4: [Google](https://blog.google/innovation-and-ai/technology/developers-tools/gemma-4/) · [registro de Ollama](https://registry.ollama.ai/library/gemma4)
- Ollama, versiones: [Wikipedia](https://en.wikipedia.org/wiki/Ollama) · [Releasebot](https://releasebot.io/updates/ollama)
- STT: [OpenWhispr](https://openwhispr.com/blog/parakeet-vs-whisper-vs-nemotron) · [Whisper Notes](https://whispernotes.app/en/blog/parakeet-v3-default-mac-model)
- Hablante: [CAM++](https://arxiv.org/pdf/2303.00332) · [SASV 2022](https://ar5iv.labs.arxiv.org/html/2201.10283) · [ReDimNet2 / ELEAT-SAGA](https://arxiv.org/html/2602.13761v1)
- Embeddings: [SurrealDB](https://surrealdb.com/blog/embedding-models-comparison) · [Regolo](https://regolo.ai/embeddinggemma-2-vs-qwen3-embedding-benchmarks.md) · [registro de Ollama](https://registry.ollama.ai/library/qwen3-embedding)
- MCP 2026-07-28: [The Register](https://www.theregister.com/a/5280027) · [SecurityWeek](https://securityweek.com/new-enterprise-ready-mcp-specification-brings-new-security-challenges) · [MLOps Community](https://home.mlops.community/public/blogs/mcp-2026-07-28-stateless-core-enterprise-authorization-and-sdk-betas)
