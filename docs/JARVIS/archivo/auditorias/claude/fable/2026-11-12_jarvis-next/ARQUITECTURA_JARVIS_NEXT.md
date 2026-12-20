# ARQUITECTURA DE JARVIS-NEXT

**Versión:** 0.1 — **BORRADOR PRELIMINAR**
**Fecha:** 12 de noviembre de 2026

> **Aviso de alcance.** Este diseño se ha hecho **sin leer el código de JARVIS** (no tuve acceso al repositorio privado). Se apoya en los requisitos de la misión, en el hardware declarado y en la investigación de `INVESTIGACION_TECNOLOGIAS_JARVIS.md`. Las secciones marcadas **[PENDIENTE DE AUDITORÍA]** dependen del código real y pueden cambiar. Lo que sé del proyecto actual procede solo de tu descripción: un `jarvis.py` con bucle de conversación sobre Ollama en streaming y memoria JSON, `tools/router.py` con lista de herramientas permitidas, `tools/files.py` con control de rutas, enlaces simbólicos y duros, y límites de tamaño, 65 pruebas, e `integracion/` con niri y Quickshell.

Marcas: **[V]** verificado en fuente primaria · **[H]** hipótesis a medir · **[R]** recomendación · **[D-nn]** remite a una decisión de `DECISIONES_TECNICAS_JARVIS.md`.

---

## 1. Principios de diseño

1. **El modelo propone; un proceso distinto decide y ejecuta.** El LLM solo emite texto y llamadas estructuradas. Ninguna acción ocurre por lo que el modelo "diga" en prosa.
2. **Se asume que el modelo será engañado.** Un modelo de 4B es vulnerable a prompt injection [V, doc. de OpenClaw]. La seguridad descansa en reglas deterministas fuera del modelo.
3. **Denegar por defecto.** Herramienta no registrada, argumento no validado o permiso no concedido significan "no".
4. **Monolito modular con pocos procesos.** Se separa en procesos solo donde hay una razón concreta: aislar privilegios, aislar fallos o trabajo en tiempo real.
5. **Un solo modelo residente.** Todo lo que pueda ir en CPU va en CPU, para dejar la VRAM al LLM.
6. **Interfaces finas.** La interfaz gráfica es un cliente más de un protocolo local; no contiene lógica.
7. **Todo lo que JARVIS sabe y hace es inspeccionable:** memoria legible y borrable, registro de auditoría, comando "explica por qué se bloqueó".

---

## 2. Vista general

```mermaid
flowchart TB
    subgraph Clientes["Clientes (sin lógica)"]
        QS[Módulo Quickshell: panel, indicador, confirmaciones]
        CLI[CLI / TUI]
    end

    subgraph Core["jarvisd — núcleo (proceso de usuario)"]
        API[API local: socket Unix, JSON-RPC + eventos]
        CONV[Gestor de conversación y turnos]
        CTX[Constructor de contexto]
        ORQ[Orquestador y perfiles de subagente]
        INF[Cliente de inferencia]
        MEM[Servicio de memoria]
        PERS[Personalidad y modos]
        OBS[Trazas y métricas]
    end

    subgraph Broker["jarvis-broker — autorización y ejecución (proceso aparte)"]
        REG[Registro de herramientas]
        POL[Motor de permisos]
        CONF[Confirmación humana]
        AUD[(Auditoría: solo añadir)]
        EXE[Lanzador de workers en sandbox]
    end

    subgraph Workers["Workers bajo demanda, aislados"]
        WF[Ficheros]
        WD[Escritorio: niri, apps]
        WS[Sistema: solo lectura]
        WX[Contenido no confiable: web, documentos]
        WM[Adaptador MCP]
    end

    VOZ[jarvis-voice: audio, VAD, STT, TTS, hablante]
    VIS[jarvis-vision: cámara, pantalla, OCR]
    OLL[Ollama]
    DB[(SQLite: memoria y sesiones)]

    QS <--> API
    CLI <--> API
    VOZ <--> API
    VIS <--> API
    API --> CONV --> CTX --> INF --> OLL
    CONV --> ORQ --> INF
    CTX --> MEM --> DB
    CTX --> PERS
    ORQ -- "solicitud de herramienta (tipada)" --> POL
    POL --> REG
    POL --> CONF --> QS
    POL --> AUD
    POL --> EXE --> WF & WD & WS & WX & WM
    EXE -- "resultado etiquetado como dato" --> ORQ
```

### 2.1 Procesos y por qué existe cada uno

| Proceso | Responsabilidad | Por qué va aparte |
|---|---|---|
| `jarvisd` | Conversación, contexto, inferencia, memoria, orquestación, API | Es el núcleo; todo lo que es lógica pura vive aquí como módulos de un mismo proceso |
| `jarvis-broker` | Registro, permisos, confirmaciones, auditoría, lanzamiento de workers | **Separación de privilegios.** El núcleo procesa texto no confiable; un fallo ahí no debe poder ejecutar nada sin pasar por otro proceso con sus propias reglas |
| Workers | Ejecutar una herramienta concreta con el mínimo acceso | **Mínimo privilegio.** Cada tipo de worker tiene su perfil de sandbox |
| `jarvis-voice` | Audio en tiempo real | **Tiempo real y aislamiento de fallos.** El audio no puede esperar al bucle del núcleo; si un runtime ONNX se cae, se reinicia solo. Puede usar otro intérprete de Python [D-04] |
| `jarvis-vision` | Cámara y pantalla | Solo existe mientras la visión está activada: si el proceso no corre, la cámara no puede estar abierta |
| Ollama | Inferencia | Ya es un servicio externo |

No hay red entre ellos, ni descubrimiento de servicios, ni colas externas. Son unidades `systemd --user` que se hablan por sockets Unix. Esto no es una arquitectura de microservicios.

### 2.2 Comunicación

- **Transporte:** sockets Unix en `$XDG_RUNTIME_DIR/jarvis/`, permisos `0600`, y comprobación de credenciales del par (`SO_PEERCRED`). **Nada de TCP en localhost**: según fuentes secundarias, el fallo más conocido de OpenClaw (CVE-2026-25253) vino de un plano de control WebSocket alcanzable desde el navegador.
- **Protocolo:** JSON-RPC 2.0 con mensajes delimitados por línea, más un flujo de eventos (tokens, cambios de estado, peticiones de confirmación). Esquemas versionados y generados desde modelos Pydantic, de modo que el cliente QML y las pruebas comparten contrato.
- **Idempotencia:** toda petición con efectos lleva una clave de idempotencia (idea tomada de OpenClaw [V]).
- **Dos sockets del broker:** uno para el núcleo (solicitar herramientas) y otro para la interfaz de confirmación. El núcleo no puede responder a sus propias peticiones de confirmación.

---

## 3. Núcleo conversacional

```mermaid
sequenceDiagram
    participant U as Usuario (voz o texto)
    participant C as Gestor de conversación
    participant X as Constructor de contexto
    participant L as LLM (Ollama)
    participant B as Broker
    participant W as Worker
    U->>C: turno
    C->>X: construir contexto (presupuesto de tokens)
    X-->>C: sistema + perfil + memoria recuperada + historial
    C->>L: chat en streaming, con esquemas de herramientas
    L-->>C: tokens (se reenvían a interfaz y a voz)
    L-->>C: llamada a herramienta
    C->>B: solicitud tipada + contexto de seguridad
    B->>B: validar, autorizar, (confirmar)
    B->>W: ejecutar en sandbox
    W-->>B: resultado
    B-->>C: resultado etiquetado como dato + registro
    C->>L: continuar
    L-->>C: respuesta final
    C-->>U: texto / voz
```

- **Estado del turno:** máquina de estados explícita (`escuchando → pensando → actuando → hablando → inactivo`), con cancelación en cualquier punto. La interrupción por voz y el botón de parar usan el mismo mecanismo.
- **Concurrencia:** un único turno activo por conversación. Las tareas de fondo (resúmenes, consolidación de memoria) se encolan y ceden ante cualquier turno interactivo, porque Ollama atiende una petición a la vez por modelo [V].
- **Gestión del contexto:** presupuesto explícito por sección (sistema, herramientas, perfil, memoria, historial, respuesta). `num_ctx` se fija siempre; el valor por defecto de Ollama en este equipo es 4k [V]. El historial antiguo se resume; lo literal queda en SQLite y se recupera por búsqueda.
- **Herramientas en el prompt:** solo se exponen las del perfil activo. Menos esquemas significan menos tokens y menos errores con un modelo pequeño [H].
- **Errores:** Ollama caído, modelo ausente, tiempo agotado o JSON de herramienta inválido tienen cada uno un camino de recuperación definido y un mensaje claro. Reintentos acotados con espera creciente.

**[PENDIENTE DE AUDITORÍA]:** qué partes del bucle actual de `jarvis.py` (streaming, comandos, construcción del prompt) se conservan tal cual, cuáles se extraen a módulos y cuáles se reescriben.

---

## 4. Estrategia de modelos y presupuesto de recursos

| Función | Dónde | Modelo inicial | Carga |
|---|---|---|---|
| Conversación + herramientas + visión bajo demanda | GPU | `qwen3.5:4b` | Residente mientras hay actividad |
| STT | CPU | Parakeet v3 o Moonshine (a medir) | Residente en `jarvis-voice` |
| TTS | CPU | Piper o Kokoro (a elegir de oído) | Residente en `jarvis-voice` |
| VAD, palabra de inicio, hablante | CPU | Silero, openWakeWord, CAM++/ECAPA | Residente, coste mínimo |
| Embeddings | CPU | `embeddinggemma` o `bge-m3` | Bajo demanda |
| Detector de objetos | CPU o GPU | RF-DETR Nano | Solo con visión activa |
| Razonamiento profundo | GPU + CPU | `qwen3.5:9b` (opcional) | Bajo demanda, sustituye al 4B mientras dura |
| Nube | — | Opcional, con consentimiento por tarea | — |

Presupuesto estimado [H], a confirmar en la Fase 0 con mediciones:

- **VRAM (6 GB):** pesos del 4B ≈3,3 GB + proyector de visión ≈0,7 GB + caché KV según contexto. El objetivo es encontrar el mayor `num_ctx` con el que `ollama ps` siga mostrando "100% GPU", dejando ≈0,5 GB libres.
- **RAM (16 GB):** escritorio y aplicaciones, más STT, TTS, embeddings y el núcleo. Es el recurso más ajustado si además hay navegador abierto. Ampliar a 32 GB es la mejora de hardware con mejor retorno, y es opcional.
- **Batería:** mantener el modelo cargado mantiene la NVIDIA despierta. Política propuesta: en batería, `keep_alive` corto y sin escucha continua salvo que se pida [D-12].

Reglas:

- Nunca dos LLM residentes en GPU a la vez.
- *Thinking* desactivado en turnos de voz y activado en planificación [H: medir el efecto en latencia].
- Cada capacidad que la documentación anuncia (tool calling, visión, salidas estructuradas) se da por buena **solo después** de pasar la batería de evaluación propia (§12).

---

## 5. Sistema de herramientas y autorización

### 5.1 Contrato de una herramienta

Cada herramienta se declara con un manifiesto; el modelo solo ve nombre, descripción y esquema de argumentos.

| Campo | Contenido |
|---|---|
| `nombre`, `descripción` | Lo que ve el modelo |
| `args` | Esquema estricto (Pydantic → JSON Schema); campos desconocidos rechazados |
| `efecto` | `lectura` · `escritura_local` · `entorno` (ventanas, apps) · `externo` (red, servicios) · `irreversible` |
| `riesgo` | `bajo` · `medio` · `alto` · `crítico` |
| `permisos` | Recursos que necesita (rutas, sockets, red) |
| `sandbox` | Perfil de aislamiento del worker |
| `límites` | Tiempo máximo, tamaño de salida, frecuencia |
| `confirmación` | `nunca` · `primera_vez` · `siempre` · `siempre_fuerte` (polkit) |
| `salida_confiable` | Si el resultado puede contener texto de terceros (casi siempre: no) |

### 5.2 Decisión de autorización

```mermaid
flowchart TD
    A[Solicitud del núcleo] --> B{¿Herramienta registrada y en el perfil activo?}
    B -- no --> X[DENEGAR + auditar]
    B -- sí --> C{¿Argumentos válidos según esquema?}
    C -- no --> X
    C -- sí --> D{¿Política permite este efecto con estos argumentos?}
    D -- no --> X
    D -- sí --> E{¿Sesión contaminada por contenido no confiable y efecto distinto de lectura?}
    E -- sí --> F[Exigir confirmación humana]
    E -- no --> G{¿Riesgo o política exigen confirmación?}
    G -- sí --> F
    G -- no --> H[Ejecutar en sandbox con límites]
    F -- aprobado --> H
    F -- rechazado o sin respuesta --> X
    H --> I[Auditar + devolver resultado como dato]
```

Puntos que van más allá de lo que hace OpenClaw:

- **Se decide por argumentos y por efecto, no solo por nombre.** OpenClaw reconoce que su política filtra por nombre y no inspecciona los efectos [V].
- **Contaminación de sesión.** En cuanto entra al contexto contenido no confiable (web, documento, salida de un servidor MCP, texto de OCR), la sesión queda marcada. Desde ese momento, toda herramienta con efecto distinto de lectura exige confirmación, diga lo que diga el modelo. Es una regla determinista del broker.
- **La confirmación muestra la acción real:** herramienta, argumentos normalizados y efecto, tal como se van a ejecutar. La aprobación queda ligada a esos argumentos exactos y caduca.
- **Nada de shell.** No existe la herramienta "ejecutar comando". Existen herramientas concretas que internamente lanzan binarios con `argv` como lista, sin intérprete de comandos.
- **Voz y riesgo.** Una orden por voz verificada puede autorizar riesgo bajo o medio; alto y crítico siempre piden confirmación en pantalla o polkit.

### 5.3 Aislamiento de workers

| Perfil | Ve | No ve |
|---|---|---|
| `ficheros` | Raíces permitidas (lectura o escritura según la herramienta) | Red, Wayland, niri, D-Bus, resto de `$HOME` |
| `escritorio` | Socket de niri | Red, ficheros del usuario |
| `sistema_lectura` | `/proc`, `/sys`, D-Bus filtrado | Escritura, red |
| `no_confiable` | Un directorio temporal, red solo si la herramienta es de red | Todo lo demás; sin Wayland, sin niri, sin D-Bus |
| `mcp_externo` | Lo mínimo declarado para ese servidor | Todo lo demás |

Mecanismos: `bubblewrap` y unidades transitorias de systemd con límites de memoria, CPU y tiempo. El modelo de seguridad de niri [V] obliga a que cualquier worker que procese contenido ajeno no herede el socket Wayland, el de niri ni el bus de sesión.

### 5.4 Herramientas de ficheros **[PENDIENTE DE AUDITORÍA]**

Según tu descripción, `tools/files.py` ya impone raíces permitidas, rechazo de enlaces simbólicos y duros, directorios excluidos y límites de tamaño. La intención es **conservar esas garantías como especificación** y verificar en la auditoría que la implementación resiste carreras entre la comprobación y el uso. La técnica robusta en Linux es resolver la ruta componente a componente con descriptores de directorio y `O_NOFOLLOW`, o `openat2` con `RESOLVE_BENEATH`, y operar sobre el descriptor ya abierto, nunca sobre la ruta. No puedo decir si el código actual ya lo hace.

### 5.5 MCP

Adaptador en el borde [D-07]: los servidores MCP se declaran a mano, con versión fijada; cada uno corre en un worker `mcp_externo`; sus herramientas entran al registro con prefijo, `salida_confiable = no` y denegadas hasta que se permiten una a una. Las instrucciones que publique el servidor **no** se inyectan en el prompt del sistema.

---

## 6. Voz

Detalle de componentes en `INVESTIGACION_TECNOLOGIAS_JARVIS.md` §4. Lo arquitectónico:

- `jarvis-voice` es dueño del audio de principio a fin. Al núcleo le llegan **eventos**: `turno_de_voz{texto, confianza, hablante_probable, puntuación}` e `interrupción`. Del núcleo recibe texto en streaming para sintetizar y órdenes de parar.
- El núcleo no sabe qué motor de STT o TTS hay detrás; son intercambiables por configuración.
- Estados visibles en la interfaz: micrófono apagado, esperando palabra de inicio, escuchando, procesando, hablando.
- La identidad del hablante viaja como **atributo del turno**, y el broker la usa como una señal más. No es un interruptor global de "usuario autenticado".
- Coherencia entre voz y texto: una sola respuesta del modelo, dos renderizadores. El de voz elimina formato, expande abreviaturas y resume listas y tablas.

---

## 7. Memoria

### 7.1 Capas

| Capa | Contenido | Uso |
|---|---|---|
| Perfil | Preferencias estables y datos clave del usuario; pequeño | Siempre en contexto |
| Semántica | Hechos y preferencias con procedencia y vigencia | Recuperación por búsqueda |
| Episódica | Resúmenes de conversaciones y sucesos con fecha | Recuperación por búsqueda y por tiempo |
| Proyectos y tareas | Estado estructurado | Consultas directas |
| Transcripciones | Mensajes literales | Búsqueda; retención limitada |
| Relaciones | Tripletas entidad–relación–entidad | "Grafo" ligero, sin base de grafos |

### 7.2 Esquema lógico (SQLite)

```mermaid
erDiagram
    HECHO {
        int id
        text sujeto
        text predicado
        text valor
        text tipo "afirmado | observado | inferido"
        real confianza
        text origen "usuario | conversación | herramienta | externo | legado_json"
        text sensibilidad "normal | personal | sensible"
        datetime valido_desde
        datetime valido_hasta
        int sustituye_a
    }
    EPISODIO {
        int id
        datetime inicio
        text resumen
        text sesion
    }
    MENSAJE {
        int id
        int episodio_id
        text rol
        text contenido
        text procedencia
    }
    ENTIDAD {
        int id
        text nombre
        text clase
    }
    RELACION {
        int id
        int origen_id
        text tipo
        int destino_id
        int hecho_id
    }
    TAREA {
        int id
        text proyecto
        text estado
        text descripcion
    }
    EPISODIO ||--o{ MENSAJE : contiene
    HECHO }o--o| EPISODIO : "aprendido en"
    ENTIDAD ||--o{ RELACION : origen
    ENTIDAD ||--o{ RELACION : destino
    HECHO ||--o{ RELACION : sustenta
```

Más índices FTS5 sobre hechos, episodios y mensajes, y una tabla de vectores.

### 7.3 Políticas

- **Hechos frente a inferencias:** el campo `tipo` es obligatorio. Lo que dices explícitamente es `afirmado`; lo que JARVIS deduce es `inferido`, con confianza baja, y no entra en el perfil hasta que se confirma o se repite.
- **Qué se guarda:** por defecto, solo lo que pides ("recuerda que…") y resúmenes de sesión. La extracción automática de preferencias es opcional y propone, no escribe en silencio [D-09].
- **Actualización sin duplicados:** clave normalizada `(sujeto, predicado)` más similitud de embeddings. Un valor nuevo no pisa al anterior: lo sustituye cerrando su vigencia, de modo que se puede ver qué cambió y cuándo.
- **Procedencia y envenenamiento:** todo lo que venga de contenido externo se guarda con `origen = externo`, nunca entra al perfil y, si se recupera, se presenta al modelo como dato citado. La escritura en memoria es una herramienta más y pasa por el broker.
- **Borrado:** "olvida X" borra de verdad el hecho, sus vectores, sus entradas de FTS y las menciones en resúmenes; después compacta el fichero. Queda una marca mínima para que una reimportación no lo resucite.
- **Retención:** transcripciones literales con caducidad configurable; resúmenes y hechos sin caducidad hasta que se borren.
- **Sensibilidad:** lo marcado `sensible` no se envía nunca a un modelo en la nube y no se lee en voz alta si hay otra voz detectada [H].
- **Recuperación:** búsqueda híbrida (FTS5 + vectores) con fusión de rankings; resultados acotados por presupuesto de tokens.
- **Inspección:** `jarvis memoria listar|buscar|exportar|olvidar`, y exportación completa a Markdown/JSON.

### 7.4 Migración desde JSON **[PENDIENTE DE AUDITORÍA]**

No conozco el formato del JSON actual. El procedimiento previsto: copia de seguridad intacta del original, importador idempotente que marca cada registro con `origen = legado_json`, informe de lo importado y lo descartado, y posibilidad de repetir la importación sin duplicar.

---

## 8. Visión

- `jarvis-vision` no se inicia con el sistema. Se activa por orden explícita o por configuración, y mientras corre la interfaz muestra un indicador.
- Procesamiento por niveles (movimiento → detector → VLM), descrito en la investigación §5.3.
- Salida hacia el núcleo: eventos estructurados (`persona_presente`, `objeto{clase, confianza}`, `texto_en_pantalla{…}`) y, bajo demanda, un fotograma para el VLM. Los fotogramas no se guardan.
- El texto obtenido por OCR o por el VLM es **contenido no confiable**: contamina la sesión igual que una página web. Una pantalla puede contener instrucciones maliciosas.
- Sin reconocimiento facial de terceros. El reconocimiento del propietario queda aplazado y sería de alta voluntaria [D-10].

---

## 9. Orquestación y subagentes

- Un **perfil de agente** es declarativo: prompt, lista de herramientas, presupuesto de pasos, de tokens y de tiempo, ámbito de memoria (ninguno, lectura, lectura y propuesta) y modelo.
- El orquestador ejecuta un perfil con **contexto aislado** y recibe un resultado estructurado, que trata como dato.
- Profundidad máxima 1 al principio: el agente principal delega, los subagentes no delegan.
- **Patrón lector/actor:** el perfil que lee contenido no confiable (investigación web, documentos) no tiene herramientas con efectos. El perfil que actúa no ve el texto crudo, solo el resumen estructurado, y aun así la sesión queda contaminada.

| Control | Mecanismo |
|---|---|
| Bucles | Bloqueo tras 3 llamadas idénticas con el mismo error; detector de repetición sin progreso; activos por defecto |
| Presupuestos | Pasos, tokens y tiempo por tarea y por subagente; al agotarse, se devuelve lo que haya con el motivo |
| Reintentos | Acotados, solo en errores transitorios |
| Cancelación | Un identificador de tarea cancela modelo, herramienta en curso y subagentes |
| Trazabilidad | Cada tarea tiene un identificador de traza; cada paso (prompt, respuesta, herramienta, decisión del broker) es un tramo consultable |
| Evaluación | El orquestador comprueba que el resultado cumple el esquema pedido; la calidad se mide con la batería de evaluación, no con otro modelo juzgando en vivo |

Perfiles previstos, por orden de utilidad esperada: investigación (lector), documentos (lector), sistema (solo lectura), escritorio (actor), planificación, programación (aplazado: es donde un 4B local más se queda corto [H]).

---

## 10. Personalidad e interacción

- La personalidad es **un fichero de datos** (tono, registro, límites, ejemplos), separado del código y de los permisos. Cambiarla no puede conceder ni retirar capacidades.
- **Modos** (`trabajo`, `conversación`, `silencio`), deducidos de señales deterministas: aplicación enfocada según niri, hora, "No molestar" de tu barra, o elección explícita.
- **Proactividad con presupuesto:** por defecto JARVIS no inicia conversación. Los avisos proactivos se activan por tipo y tienen un tope diario.
- **Honestidad como comportamiento comprobable:** casos de evaluación en los que la respuesta correcta es "no lo sé" o "no puedo hacerlo sin permiso".
- La personalidad vive en el prompt; la seguridad vive en el broker. Si el prompt se pierde o se manipula, los permisos no cambian.

---

## 11. Interfaz e integraciones

- **Módulo Quickshell `jarvis`**, con el mismo patrón que tus demás módulos: una instancia independiente que habla con `jarvisd` por el socket. Contiene panel de conversación, indicador de estado (micrófono, cámara, pensando, actuando), diálogo de confirmación y avisos.
- **Diálogo de confirmación:** superficie propia, con foco de teclado exclusivo mientras está abierto, que muestra la acción real. Para riesgo crítico se delega en tu agente polkit.
- **CLI/TUI:** cliente de pleno derecho y herramienta de depuración. Garantiza que el núcleo se puede usar y probar sin interfaz gráfica.
- **Contrato estable:** esquema versionado del protocolo; pruebas de contrato en ambos lados. La interfaz puede reescribirse sin tocar el núcleo.
- **Panel web opcional** (explorar memoria y auditoría): fuera del alcance inicial; sería el único lugar donde Astryx tendría sentido.

**[PENDIENTE DE AUDITORÍA]:** cómo se comunica hoy `integracion/` con `jarvis.py` y qué QML se puede reaprovechar.

---

## 12. Observabilidad, configuración y pruebas

- **Registro de auditoría:** solo añadir, con cadena de hashes para detectar manipulación; quién pidió qué, con qué argumentos, qué decidió el broker y por qué, y el resultado.
- **Trazas** por turno y por tarea, guardadas localmente; métricas de latencia por etapa (STT, primer token, primera frase hablada), VRAM y RAM.
- **Configuración:** un fichero legible con validación de esquema; los permisos van en un fichero aparte que el núcleo no puede escribir.
- **Secretos:** servicio de secretos del sistema; se inyectan en el worker que los necesita en el momento de ejecutar; nunca en prompts, registros ni en el entorno del núcleo.
- **Recuperación:** unidades systemd con reinicio; estado en SQLite con WAL; al arrancar, las tareas a medias se marcan como interrumpidas y no se reanudan solas si tenían efectos.

Estrategia de pruebas:

| Tipo | Qué cubre |
|---|---|
| Unitarias | Validación de argumentos, resolución de rutas, política, memoria |
| De propiedad / fuzzing | Rutas maliciosas, argumentos límite, JSON malformado del modelo |
| De seguridad | Batería de prompt injection, escapes de sandbox, carreras de ficheros |
| De contrato | Protocolo núcleo–interfaz y núcleo–broker |
| De integración | Turno completo con un modelo simulado determinista |
| De evaluación de modelo | Casos de tool calling, negativas correctas, "no lo sé"; se ejecutan contra el modelo real y dan una tasa, no un sí/no |
| De regresión | Todo fallo encontrado se convierte en caso permanente |
| Entorno seguro | Las herramientas se prueban contra un `$HOME` falso y un compositor simulado; nunca contra el sistema real |

**[PENDIENTE DE AUDITORÍA]:** qué protegen exactamente las 65 pruebas actuales y cuáles se portan.

---

## 13. Modelo de amenazas

### 13.1 Límites de confianza

```mermaid
flowchart LR
    subgraph NC["No confiable"]
        WEB[Web y documentos]
        MCPX[Servidores MCP]
        AUDIO[Audio ambiente y voces ajenas]
        PANT[Contenido en pantalla y cámara]
    end
    subgraph SC["Semi-confiable"]
        LLM[Salida del modelo]
        MEMX[Memoria con origen externo]
    end
    subgraph C["Confiable"]
        USR[Usuario en teclado/pantalla]
        POLI[Broker y política]
        CFG[Configuración de permisos]
    end
    NC --> LLM
    LLM -->|solo solicitudes tipadas| POLI
    USR --> POLI
    POLI -->|ejecución| SYS[Sistema]
```

La salida del modelo es **semi-confiable siempre**, también cuando la conversación parece normal.

### 13.2 Amenazas y controles

| Amenaza | Vector | Impacto | Controles |
|---|---|---|---|
| Prompt injection indirecta | Web, PDF, correo, OCR | El modelo pide acciones dañinas | Contaminación de sesión → confirmación obligatoria; patrón lector/actor; resultados marcados como dato |
| Inyección vía herramienta | Descripción o salida de un servidor MCP | Igual | Servidores elegidos a mano y con versión fijada; instrucciones no inyectadas; salida no confiable |
| Inyección de comandos | Argumentos que llegan a un intérprete | Ejecución arbitraria | Sin shell; `argv` como lista; esquemas estrictos; listas de valores permitidos |
| Path traversal y enlaces | `..`, enlaces simbólicos y duros, carreras | Leer o escribir fuera de las raíces | Resolución por descriptor; sandbox del worker de ficheros como segunda barrera |
| Escalada de privilegios | Herramienta con más acceso del necesario; `sudo` | Control del sistema | Sin root; polkit solo para acciones concretas; workers sin privilegios |
| Ejecución arbitraria | "Ejecuta este script", agentes que generan código | Total | No existe esa herramienta; el perfil de programación, si llega, trabaja en sandbox sin red y sin `$HOME` |
| Manipulación de memoria | Contenido externo que se guarda como hecho | Comportamiento alterado de forma persistente | Procedencia obligatoria; lo externo no entra al perfil; escritura vía broker; revisión y borrado |
| Exfiltración | El modelo incluye datos privados en una búsqueda o URL | Fuga | Herramientas de red separadas de las de datos locales; sesión contaminada → confirmación antes de cualquier salida a red; listas de dominios |
| Abuso de subagentes | Delegación para saltarse límites | Acciones no previstas | El subagente nunca tiene más permisos que quien lo llama; profundidad 1; presupuestos |
| Suplantación por voz | Grabación, voz sintética, otra persona | Órdenes no autorizadas | La voz no autoriza acciones sensibles; confirmación fuera de la voz; sesión bloqueada → solo inocuo |
| Autoactivación | El TTS o un vídeo dicen la palabra de inicio | Órdenes fantasma | Cancelación de eco; descartar audio que coincide con la salida propia |
| Acceso indebido a cámara o micrófono | Otro proceso, o JARVIS fuera de modo | Vigilancia | Proceso de visión inexistente si no está activada; indicador; nada persistido |
| Proceso local malicioso | Cualquier programa del usuario | Usar JARVIS como intermediario | Socket `0600` + credenciales del par. Límite reconocido: un programa malicioso con tu usuario ya puede hacer casi todo [V, modelo de niri] |
| Cadena de suministro | Dependencias, modelos, voces | Código ajeno | Versiones fijadas con hash; pocas dependencias en el núcleo; modelos descargados de su fuente oficial y verificados |
| Integraciones externas | Tokens robados, APIs comprometidas | Acceso a cuentas | Mínimo alcance por token; secretos fuera del núcleo; cada integración, un worker |
| Agotamiento de recursos | Bucles, salidas enormes | Equipo inutilizable | Límites de tiempo, memoria y tamaño; presupuestos; cola con tope |

### 13.3 Riesgos residuales que hay que aceptar o vigilar

1. **Fatiga de confirmación:** si JARVIS pregunta demasiado, acabarás aprobando sin leer. Hay que medir cuántas confirmaciones se piden y afinar las políticas.
2. **Un atacante con tu sesión de usuario** queda fuera del modelo de amenazas: JARVIS no puede defender un equipo ya comprometido.
3. **La calidad del modelo pequeño:** negará cosas legítimas y pedirá cosas absurdas. Eso es molesto pero no peligroso si el broker funciona.
4. **Antifalsificación de voz:** no hay solución libre fiable; el riesgo se contiene limitando lo que la voz puede autorizar.

---

## 14. Estructura propuesta del repositorio

```
jarvis-next/
├── README.md
├── pyproject.toml
├── docs/
│   ├── arquitectura/           # este documento, diagramas, ADR
│   ├── seguridad/              # modelo de amenazas, políticas
│   └── protocolo/              # esquemas versionados
├── src/jarvis/
│   ├── core/                   # conversación, turnos, cancelación
│   ├── context/                # presupuesto y construcción del prompt
│   ├── inference/              # cliente Ollama; interfaz de proveedor
│   ├── memory/                 # esquema, búsqueda, políticas, migraciones
│   ├── orchestrator/           # perfiles, presupuestos, trazas
│   ├── persona/                # carga de personalidad y modos
│   ├── api/                    # servidor del socket, JSON-RPC
│   ├── protocol/               # modelos Pydantic compartidos
│   ├── broker/                 # registro, política, confirmación, auditoría
│   ├── tools/                  # una carpeta por herramienta: manifiesto + worker
│   │   ├── files/
│   │   ├── desktop/
│   │   ├── system/
│   │   └── web/
│   ├── sandbox/                # perfiles bubblewrap/systemd
│   ├── voice/                  # proceso de voz e interfaces STT/TTS/VAD
│   ├── vision/                 # proceso de visión
│   ├── mcp_adapter/
│   └── cli/
├── ui/quickshell/jarvis/       # módulo QML
├── config/
│   ├── jarvis.example.toml
│   ├── permisos.example.toml
│   ├── persona/
│   └── agentes/                # perfiles declarativos
├── systemd/                    # unidades de usuario
├── evals/                      # casos de tool calling, inyección, honestidad
├── tests/
│   ├── unit/ ├── security/ ├── contract/ └── integration/
└── scripts/                    # migración desde JSON, benchmarks
```

## 15. Lo que este documento no decide todavía

- Todo lo marcado **[PENDIENTE DE AUDITORÍA]**.
- Los valores concretos de `num_ctx`, motores de STT/TTS y modelo de embeddings: salen de las mediciones de la Fase 0.
- Las decisiones que requieren tu aprobación, listadas en `DECISIONES_TECNICAS_JARVIS.md`.
