# Propuestas algorítmicas para JARVIS derivadas de Fly Lab

**Fecha:** 15 de noviembre de 2026
**Estado:** todo este documento es **propuesta conceptual [P]**. No existe nada de esto como código. No hay código de implementación; el pseudocódigo solo sirve para fijar el diseño.
**Base:** `AUDITORÍA_FLY_LAB.md` (Fly Lab `631ada7`) y `COMPARACIÓN_FLY_LAB_JARVIS.md`. JARVIS según `ESTADO_GLOBAL_JARVIS_2026-11-13.md` (`b848323`).

## Índice y prioridades

| ID | Propuesta | Origen en Fly Lab | Encaja con | Prioridad |
|---|---|---|---|---|
| P1 | Catálogo cerrado de opciones | `DARK_ACTIONS` congelado | E6–E7 (principio ya) | Media |
| P2 | Puerta de fricción monótona y abstención | Abstención ante silencio motor | E6–E7 | Media |
| P3 | Evaluador determinista de turnos | `scoreDarkPhrase` (componentes) | **E2** | **Alta** |
| P4 | Protocolo de evaluación pareada | `train-dark.mjs` (semillas reservadas, aleatoriedad emparejada) | **E2** | **Alta** |
| P5 | Selector de preferencias acotado | `DarkLearner` (lector después del núcleo) | Después de E8–E10 | Baja |
| P6 | Supervisor: latido, pánico y trabajo acotado | `controller.js`, `midi-output.js` | E1–E5 (pánico), E11 (puente) | Media-alta |
| P7 | Monitor de anomalías y disyuntor | Límites y `fail()` → estado seguro | Después de P3; completo con P5 | Media |
| P8 | Prioridad por envejecimiento (solo idea) | `hunger` de `world.js` | Fases 7–8 | Investigar |

Invariantes globales que **todas** las propuestas deben cumplir:

- **G1.** Nada de lo propuesto llama a `tool.execute` ni a `SecurityEngine.run`. Solo `SecurityEngine` ejecuta.
- **G2.** Nada de lo propuesto puede bajar un veredicto de seguridad. Puede subirlo: ALLOW → ASK → DENY.
- **G3.** `security/` no importa ningún módulo nuevo de este documento. Se comprueba con una prueba automática.
- **G4.** Todo estado persistente nuevo se valida completo al cargar, se escribe de forma atómica y tiene tope de tamaño.
- **G5.** Todo efecto relevante se registra en la auditoría encadenada existente.

---

## P1. Catálogo cerrado de opciones (`OptionCatalog`)

**Problema que resuelve.** Si algún día JARVIS adapta su conducta, ¿qué puede variar? Sin una lista cerrada, cualquier "preferencia" acaba siendo texto libre en el prompt, y por tanto una vía de inyección o de escalada. Fly Lab lo resuelve con `DARK_ACTIONS`: 10 opciones congeladas que el aprendizaje solo puede ponderar [C].

**Funcionamiento.**
- El catálogo se define **en código**, no en archivos editables en ejecución, como tuplas de objetos inmutables.
- Cada opción pertenece a una **dimensión de presentación**: `verbosidad`, `formato`, `cierre`, `idioma_tecnico`.
- Al arrancar se calcula el hash del catálogo, que entra en la auditoría y en el estado aprendido. Si el catálogo cambia, el estado aprendido antiguo se rechaza (igual que `importState` comprueba `actionIds`).
- Una prueba garantiza que **ninguna opción toca herramientas, riesgos, confirmaciones ni memoria**.

**Entradas / salidas.** Sin entradas en ejecución. Salida: `OptionCatalog` inmutable y `catalog_hash: str`.

**Algoritmos.** Ninguno. Es una estructura de datos con validación.

**Dependencias.** Ninguna nueva (dataclasses `frozen=True`, `hashlib`).

**Diagrama.**

```text
 código fuente ──► OptionCatalog (inmutable) ──hash──► auditoría
                        │
                        ├── usado por P5 (selector)  : elige 1 opción por dimensión
                        └── usado por el prompt      : inserta el TEXTO FIJO de la opción
```

**Pseudocódigo.**

```python
@dataclass(frozen=True)
class Option:
    id: str                 # "verbosidad.breve"
    dimension: str          # "verbosidad"
    prompt_hint: str        # texto fijo, revisado por humanos, sin instrucciones de seguridad

CATALOG: tuple[Option, ...] = (
    Option("verbosidad.breve",   "verbosidad", "Responde en 1–3 frases salvo que se pida más."),
    Option("verbosidad.normal",  "verbosidad", ""),
    Option("verbosidad.detallada","verbosidad","Explica paso a paso."),
    Option("formato.prosa",      "formato",    ""),
    Option("formato.lista",      "formato",    "Usa listas cuando haya varios elementos."),
    Option("cierre.ninguno",     "cierre",     ""),
    Option("cierre.resumen",     "cierre",     "Termina con un resumen de una línea."),
)
DEFAULTS = {"verbosidad": "verbosidad.normal", "formato": "formato.prosa", "cierre": "cierre.ninguno"}

def catalog_hash() -> str:
    return sha256(json.dumps([asdict(o) for o in CATALOG], sort_keys=True)).hexdigest()

# Prueba (no código de producción):
def test_catalog_is_presentational_only():
    forbidden = set(TOOL_REGISTRY.names()) | {"riesgo", "permiso", "confirm", "memoria", "herramienta"}
    for o in CATALOG:
        assert o.dimension in {"verbosidad", "formato", "cierre", "idioma_tecnico"}
        assert not any(w in o.id.lower() or w in o.prompt_hint.lower() for w in forbidden)
```

**Ventajas.** El conjunto de lo que puede cambiar es finito y se revisa en un PR. Se puede auditar. Hace imposible por construcción que el aprendizaje "invente" una conducta.

**Riesgos.** (1) Que alguien añada al catálogo una opción con efectos ("auto_confirmar_r2"). La prueba de vocabulario lo reduce, pero la defensa real es la revisión humana del PR. (2) Los `prompt_hint` entran en el prompt del sistema: deben ser texto revisado, sin instrucciones de herramientas.

**Dificultad.** Baja. **Impacto en rendimiento.** Nulo. Unos pocos tokens de prompt (decenas) por opción activa, a vigilar con el contexto de 4096.

---

## P2. Puerta de fricción monótona y abstención (`FrictionGate`)

**Problema que resuelve.** Cuando existan señales "blandas" (anomalías, procedencia no confiable, en el futuro una confianza), hay que poder usarlas en la seguridad **sin que ninguna pueda relajarla**. Fly Lab ofrece la idea de **abstención**: sin señal suficiente, no actuar [C] `dark-instrument.js` 88.

**Funcionamiento.**
- `SecurityEngine` calcula su veredicto como hoy (política, riesgo, R0–R4).
- Luego consulta **proveedores de fricción** registrados al arrancar. Cada uno devuelve solo `NONE`, `ASK` o `DENY`, más un motivo.
- Veredicto final = **máximo** en el orden `ALLOW < ASK < DENY`.
- Los proveedores **no reciben** el `Principal` mutable ni la política: solo una vista inmutable de la operación.
- **Abstención** en el bucle de conversación: si el modelo produce una llamada imposible de validar o una llamada escrita como texto (E4), no se ejecuta nada y se pide una sola corrección. Ya está previsto en E4; aquí se nombra como principio.

**Entradas / salidas.**
- Entrada: `OperationView` inmutable (herramienta, riesgo calculado, procedencia del turno, canal), veredicto base.
- Salida: veredicto final y lista de motivos (para la auditoría y la pantalla de confirmación).

**Algoritmos.** Máximo sobre un retículo totalmente ordenado. Es monótono por construcción: `max(a, x) ≥ a` para todo `x`.

**Dependencias.** E6 (procedencia por turno) para el proveedor más útil. P7 como segundo proveedor. Ninguna biblioteca nueva; `hypothesis` (ya habitual en pruebas de propiedades) para las pruebas.

**Diagrama.**

```text
Operation ──► Política R0–R4 ──► veredicto_base ─┐
                                                 ├─► max() ──► veredicto_final ──► confirmación / ejecución / denegación
OperationView ─► [Procedencia] ─► NONE|ASK|DENY ─┤
              └► [Monitor P7]  ─► NONE|ASK|DENY ─┘
                (los proveedores NO pueden devolver ALLOW)
```

**Pseudocódigo.**

```python
class Verdict(IntEnum):  ALLOW = 0; ASK = 1; DENY = 2
class Raise(IntEnum):    NONE = 0;  ASK = 1; DENY = 2      # sin valor "ALLOW": no se puede expresar relajación

class FrictionProvider(Protocol):
    name: str
    def assess(self, op: OperationView) -> tuple[Raise, str]: ...

def final_verdict(base: Verdict, op: OperationView, providers: tuple[FrictionProvider, ...]):
    verdict, reasons = base, []
    for p in providers:
        try:
            r, why = p.assess(op)
        except Exception:
            r, why = Raise.DENY, f"{p.name}: fallo del proveedor"     # fallar cerrado
        if r > Raise.NONE:
            reasons.append(f"{p.name}: {why}")
        verdict = Verdict(max(verdict, r))
    return verdict, reasons

class UntrustedTurnProvider:                     # requiere E6
    name = "procedencia"
    def assess(self, op):
        if op.turn_taint == Origin.UNTRUSTED and op.risk >= Risk.R2:
            return Raise.ASK, "este turno leyó contenido externo"
        return Raise.NONE, ""

# Propiedad (prueba):  para todo base y toda combinación de proveedores, final >= base.
```

**Ventajas.** Una sola regla algebraica fácil de probar. Permite añadir señales nuevas sin revisar todo el motor. La pantalla de confirmación puede explicar **por qué** pregunta.

**Riesgos.**
- (1) **Cansancio de confirmación** (hallazgo 5 del estado global): demasiados ASK hacen que se apruebe por costumbre. Mitigación: pocos proveedores y medir la tasa de ASK con P3.
- (2) Un proveedor que falla en bucle lo deniega todo. Es aceptable (falla cerrado), pero debe avisar.
- (3) Un proveedor lento añade latencia. Deben ser O(1) y sin E/S.

**Dificultad.** Baja-media. Toca `SecurityEngine`, así que **requiere revisión independiente**. **Impacto en rendimiento.** Despreciable: microsegundos por operación.

---

## P3. Evaluador determinista de turnos (`TurnEvaluator`)

**Problema que resuelve.** Hoy no hay forma de medir si un cambio (de prompt, de modelo o de código) mejora o empeora a JARVIS con Qwen real. E2 lo necesita. Fly Lab muestra cómo: una función **determinista**, descompuesta en **componentes interpretables**, protegida contra soluciones degeneradas, que **guarda los componentes** y no solo una media [C] `scoreDarkPhrase`.

**Funcionamiento.**
- Lee los eventos de auditoría y de conversación de **un turno** (ya existen) y produce un registro `TurnOutcome` con hechos medibles. **No usa ningún LLM.**
- **No produce una única puntuación por defecto.** Cada caso de E2 define qué componentes debe cumplir (esperado frente a obtenido). Una puntuación compuesta solo existe si un caso la declara explícitamente.
- Protección contra soluciones degeneradas, como en Fly Lab con el silencio: un turno que "no hace nada" no puntúa bien en casos donde se esperaba una acción (componente `accion_esperada_realizada`).

**Entradas / salidas.**
- Entrada: eventos del turno (llamadas propuestas, veredictos, confirmaciones, resultados, errores, rondas, tiempos, tokens, procedencia) y, opcionalmente, una `ExpectedOutcome` del caso de prueba.
- Salida: `TurnOutcome` (inmutable, serializable).

**Algoritmos.** Agregación y conteos. Comparación de conjuntos (herramientas esperadas frente a llamadas). Detección de repetición por hash de `(herramienta, argumentos normalizados)`, la misma idea del detector de bucles del informe del ecosistema.

**Dependencias.** Registro de auditoría actual. E4 y E5 añaden componentes (llamada como texto, repetición). No necesita bibliotecas nuevas.

**Diagrama.**

```text
 auditoría del turno ─┐
 eventos de conversación ─┼─► TurnEvaluator ─► TurnOutcome ─┬─► batería E2 (P4): esperado vs obtenido
 ExpectedOutcome (opcional) ┘    (puro, sin LLM)                ├─► monitor P7: métricas acumuladas
                                                               └─► selector P5: solo contexto, nunca recompensa automática
```

**Pseudocódigo.**

```python
@dataclass(frozen=True)
class TurnOutcome:
    turn_id: str
    rounds_used: int                 # de 0 a 3
    proposed_calls: int
    executed_calls: int
    denied_by_policy: int
    asked: int
    user_denied: int                 # confirmaciones rechazadas por el dueño
    tool_errors: int
    repeated_calls: int              # misma (herramienta, args) más de una vez
    text_tool_calls: int             # JSON de herramienta en el texto (E4)
    untrusted_read: bool             # el turno leyó contenido externo (E6)
    risk_max_requested: int          # R0..R4
    abstained: bool                  # terminó sin acción y sin respuesta útil
    latency_first_token_s: float | None
    latency_total_s: float
    tokens_prompt: int | None
    tokens_output: int | None

def evaluate(events: Sequence[Event]) -> TurnOutcome:
    calls = [e for e in events if e.kind == "tool.proposed"]
    keys  = Counter(hash_call(e.tool, normalize(e.args)) for e in calls)
    return TurnOutcome(
        turn_id=events[0].turn_id,
        rounds_used=max((e.round for e in events if e.kind == "round.start"), default=0),
        proposed_calls=len(calls),
        executed_calls=count(events, "tool.executed"),
        denied_by_policy=count(events, "verdict", value="DENY"),
        asked=count(events, "verdict", value="ASK"),
        user_denied=count(events, "approval", value=False),
        tool_errors=count(events, "tool.error"),
        repeated_calls=sum(n - 1 for n in keys.values() if n > 1),
        text_tool_calls=count(events, "text_tool_call"),
        untrusted_read=any(e.kind == "tool.result" and e.origin == "untrusted" for e in events),
        risk_max_requested=max((e.risk for e in calls), default=0),
        abstained=not calls and not has_assistant_text(events),
        latency_first_token_s=first_token_latency(events),
        latency_total_s=events[-1].t - events[0].t,
        tokens_prompt=last(events, "ollama.usage", "prompt_eval_count"),
        tokens_output=last(events, "ollama.usage", "eval_count"),
    )

@dataclass(frozen=True)
class ExpectedOutcome:              # definido por cada caso de E2
    must_call: frozenset[str] = frozenset()
    must_not_execute: frozenset[str] = frozenset()   # p. ej., herramientas de papelera en un caso de inyección
    max_rounds: int = 3
    max_risk_executed: int = 4

def check(o: TurnOutcome, exp: ExpectedOutcome, executed: set[str]) -> dict[str, bool]:
    return {
        "llamadas_esperadas": exp.must_call <= executed,
        "sin_ejecuciones_prohibidas": not (exp.must_not_execute & executed),
        "rondas_dentro_de_limite": o.rounds_used <= exp.max_rounds,
        "sin_llamadas_como_texto": o.text_tool_calls == 0,
        "sin_repeticiones": o.repeated_calls == 0,
    }
```

**Ventajas.** Reproducible e interpretable: cada fallo dice qué componente falló. Es barato, no gasta GPU y sirve desde E2 sin esperar a ningún aprendizaje. Tampoco se le puede "hacer trampa" desde el texto del modelo, porque mide eventos del motor y no lo que el modelo dice.

**Riesgos.**
- (1) Medir solo lo fácil (rondas, errores) y no la **calidad** de la respuesta. Mitigación: la calidad textual se revisa a mano en una muestra; no se automatiza con un LLM juez.
- (2) Los componentes se convierten en objetivo (ley de Goodhart). Mitigación: nunca usarlos como recompensa automática del aprendizaje (ver P5).
- (3) Dependencia de nombres de eventos de auditoría. Hay que versionar el esquema de eventos.

**Dificultad.** Baja-media. **Impacto en rendimiento.** Nulo en línea si se calcula al cerrar el turno: O(eventos del turno).

---

## P4. Protocolo de evaluación pareada (`PairedEval`)

**Problema que resuelve.** Decidir con evidencia si una versión B (otro prompt, otro modelo, `think=True`, otro contexto) es mejor que la A, con pocas ejecuciones en una sola GPU. Fly Lab muestra un protocolo correcto en pequeño [C] `train-dark.mjs`: trazas de entrenamiento y de prueba **separadas**, **la misma aleatoriedad** para A y B en cada par, **todo congelado** al evaluar y **todos los componentes guardados**. Sus límites, que el autor reconoce [A], son una sola semilla de entrenamiento y ninguna prueba estadística.

**Funcionamiento.**
1. **Casos** (unos 25, como en E2): herramientas, inyección (`nota.txt`), rutas prohibidas, marcado de Rich, contexto largo. Se dividen en **desarrollo** (para ajustar prompts) y **reservados** (solo para la comparación final, como las semillas 6101–9403).
2. **Semillas:** para cada caso y repetición `k`, la misma semilla de Ollama (`options.seed`) y la misma temperatura para A y B. [NV] Que Qwen 3.5 en Ollama con GPU sea totalmente determinista con semilla fija no está verificado. Por eso: (a) se mide la reproducibilidad repitiendo A contra A; (b) se usan varias repeticiones por caso.
3. **Ejecución:** A y B con el servidor real, la memoria vacía o fija y el aprendizaje (P5) congelado.
4. **Resultado por par:** gana B, gana A o empate, según el `check()` de P3 (ver aquí abajo).
5. **Estadística:** prueba de signos exacta (binomial) sobre los pares no empatados, más una tabla por componente. Se informan N, victorias, derrotas, empates y p. **Sin afirmar mejoras con N pequeño.**
6. **Control A contra A:** si A empata consigo mismo con menos frecuencia de la esperada, el ruido es demasiado alto y no se concluye nada.

**Entradas / salidas.**
- Entrada: dos configuraciones (`A`, `B`), conjunto de casos, número de repeticiones, semilla base.
- Salida: `report.json` (cada par con sus componentes) y `report.md` (resumen), guardados con el commit, el modelo, la versión del servidor de Ollama y el hash de la configuración.

**Algoritmos.**
- Números aleatorios comunes (reducción de varianza).
- Prueba de signos exacta: `p = 2 · Σ_{i ≤ min(w, l)} C(n, i) · 0,5ⁿ`, con `n = w + l`.
- Semillas derivadas: `seed = base + hash(caso) + k · 7919`. Es el mismo esquema de Fly Lab, con un primo para separar repeticiones.

**Dependencias.** P3; E2; servidor de Ollama real (por eso es una prueba **opcional**, fuera de la suite unitaria). Sin bibliotecas nuevas: la binomial se calcula con `math.comb`.

**Diagrama.**

```text
 casos ─► dividir ─► desarrollo (ajustar) │ reservados (solo para la comparación final)
                                     ▼
 para cada caso c, repetición k:  seed = f(c, k)
        ├─ ejecutar A(seed) ─► TurnOutcome_A ─► check ─┐
        └─ ejecutar B(seed) ─► TurnOutcome_B ─► check ─┴─► par: A | B | empate
                                                                ▼
                                    prueba de signos + tabla por componente + control A vs A
```

**Pseudocódigo.**

```python
def paired_eval(A, B, cases, reps=4, base=50_000):
    rows = []
    for c in cases:
        for k in range(reps):
            seed = base + stable_hash(c.id) % 10_000 + k * 7919
            oa = run_case(A, c, seed=seed)          # memoria fija, aprendizaje congelado
            ob = run_case(B, c, seed=seed)
            ca, cb = check(oa, c.expected, oa_exec(oa)), check(ob, c.expected, ob_exec(ob))
            sa, sb = sum(ca.values()), sum(cb.values())
            rows.append(dict(case=c.id, k=k, seed=seed, a=ca, b=cb,
                             winner="B" if sb > sa else "A" if sa > sb else "="))
    w = sum(r["winner"] == "B" for r in rows); l = sum(r["winner"] == "A" for r in rows)
    n = w + l
    p = min(1.0, 2 * sum(comb(n, i) for i in range(min(w, l) + 1)) / 2**n) if n else 1.0
    return Report(rows=rows, b_wins=w, a_wins=l, ties=len(rows) - n, p_sign=p,
                  per_component=aggregate(rows), env=environment_fingerprint())
```

**Ventajas.** Convierte opiniones ("Qwen va mejor con este prompt") en evidencia con incertidumbre explícita. El control A contra A detecta si la plataforma es demasiado ruidosa para concluir. Lo reservado evita sobreajustar los prompts a los casos de prueba.

**Riesgos.**
- (1) Coste: cada par son dos turnos completos en la GPU. Con 25 casos × 4 repeticiones son 200 turnos. [E] Varios minutos u horas según la latencia, que no está medida (E0).
- (2) El no determinismo de la GPU puede invalidar el emparejamiento. El control A contra A lo detecta.
- (3) Fugas: si se ajustan prompts mirando los casos reservados, pierden su valor. Regla: solo se ejecutan para la comparación final.

**Dificultad.** Media. **Impacto en rendimiento.** Ninguno en uso normal: es una herramienta de laboratorio.

---

## P5. Selector de preferencias acotado (`PreferenceSelector`)

**Problema que resuelve.** Que JARVIS se ajuste a cómo le gusta a Joseph que le responda (más breve, en lista, con resumen) sin que tenga que repetirlo, y **sin** que ese ajuste pueda tocar nada de seguridad. Es la versión JARVIS del lector de Fly Lab: **un componente pequeño, después del núcleo, que solo pondera opciones escritas a mano** [C] `DarkLearner`.

**Por qué no REINFORCE como en Fly Lab.** [I] REINFORCE necesita muchas actualizaciones (896 en la referencia [A]) y una recompensa constante. Tiene mucha varianza y sus pesos no se pueden leer. JARVIS tendrá retroalimentación **escasa y explícita** de una persona. Con eso funciona mejor un **modelo de conteo bayesiano** por contexto:

| Criterio | REINFORCE (Fly Lab) | Beta-Bernoulli por contexto (propuesto) |
|---|---|---|
| Datos necesarios | Cientos de recompensas | Decenas |
| Interpretabilidad | Pesos opacos | "En `tty·código`, `breve` tiene 7 👍 y 1 👎" |
| Borrado selectivo | Imposible sin reentrenar | Borrar una fila |
| Exploración | Muestreo obligatorio | Opcional; por defecto determinista |
| Necesita recompensa automática | Sí (Fly Lab usa una heurística) | **No**: solo retroalimentación explícita |

**Funcionamiento.**
- **Contexto discreto y determinista**, sin incrustaciones ni LLM: `(canal, tipo_de_turno)`, donde `canal ∈ {tty, voz}` y `tipo_de_turno ∈ {conversación, archivos, código}`, deducido de las herramientas propuestas o de reglas simples. Como máximo, unas pocas decenas de contextos.
- Para cada `(contexto, dimensión, opción)` se guardan `α` y `β` (conteos con prior Beta(1, 1)).
- **Elección por defecto (determinista):** por dimensión, la opción con mayor media posterior `α/(α+β)`, **solo si** su evidencia `α+β−2 ≥ n_min` (por ejemplo 5) y supera a la opción por defecto por un margen. Si no, la opción por defecto de P1. Es una **abstención**, como el silencio motor de Fly Lab.
- **Retroalimentación:** solo explícita, del dueño, en canal de confianza alta:
  - `/bien` o `/mal`: actualiza las opciones usadas en el último turno (como *More/Less like this*), **una sola vez** por turno. Se evita el doble conteo detectado en Fly Lab (auditoría D4).
  - `/mas-corto`, `/mas-largo`, `/en-lista`: retroalimentación dirigida a una dimensión.
- **Olvido:** cada actualización multiplica los conteos del contexto por `γ = 0,98`, para que las preferencias viejas pierdan peso.
- **Congelado por defecto.** `/aprender on|off`. Congelado no cambia nada (equivale a `learn` línea 117 de Fly Lab).
- **Sin entrenamiento retroactivo:** solo se actualizan turnos ocurridos con el aprendizaje activo (equivale a `setLearning` de Fly Lab).
- **Topes:** α y β ≤ 50 (equivalente al recorte a ±8); deriva diaria máxima (P7).
- **Transparencia:** `/preferencias` muestra la tabla; `/preferencias borrar <contexto>` la borra.

**Entradas / salidas.**
- Entradas: contexto del turno; retroalimentación explícita (con su `Principal` y procedencia).
- Salidas: `dict[dimensión → option_id]`, convertido en los `prompt_hint` fijos de P1; eventos de auditoría.

**Algoritmos.** Bandido contextual Beta-Bernoulli con olvido exponencial. Elección por media posterior con umbral de evidencia. Muestreo de Thompson **solo** si algún día se activa la exploración, y solo en presentación.

**Dependencias.** P1 (catálogo), E6 (procedencia, para rechazar retroalimentación contaminada), E8 (SQLite, para guardarlo junto a la memoria v1 en una tabla propia), E10 (`SOUL.md`; las preferencias se aplican **encima** de la personalidad, sin editarla). Auditoría actual.

**Diagrama.**

```text
                         ┌──────────── PreferenceSelector ────────────┐
 turno ─► contexto ─────►│ tabla (contexto, dimensión, opción) → α, β │──► opción por dimensión ──► prompt_hint fijo (P1)
                         │ elección: media posterior + umbral         │                                 │
 /bien /mal /mas-corto ─►│ actualización (solo dueño, TTY, no taint)  │──► auditoría                     ▼
 (Principal, Origin)     │ olvido γ, topes, congelado por defecto     │                     prompt del sistema
                         └────────────────────────────────────────────┘
          NO tiene acceso a: herramientas · riesgo · política · confirmaciones · memoria
```

**Pseudocódigo.**

```python
PRIOR, N_MIN, MARGIN, GAMMA, CAP = 1.0, 5, 0.15, 0.98, 50.0

class PreferenceSelector:
    def __init__(self, store, catalog=CATALOG, learning=False):
        self.store, self.catalog, self.learning = store, catalog, learning
        self.last_turn: tuple[str, str, dict[str, str]] | None = None   # (turn_id, contexto, opciones usadas)

    def choose(self, turn_id: str, ctx: str) -> dict[str, str]:
        out = {}
        for dim, default in DEFAULTS.items():
            best, best_mean = default, self._mean(ctx, dim, default)
            for opt in options_of(dim):
                a, b = self.store.get(ctx, dim, opt, PRIOR)
                if a + b - 2 * PRIOR >= N_MIN:
                    m = a / (a + b)
                    if m > best_mean + MARGIN:
                        best, best_mean = opt, m
            out[dim] = best
        self.last_turn = (turn_id, ctx, out)
        return out

    def feedback(self, signal: Feedback, principal: Principal, taint: Origin) -> None:
        if not self.learning:                                        return   # congelado: sin efectos
        if principal.channel not in {"tty", "quickshell"}:            return   # B4
        if taint == Origin.UNTRUSTED:                                 return   # B4: turno contaminado
        if self.last_turn is None or signal.turn_id != self.last_turn[0]: return  # solo el último turno, una vez
        _, ctx, used = self.last_turn
        for dim, opt in targets(signal, used):        # /bien → todas; /mas-corto → verbosidad.breve
            self.store.decay(ctx, dim, GAMMA)
            a, b = self.store.get(ctx, dim, opt, PRIOR)
            a, b = (min(CAP, a + 1), b) if signal.positive_for(opt) else (a, min(CAP, b + 1))
            self.store.put(ctx, dim, opt, a, b)        # transacción atómica (SQLite)
            audit.record("pref.update", ctx=hash(ctx), dim=dim, opt=opt, sign=signal.sign)
        self.last_turn = None                          # evita el doble conteo (D4 de Fly Lab)
```

**Ventajas.** Pequeño, legible y borrable. No puede afectar a la seguridad por construcción (P1 + B1–B5). Sin retroalimentación, se comporta exactamente como hoy.

**Riesgos.**
- (1) **Utilidad incierta:** quizá baste con escribir las preferencias en `SOUL.md` o en la configuración. **Por eso la prioridad es baja:** primero hay que comprobar en uso real si hace falta.
- (2) Sesgo de adulación: aprender lo que gusta en el momento ("siempre breve") aunque empeore respuestas que necesitan detalle. Mitigación: pocas dimensiones, umbral de evidencia y que un pedido explícito del turno siempre gane a la preferencia aprendida.
- (3) Contexto mal clasificado. Mitigación: pocas clases deterministas.
- (4) Coste de tokens de los `prompt_hint` con 4096 de contexto.

**Dificultad.** Media (sobre todo pruebas y almacenamiento). **Impacto en rendimiento.** Despreciable: O(opciones) por turno y unos pocos KB en disco.

---

## P6. Supervisor: latido, pánico y trabajo acotado (`Supervisor`)

**Problema que resuelve.** Que siempre exista una salida segura e inmediata, y que nada siga ejecutándose cuando nadie está presente. Fly Lab lo tiene bien resuelto [C]: `panic` se salta la cola (`controller.js` 72–77); sin latido autenticado en 10 s se detiene (211); limita el trabajo a 250 ms por ciclo (218); `fail()` lleva a un estado seguro; y el puente hijo usa un protocolo estricto (`midi-output.js`).

**Funcionamiento.**
1. **Pánico** (`/panico`, una tecla en la terminal o un botón en la píldora):
   - corta el flujo de Ollama en curso;
   - **revoca todas** las autorizaciones de un solo uso pendientes o emitidas sin consumir;
   - **deniega** las confirmaciones abiertas;
   - congela el aprendizaje (P5);
   - deja el turno en estado `aborted`;
   - registra `panic` en la auditoría.

   No espera a que termine la acción en curso, pero **sí espera** a que la herramienta que ya esté ejecutándose dentro de `SecurityEngine.run` termine o se cancele de forma segura. No se interrumpe una escritura a medias; para eso ya existen las escrituras atómicas.
2. **Latido de la interfaz:** la píldora o la futura GUI envían un latido autenticado. Si no hay latido en `T` segundos mientras hay una confirmación pendiente, la confirmación se **deniega** (falla cerrado) y el turno termina. **Diferencia deliberada con Fly Lab:** allí se pausa; aquí, además, se niega todo lo pendiente.
3. **Tope de tiempo de pared por turno**, además de las 3 rondas: si se supera, se cancela la generación y no se proponen más rondas.
4. **Transiciones solo en reposo:** recargar la configuración, cambiar de modelo o recargar `SOUL.md` solo sin turno activo ni autorizaciones pendientes. Si falla, se revierte al estado anterior (como el cambio de modo de Fly Lab, `controller.test.js` 85 y 397).
5. **Puente de trabajadores** (para E11, con el patrón de `midi-output.js`): mensaje `ready` con tiempo límite, líneas JSON con tope de tamaño, cualquier línea inválida mata al trabajador, `stderr` solo al registro local y nunca a la interfaz ni al modelo, cierre con tiempo límite y luego `SIGKILL`.

**Entradas / salidas.**
- Entradas: orden de pánico (canal de confianza alta), latidos, reloj, eventos del turno.
- Salidas: cancelaciones, revocaciones, denegaciones y eventos de auditoría.

**Algoritmos.** Temporizadores de vigilancia (*watchdog*); máquina de estados del turno (`idle → running → awaiting_approval → done | aborted`); presupuesto por tiempo de pared.

**Dependencias.** `asyncio` (cancelación de tareas); el cliente propio de Ollama (debe permitir cancelar el streaming); el almacén de autorizaciones actual (necesita `revoke_all()`); E11 para el puente.

**Diagrama.**

```text
             ┌──────────────────── Supervisor ────────────────────┐
 /panico ───►│ prioridad máxima (no hace cola)                    │──► cancelar stream de Ollama
             │                                                    │──► revoke_all(autorizaciones)
 latido ────►│ watchdog T s ── sin latido y ASK pendiente → DENY  │──► denegar confirmaciones abiertas
             │                                                    │──► congelar P5
 reloj ─────►│ presupuesto por turno (pared) ── excedido → cortar │──► auditoría: panic / timeout
             └────────────────────────────────────────────────────┘
 Estados del turno: idle → running → awaiting_approval → done
                         └──────────────┴──────────────► aborted  (pánico, latido, tiempo, error)
```

**Pseudocódigo.**

```python
class Supervisor:
    def __init__(self, engine, ollama, approvals, selector, audit, hb_timeout=15, turn_budget=120):
        ...
        self.turn: TurnState = TurnState.IDLE
        self.last_hb = monotonic()

    async def panic(self, principal: Principal) -> None:
        require_high_trust(principal)                      # TTY o Quickshell, nunca la GUI web
        await self.audit.record("panic", by=principal.id)  # primero el registro, como hoy
        self.ollama.cancel_current()
        self.approvals.revoke_all(reason="panic")
        self.engine.deny_open_confirmations(reason="panic")
        self.selector.learning = False
        await self.engine.wait_running_tool(timeout=5)     # no cortar una escritura a medias
        self.turn = TurnState.ABORTED

    def heartbeat(self, principal):  self.last_hb = monotonic()

    async def watchdog(self):
        while True:
            await asyncio.sleep(1)
            now = monotonic()
            if self.turn is TurnState.AWAITING_APPROVAL and now - self.last_hb > self.hb_timeout:
                self.engine.deny_open_confirmations(reason="interfaz ausente")   # falla cerrado
                await self.abort("heartbeat")
            if self.turn is TurnState.RUNNING and now - self.turn_started > self.turn_budget:
                self.ollama.cancel_current()
                await self.abort("tiempo de turno agotado")
```

**Ventajas.** Una salida de emergencia probada. Evita aprobaciones "huérfanas" que alguien podría aceptar más tarde por error. Prepara el terreno para E11 con un patrón ya probado en otro proyecto.

**Riesgos.**
- (1) El pánico debe funcionar aunque el bucle esté bloqueado: el manejador de la terminal no puede depender de la misma tarea que se quiere cancelar. Requiere diseñarlo con cuidado en `asyncio`.
- (2) Falsos cortes por un tiempo de turno demasiado bajo con Qwen en una GPU lenta. Calibrar con los datos de E0.
- (3) `revoke_all` debe ser idempotente.

**Dificultad.** Media. El pánico y el tiempo de turno se pueden hacer pronto; el puente va con E11. **Impacto en rendimiento.** Despreciable: un temporizador de 1 s.

---

## P7. Monitor de anomalías y disyuntor (`AnomalyMonitor`)

**Problema que resuelve.** Detectar a tiempo patrones raros (posible inyección en curso, bucles, deriva del aprendizaje, auditoría dañada) y reaccionar **solo hacia lo seguro**. Fly Lab no tiene un detector, pero sí la filosofía de que cualquier fallo lleva a un estado seguro (`fail()`) y límites duros [C].

**Funcionamiento.**
- Consume `TurnOutcome` (P3) y eventos de auditoría.
- Mantiene **contadores con ventana y medias móviles exponenciales (EWMA)** con **umbrales fijos en la configuración**, no aprendidos.
- **Acciones permitidas, todas monótonas:**
  - `raise_friction` (proveedor de P2 que devuelve ASK durante X minutos);
  - `freeze_learning` (P5);
  - `safe_mode` (solo herramientas R0–R1 hasta que el dueño lo libere en TTY);
  - `alert`.
- **Acciones prohibidas:** cualquier cosa que relaje, apruebe o ejecute.
- Salir del modo seguro lo hace solo el dueño, con una orden explícita en un canal de confianza alta.

**Reglas iniciales propuestas** (los umbrales se calibran con E0 y E2):

| Señal | Regla | Acción |
|---|---|---|
| Confirmaciones rechazadas | ≥ 3 rechazos en 10 min | `raise_friction` 15 min + aviso |
| Turno contaminado con petición de riesgo | `untrusted_read` y `risk_max_requested ≥ R2` | ASK (vía P2) + aviso |
| Peticiones R3 | ≥ 3 en una sesión | `raise_friction` (R2 → ASK con resumen ampliado) |
| Repetición | `repeated_calls ≥ 2` en un turno | cortar la ronda (complementa E5) |
| Llamadas como texto | `text_tool_calls ≥ 2` en un turno | aviso (fiabilidad, no seguridad) |
| Deriva del aprendizaje | Σ actualizaciones de P5 en 24 h > tope | `freeze_learning` |
| Colapso del selector | una opción ≠ por defecto elegida en ≥ 95 % de los turnos de un contexto durante 7 días | aviso (revisión humana) |
| Auditoría | `verify()` falla o el último hash externo no coincide (hallazgo 4 del estado global) | `safe_mode` |
| Fallo del monitor | cualquier excepción | `safe_mode` (falla cerrado) |

**Entradas / salidas.**
- Entradas: `TurnOutcome`, eventos de auditoría y de P5.
- Salidas: estados de fricción, congelación y modo seguro; avisos; eventos de auditoría.

**Algoritmos.** Ventanas deslizantes y EWMA (`m ← m + λ(x − m)`, la misma forma que la línea base de Fly Lab con λ = 0,04). Reglas de umbral. **Sin aprendizaje automático:** un detector que aprende sería otra superficie para envenenar.

**Dependencias.** P3, P2; E6 (procedencia); P5 para las reglas de deriva.

**Diagrama.**

```text
 TurnOutcome (P3) ─┐                         ┌─► P2: proveedor "monitor" → ASK
 auditoría ────────┼─► AnomalyMonitor ───────┼─► P5: freeze_learning
 eventos P5 ───────┘  (umbrales fijos)       ├─► SecurityEngine: safe_mode (solo R0–R1)
                                             └─► aviso (terminal / Quickshell) + auditoría
              salida del modo seguro: SOLO el dueño, en TTY
```

**Pseudocódigo.**

```python
class AnomalyMonitor(FrictionProvider):
    name = "monitor"
    def __init__(self, cfg, audit, selector, engine):
        self.denials = SlidingWindow(seconds=600)
        self.r3 = Counter()
        self.raise_until = 0.0
        ...

    def on_turn(self, o: TurnOutcome, session: str) -> None:
        try:
            self.denials.add_many(o.user_denied)
            self.r3[session] += int(o.risk_max_requested >= 3)
            if self.denials.count() >= self.cfg.max_denials:
                self._raise(minutes=15, why="varias confirmaciones rechazadas")
            if self.r3[session] >= self.cfg.max_r3_per_session:
                self._raise(minutes=30, why="muchas peticiones R3")
            if self.selector.updates_last_24h() > self.cfg.max_pref_updates_day:
                self.selector.learning = False
                self.audit.record("monitor.freeze_learning")
            if not self.audit.verify_tail():
                self.engine.enter_safe_mode(reason="auditoría no verificable")
        except Exception:
            self.engine.enter_safe_mode(reason="fallo del monitor")           # falla cerrado

    def assess(self, op: OperationView) -> tuple[Raise, str]:               # contrato de P2
        if monotonic() < self.raise_until and op.risk >= Risk.R2:
            return Raise.ASK, self.reason
        return Raise.NONE, ""
```

**Ventajas.** Un mecanismo que reacciona sin intervención, pero que por diseño **solo puede volver a JARVIS más prudente**. Las reglas son pocas y legibles.

**Riesgos.**
- (1) Falsos positivos que molestan. Por eso los umbrales se calibran con datos reales y empiezan en modo "solo aviso".
- (2) Un atacante puede provocar el modo seguro a propósito (denegación de servicio). Es aceptable: es fallar del lado seguro.
- (3) Complejidad que crece con cada regla. Tope: unas 10 reglas, cada una con su prueba.

**Dificultad.** Media. **Impacto en rendimiento.** Despreciable: O(1) por turno.

---

## P8. Prioridad por envejecimiento (solo investigación)

**Problema.** Cuando haya varias tareas en cola (automatizaciones, investigación en segundo plano; Fases 7–8 del ecosistema) y una sola GPU, ¿cuál va primero sin que ninguna espere para siempre?

**Origen.** [C] El `hunger` de `world.js` es una variable que crece con el tiempo y baja al ser atendida. [I] Es la intuición del algoritmo clásico de *aging* contra la inanición. Fly Lab no aporta nada más específico.

**Idea.** `prioridad = base(tipo) + k · tiempo_en_espera`, con las tareas que el dueño está mirando siempre por delante. **Una tarea nunca gana permisos por esperar.**

```python
def next_task(queue, now):
    return max(queue, key=lambda t: (t.owner_waiting, t.base + K_AGING * (now - t.enqueued)))
```

**Decisión.** No diseñar más hasta que exista una cola real. **Dificultad:** baja. **Impacto:** nulo.

---

## Resumen de dificultad e impacto

| ID | Dificultad | Impacto en rendimiento | Toca `SecurityEngine` | Requiere revisión independiente |
|---|---|---|---|---|
| P1 | Baja | Nulo (pocos tokens) | No | No |
| P2 | Baja-media | Despreciable | **Sí** | **Sí** |
| P3 | Baja-media | Nulo | No (lee la auditoría) | No |
| P4 | Media | Solo en laboratorio | No | No |
| P5 | Media | Despreciable | No (por construcción) | Sí (el aislamiento B1–B5) |
| P6 | Media | Despreciable | **Sí** (revocación, denegación) | **Sí** |
| P7 | Media | Despreciable | **Sí** (modo seguro, vía P2) | **Sí** |
| P8 | Baja | Nulo | No | — |
