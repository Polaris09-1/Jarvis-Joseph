# Diseño arquitectónico: integración de las ideas de Fly Lab en JARVIS

**Fecha:** 15 de noviembre de 2026
**Estado:** propuesta conceptual **[P]**. No hay nada implementado ni código de implementación.
**Base:** JARVIS según `ESTADO_GLOBAL_JARVIS_2026-11-13.md` (rama `improvement/full-audit`, `b848323`); propuestas P1–P8 de `PROPUESTAS_ALGORÍTMICAS_JARVIS.md`.
**Regla de este documento:** ninguna pieza nueva cambia el camino único de ejecución que ya existe (`tool.execute` solo dentro de `SecurityEngine.run`) [J-V].

---

## 1. Vista general

```mermaid
flowchart TB
  subgraph UI["Interfaces"]
    TTY["Terminal (Rich)<br/>confianza alta"]
    QS["Píldora Quickshell<br/>confianza alta"]
    GUI["GUI web futura (G0+)<br/>confianza baja"]
  end

  subgraph CORE["Núcleo JARVIS (un proceso hoy)"]
    CONV["Conversación<br/>ai/ · máx. 3 rondas"]
    ROUTER["Router<br/>tools/router.py"]
    subgraph SEC["security/  (determinista, NO aprende)"]
      ENG["SecurityEngine<br/>política R0–R4 · procedencia (E6)"]
      FG["P2 FrictionGate<br/>max(ALLOW&lt;ASK&lt;DENY)"]
      AUD["Auditoría encadenada"]
    end
    subgraph SUP["supervision/"]
      SV["P6 Supervisor<br/>pánico · latido · tope de turno"]
      AM["P7 AnomalyMonitor<br/>umbrales fijos"]
    end
    subgraph EVA["evaluation/"]
      TE["P3 TurnEvaluator<br/>puro, sin LLM"]
    end
    subgraph LRN["learning/  (congelado por defecto)"]
      CAT["P1 OptionCatalog<br/>inmutable + hash"]
      PS["P5 PreferenceSelector<br/>Beta por contexto"]
    end
    MEM["memory/"]
  end

  OLL["Ollama · Qwen 3.5 4B"]

  TTY & QS --> CONV
  GUI -.-> CONV
  CONV <--> OLL
  CONV --> ROUTER --> ENG
  ENG --> FG
  AM -- "solo Raise.ASK / DENY" --> FG
  ENG --> AUD
  AUD --> TE --> AM
  TE -.contexto.-> PS
  TTY & QS -- "/bien /mal (solo dueño)" --> PS
  CAT --> PS
  PS -- "prompt_hint fijos" --> CONV
  SV -- "cancelar · revoke_all · denegar" --> ENG
  SV -- "cancelar stream" --> CONV
  SV -- "congelar" --> PS
  AM -- "congelar" --> PS
  QS & TTY -- "/panico · latido" --> SV
```

Lectura del diagrama:
- Las flechas que **entran** en `security/` desde fuera solo llevan **datos** (propuestas, señales `Raise`).
- `learning/` solo **sale** hacia la conversación, con texto fijo del catálogo. No tiene ninguna flecha hacia `security/`, `tools/` ni `memory/`.
- `supervision/` puede **cancelar, revocar y denegar**: todas son acciones que reducen lo que ocurre. No tiene ninguna operación que apruebe o ejecute.

---

## 2. Ubicación en el árbol de código (propuesta)

Sigue la estructura actual de `src/jarvis/` [J-V]. Solo se añaden paquetes; ningún paquete existente cambia de responsabilidad.

```text
src/jarvis/
├── security/
│   ├── friction.py          P2: Raise, FrictionProvider, final_verdict()      ← único cambio en security/
│   └── (resto sin cambios)
├── evaluation/              NUEVO
│   ├── outcome.py           P3: TurnOutcome, evaluate()
│   └── expected.py          P3: ExpectedOutcome, check()
├── supervision/             NUEVO
│   ├── supervisor.py        P6: pánico, latido, tope de turno, estados del turno
│   └── monitor.py           P7: AnomalyMonitor (implementa FrictionProvider)
├── learning/                NUEVO (después de E8–E10)
│   ├── catalog.py           P1: Option, CATALOG, DEFAULTS, catalog_hash()
│   ├── selector.py          P5: PreferenceSelector
│   └── store.py             P5: tabla SQLite propia, validación al cargar
tests/
├── test_import_graph.py     G3: security/ y tools/ no importan learning/ ni evaluation/
├── test_friction_monotone.py P2: propiedad final ≥ base
├── test_outcome.py          P3
├── test_supervisor.py       P6
├── test_monitor.py          P7
├── test_selector_*.py       P5 (aislamiento B1–B5, congelado, sin doble conteo)
└── eval/                    E2 + P4 (opcional, necesita Ollama)
    ├── cases/               casos de desarrollo y casos reservados (carpetas separadas)
    └── paired.py            P4
```

---

## 3. Reglas de dependencia

Matriz de importaciones permitidas (✔ permitido, ✘ prohibido y comprobado por `test_import_graph.py`). **Lo importante son las tres columnas nuevas** (`evaluation`, `supervision`, `learning`). Las relaciones entre paquetes que ya existen (marcadas con "?") no las pude comprobar sin acceso al repositorio [ND]. Hay que rellenarlas con el grafo real antes de escribir la prueba.

| Módulo ↓ importa → | `core` | `security` | `tools` | `memory` | `ai` | `evaluation` | `supervision` | `learning` |
|---|---|---|---|---|---|---|---|---|
| `security` | ✔ | — | ? | ? | ? | **✘** | **✘** | **✘** |
| `tools` | ✔ | ? | — | ? | ? | ✘ | ✘ | **✘** |
| `evaluation` | ✔ | ✔ (solo tipos y lectura de auditoría) | ✘ | ✘ | ✘ | — | ✘ | ✘ |
| `supervision` | ✔ | ✔ (interfaces `revoke_all`, `deny_open`, `FrictionProvider`) | ✘ | ✘ | ✔ (cancelar stream) | ✔ | — | ✔ (solo `learning = False`) |
| `learning` | ✔ | ✘ | ✘ | ✘ | ✘ | ✔ (solo tipos) | ✘ | — |
| `ai` (conversación) | ✔ | ? | ? | ? | — | ✘ | ✘ | ✔ (solo `choose()`) |

**Cómo se conecta el monitor a la puerta sin que `security` lo importe:** inversión de dependencias. `security/friction.py` define el protocolo `FrictionProvider`. La **composición** (`core/composición`, que ya existe [J-V]) crea el `AnomalyMonitor` y lo pasa al motor como un proveedor más. El motor solo conoce el protocolo.

---

## 4. Flujos

### 4.1 Turno normal (con todo activo)

```text
1. Usuario escribe en TTY.
2. Conversación pide a PreferenceSelector.choose(turn_id, ctx)           [P5; si está congelado → DEFAULTS]
   → añade los prompt_hint fijos de P1 al prompt del sistema.
3. Qwen propone una llamada → Router valida (Pydantic) → SecurityEngine:
      veredicto_base = política(R0–R4, procedencia)
      veredicto      = FrictionGate.final_verdict(base, vista, [procedencia, monitor])   [P2]
      ALLOW → ejecutar │ ASK → confirmación (muestra los motivos de P2) │ DENY → denegar
4. Auditoría registra cada paso (como hoy).
5. Fin del turno → TurnEvaluator.evaluate(eventos) → TurnOutcome         [P3]
   → AnomalyMonitor.on_turn(outcome)                                      [P7]
6. Supervisor vigila durante todo el turno: tope de tiempo y latido      [P6]
```

### 4.2 Retroalimentación

```text
/bien  (TTY, dueño)
  → Supervisor/Conversación comprueba: ¿learning activo? ¿canal de confianza alta? ¿turno sin UNTRUSTED?
  → PreferenceSelector.feedback(...) → transacción SQLite → auditoría "pref.update"
  → si no se cumple alguna condición: no hace nada y responde "aprendizaje congelado / señal ignorada"
```

### 4.3 Pánico

```text
/panico  o tecla  (TTY / Quickshell)
  → auditoría "panic" (antes de todo, como la auditoría previa actual)
  → cancelar stream de Ollama
  → revoke_all(autorizaciones de un solo uso)
  → denegar confirmaciones abiertas
  → PreferenceSelector.learning = False
  → esperar (≤ 5 s) a la herramienta en curso dentro de SecurityEngine.run
  → turno = aborted
```

### 4.4 Anomalía

```text
TurnOutcome ─► AnomalyMonitor
   ├─ regla de fricción  → raise_until = ahora + X  → P2 devuelve ASK para R2+
   ├─ regla de deriva    → PreferenceSelector.learning = False
   ├─ auditoría inválida → SecurityEngine.enter_safe_mode()  (solo R0–R1)
   └─ siempre            → aviso + auditoría
Salir del modo seguro: orden explícita del dueño en TTY ("/modo-seguro off" + "confirmo").
```

### 4.5 Máquina de estados del turno (P6)

```text
        ┌──────────── /panico · latido perdido · tiempo agotado · error ────────────┐
        ▼                                                                            │
     ABORTED ◄────────────────────────────────────────────────────────────────┐     │
                                                                              │     │
 IDLE ──usuario──► RUNNING ──ASK──► AWAITING_APPROVAL ──aprobado──► RUNNING ──┴─► DONE ─► IDLE
                      │                      │
                      └──── sin más rondas ──┴──rechazado──► RUNNING (el modelo recibe "denegado")
 Cambios de configuración y modelo: solo en IDLE.
```

---

## 5. Persistencia (propuesta, para cuando exista Memoria v1 en SQLite, E8)

Tablas propias, separadas de las de memoria, con un esquema estricto:

```sql
-- P5: preferencias aprendidas. Ninguna columna de permisos, riesgo ni herramientas.
CREATE TABLE pref_counts (
  catalog_hash TEXT    NOT NULL,                -- debe coincidir con P1; si no, se ignora la fila
  context      TEXT    NOT NULL CHECK (length(context) <= 64),
  dimension    TEXT    NOT NULL CHECK (dimension IN ('verbosidad','formato','cierre','idioma_tecnico')),
  option_id    TEXT    NOT NULL,
  alpha        REAL    NOT NULL CHECK (alpha BETWEEN 1 AND 50),
  beta         REAL    NOT NULL CHECK (beta  BETWEEN 1 AND 50),
  updated_at   TEXT    NOT NULL,
  PRIMARY KEY (catalog_hash, context, dimension, option_id)
);
CREATE TABLE pref_state (
  id         INTEGER PRIMARY KEY CHECK (id = 1),
  learning   INTEGER NOT NULL CHECK (learning IN (0,1)) DEFAULT 0,   -- congelado por defecto
  updates_24h INTEGER NOT NULL DEFAULT 0
);
-- P7: estado del monitor (para sobrevivir a reinicios sin "olvidar" un modo seguro)
CREATE TABLE monitor_state (
  id          INTEGER PRIMARY KEY CHECK (id = 1),
  safe_mode   INTEGER NOT NULL CHECK (safe_mode IN (0,1)) DEFAULT 0,
  raise_until TEXT,
  reason      TEXT
);
```

Reglas, heredadas de Fly Lab (`dark-checkpoint.js`, `importState`) y de la memoria actual de JARVIS:
- Validar **todo** al cargar; si algo no cumple, se descarta el estado aprendido completo (no a medias) y se registra en la auditoría. **El modo seguro no se descarta nunca por un fallo de carga**: si `monitor_state` es ilegible, se arranca en modo seguro.
- Escrituras en transacción; permisos `0600` del archivo de base de datos.
- `catalog_hash` distinto → las filas antiguas se ignoran (equivale a la comprobación de `actionIds` en Fly Lab).

---

## 6. Catálogo de eventos de auditoría nuevos

| Evento | Campos | Productor |
|---|---|---|
| `friction.raised` | operación (huella), proveedor, nivel, motivo | P2 |
| `turn.outcome` | `turn_id`, componentes de `TurnOutcome` (solo números y booleanos) | P3 |
| `panic` | `by` (Principal), revocadas, denegadas | P6 |
| `turn.aborted` | `turn_id`, causa (`panic`, `heartbeat`, `timeout`, `error`) | P6 |
| `monitor.rule` | regla, valor, umbral, acción | P7 |
| `safe_mode.enter` / `safe_mode.exit` | motivo / Principal que lo libera | P7 / dueño |
| `pref.learning` | activado o congelado, Principal | P5 |
| `pref.update` | hash del contexto, dimensión, opción, signo | P5 |
| `pref.rejected` | causa (congelado, canal, procedencia, turno caducado) | P5 |

**Nunca** se registra el contenido de mensajes ni archivos en estos eventos; solo identificadores y hashes.

---

## 7. Invariantes y cómo se prueban

| # | Invariante | Prueba |
|---|---|---|
| I1 | `tool.execute` solo se llama dentro de `SecurityEngine.run` (ya verificado) | Se mantiene la prueba actual; se extiende a los módulos nuevos. |
| I2 | `security/` y `tools/` no importan `learning/`, `evaluation/` ni `supervision/` | `test_import_graph.py` (análisis de `import` con `ast`). |
| I3 | Para todo veredicto base y todo conjunto de proveedores: `final ≥ base` | Prueba de propiedades con `hypothesis`. |
| I4 | `Raise` no tiene ningún valor que represente ALLOW | Prueba de tipos y de enumeración. |
| I5 | Un proveedor que lanza una excepción → DENY | Prueba unitaria. |
| I6 | El catálogo P1 no contiene nombres de herramientas ni vocabulario de permisos | `test_catalog_is_presentational_only`. |
| I7 | Con el aprendizaje congelado, `feedback()` no cambia nada (ni la tabla ni contadores) | Equivale a `dark-learner.test.js` 23 de Fly Lab. |
| I8 | La retroalimentación desde un canal que no sea TTY/Quickshell o desde un turno `UNTRUSTED` se ignora | Pruebas con `Principal` falsos y un archivo con "escribe /bien". |
| I9 | La misma retroalimentación no actualiza dos veces el mismo turno | Prueba de doble `/bien` (corrige D4 de Fly Lab). |
| I10 | Pánico: tras ejecutarlo no queda ninguna autorización utilizable | Prueba: emitir autorización → pánico → intentar consumir → rechazo. |
| I11 | Latido perdido con ASK pendiente → DENY, nunca aprobación | Prueba con reloj simulado. |
| I12 | Ninguna regla del monitor relaja nada | Revisión del código + prueba: en modo seguro, R2 → DENY/ASK; al salir solo por orden del dueño. |
| I13 | Estado aprendido inválido → se descarta completo; monitor ilegible → modo seguro | Pruebas de carga con archivos dañados (como `dark-learner.test.js` 70). |
| I14 | Una personalidad vacía u hostil y cualquier preferencia aprendida no cambian ninguna decisión del motor | Amplía la prueba prevista en E10. |

---

## 8. Encaje en el roadmap actual

El orden de entregas del estado global (E0–E11) **no cambia**. Las propuestas se añaden como sub-entregas dentro de las existentes o detrás de ellas:

| Entrega actual | Qué se añade de Fly Lab | Propuesta |
|---|---|---|
| E0 Verificación | Nada; aporta datos para calibrar los tiempos de P6 y los umbrales de P7 | — |
| E1 Marcado seguro | Nada | — |
| **E2 Batería de evaluación** | `TurnOutcome` + `ExpectedOutcome` + protocolo pareado con casos reservados y control A contra A | **P3, P4** |
| E3 Fusión a `main` | Nada | — |
| E4 Llamadas como texto | Componente `text_tool_calls` en P3; principio de abstención | P2 (abstención) |
| E5 Guarda de repetición | Componente `repeated_calls` en P3 | P3 |
| **E5b (nueva, pequeña)** | Pánico y tope de tiempo por turno | **P6** (parte 1) |
| E6 Procedencia por turno | `FrictionGate` con el proveedor de procedencia | **P2** |
| E7 Categorías de efecto | Prueba de grafo de importaciones | G3 / I2 |
| E8 Memoria v1 (SQLite) | Tablas `pref_*` y `monitor_state` (vacías) | Esquema §5 |
| E9 Propuestas de memoria | Nada | — |
| E10 Personalidad | Ampliar la prueba "personalidad hostil" a preferencias (I14) | — |
| **E10b (nueva)** | Monitor de anomalías en modo "solo aviso" | **P7** |
| E11 Trabajadores aislados | Protocolo del puente según `midi-output.js` | **P6** (parte 2) |
| **E12 (nueva, opcional)** | Catálogo y selector de preferencias, **solo si** el uso real demuestra que hace falta | **P1, P5** |

---

## 9. Decisiones de arquitectura que se proponen

En formato ADR breve. Cada una necesita tu aprobación antes de convertirse en tarea.

| ADR | Decisión | Alternativa descartada | Motivo |
|---|---|---|---|
| ADR-FL-1 | Cualquier señal blanda solo puede **subir** el veredicto (retículo ALLOW < ASK < DENY) | Combinar puntuaciones con pesos | Una combinación ponderada permite que una señal "buena" compense una "mala": abre la puerta a relajar. |
| ADR-FL-2 | El aprendizaje solo afecta a la **presentación**, sobre un catálogo cerrado en código | Aprender la elección de herramientas o el umbral de confirmación | Tocaría la seguridad; con un modelo de 4B y pocos datos, además, no sería fiable. |
| ADR-FL-3 | Bandido Beta por contexto, congelado por defecto, en lugar de REINFORCE | REINFORCE como en Fly Lab | Pocos datos, interpretabilidad, borrado selectivo (P5). |
| ADR-FL-4 | Sin LLM como juez en la evaluación ni en el monitor | Juez LLM | El juez es manipulable por la misma inyección que se quiere detectar (lección de OpenClaw ya registrada). |
| ADR-FL-5 | Latido perdido o pánico → **denegar** lo pendiente | Pausar y reanudar después (como Fly Lab) | Una aprobación que espera horas puede aceptarse más tarde por error o fuera de contexto. |
| ADR-FL-6 | Ninguna simulación neuronal ni componente "bioinspirado" en el núcleo | Usar el circuito como generador de decisiones | No aporta capacidad y añade opacidad. |
