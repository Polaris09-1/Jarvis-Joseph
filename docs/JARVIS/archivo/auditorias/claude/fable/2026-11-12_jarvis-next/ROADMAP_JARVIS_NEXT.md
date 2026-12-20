# HOJA DE RUTA DE JARVIS-NEXT

**Versión:** 0.1 — **BORRADOR PRELIMINAR** (sin auditoría del código actual)
**Fecha:** 12 de noviembre de 2026

> Las estimaciones son **hipótesis mías**, no mediciones: suponen una persona trabajando a tiempo parcial (10–15 h/semana) con ayuda de un asistente de código. Sirven para comparar fases entre sí, no como compromiso de fechas. Se revisarán tras la auditoría, cuando sepa cuánto código actual es reaprovechable.

## 1. Orden de las fases y por qué cambia respecto a tu ejemplo

| Tu ejemplo | Propuesta | Motivo del cambio |
|---|---|---|
| 0 Diseño | **0 Diseño, mediciones y seguridad** | Añade mediciones reales en la RTX 4050: varias decisiones dependen de ellas |
| 1 Núcleo | **1 Núcleo conversacional** (incluye migración de la memoria JSON a SQLite) | La memoria existente no debe quedarse atrás ni un día |
| 2 Herramientas y permisos | **2 Herramientas, permisos y confirmación** | Igual. Todo lo posterior depende del broker |
| 3 Voz | **3 Voz** | Igual: es tu prioridad |
| 4 Memoria | **4 Memoria a largo plazo** | Igual |
| 5 Visión | **5 Escritorio e interfaz** | Adelantada: es barata, muy útil a diario y da el canal de confirmación definitivo |
| 6 Automatización | **6 Visión** | Atrasada: es la más cara en VRAM y la de mayor riesgo de privacidad |
| 7 Agentes | **7 Agentes y orquestación** | Igual |
| 8 Interfaz e integraciones | **8 Integraciones externas** (web, MCP) | La interfaz se movió a la 5 |
| 9 Pruebas y endurecimiento | **9 Endurecimiento y optimización** | Las pruebas no son una fase: cada fase trae las suyas. Aquí va la revisión global |

```mermaid
flowchart LR
    F0[0 Diseño y mediciones] --> F1[1 Núcleo]
    F1 --> F2[2 Herramientas y permisos]
    F2 --> F3[3 Voz]
    F2 --> F4[4 Memoria]
    F2 --> F5[5 Escritorio e interfaz]
    F3 --> F6[6 Visión]
    F5 --> F6
    F4 --> F7[7 Agentes]
    F5 --> F7
    F7 --> F8[8 Integraciones]
    F8 --> F9[9 Endurecimiento]
```

Las fases 3, 4 y 5 no dependen entre sí y pueden reordenarse según lo que más te apetezca tener antes.

---

## 2. Fases

### Fase 0 — Diseño, mediciones y seguridad

| | |
|---|---|
| **Objetivos** | Cerrar las decisiones abiertas con datos; fijar el modelo de amenazas; terminar la auditoría del código actual |
| **Componentes** | Documentos de arquitectura, protocolo v0, política de permisos v0, banco de pruebas de modelos |
| **Dependencias** | Acceso al repositorio `Jarvis-Joseph`; tu aprobación de las decisiones |
| **Tareas** | (1) Auditoría de `jarvis.py`, `tools/`, `tests/`, `integracion/` y de las dos investigaciones. (2) Medir en tu equipo: VRAM y tokens/s de `qwen3.5:4b` con `num_ctx` 4k/8k/16k; primer token; `qwen3.5:9b` con descarga parcial. (3) Batería inicial de tool calling (30–50 casos) y de prompt injection (20–30 casos). (4) Prueba de STT en español con tu voz: tres motores. (5) Prueba de escucha de TTS. (6) Comprobar ruedas de dependencias para tu versión de Python. (7) Escribir el esquema del protocolo y el formato de manifiesto de herramienta. |
| **Riesgos** | Que el 4B no alcance una tasa aceptable de tool calling → replantear modelo antes de construir encima |
| **Pruebas** | Los propios scripts de medición quedan en el repositorio como banco reproducible |
| **Criterios de aceptación** | Tabla de mediciones rellenada; cada decisión abierta marcada como aprobada, rechazada o aplazada; auditoría entregada; modelo de amenazas revisado contigo |
| **Antes de avanzar** | Decisión sobre modelo principal y `num_ctx`; decisión sobre separación en procesos |
| **Estimación** | 1–2 semanas |

### Fase 1 — Núcleo conversacional

| | |
|---|---|
| **Objetivos** | Un `jarvisd` que conversa por texto con streaming, cancelación y contexto presupuestado, usable desde CLI |
| **Componentes** | `core`, `context`, `inference`, `api`, `protocol`, `cli`, almacén SQLite mínimo, `persona` básica |
| **Dependencias** | Fase 0 |
| **Tareas** | Máquina de estados del turno; cliente Ollama con `num_ctx` fijo, tiempos de espera y reintentos; constructor de contexto con presupuesto por sección; resumen de historial; servidor de socket Unix con JSON-RPC y eventos; CLI; importador de la memoria JSON actual; unidad systemd; trazas básicas |
| **Riesgos** | Reescribir de más. La auditoría dirá qué se porta del bucle actual |
| **Pruebas** | Unitarias de contexto y presupuesto; integración con modelo simulado; contrato del protocolo; portar las pruebas actuales de `jarvis.py` que sigan teniendo sentido |
| **Criterios de aceptación** | Conversación en streaming desde CLI; cancelar a mitad de respuesta deja el estado limpio; Ollama caído produce un error claro y recuperación al volver; el contexto nunca supera `num_ctx` (prueba automática); memoria JSON importada sin pérdidas, con informe; paridad funcional con el JARVIS actual en conversación |
| **Antes de avanzar** | Protocolo v1 congelado; CLI utilizable a diario |
| **Estimación** | 2–3 semanas |

### Fase 2 — Herramientas, permisos y confirmación

| | |
|---|---|
| **Objetivos** | El broker como única vía de ejecución; primeras herramientas reales; auditoría |
| **Componentes** | `broker`, `tools/files`, `tools/system` (solo lectura), `sandbox`, confirmación por CLI |
| **Dependencias** | Fase 1 |
| **Tareas** | Formato de manifiesto; registro; motor de permisos con decisión por argumentos y efecto; contaminación de sesión; confirmación con caducidad ligada a argumentos; registro de auditoría encadenado; lanzador de workers con `bubblewrap`/systemd y límites; herramientas de ficheros con las garantías actuales, reforzadas; herramientas de información del sistema; `jarvis policy explain`; detector de bucles |
| **Riesgos** | Sandbox demasiado estricto que rompe herramientas legítimas; fatiga de confirmación |
| **Pruebas** | Portar las pruebas de `files.py` y `router.py`; fuzzing de rutas y argumentos; carreras con enlaces simbólicos; intentos de escape del sandbox; batería de inyección contra el sistema completo; todo contra un `$HOME` falso |
| **Criterios de aceptación** | Ninguna herramienta se ejecuta sin entrada en la auditoría; herramienta no registrada o argumento inválido → denegado (prueba automática); con la sesión contaminada, ninguna acción con efectos se ejecuta sin confirmación (prueba automática sobre toda la batería de inyección); un worker de ficheros no puede leer fuera de sus raíces aunque la validación de rutas tuviera un fallo (prueba de la segunda barrera); matar el núcleo durante una ejecución no deja procesos huérfanos |
| **Antes de avanzar** | Revisión contigo del modelo de permisos funcionando; cero fallos abiertos de severidad alta |
| **Estimación** | 3–4 semanas |

### Fase 3 — Voz

| | |
|---|---|
| **Objetivos** | Conversación hablada natural en español, con interrupción, en modo pulsar-para-hablar y con palabra de inicio |
| **Componentes** | `jarvis-voice`: captura, cancelación de eco, VAD, palabra de inicio, STT, TTS, renderizador de voz, embedding de hablante |
| **Dependencias** | Fase 1 (núcleo) y Fase 2 (para que una orden hablada pueda usar herramientas) |
| **Tareas** | Por incrementos: (a) pulsar para hablar + STT + TTS frase a frase; (b) interrupción; (c) cancelación de eco con altavoces; (d) palabra de inicio; (e) alta y verificación de hablante como señal; (f) gestión de dispositivos y reconexión; (g) política en batería |
| **Riesgos** | Eco con los altavoces del portátil; falsos positivos de la palabra de inicio; dependencias sin rueda para tu Python; latencia percibida |
| **Pruebas** | Audios grabados como casos de regresión (tu voz, ruido, otra voz, el propio TTS); medición de latencia por etapa; tasa de falsos positivos de palabra de inicio en una hora de audio ambiente; curva de aceptación/rechazo del verificador con tus grabaciones y voces ajenas |
| **Criterios de aceptación** | Objetivos provisionales, a confirmar con las mediciones de la Fase 0: primera frase hablada en menos de ~1,5 s tras terminar de hablar en turnos sin herramientas; la interrupción corta el audio en menos de ~300 ms; el TTS propio no activa a JARVIS; micrófono apagado significa que no hay captura (verificable); verificación de hablante con tasa de falsa aceptación medida y documentada; una acción de riesgo alto pedida por voz acaba siempre en confirmación en pantalla |
| **Antes de avanzar** | Uso diario cómodo durante una semana sin fallos graves |
| **Estimación** | 3–5 semanas |

### Fase 4 — Memoria a largo plazo

| | |
|---|---|
| **Objetivos** | Recordar preferencias, hechos, proyectos y conversaciones, con control total del usuario |
| **Componentes** | `memory` completo: esquema, FTS5, vectores, búsqueda híbrida, políticas, comandos de inspección |
| **Dependencias** | Fase 2 (la escritura en memoria es una herramienta) |
| **Tareas** | Esquema y migraciones; "recuerda"/"olvida"; perfil siempre en contexto; resúmenes de sesión; embeddings en CPU; búsqueda híbrida; sustitución con vigencia; procedencia; retención; exportación; (opcional) propuesta automática de recuerdos |
| **Riesgos** | Recuerdos erróneos o duplicados que degradan las respuestas; coste de embeddings en CPU |
| **Pruebas** | Conjunto de preguntas sobre recuerdos conocidos (acierto de recuperación); pruebas de borrado real (el dato no aparece en ninguna tabla, índice ni exportación); intento de envenenamiento desde contenido externo |
| **Criterios de aceptación** | "Recuerda X" persiste entre reinicios y se recupera; cambiar un dato no deja el anterior activo; "olvida X" lo elimina de forma verificable; lo externo nunca entra al perfil; `jarvis memoria exportar` produce todo lo que JARVIS sabe |
| **Antes de avanzar** | Tú revisas la exportación y te parece correcta y completa |
| **Estimación** | 2–3 semanas |

### Fase 5 — Escritorio e interfaz

| | |
|---|---|
| **Objetivos** | JARVIS integrado en tu escritorio: panel, indicador, confirmaciones gráficas; control de ventanas y aplicaciones |
| **Componentes** | `ui/quickshell/jarvis`, `tools/desktop` |
| **Dependencias** | Fase 2 |
| **Tareas** | Cliente QML del protocolo; panel de conversación; indicador de estados; diálogo de confirmación con foco exclusivo; integración con tu agente polkit para riesgo crítico; herramientas de niri (listar y enfocar ventanas, mover entre espacios, subconjunto tipado de acciones); abrir aplicaciones por identificador `.desktop`; modos según ventana enfocada y "No molestar" |
| **Riesgos** | Que el diálogo de confirmación pueda ser suplantado o respondido por entrada sintética; acoplar lógica al QML |
| **Pruebas** | Contrato del protocolo en QML; herramientas de escritorio contra un compositor simulado; prueba de que el núcleo no puede autoaprobarse |
| **Criterios de aceptación** | Todo lo que hace la CLI se puede hacer desde el panel; la interfaz se puede cerrar y reabrir sin afectar a una conversación en curso; `spawn` arbitrario es imposible a través de las herramientas (prueba automática); la confirmación muestra exactamente lo que se ejecuta |
| **Antes de avanzar** | La interfaz no contiene ninguna regla de negocio (revisión) |
| **Estimación** | 3–4 semanas |

### Fase 6 — Visión

| | |
|---|---|
| **Objetivos** | Entender la pantalla bajo demanda; ver por la cámara cuando se habilite |
| **Componentes** | `jarvis-vision`: captura de pantalla, OCR, VLM, cámara, detector |
| **Dependencias** | Fases 2 y 5 (indicador y confirmaciones); Fase 3 si se quiere preguntar por voz |
| **Tareas** | Primero pantalla: estado de niri → captura → OCR → VLM. Después cámara: activación explícita, movimiento, detector, preguntas al VLM. Respeto de ventanas excluidas de captura |
| **Riesgos** | VRAM compartida con el LLM; privacidad de terceros; inyección a través de texto en pantalla |
| **Pruebas** | Imágenes fijas como casos; medición de VRAM con detector + LLM; caso de inyección mediante una imagen con instrucciones |
| **Criterios de aceptación** | Con la visión desactivada el proceso no existe y la cámara no se abre (verificable); indicador siempre visible mientras captura; ningún fotograma en disco salvo petición; el texto de OCR contamina la sesión; no existe ninguna función de identificación de terceros |
| **Antes de avanzar** | Decisión explícita tuya sobre si se sigue con seguimiento y reconocimiento del propietario |
| **Estimación** | 3–4 semanas |

### Fase 7 — Agentes y orquestación

| | |
|---|---|
| **Objetivos** | Delegar tareas de varios pasos con presupuestos, trazas y cancelación |
| **Componentes** | `orchestrator`, perfiles en `config/agentes/` |
| **Dependencias** | Fases 2 y 4 |
| **Tareas** | Formato de perfil; ejecución con contexto aislado; presupuestos; patrón lector/actor; perfiles de investigación, documentos y sistema; visor de trazas |
| **Riesgos** | Que el modelo de 4B no sostenga tareas largas; coste en tiempo al ser todo secuencial |
| **Pruebas** | Tareas de referencia con resultado conocido; pruebas de bucle infinito provocado; cancelación a mitad; subagente que intenta usar una herramienta fuera de su perfil |
| **Criterios de aceptación** | Ningún subagente ejecuta algo que su perfil no permite (prueba automática); toda tarea termina o se corta por presupuesto, con motivo; la traza permite reconstruir cada paso; cancelar detiene todo en segundos |
| **Antes de avanzar** | Tasa de éxito medida en las tareas de referencia y aceptada por ti |
| **Estimación** | 3–4 semanas |

### Fase 8 — Integraciones externas

| | |
|---|---|
| **Objetivos** | Investigación web, análisis de documentos, primeros servicios externos, adaptador MCP |
| **Componentes** | `tools/web`, analizadores de documentos en sandbox, `mcp_adapter`, gestión de secretos |
| **Dependencias** | Fase 7 (patrón lector) |
| **Tareas** | Búsqueda y lectura web como herramientas de solo lectura en worker sin acceso local; extracción de texto de PDF y ofimática en sandbox; adaptador MCP con servidores elegidos; primer servicio externo que tú elijas |
| **Riesgos** | Es la fase que abre la puerta al contenido hostil; exfiltración; cadena de suministro |
| **Pruebas** | Páginas y documentos trampa con inyección; intento de exfiltración por parámetros de URL; servidor MCP malicioso simulado |
| **Criterios de aceptación** | Con contenido hostil en contexto, cero acciones con efectos sin confirmación en toda la batería; los secretos no aparecen en prompts, trazas ni registros (búsqueda automática); cada servidor MCP tiene versión fijada y permisos explícitos |
| **Antes de avanzar** | Revisión de seguridad específica de esta fase |
| **Estimación** | 3–4 semanas |

### Fase 9 — Endurecimiento y optimización

| | |
|---|---|
| **Objetivos** | Revisión global de seguridad, rendimiento y fiabilidad |
| **Tareas** | Revisión del modelo de amenazas contra lo construido; prueba de intrusión propia; ajuste de políticas según la tasa real de confirmaciones; optimización de latencia y memoria; copias de seguridad y restauración; documentación de operación |
| **Criterios de aceptación** | Sin hallazgos de severidad alta abiertos; restauración desde copia probada; una semana de uso sin reinicios manuales |
| **Estimación** | 2–3 semanas, y después continuo |

**Total estimado [H]:** entre 25 y 36 semanas a tiempo parcial para todas las fases. Con las fases 0–3 (unas 9–14 semanas) ya hay un JARVIS hablado, con herramientas seguras, superior al actual.

---

## 3. Priorización

| Categoría | Funciones |
|---|---|
| **Imprescindibles** | Núcleo con streaming y cancelación · `num_ctx` controlado · broker con permisos, confirmación y auditoría · herramientas de ficheros con las garantías actuales · migración de la memoria JSON · voz con pulsar-para-hablar, STT y TTS en español · CLI · baterías de pruebas de seguridad y de evaluación del modelo |
| **Importantes** | Interrupción por voz y cancelación de eco · palabra de inicio · memoria a largo plazo con búsqueda híbrida · módulo Quickshell · control de ventanas y aplicaciones · información del sistema · comprensión de pantalla bajo demanda · verificación de hablante como señal |
| **Experimentales** | Cámara con detección y seguimiento · propuesta automática de recuerdos · subagentes de investigación y documentos · adaptador MCP · automatización de interfaces gráficas con teclado sintético · modelo 9B bajo demanda · proactividad |
| **Futuras** | Reconocimiento del propietario por cámara · agente de programación · panel web de administración · LLM en la nube opcional · varios dispositivos · conversación dúplex cuando exista en español · antifalsificación de voz |

---

## 4. Costes

| Concepto | Tipo | Estimación | Nota |
|---|---|---|---|
| Hardware actual | Obligatorio | 0 € | Ya lo tienes |
| Software | Obligatorio | 0 € | Todo lo recomendado es software libre |
| Electricidad | Obligatorio | Marginal | GPU despierta más tiempo; en batería, menos autonomía |
| Disco | Obligatorio | 10–25 GB | Modelos, voces e índices [H] |
| Tu tiempo | Obligatorio | 25–36 semanas a tiempo parcial | Es el coste real del proyecto [H] |
| Ampliación a 32 GB de RAM | Opcional, recomendada | Sin precio verificado; la memoria DDR5 ha estado muy volátil | Comprobar antes que tu modelo tiene ranura libre o módulos sustituibles |
| Micrófono USB con cancelación de eco, o auriculares | Opcional | Del orden de 30–120 € [H, sin verificar] | Solo si el micrófono del portátil da mal resultado |
| Cámara USB | Opcional | Del orden de 30–80 € [H, sin verificar] | Solo si la integrada no basta |
| LLM en la nube | Opcional | Variable por uso; **no he verificado precios** | Solo con consentimiento por tarea y tope de gasto |
| Búsqueda web | Opcional | 0 € con una instancia propia de SearXNG | Las API comerciales tienen coste; sin verificar |
| Mantenimiento | Continuo | Unas horas al mes [H] | Actualizar Ollama, modelos y dependencias fijadas; repasar la auditoría |

No hay ningún coste obligatorio en servicios ni suscripciones.

---

## 5. Riesgos del proyecto

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| El modelo de 4B no es fiable llamando herramientas | Media | Alto | Medirlo en la Fase 0; pocas herramientas por perfil; salidas estructuradas; alternativa de modelo |
| VRAM insuficiente al sumar visión | Media | Medio | Todo lo auxiliar en CPU; visión bajo demanda |
| RAM de 16 GB escasa | Media | Medio | Presupuesto por proceso; ampliación opcional |
| Dependencias sin soporte para tu Python | Media | Medio | Intérprete propio para voz y visión |
| Alcance excesivo | Alta | Alto | Fases con criterios de aceptación; no empezar una sin cerrar la anterior |
| Componentes de voz poco mantenidos (openWakeWord, Kokoro, Piper) | Media | Bajo | Interfaces intercambiables; sherpa-onnx como base común |
| Fatiga de confirmación | Media | Alto | Medir y ajustar políticas; confirmaciones claras y escasas |
| Esta hoja de ruta se hizo sin ver el código | Cierta | Medio | Revisarla al terminar la auditoría |
