# DECISIONES TÉCNICAS — JARVIS-NEXT

**Versión:** 0.1 — **BORRADOR PRELIMINAR** (sin auditoría del código actual)
**Fecha:** 12 de noviembre de 2026

Ninguna decisión está tomada. Todas son **propuestas** que esperan tu aprobación. La columna "Base" indica en qué se apoya cada una: **[V]** hecho verificado en fuente primaria, **[S]** fuente secundaria, **[H]** hipótesis que hay que medir, **[J]** juicio de diseño mío.

## 1. Resumen

| Id | Decisión propuesta | Base | ¿Necesita tu aprobación? |
|---|---|---|---|
| D-01 | JARVIS-NEXT es un proyecto propio en Python; OpenClaw se usa como referencia de diseño, sin reutilizar su código | [V] + [J] | **Sí** |
| D-02 | Monolito modular con un broker de ejecución en proceso aparte, y voz y visión como procesos propios | [V] + [J] | **Sí** |
| D-03 | Un solo LLM residente (`qwen3.5:4b`) con `num_ctx` explícito; todo lo demás en CPU | [V] + [H] | Sí, tras las mediciones |
| D-04 | El núcleo con pocas dependencias; voz y visión pueden usar otro intérprete de Python | [V] + [H] | Sí |
| D-05 | Comunicación por sockets Unix con JSON-RPC; nada de TCP en localhost | [S] + [J] | Sí |
| D-06 | Sin herramienta de shell; herramientas declaradas con manifiesto y motor de permisos que decide por argumentos y efecto | requisito tuyo + [V] | No (ya lo pediste); sí el detalle |
| D-07 | MCP como adaptador en el borde, no como bus interno | [V] + [J] | **Sí** |
| D-08 | Orquestador propio; sin framework de agentes por ahora | [V] + [J] | **Sí** |
| D-09 | Memoria en SQLite (FTS5 + vectores); escritura explícita por defecto | [V] + [J] | **Sí** |
| D-10 | Visión limitada a detección y seguimiento anónimo; sin identificar a terceros | requisito tuyo + [J] | **Sí** |
| D-11 | La voz es una señal, nunca una autorización; lo sensible se confirma en pantalla o con polkit | requisito tuyo + [S] | No (ya lo pediste); sí los umbrales |
| D-12 | Política de energía: en batería, descarga rápida del modelo y sin escucha continua | [V] + [H] | Sí |
| D-13 | Interfaz como módulo de Quickshell; Astryx descartado para la interfaz principal | [V] + [J] | **Sí** |
| D-14 | sherpa-onnx como base común de voz; motores de STT y TTS elegidos por medición | [V] + [H] | Sí, tras las pruebas |
| D-15 | RF-DETR en lugar de Ultralytics YOLO | [V] | Sí |
| D-16 | Contaminación de sesión: contenido no confiable en contexto obliga a confirmar toda acción con efectos | [V] + [J] | **Sí** |
| D-17 | Pipeline de voz propio antes que Pipecat | [V] + [J] | Sí |
| D-18 | La nube es opcional, desactivada por defecto y con consentimiento por tarea | requisito tuyo + [J] | Sí |

---

## 2. Detalle

### D-01 — Proyecto propio; OpenClaw como referencia

- **Propuesta:** tomar de OpenClaw ideas de diseño (política por capas con "deny gana", aprobación ligada a `argv`, memoria con procedencia, subagentes que anuncian, bloqueo tras tres errores idénticos, agente lector). No copiar ni portar código.
- **Justificación:** OpenClaw es TypeScript sobre Node 24 con más de 127.000 commits y un Gateway multi-canal [V]; su modelo de confianza es "un operador por Gateway" con sandbox desactivado y agente-a-agente activado por defecto [V], lo contrario de "denegar por defecto". Portarlo sería más trabajo que escribir lo necesario.
- **Descartado:** (a) instalar OpenClaw y personalizarlo: no es lo que quieres y heredaría sus valores por defecto y su superficie de ataque; (b) usar OpenClaw como motor oculto con una interfaz propia: dependencia enorme, versiones varias veces al mes; (c) portar módulos concretos: la licencia MIT lo permite conservando el aviso, pero ningún módulo es lo bastante independiente para compensar.
- **Legal:** las ideas no están sujetas a licencia. Si alguna vez se porta código de forma sustancial, hay que conservar el aviso MIT de "OpenClaw Foundation".
- **Duda:** si tu investigación `INVESTIGACION_ECOSISTEMA_JARVIS.md` propone reutilizar algo concreto, hay que revisarlo cuando pueda leerla.

### D-02 — Procesos

- **Propuesta:** `jarvisd` (núcleo), `jarvis-broker` (permisos y ejecución), workers efímeros, `jarvis-voice`, `jarvis-vision`.
- **Justificación:** cada separación responde a un motivo: privilegios (broker), mínimo acceso (workers), tiempo real y fallos (voz), garantía de cámara apagada (visión). El modelo de seguridad de niri [V] hace que cualquier proceso con acceso a Wayland tenga control total de la sesión, así que lo que procese contenido ajeno debe estar fuera.
- **Descartado:** (a) un solo proceso: más simple, pero un error en el análisis de la salida del modelo quedaría a una llamada de función de ejecutar algo; (b) microservicios con red y colas: complejidad sin beneficio en una máquina.
- **Alternativa más sencilla si prefieres empezar con menos:** broker dentro del núcleo como módulo, con los workers ya aislados, y separarlo en la Fase 9. Se pierde una barrera; se gana velocidad inicial. **Requiere tu elección.**

### D-03 — Estrategia de modelos

- **Propuesta:** `qwen3.5:4b` como único residente en GPU; `num_ctx` fijado al mayor valor que mantenga "100% GPU"; STT, TTS, VAD, hablante y embeddings en CPU.
- **Justificación:** Ollama usa 4k de contexto por defecto en este equipo [V]; cambiar de modelo cuesta segundos; `OLLAMA_NUM_PARALLEL` vale 1 [V].
- **Descartado:** dos LLM residentes; modelo de visión separado (el 4B ya ve [S]); 9B como principal (no cabe [S]).
- **Pendiente de medir:** tokens/s, VRAM por tamaño de contexto, tasa de tool calling correcto, y comparación con `gemma4:e4b`.

### D-04 — Python e intérpretes

- **Propuesta:** núcleo y broker con stdlib, `ollama` y `pydantic`; voz y visión con su propio entorno y, si hace falta, otro intérprete gestionado con `uv`.
- **Justificación:** el retraso de dependencias con 3.14 es real (CrewAI declara `<3.14` [V]); no he podido verificar ruedas de `onnxruntime`, `ctranslate2` o `torch`.
- **Duda:** la versión exacta de tu Python. No pude confirmar que exista 3.14.9.

### D-05 — Transporte

- **Propuesta:** sockets Unix con permisos `0600`, verificación de credenciales del par, JSON-RPC 2.0 por líneas y flujo de eventos.
- **Justificación:** el fallo más grave de OpenClaw (CVE-2026-25253 [S]) explotó un plano de control WebSocket alcanzable desde el navegador. Un socket Unix no es alcanzable desde una página web.
- **Descartado:** HTTP/WebSocket en localhost; D-Bus (viable, pero añade una dependencia y es menos cómodo de probar); gRPC (excesivo).
- **Duda:** confirmar que Quickshell consume cómodamente un socket Unix con este protocolo; depende también de lo que haga hoy `integracion/`.

### D-06 — Herramientas

- **Propuesta:** manifiesto por herramienta (esquema, efecto, riesgo, permisos, sandbox, límites, confirmación); motor de permisos central en el broker.
- **Justificación:** OpenClaw admite que su política filtra por nombre y no por efecto [V]; con un modelo pequeño hace falta decidir sobre los argumentos reales.
- **Descartado:** shell libre (lo prohibiste); "shell con lista de comandos permitidos" (los intérpretes y las opciones de cada comando lo convierten en shell libre en la práctica; OpenClaw necesita reglas especiales para `python -c` y heredocs [V]).
- **A decidir contigo:** la tabla inicial de qué nivel de riesgo exige qué confirmación.

### D-07 — MCP

- **Propuesta:** adaptador cliente opcional; servidores elegidos a mano, versión fijada, un worker aislado por servidor, herramientas denegadas hasta permitirlas una a una; instrucciones del servidor fuera del prompt.
- **Justificación:** la especificación ha tenido cinco revisiones y la última cambió el núcleo [V][S]; los esquemas consumen un contexto escaso; las descripciones son un vector de inyección.
- **Descartado:** MCP como bus interno de todas las herramientas (sobrecoste y dependencia de una especificación en movimiento); ignorar MCP por completo (se perdería acceso a integraciones ya hechas).
- **Posible más adelante:** exponer herramientas de JARVIS como servidor MCP.

### D-08 — Orquestación

- **Propuesta:** orquestador propio con perfiles declarativos, contexto aislado, presupuestos, profundidad 1.
- **Justificación:** inferencia serializada en una GPU [V]; el control fino debe pasar por el broker de todos modos.
- **Descartado:** CrewAI (`<3.14` [V]); Semantic Kernel (su README remite a Microsoft Agent Framework [V]); smolagents (ejecuta código generado por el modelo); Microsoft Agent Framework (pensado para empresa y Azure; sin ventaja aquí); LangGraph **por ahora**.
- **Condición para reconsiderar LangGraph:** cuando haga falta reanudar tareas largas tras un reinicio o definir flujos con ramas y esperas humanas.
- **Duda:** si un 4B sostiene tareas de más de 5–8 pasos. Se mide en la Fase 7.

### D-09 — Memoria

- **Propuesta:** SQLite como fuente de verdad; FTS5; vectores por fuerza bruta al principio; `sqlite-vec` solo si hace falta; escritura explícita por defecto y extracción automática como opción que propone.
- **Justificación:** es el patrón que OpenClaw usa en producción [V]; `sqlite-vec` sigue en pre-v1 y sin commits desde mayo [V].
- **Descartado:** PostgreSQL/pgvector y Qdrant (un servicio más para un solo usuario); Graphiti (base de grafos y muchas llamadas al LLM por escritura); Mem0 y Letta (capas completas que duplican lo que el núcleo ya hace); Markdown como fuente de verdad (cómodo de leer, peor para vigencias, procedencia y borrado verificable; se ofrece como exportación).
- **Requiere tu aprobación:** (a) ¿extracción automática activada o no?; (b) plazo de retención de transcripciones literales; (c) qué categorías consideras sensibles.

### D-10 — Alcance de visión

- **Propuesta:** detección y seguimiento anónimo; preguntas al VLM bajo demanda; sin reconocimiento ni identificación de terceros; reconocimiento del propietario aplazado.
- **Requiere tu aprobación** porque limita la visión que describiste ("que pueda verme"). Con esta propuesta JARVIS sabe que hay alguien y, por contexto, asume que eres tú; no lo comprueba por la cara.

### D-11 — Voz e identidad

- **Propuesta:** cuatro niveles (contenido, hablante probable, verificación, autorización); la autorización de acciones de riesgo alto o crítico es siempre externa a la voz.
- **Justificación:** verificadores vulnerables a falsificación [S]; antifalsificación libre sin mantenimiento (AASIST parado desde 2022 [V]).
- **A decidir contigo:** umbral de aceptación (equilibrio entre rechazarte a ti y aceptar a otro), y si quieres conservar las grabaciones del alta.

### D-12 — Energía

- **Propuesta:** con corriente, modelo residente; en batería, descarga tras pocos minutos y solo pulsar-para-hablar.
- **Justificación:** tu escritorio está configurado para no despertar la NVIDIA [V, tu repositorio público]; un modelo cargado la mantiene activa.
- **Pendiente de medir:** consumo real y tiempo de recarga del modelo.

### D-13 — Interfaz

- **Propuesta:** módulo Quickshell + CLI. Astryx, descartado como interfaz principal.
- **Justificación:** Astryx es una biblioteca de componentes React 19 en beta (`0.7.14`), sin soporte de escritorio declarado y con su paquete nativo en estado experimental [V]; tu escritorio ya es Quickshell con temas de `matugen` [V]. Una interfaz web añadiría un WebView, una cadena de herramientas Node y un segundo sistema de temas, y no podría integrarse como capa del escritorio.
- **Descartado:** Tauri/Electron con React; GTK/Qt independiente.
- **Dónde encajaría Astryx:** un panel web de administración, si algún día lo quieres.
- **Duda:** lo que proponga tu `INVESTIGACION_ASTRYX_JARVIS.md`, que no he leído.

### D-14 — Base de voz

- **Propuesta:** sherpa-onnx (Apache-2.0, `v2.0.1`, activo [V]) como runtime común; Silero VAD; openWakeWord; STT y TTS elegidos tras medir.
- **Descartado:** SpeechBrain en ejecución (arrastra PyTorch; útil para investigar, no para el proceso residente); TEN VAD (licencia con cláusulas de no competencia [V]); Kyutai (sin español [V]); TTS de Ollama (solo inglés [V]).
- **Riesgo aceptado:** openWakeWord sin commits desde diciembre de 2025 y Kokoro desde agosto de 2025 [V]; Piper busca mantenedores [V]. Por eso todo va detrás de interfaces.

### D-15 — Detector

- **Propuesta:** RF-DETR Nano (Apache-2.0 [V]).
- **Descartado:** Ultralytics YOLO, por AGPL-3.0 [V] si el proyecto llega a publicarse; YOLOX, por inactividad [V].
- **Si el proyecto va a ser siempre privado,** Ultralytics es una opción válida y con más documentación. **Tu elección.**

### D-16 — Contaminación de sesión

- **Propuesta:** en cuanto entra contenido no confiable al contexto, toda herramienta con efecto distinto de lectura exige confirmación.
- **Justificación:** es la única defensa contra prompt injection que no depende del modelo. La documentación de OpenClaw reconoce más del 80% de éxito de atacantes adaptativos contra defensas actuales y desaconseja dar herramientas a modelos pequeños con entradas no confiables [V].
- **Coste:** más confirmaciones tras leer una web o un documento. Se mitiga abriendo una conversación limpia para actuar.
- **Requiere tu aprobación** porque afecta a la comodidad de uso diario.

### D-17 — Pipeline de voz

- **Propuesta:** pipeline propio sobre `asyncio`, con los conceptos de Pipecat.
- **Justificación:** el caso local (micrófono → altavoces) es acotado; Pipecat (BSD-2, Python ≥3.11 [V]) trae transporte WebRTC, telefonía y decenas de integraciones que no se usarían.
- **Condición para pasar a Pipecat:** si el pipeline propio supera unas mil líneas o empiezan a aparecer fallos de sincronización difíciles.
- **Alternativa legítima:** empezar directamente con Pipecat para llegar antes a una demo. **Tu elección.**

### D-18 — Nube

- **Propuesta:** ningún dato sale de la máquina por defecto. Un proveedor en la nube se puede configurar como modelo opcional, usado solo cuando lo pidas para una tarea concreta, con tope de gasto y excluyendo la memoria marcada como sensible.
- **Sin verificar:** precios de cualquier proveedor.

---

## 3. Dudas pendientes

| # | Duda | Cómo se resuelve |
|---|---|---|
| 1 | Estado real del código actual, sus contratos y sus 65 pruebas | Auditoría, cuando haya acceso al repositorio |
| 2 | Contenido y conclusiones de tus dos investigaciones | Leerlas y contrastarlas con la mía |
| 3 | Formato de la memoria JSON actual | Auditoría |
| 4 | Cómo se comunican hoy Quickshell y `jarvis.py` | Auditoría de `integracion/` |
| 5 | Fiabilidad de tool calling de `qwen3.5:4b` | Batería de evaluación en la Fase 0 |
| 6 | Mayor `num_ctx` viable en 6 GB | Medición |
| 7 | Mejor STT y TTS para tu voz en español | Pruebas comparativas |
| 8 | Calidad del micrófono y eco con los altavoces del portátil | Prueba con y sin auriculares |
| 9 | Ruedas disponibles para tu Python | Comprobación en tu equipo |
| 10 | Si la RAM del portátil es ampliable | Comprobación física o manual del modelo |
| 11 | Idioma único (español) o también inglés | Tu respuesta; afecta a STT, TTS y palabra de inicio |
| 12 | ¿JARVIS-NEXT será público? | Tu respuesta; afecta a las licencias GPL/AGPL (Piper, Ultralytics, ydotool) |
| 13 | Si Astryx incluye un servidor MCP | Documentación oficial, no accesible desde aquí |
| 14 | Cifras exactas de los incidentes de seguridad de OpenClaw | Avisos de GitHub |

## 4. Decisiones que necesitan tu aprobación explícita antes de empezar

1. **D-01:** proyecto propio en Python, OpenClaw solo como referencia.
2. **D-02:** broker en proceso aparte desde el principio, o integrado al inicio y separado después.
3. **D-07:** MCP solo como adaptador opcional.
4. **D-08:** orquestador propio, sin framework.
5. **D-09:** SQLite; y si la extracción automática de recuerdos empieza activada o no.
6. **D-10:** visión sin reconocimiento ni identificación de personas en la primera versión.
7. **D-13:** interfaz en Quickshell; Astryx descartado.
8. **D-16:** confirmación obligatoria tras leer contenido no confiable.
9. **Orden de fases:** escritorio e interfaz antes que visión.
10. **Preguntas 11 y 12** de la tabla de dudas: idiomas y publicación.
