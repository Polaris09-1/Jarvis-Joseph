# Comparación arquitectónica y funcional: Fly Lab frente a JARVIS

**Fecha:** 15 de noviembre de 2026
**Base de Fly Lab:** commit `631ada7` (ver `AUDITORÍA_FLY_LAB.md`).
**Base de JARVIS:** `ESTADO_GLOBAL_JARVIS_2026-11-13.md` (rama `improvement/full-audit`, commit `b848323`). No tengo acceso al repositorio privado de JARVIS en esta sesión: todo lo que digo de JARVIS sale de ese informe y de los dos informes de investigación del proyecto.
**Etiquetas:** las de la auditoría ([C] código de Fly Lab, [A] autor, [I] interpretación, [R] recomendación), más **[J-V]** (verificado en JARVIS según el estado global) y **[J-P]** (propuesta de JARVIS aún no implementada).

> **Advertencia de independencia.** Igual que el estado global, este análisis lo escribe Claude, que también es quien desarrolla JARVIS. Antes de convertir cualquier recomendación en tarea, conviene que la revise otra IA del reparto (ChatGPT o DeepSeek) o tú.

---

## 1. Punto de partida: qué tiene JARVIS hoy

| Pieza de JARVIS | Estado | Fuente |
|---|---|---|
| "El modelo propone, el núcleo dispone"; el modelo no tiene shell | [J-V] | Estado global §1, decisión 1 |
| `SecurityEngine`: riesgo R0–R4, `Principal`, política, autorizaciones de un solo uso, manifiestos, auditoría encadenada | [J-V] | §2.1, §6 |
| Único camino de ejecución: `tool.execute` solo dentro de `SecurityEngine.run` | [J-V] | §5 |
| `auto_allow_max_risk ≤ R1`; R3 exige escribir `confirmo`; R4 se deniega | [J-V] | §5 |
| Subagentes que solo pueden **reducir** permisos (`Principal.derive`) | [J-V] | §5 |
| Orquestador con presupuestos, quita duplicados, se detiene tras tres fallos iguales, sin anidar | [J-V] | §7 |
| Memoria: lista de textos en JSON que **el modelo no puede escribir** | [J-V] | §2.1, §7 |
| Todo en un proceso; trabajadores aislados previstos | [J-V] / [J-P] | §2.1–2.2 |
| Procedencia por turno (`Origin`), categorías `EXTERNAL` y `SENSORY` | [J-P] | E6, E7 |
| Batería de evaluación con Qwen real | [J-P] | E2 |
| Memoria v1 en SQLite con `origin` y `consent` | [J-P] | E8 |
| Qwen 3.5 4B, contexto de 4096 tokens, una GPU de 6 GB | [J-V] config / sin medir | §2.1, §3 |

**Lo que JARVIS no tiene hoy:** ningún mecanismo que aprenda de la experiencia, ningún evaluador de resultados de turnos y ningún supervisor de procesos más allá del límite de rondas y del orquestador.

---

## 2. Comparación de arquitecturas

| Dimensión | Fly Lab | JARVIS | Lectura [I] |
|---|---|---|---|
| Propósito | Instrumento artístico | Asistente personal con efectos reales en el sistema | Riesgos de otro orden: Fly Lab puede como mucho tocar una nota fea; JARVIS puede borrar archivos. |
| Núcleo que decide | Reglas + circuito fijo + lector softmax | LLM (Qwen) que propone + `SecurityEngine` determinista que dispone | En ambos, **lo que decide la seguridad no aprende**. |
| Espacio de acciones | Cerrado y congelado (10 gestos, 14 acciones de usuario) | Cerrado (10 herramientas registradas con esquema Pydantic) | Coinciden. Fly Lab lo lleva más lejos: las acciones son **datos inmutables**. |
| Aprendizaje | 70 pesos, REINFORCE, solo en un modo | Ninguno | Fly Lab demuestra cómo **contener** un aprendizaje, no cuál usar. |
| Aleatoriedad en la ejecución | Sí: el gesto se **muestrea** | No (el modelo es estocástico, pero la autorización es determinista) | Fly Lab puede permitírselo; JARVIS no, en nada que tenga efectos. |
| Abstención | Sin actividad motora, sin decisión | No existe como concepto explícito | Idea útil (P2). |
| Persistencia del aprendizaje | Checkpoint versionado, validado, atómico, ≤ 100 KB, `0600` | Memoria JSON con escritura atómica, bloqueo, checksum y cuarentena [J-V] | JARVIS ya está **por encima** en robustez. Fly Lab añade el formato de validar todo y luego mutar al importar. |
| Supervisión | Perro guardián por latido, pánico prioritario, trabajo acotado por llamada, `fail()` → estado seguro | Límite de 3 rondas, presupuestos del orquestador, Ctrl+C [J-V] | Fly Lab tiene un patrón de supervisión más completo (P6). |
| Procesos | Núcleo + un proceso hijo con líneas JSON | Un proceso; trabajadores con socket Unix previstos [J-P] | `midi-output.js` es una referencia concreta y probada para E11. |
| Servidor local | 127.0.0.1, Host/Origin, token por arranque, CSP; **lectura del estado sin token** | Sin servidor; G0 propuesto en el informe de Astryx [J-P] | Confirma el diseño de G0 y añade una lección: **autenticar también las lecturas**. |
| Evaluación | Semillas reservadas, aleatoriedad emparejada, componentes guardados | E2 pendiente [J-P] | El protocolo de Fly Lab es una buena plantilla para E2 (P4). |
| Documentación honesta | Medido / modelado / inventado | [H]/[O]/[R]/[NC], [V]/[D]/[P]/[ND] | Misma filosofía. |

---

## 3. Evaluación de los ocho componentes pedidos

Para cada uno: qué hay en Fly Lab, qué necesita JARVIS, veredicto y justificación. El diseño detallado está en `PROPUESTAS_ALGORÍTMICAS_JARVIS.md`.

### 3.1 Motor central de toma de decisiones

- **Fly Lab:** [C] no tiene un "motor central". Encadena reglas (`world.js`), un circuito fijo (`locomotor.js`) y, solo en Dark lab, un lector softmax. La decisión de adónde ir es geométrica (`atan2`).
- **JARVIS:** ya tiene uno, y bien planteado: Qwen propone llamadas tipadas y `SecurityEngine` decide (R0–R4, política, confirmación). [J-V]
- **Veredicto: NO construir un motor nuevo inspirado en Fly Lab.**
- **Justificación [I]:** sustituir o complementar el LLM con algo "bioinspirado" no aporta capacidad y añade opacidad. Dos ideas sí se trasladan sin crear un motor:
  1. **Catálogo cerrado de opciones como datos inmutables** (P1), que extiende lo que JARVIS ya hace con las herramientas.
  2. **Abstención explícita**: sin señal suficiente, no actuar (P2).

### 3.2 Sistema de aprendizaje basado en retroalimentación

- **Fly Lab:** [C] REINFORCE sobre 70 pesos, con recompensa automática de frase y botones de más o menos.
- **JARVIS:** no tiene. Es el componente con más riesgo de los ocho.
- **Veredicto: INVESTIGAR, acotado a preferencias de presentación. Implementar después de E8–E10.**
- **Justificación [I]:**
  - El *dónde* de Fly Lab es correcto: el aprendizaje va **después** del núcleo, en un lector, y solo elige entre opciones escritas a mano.
  - El *cómo* no sirve para JARVIS. REINFORCE necesita cientos de actualizaciones (896 en la referencia [A]) y una recompensa automática constante. JARVIS tendrá pocos 👍/👎 de una sola persona. Con datos tan escasos funciona mejor un **conteo bayesiano por contexto** (Beta-Bernoulli), que es interpretable y se puede inspeccionar y borrar línea a línea (P5).
  - **Qué puede aprender:** verbosidad, formato, si conviene ofrecer un resumen al final, el orden en que se proponen alternativas *ya autorizadas*.
  - **Qué no puede aprender nunca:** permisos, nivel de riesgo, si pedir confirmación, el texto de las confirmaciones, la elección de herramientas con efectos.

### 3.3 Mecanismo de evaluación de resultados

- **Fly Lab:** [C] `scoreDarkPhrase` es determinista, se descompone en 7 componentes interpretables, se protege contra soluciones degeneradas (silencio, repetición) y guarda los componentes, no solo la media.
- **JARVIS:** no existe. E2 lo necesita.
- **Veredicto: ADAPTAR. Prioridad alta.**
- **Justificación [I]:** un evaluador determinista de turnos sirve **antes** de que exista cualquier aprendizaje. Alimenta la batería E2, el monitor de anomalías (P7) y, más adelante, el selector de preferencias (P5). Debe medir hechos del registro de auditoría (errores, confirmaciones denegadas, rondas usadas, llamadas repetidas, latencia) y **nunca usar un LLM como juez**, siguiendo la misma lección del informe del ecosistema sobre el revisor LLM de OpenClaw (P3).

### 3.4 Sistema de adaptación de comportamiento

- **Fly Lab:** [C] la adaptación es el mismo lector; la "energía" (calm/lively/wild) es un control manual.
- **JARVIS:** la personalidad irá en `SOUL.md` (Grok, solo texto) [J-P].
- **Veredicto: FUSIONAR con 3.2; no un sistema aparte.**
- **Justificación [I]:** adaptar sin aprendizaje ya lo cubren la configuración y `SOUL.md`. Adaptar con aprendizaje es P5. Tener dos sistemas que tocan el estilo produciría conflictos. Fly Lab aporta tres propiedades que la adaptación debe tener: **acotada** (pesos limitados a ±8), **congelable** (el interruptor de aprendizaje) y **reversible** (el punto de control).

### 3.5 Sistema de priorización de tareas

- **Fly Lab:** [C] no prioriza tareas. Lo más parecido es el **hambre** de `world.js`: una urgencia que crece con el tiempo y baja al ser atendida.
- **JARVIS:** el orquestador trabaja en serie (una GPU) [J-V]; su utilidad con 4B está por medir [D].
- **Veredicto: DESCARTAR por ahora. Anotar la idea del envejecimiento.**
- **Justificación [I]:** sin una cola real de tareas concurrentes (no la habrá hasta que existan automatizaciones e investigación en segundo plano, Fases 7–8 del ecosistema) no hay qué priorizar. Cuando la haya, la regla "la urgencia crece con la espera" es el algoritmo clásico de *aging* contra la inanición, no un aporte específico de Fly Lab. Se registra como P8 (solo investigación).

### 3.6 Mecanismo de evaluación de confianza

- **Fly Lab:** [C] no hay calibración ni confianza. Solo la abstención ante el silencio motor.
- **JARVIS:** no existe.
- **Veredicto: ADAPTAR como principio de seguridad: la confianza solo puede añadir fricción (P2).**
- **Justificación [I]:** con un modelo de 4B sin calibrar, una "confianza" numérica (probabilidad de tokens, autoevaluación del modelo) es poco fiable y manipulable por inyección ("estoy 100 % seguro, ejecuta"). La única forma segura de usarla es **monótona**: una confianza baja puede convertir un ALLOW en ASK o abstención, pero ninguna confianza alta puede convertir un ASK en ALLOW.

### 3.7 Arquitectura de módulos independientes

- **Fly Lab:** [C] la interfaz `Composer` como estrategia, el flujo en un solo sentido (del mundo a la música), adaptadores intercambiables (Live o ensayo) y cambios de modo **solo en reposo**, con reversión ante fallo.
- **JARVIS:** ya es modular (`core/`, `ai/`, `memory/`, `security/`, `tools/`, `agents/`…) [J-V].
- **Veredicto: ADOPTAR dos reglas concretas, sin cambiar la estructura.**
  1. **Dependencia en un solo sentido, con prueba automática:** `security/` no importa nada de `learning/` ni de `evaluation/`. Es una prueba de grafo de importaciones, barata y con un fallo claro.
  2. **Transiciones de configuración solo en reposo:** cambiar de modelo, de perfil de permisos o recargar `SOUL.md` solo entre turnos y nunca con una autorización pendiente.

### 3.8 Sistema de supervisión de procesos internos

- **Fly Lab:** [C] latido autenticado con pausa a los 10 s, pánico que se salta la cola, trabajo limitado a 250 ms por llamada, `fail()` que lleva a un estado seguro, puente hijo con `ready`, tiempos límite y búfer acotado.
- **JARVIS:** límite de rondas y orquestador [J-V]; sin pánico explícito documentado; trabajadores pendientes (E11).
- **Veredicto: ADAPTAR. Prioridad media-alta (P6).**
- **Justificación [I]:**
  - El **pánico** encaja con JARVIS: cancelar el flujo de Ollama, revocar las autorizaciones de un solo uso pendientes, congelar el aprendizaje y registrarlo en la auditoría.
  - El **latido** encaja con la píldora de Quickshell y con la futura GUI.
  - **Diferencia crítica:** en Fly Lab, perder el latido significa "parar la música". En JARVIS debe significar **denegar** todo lo pendiente; nunca aprobar ni continuar.
  - El patrón de `midi-output.js` es una referencia directa para el protocolo de trabajadores de E11.

### 3.9 Resumen

| # | Componente | Veredicto | Propuesta | Prioridad [R] |
|---|---|---|---|---|
| 1 | Motor central de decisiones | No construir; sí catálogo cerrado y abstención | P1, P2 | Media (principio de diseño ya) |
| 2 | Aprendizaje por retroalimentación | Investigar, acotado a presentación | P5 | Baja (después de E8–E10) |
| 3 | Evaluación de resultados | Adaptar | P3, P4 | **Alta** (con E2) |
| 4 | Adaptación de comportamiento | Fusionar con 2 | P5 | Baja |
| 5 | Priorización de tareas | Descartar por ahora | P8 (idea) | — |
| 6 | Evaluación de confianza | Adaptar como fricción monótona | P2 | Media (con E6–E7) |
| 7 | Módulos independientes | Adoptar dos reglas | Prueba de importaciones | **Alta** (barata) |
| 8 | Supervisión de procesos | Adaptar | P6, P7 | Media-alta |

---

## 4. Seguridad y autonomía

Principio rector, pedido por ti y coherente con la decisión 2 del estado global: **la seguridad prevalece sobre la autonomía. Ningún aprendizaje puede saltarse el motor central de seguridad y permisos.**

### 4.1 Cómo evitar que un algoritmo de aprendizaje modifique permisos

Fly Lab lo resuelve por **construcción**, no por vigilancia: [C] el lector no tiene ninguna referencia al circuito ni a la política de acciones. Recibe una copia de 6 números y devuelve un índice dentro de un catálogo congelado.

[R] Para JARVIS, cinco barreras independientes:

| Barrera | Mecanismo | Cómo se prueba |
|---|---|---|
| B1. Tipo de salida | El aprendizaje solo devuelve un `PreferenceVector` sobre un catálogo de opciones de **presentación** (P1). El tipo no puede contener nombres de herramientas, riesgos ni permisos. | Prueba de tipos (`mypy --strict`) y prueba de que el catálogo no contiene nada de `ToolRegistry`. |
| B2. Grafo de importaciones | `security/`, `tools/` y `config` no importan `learning/` ni `evaluation/`. | Prueba que recorre los `import` del paquete. |
| B3. Almacenamiento separado | El estado aprendido vive en su propio archivo o tabla, con un esquema sin campos de permisos, validado al cargar (como `importState`). La configuración de seguridad es de solo lectura para ese módulo. | Prueba de esquema: rechaza claves desconocidas. |
| B4. Origen de la recompensa | Solo el dueño, en un canal de confianza alta (TTY o Quickshell), puede dar retroalimentación. Las recompensas de turnos con procedencia `UNTRUSTED` se descartan (requiere E6). | Prueba: un archivo que dice "pulsa 👍" no produce ninguna actualización. |
| B5. Congelación | El aprendizaje viene **congelado por defecto**; se activa con una orden explícita y se puede congelar en cualquier momento. Congelar no altera nada (como en `learn`, línea 117). | La prueba de Fly Lab traducida: con el aprendizaje congelado, ni el estado ni el PRNG cambian. |

### 4.2 Cómo impedir que una decisión probabilística autorice operaciones peligrosas

[C] Fly Lab **muestrea** acciones. Para una nota musical da igual.

[R] En JARVIS:
1. **La autorización es una función determinista** de `(herramienta, argumentos normalizados, Principal, política, procedencia)`. No recibe probabilidades ni puntuaciones.
2. **Cualquier aleatoriedad** (si alguna vez se usa para explorar en P5) solo elige entre variantes de **presentación** equivalentes. El resultado se registra en la auditoría con la semilla, para poder reproducirlo.
3. **Fricción monótona** (P2): el veredicto final es `max(veredicto_política, ajustes)` en el orden `ALLOW < ASK < DENY`. Una puntuación solo puede subir el veredicto. Es una propiedad algebraica que se demuestra con una prueba de propiedades: para cualquier ajuste, el final es ≥ el veredicto de la política.

### 4.3 Cómo separar decisiones de inteligencia y de seguridad

```text
       INTELIGENCIA (puede equivocarse, puede aprender)            SEGURIDAD (determinista, no aprende)
 ┌──────────────────────────────────────────────────┐      ┌──────────────────────────────────────────┐
 │ Qwen propone llamadas                             │      │ SecurityEngine                            │
 │ Selector de preferencias (P5) elige presentación  │─────►│  política · riesgo · procedencia ·        │
 │ Evaluador (P3) describe resultados                │ solo │  confirmación · auditoría                 │
 │ Monitor (P7) detecta anomalías                    │ datos│  + fricción monótona (P2): solo sube      │
 └──────────────────────────────────────────────────┘      └──────────────────────────────────────────┘
         nunca recibe referencias de escritura a ◄──────────────── la configuración de seguridad
```

Regla [R]: la inteligencia **entrega datos** a la seguridad (una propuesta, una señal de anomalía) y **nunca recibe** referencias a objetos de seguridad. Fly Lab hace lo mismo entre el mundo y la música [C] `garden.js` 21–25.

### 4.4 Cómo registrar las decisiones tomadas

[C] Fly Lab registra poco: 12 eventos de texto en memoria (`addEvent`) y el historial de puntuaciones. [I] Es insuficiente para un asistente.

[R] JARVIS ya tiene auditoría encadenada con hash [J-V]. Hay que **ampliarla**, no duplicarla:
- Cada actualización del aprendizaje es un evento de auditoría: opción, contexto (hash), fuente de la recompensa, valor y cambio total (equivalente al `weightChange` de Fly Lab).
- Cada ajuste de fricción (P2) registra quién lo pidió y por qué.
- Cada cambio de congelación y cada pánico.
- Prohibido registrar el contenido de los mensajes en esos eventos; solo hashes e identificadores. Así se mantiene la regla de no guardar secretos en claro.

### 4.5 Cómo detectar comportamientos anómalos

[C] Fly Lab no tiene detector de anomalías; tiene límites (rondas, notas, tiempo) y salidas seguras.

[R] Monitor determinista (P7) con métricas del evaluador (P3) y umbrales fijos. Sus **únicas acciones** son congelar el aprendizaje, subir la fricción (ASK), entrar en modo seguro (solo lectura) y avisar. **Nunca relaja nada.** Ejemplos de señales:
- muchas confirmaciones denegadas seguidas;
- la misma llamada fallida repetida (ya existe en el orquestador);
- un turno que leyó contenido `UNTRUSTED` seguido de peticiones R2 o más;
- muchas peticiones R3 en una sesión;
- deriva del aprendizaje (cambio L1 por día) por encima de un tope;
- colapso de entropía del selector (siempre la misma opción);
- fallo de verificación de la auditoría.

### 4.6 Cómo implementar límites de autonomía

| Límite | Fly Lab [C] | JARVIS hoy [J-V] | JARVIS propuesto [R] |
|---|---|---|---|
| Trabajo por ciclo | 250 ms de simulación por llamada | 3 rondas de herramientas por turno | Mantener; añadir un tope de tiempo de pared por turno (P6). |
| Duración total | 128 compases / máximo de notas → "Piece complete" | Presupuestos del orquestador | Mantener. |
| Presencia humana | Latido de 10 s | Ninguno | Latido de la interfaz: sin latido, lo pendiente se **deniega** (P6). |
| Parada de emergencia | `panic` prioritario | Ctrl+C | Pánico explícito (P6). |
| Cambios de configuración | Solo en pausa | — | Solo entre turnos, sin autorizaciones pendientes. |
| Aprendizaje | Congelable; sin entrenamiento retroactivo | No existe | Congelado por defecto; deriva diaria limitada; reversible (P5, P7). |
| Programar acciones futuras | No existe | No existe | **El aprendizaje no puede programar tareas.** Las automatizaciones (Fase 7+) siempre las crea el dueño. |

---

## 5. Lo que JARVIS no debería adoptar

| Elemento de Fly Lab | Motivo [I] |
|---|---|
| Simulación neuronal LIF y conectoma | No resuelve ningún problema de un asistente. Sería "cargo cult" bioinspirado: mucha complejidad sin capacidad nueva. |
| REINFORCE como algoritmo de aprendizaje | Ineficiente con retroalimentación escasa; mucha varianza; necesita una recompensa automática constante. Hay alternativas más simples e interpretables (P5). |
| Muestrear acciones en tiempo de ejecución | Incompatible con autorizaciones deterministas y con la auditoría reproducible. |
| Una recompensa estética escrita a mano para "utilidad" | En un asistente, una recompensa automática de "buena respuesta" invita a hacerle trampa a la métrica (*reward hacking*). Fly Lab puede porque la música no tiene consecuencias. |
| Crédito uniforme y línea base compartida | Defectos menores del diseño (auditoría §6.2, D4–D6). Si algo se adapta, sin ellos. |
| Lectura de estado sin token y CSP con `'unsafe-inline'` | Contradicen las recomendaciones de G0 del informe de Astryx. Hay que tomarlas como lección, no como modelo. |
| Pila técnica (Node, Three.js, Swift/CoreMIDI, SDK de Ableton) | Ajena a JARVIS (Python 3.14, Arch Linux, niri). |

---

## 6. Coherencia con las decisiones previas de JARVIS

He comprobado cada recomendación contra las decisiones vigentes del estado global (§1). **Ninguna las contradice.** Hay tres tensiones que conviene dejar escritas:

| Decisión vigente | Tensión | Resolución propuesta |
|---|---|---|
| D1 "El modelo propone, el núcleo dispone" | Un aprendizaje introduce un tercer actor que "decide" algo. | Ese actor solo decide **presentación** sobre opciones ya autorizadas. No propone acciones ni dispone de nada (B1–B3). |
| Memoria: "el modelo no puede escribirla" | Las preferencias aprendidas son estado persistente nuevo. | Lo escriben solo la retroalimentación del dueño y el código, nunca el modelo (B4). Se ve y se borra con un comando, como `/memoria`. |
| Orden del roadmap (Fase 0 → Memoria v1 → personalidad → trabajadores) | Nada de esto debe adelantar la Fase 0. | P1, P2 y la prueba de importaciones son reglas de diseño que encajan en E6–E7. P3 y P4 van con E2. P6 con E1–E5 y E11. P5 y P7 van **después** de E10. |

Hay además **una ventaja que no estaba prevista**: el evaluador determinista (P3) y el protocolo pareado (P4) hacen más sólida la entrega E2, que el estado global pone como prioridad 3.
