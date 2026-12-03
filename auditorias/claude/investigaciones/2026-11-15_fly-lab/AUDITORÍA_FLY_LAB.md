# Auditoría técnica de Fly Lab

**Fecha:** 15 de noviembre de 2026
**Revisión examinada:** `Apolotary/fly-lab`, rama por defecto, commit `631ada7f1e074581ac986e91c7e68ad7074fedb1` (11-sep-2026), `package.json` versión `0.10.2`.
**Alcance:** lectura estática del repositorio, clonado en un directorio temporal **solo para lectura**. No se modificó nada. Este informe forma parte del proyecto JARVIS y sigue el método de `INVESTIGACION_ECOSISTEMA_JARVIS.md` y `INVESTIGACION_ASTRYX_JARVIS.md`.

Enlace permanente usado en las citas:
`FL = https://github.com/Apolotary/fly-lab/blob/631ada7f1e074581ac986e91c7e68ad7074fedb1`

## Etiquetas

Son las cuatro categorías que pediste, más dos de estado:

| Etiqueta | Significado |
|---|---|
| **[C]** | Evidencia encontrada en el código o en los datos del commit examinado. Se indica archivo y función o líneas. |
| **[A]** | Explicación del autor (README, `docs/`, comentarios). No la comprobé ejecutando nada. |
| **[I]** | Interpretación técnica propia. |
| **[R]** | Recomendación para JARVIS. Solo aparece aquí cuando es inevitable; el desarrollo está en los otros cuatro documentos. |
| **[V]** | Verificado por mí con un script propio que **solo lee** los datos (no ejecuta código del repositorio). |
| **[NV]** | No verificado o no accesible. Se dice por qué. |

## Limitaciones del método

- **No ejecuté el código del repositorio.** El entorno de esta sesión bloqueó instalar dependencias y correr las pruebas (`node --test`) o el entrenamiento (`npm run train:dark`). Por eso todas las cifras de rendimiento del aprendizaje son **[A]**, no reproducidas.
- **Sí verifiqué los datos del conectoma** con un script Python propio que lee `data/locomotor_circuit.json` (conteos, hash, roles). Resultados en la sección 4.1.
- **No consulté la API de GitHub** (estrellas, issues, releases): el acceso no estaba habilitado en esta sesión. Historia y fechas salen de `git log`.
- **No compilé** el puente nativo en Swift (`native/midi-bridge.swift`) ni el paquete de la extensión. Requieren macOS y el SDK privado de Ableton.
- De la interfaz (`ui/index.html`, `ui/fly-scene.js`, `ui/recorder.js`) solo revisé lo necesario para la arquitectura. No la audité línea a línea porque no aporta a JARVIS.

---

## 1. Resumen ejecutivo

1. **Qué es.** [C][A] Un **instrumento musical experimental** para Ableton Live. Una simulación de un circuito motor de mosca de la fruta mueve unas moscas virtuales y su actividad se convierte en notas MIDI. Tiene cinco modos: *Dark lab* (por defecto), *Fly Tombola*, *Ambient*, *Fruit pads* y *Strings*. No es un agente, ni un asistente, ni un sistema de decisión de propósito general.

2. **Casi nada es aprendizaje automático.**
   - [C] La "red neuronal" es una **simulación fija** de 1 045 neuronas de integración y disparo con fugas (LIF), con conexiones medidas en un conectoma real (MaleCNS). **No tiene plasticidad**: ningún peso sináptico cambia nunca.
   - [C] El comportamiento (buscar fruta, comer, descansar, volar) es una **máquina de estados escrita a mano**. La dirección hacia la fruta la calcula una regla geométrica, no el circuito.
   - [C] **Lo único que aprende** es `DarkLearner` (`src/dark-learner.js`): una política *softmax* lineal de **70 pesos** (7 entradas × 10 acciones) entrenada con **REINFORCE** contra una recompensa **escrita a mano**. Elige entre 10 gestos musicales predefinidos.

3. **Lo valioso para JARVIS no es la neurociencia, sino el patrón de ingeniería.** [I] El proyecto separa con rigor tres cosas:
   - un **núcleo fijo** que nunca aprende (el circuito);
   - un **lector pequeño que sí aprende**, colocado *después* del núcleo y sin poder modificarlo;
   - un **catálogo cerrado de acciones**: el aprendizaje cambia probabilidades, nunca inventa acciones nuevas.

   A eso suma *congelar el aprendizaje*, no entrenar con decisiones tomadas mientras estaba congelado, puntos de control validados y escritos de forma atómica, evaluación con semillas reservadas y aleatoriedad emparejada, y documentación honesta sobre qué es medido, qué es modelado y qué es inventado. Es casi exactamente el principio de JARVIS: "ningún aprendizaje puede saltarse el motor de seguridad".

4. **Calidad de ingeniería alta para un proyecto de dos días.** [C] 11 commits entre el 10 y el 11 de septiembre de 2026, un solo autor y 181 pruebas declaradas con `test(` en `tests/`. Valida todo antes de mutar el estado, tiene un camino de *pánico* que se salta la cola, un perro guardián por latido y un servidor local endurecido. [I] También tiene limitaciones claras (sección 6.2): crédito uniforme dentro de cada frase, una sola semilla de entrenamiento, recompensa humana contada dos veces y la lectura del estado sin autenticar.

5. **Veredicto.** [I] Fly Lab no aporta ningún algoritmo que JARVIS deba copiar tal cual. REINFORCE es una mala elección para la retroalimentación escasa de un solo usuario (sección 4.5.4) y la simulación neuronal no tiene utilidad para un asistente. Lo que sí aporta es un **modelo de contención del aprendizaje** que se puede trasladar a JARVIS casi sin cambios.

---

## 2. Identidad del proyecto

| Dato | Valor | Fuente |
|---|---|---|
| Repositorio | https://github.com/Apolotary/fly-lab | [C] |
| Autor | Apolotary (único autor en `git log`) | [C] |
| Historia | 11 commits, 10–11 sep 2026. Primer commit: "Let a tiny fly circuit DJ in Ableton" | [C] `git log` |
| Versión | `0.10.2` (`package.json`, `manifest.json`) | [C] |
| Licencia del código propio | MIT, © 2026 Apolotary | [C] `FL/LICENSE` |
| Licencia de los datos | MaleCNS v1.0, **CC BY 4.0** | [C] `FL/THIRD_PARTY_NOTICES.md`, campo `provenance.license` del JSON |
| Código de terceros vendorizado | DesktopFly (MIT, © 2026 Denis Shiryaev), commit `32b0001`, copiado sin cambios | [C][A] `FL/src/vendor/desktop-fly/` |
| Lenguajes | JavaScript (ESM) en Node.js; Swift para el puente MIDI; HTML/JS con Three.js para la interfaz | [C] |
| Runtime | Node `>=24.16.0`; macOS; Xcode CLT; Ableton Live Suite beta con Extensions SDK `1.0.0-beta.1` (propietario, no incluido) | [C] `package.json`, [A] README |
| Dependencias | `three` 0.186.0 (ejecución); `esbuild` 0.28.1 (desarrollo). Ninguna más | [C] `package.json` |
| Tamaño | 68 archivos. Unas 3 500 líneas en `src/`, 4 100 en `tests/` y 1 100 en `ui/`. Un JSON de datos de 1,08 MB | [C] `wc` |

---

## 3. Arquitectura general

### 3.1 Estructura de directorios y responsabilidades

```text
fly-lab/
├── data/locomotor_circuit.json   Conectoma MaleCNS: 1 045 neuronas, 17 224 aristas (CC BY 4.0)
├── src/
│   ├── vendor/desktop-fly/       Simulador LIF de terceros (MIT), sin modificar
│   │   ├── locomotor.js          LocomotorSim: integración neuronal a 1 ms
│   │   └── legdynamics.js        Dinámica de patas (Fly Lab solo importa un constructor de comandos)
│   ├── brain.js                  FlyBrain: estímulo artificial de neuronas descendentes y lectura de 6 salidas motoras
│   ├── world.js                  FlyWorld: máquina de estados conductual, hambre, fruta, movimiento
│   ├── garden.js                 FlyGarden: 1–12 FlyWorld independientes con fruta compartida
│   ├── tombola-world.js          FlyTombola: física de partículas en un hexágono giratorio
│   ├── dark-learner.js           DarkLearner (política que aprende) + scoreDarkPhrase (recompensa)
│   ├── dark-instrument.js        DarkComposer: decisiones cada 2 s, frases de 16 s, entrenamiento en línea
│   ├── dark-checkpoint.js        Carga y guardado validados y atómicos del aprendizaje
│   ├── ambient-instrument.js     AmbientComposer: armonía fija modulada por el enjambre
│   ├── fruit-instrument.js       FruitComposer: una nota por cada nueva visita a una fruta
│   ├── string-instrument.js      StringComposer: contacto geométrico con 6 cuerdas
│   ├── tombola-instrument.js     TombolaComposer: nota por cada choque con la pared
│   ├── controller.js             FlyController: orquestación, estados, temporizador, acciones
│   ├── server.js                 Servidor HTTP local (127.0.0.1, token, Host/Origin)
│   ├── instrument-adapter.js     LiveInstrumentAdapter (SDK de Ableton) / PreviewInstrumentAdapter
│   ├── midi-output.js            Proceso hijo del puente MIDI (líneas JSON por stdin/stdout)
│   ├── midi-file.js              Codificador MIDI estándar
│   ├── extension.js              Punto de entrada de la extensión de Live
│   └── demo.js                   Punto de entrada del modo ensayo en navegador
├── native/midi-bridge.swift      Puente CoreMIDI original
├── scripts/                      setup, start, build, train-dark, privacy-check
├── ui/                           Panel (HTML), escena 3D (Three.js), grabadora de vídeo
└── tests/                        181 pruebas con node:test
```

### 3.2 Capas y comunicación

[C] Las dependencias van **en un solo sentido**: del mundo a la música y de la música al instrumento.

```text
                ┌─────────────────────── Proceso Node (extensión de Live) ───────────────────────┐
 Navegador ◄───►│ server.js ──► FlyController.action()  (lista cerrada de 14 acciones)            │
 (panel)  HTTP  │                    │                                                          │
                │  setInterval 50 ms ▼                                                          │
                │              FlyController.tick()                                             │
                │                    │ world.step(≤50 ms)          composer.step(musicWorld)     │
                │                    ▼                                   │                       │
                │   FlyGarden / FlyTombola ──snapshot──► Composer (estrategia por modo)          │
                │     └ FlyWorld (estados) ─► FlyBrain ─► LocomotorSim (LIF, fijo)               │
                │                                                ▼ notas                         │
                │                                    LiveInstrumentAdapter ──► MidiOutput ─────┐ │
                └───────────────────────────────────────────────────────────────────────────────┼─┘
                                                     SDK de Ableton (clips, Simpler, Reverb)     │ stdin JSON
                                                                         midi-bridge (Swift) ◄───┘
```

- **Del mundo a la música, nunca al revés.** [A][C] Comentario de `garden.js` (líneas 21–25): *"Music never enters this world"*. Los `Composer` reciben un `snapshot()`, que es una copia, y no tienen referencia de escritura al mundo.
- **Estrategia por modo.** [C] Los cinco `Composer` comparten interfaz implícita: `prime(world)`, `step(world) → notas[]`, `snapshot()`, `midiFile()` y, opcionalmente, `setEnergy()`. `controller.js` (`makeComposer`, líneas 9–12) los intercambia sin tocar el mundo.
- **Adaptador de salida intercambiable.** [C] `LiveInstrumentAdapter` frente a `PreviewInstrumentAdapter` (`instrument-adapter.js`, líneas 12 y 218): la misma lógica corre con Live o en modo ensayo.
- **Proceso hijo con protocolo de líneas JSON.** [C] `midi-output.js` (`open`, líneas 20–80): lanza el binario nativo, espera un mensaje `ready` con tiempo límite de 5 s, limita el búfer a 16 KB, trata cualquier línea no JSON como fallo y **no reenvía `stderr` al panel** ("Compiler/runtime diagnostics may contain local paths").

### 3.3 Flujo de ejecución

[C] `controller.js`, `tick()` (líneas 209–244), llamado cada 50 ms por `startTimer()` (línea 246):

1. Si el panel no envió un latido autenticado en más de 10 s, se ejecuta `stop` y se registra "Dashboard disconnected".
2. Se mide el tiempo real transcurrido y **se limita la simulación a 250 ms por llamada** (`Math.min(250, wallElapsed)`). Si el proceso se retrasa, la simulación avanza más despacio, pero el reloj musical sigue el tiempo real.
3. En trozos de 50 ms: `world.step(50)` → `composer.step(musicWorld())` → `adapter.play(notes)`.
4. Cada 500 ms (modos Ambient y Dark) se aplica la modulación de efectos. Cada 2 s se escriben las notas en el clip de Live. Todo ocurre en una promesa encadenada (`this.pending`) y nunca en paralelo (bandera `saving`).
5. Cualquier excepción llama a `fail()`: detiene, libera notas (*panic*) y marca la conexión como perdida.

Dentro del mundo, los pasos son fijos y deterministas:

| Nivel | Paso | Fuente |
|---|---|---|
| `FlyGarden` / `FlyWorld` | 50 ms, con acumulador `pendingMs` | [C] `garden.js` 109–127; `world.js` `step` |
| `FlyBrain` | 10 ms | [C] `brain.js` `step` 71–82 |
| `LocomotorSim` | 1 ms (Euler) | [C] `locomotor.js` `step` 86–142 |
| `FlyTombola` (física) | 5 ms | [C] `tombola-world.js` `PHYSICS_MS = 5` |

### 3.4 Gestión de estados

| Estado | Dónde | Reglas observadas |
|---|---|---|
| Controlador: `running`, `busy`, `closing`, `pending`, `actionDone` | [C] `controller.js` | Solo una acción a la vez (`busy`). **`panic` es la única que se cuela** si hay una acción en curso (líneas 72–77). El cambio de modo exige estar en pausa (líneas 80–81). |
| Conducta de cada mosca: `seeking`, `exploring`, `feeding`, `resting` + `gait` (`walking` / `flying`) | [C] `world.js` `tick` | Máquina de estados con la variable homeostática `hunger` y temporizadores sembrados. |
| Política del lector oscuro | [C] `dark-learner.js` | `learning` (activado/congelado), pesos, línea base y estado del PRNG. Exportable e importable. |
| Persistencia | [C] `dark-checkpoint.js` | Solo se guarda el lector: pesos, PRNG y un historial corto. **Ni el circuito ni el mundo se guardan.** |

### 3.5 Separación lógica / procesamiento / presentación

[C] Está bien separada:
- *Procesamiento:* `vendor/`, `brain.js`, `world.js`, `garden.js` y `tombola-world.js` no conocen la música ni la interfaz.
- *Lógica musical:* los `*-instrument.js` no conocen Live ni HTTP.
- *E/S:* `instrument-adapter.js`, `midi-output.js` y `server.js`.
- *Presentación:* `ui/` solo consume `GET /api/state` y envía `POST /api/action`.

### 3.6 Dependencias externas y superficie

| Dependencia | Uso | Observación |
|---|---|---|
| `three` 0.186.0 | Escena 3D | [C] Solo en la interfaz, empaquetada con esbuild. |
| `esbuild` 0.28.1 | Empaquetado | [C] Solo en desarrollo. |
| Ableton Extensions SDK | Control de Live | [A] Propietario. Lo aporta el usuario y no se redistribuye. |
| CoreMIDI / `swiftc` | Puente nativo | [C] `scripts/build-midi.mjs` compila con `/usr/bin/swiftc`. |
| `child_process` | Puente MIDI, `setup`, `start`, `privacy-check` | [C] Siempre con `argv` fijo, nunca a través de un shell (`spawn`/`spawnSync`/`execFileSync` sin `shell: true`). |

---

## 4. Inteligencia artificial y algoritmos

### 4.1 El circuito medido (datos)

[V] Verificado con un script propio sobre `data/locomotor_circuit.json`:

| Medida | Valor verificado | Valor declarado |
|---|---|---|
| SHA-256 del archivo | `8f76d940…56f5d6` | Igual en `THIRD_PARTY_NOTICES.md` |
| Neuronas | 1 045 | 1 045 |
| Aristas dirigidas | 17 224 | 17 224 |
| Contactos sinápticos (`rawSynapseCounts`) | 708 689 | 708 689 |
| Suma de \|peso\| | 707 241 (los 1 448 que faltan son las 113 aristas con corriente cero) | — |
| Roles | 622 premotoras, 220 motoras, 153 sensoriales, 34 ascendentes, 16 descendentes | Igual |
| Aristas positivas / negativas / cero | 8 999 / 8 112 / 113 | — |
| Somas con posición | 880 | 880 |
| Grado de salida | medio 16,5; máximo 97 | — |
| Neuronas descendentes por tipo | DNg11 ×6, MDN ×4, DNa02 ×2, DNa01 ×2, DNp09 ×2 | — |

[C] El signo de cada arista sale del neurotransmisor: acetilcolina = +1; GABA y glutamato = −1; desconocido o modulador = 0 (campo `provenance.weightModel`). [A] Las aristas se conservan con 5 contactos o más y confianza sináptica ≥ 0,5.

### 4.2 Simulador neuronal: `LocomotorSim`

[C] `src/vendor/desktop-fly/locomotor.js`. Es **código de DesktopFly**, no de Fly Lab.

**Preparación** (constructor, líneas 25–68):
- Matriz dispersa en formato CSR (`rowStart`, `targets`, `weights`).
- Normalización del peso sináptico: `w_ij = 2,4 · contactos_ij / max(60, Σ_k |contactos_kj|)`. Conserva los conteos relativos y el signo; [A] el comentario aclara que los conteos no son conductancias.

**Integración a 1 ms** (`step`, líneas 86–142). Es un modelo LIF con adaptación, discretizado con decaimientos exponenciales. Constantes de tiempo derivadas de los factores del código [I]:

| Variable | Factor por ms | τ equivalente |
|---|---|---|
| Voltaje `v` | 0,9512294 | 20 ms |
| Corriente excitadora | 0,8187308 | 5 ms |
| Corriente inhibidora | 0,9048374 | 10 ms |
| Tasa suavizada `rates` | 0,9048374 | 10 ms |
| Adaptación | 0,9950125 | 200 ms |
| Refractario | 2 pasos | 2 ms |

```text
v_i ← max(−1, 0,951·v_i + e_i + h_i + 0,022 + drive_i + sensoryDrive_i − a_i)
si v_i ≥ 1:  v_i ← 0;  refractario 2 ms;  a_i += 0,01;  rate_i += 95,16
             para cada arista i→j:  e_j o h_j (paso siguiente) += w_ij
```

**Salida motora:** para cada pata y canal, `rate/(rate + 50)` (líneas 131–141).

**Observaciones de código:**
- [C] **No hay plasticidad.** Ningún método modifica `weights`. Las únicas palancas son `synapsesEnabled` y `silenced`, que las pruebas usan como controles negativos (`tests/brain.test.js` 35–45; `tests/world.test.js` 62, 198).
- [C] **Lazo abierto.** El bucle de retroalimentación sensorial (líneas 91–102) solo funciona si `this.feedback.length === 6`. Fly Lab nunca rellena `feedback`: `brain.js` no lo toca y una búsqueda de `feedback` en `src/` fuera de `vendor/` no devuelve asignaciones. Por tanto, las **153 neuronas sensoriales solo reciben la corriente basal** y `legdynamics.js` no se usa salvo por `makeLegMotorCommand`.
- [C] Detalles de eficiencia dentro del bucle: consulta `this.silenced.has(i)` (un `Set`) por neurona y por milisegundo, y compara el `role` como cadena por cada disparo. [I] Es menor a esta escala.

### 4.3 Estimulación y lectura: `FlyBrain`

[C] `src/brain.js`, `tick` (líneas 84–135):
- Cada 0,8–2,2 s, un generador pseudoaleatorio sembrado (`seededRandom`, una variante de *mulberry32*) fija nuevos objetivos de entrada izquierda, derecha y giro. La entrada se acerca al objetivo con τ = 550 ms.
- Solo se estimulan **tres tipos descendentes**: `DNp09` (avance; `drive·72·entrada`) y `DNa02`/`DNa01` (giro). Saturación: `drive_i = min(0,35; tasa·0,004)`. [C] **MDN y DNg11 existen en el circuito pero nunca se estimulan.**
- `feed()` añade un pulso de "premio" que sube el `drive` +0,25 y decae con τ = 6 s. [A] "An explicitly engineered input pulse, not olfactory circuitry or learning".
- La lectura son **6 valores**, la tasa media de las motoneuronas de cada pata normalizada con `r/(r+22)`. Se suavizan con τ = 320 ms.
- [C] La posición `x, y` que calcula `FlyBrain` es cosmética: `FlyWorld` la sustituye (`tests/world.test.js` 79).

### 4.4 Comportamiento: `FlyWorld` (reglas, no aprendizaje)

[C] `src/world.js`, `tick`. Cada 50 ms:

1. **Hambre**, una variable homeostática: crece `0,013·dt·ritmo` y baja al comer.
2. **Selección de conducta** (máquina de estados): si no está comiendo ni descansando, pasa a `seeking` cuando hay fruta y `hunger ≥ 0,38`; si no, a `exploring`.
3. **Rumbo deseado, calculado por regla:** en `seeking`, `atan2` hacia la fruta más cercana ("idealized direction/distance sensing, identical for every fruit kind"). En `exploring`, un rumbo aleatorio que se renueva cada 2,5–5 s; cerca de las paredes, hacia el centro.
4. **El error de rumbo se envía al circuito** como estímulo de giro: `brain.setStimulus({drive, turn: −error/1,2})`.
5. **Movimiento:** `energy = clamp(4·media(actividad))`; `turnRate = (clamp(2,8·error) + 0,7·(izq − der))·energy·ganancia`; `speed = media(actividad)·0,34·…`.
6. Transiciones: comer (a menos de 0,045 de la fruta, altura < 0,05 y actividad motora > 0,002), descansar 1,8–3,2 s y vuelta a explorar. Alterna caminar y volar cada 3–7 s.

**Conclusión de código [C] e interpretación [I]:** el circuito **regula la intensidad** (sin actividad motora la mosca no se mueve ni gira; lo comprueban las pruebas), pero **la decisión de adónde ir es una regla geométrica**. El término `0,7·(izq − der)` solo aporta textura. [A] El autor lo reconoce: *"Heading control compensates the uncalibrated circuit's left/right bias"*.

### 4.5 Lo único que aprende: `DarkLearner`

[C] `src/dark-learner.js`.

#### 4.5.1 Espacio de acciones (cerrado)

[C] `DARK_ACTIONS` (líneas 5–16): 10 gestos **congelados** (`Object.freeze`) con tonos, velocidad, duración, brillo y espacio fijos: `rest`, `root`, `minor`, `fifth`, `fall`, `tension`, `tritone`, `spark`, `cluster` y `veil`. [A] "Learning changes their readout probabilities, never the pitches".

#### 4.5.2 Política

[C] `featuresFrom` y `probabilitiesFor` (líneas 41–57); `choose` (93–106):

```text
x = [2·a_1 − 1, …, 2·a_6 − 1, 1]            (6 salidas motoras centradas + sesgo; x ∈ [−1,1]^7)
z_k = W_k · x                                 W ∈ ℝ^{10×7}  → 70 pesos
π(k | x) = softmax(z)_k                       (resta del máximo para estabilidad numérica)
acción ~ Categórica(π)                        (PRNG sembrado propio; estado exportable)
```

- Inicialización: pesos uniformes en ±0,04 con semilla 1337.
- **Abstención:** [C] `dark-instrument.js` (línea 88): si la actividad media es < 0,001, no se elige nada ("Motor silence · no note") y no se registra decisión.

#### 4.5.3 Actualización (REINFORCE con línea base y entropía)

[C] `learn` (líneas 108–140):

```text
si learning = falso: no hacer nada (los pesos y el PRNG no cambian)
r ← clamp(r, −1, 1);  A ← r − b
H ← −Σ π_k log π_k
para cada k y cada característica f:
   g_pg  = A · (1[k = a] − π_k)
   g_ent = −π_k · (log π_k + H)                 (= ∂H/∂z_k)
   W_kf ← clamp(W_kf + η · (g_pg + β·g_ent) · x_f,  −8, +8)
b ← b + 0,04 · (r − b)                         (línea base: media móvil exponencial)
η = 0,08, β = 0,01
```

[I] Revisé las derivadas: el término de política es el gradiente correcto de `log π(a|x)` para una softmax lineal, y el de entropía es el gradiente exacto de H respecto de los logits. El recorte a ±8 limita la deriva y garantiza que ninguna probabilidad llegue a 0. Con |x_f| ≤ 1 y 7 entradas, la diferencia máxima entre logits es 112 y `exp(−112) ≈ 2·10⁻⁴⁹` sigue siendo representable. Eso importa porque `learn` rechaza probabilidades ≤ 0.

[I] **Qué es en realidad:** un **bandido contextual** (cada decisión es independiente; no hay estado ni transiciones) entrenado con gradiente de política de Monte Carlo sin descuento. Llamarlo "aprendizaje por refuerzo" es técnicamente correcto, pero no hay planificación.

#### 4.5.4 Asignación de crédito y fuentes de recompensa

[C] `dark-instrument.js`:
- **Recompensa de frase** (`finishPhrase`, 63–72): cada 16 s se puntúa la frase y `r = 2·score − 1` se aplica **por igual a las ~8 decisiones** tomadas con el aprendizaje activo.
- **Recompensa humana** (`reward`, 54–61): +1 o −1 aplicado de inmediato a la **última** decisión (botones *More/Less like this*).
- **Sin entrenamiento retroactivo** (`setLearning`, 42–52): al activar o congelar se vacían `decisions`, `lastDecision` y la frase en curso. Las decisiones tomadas en congelado solo se guardan si `enabled` (línea 91).

[I] Observaciones:
1. **Crédito uniforme:** las 8 decisiones de una frase reciben la misma recompensa, aunque solo una sea responsable. Añade varianza; es aceptable con 70 pesos.
2. **La recompensa humana se cuenta dos veces.** `lastDecision` también está en `this.decisions`, así que recibe el ±1 humano y, al acabar la frase, la recompensa de frase. No es un error de seguridad, pero sesga.
3. **Línea base compartida:** las recompensas humanas (±1) y las de frase (continuas) actualizan la misma `b`. Dos señales con escalas distintas en una sola línea base.
4. **Ineficiencia de muestra:** el entrenamiento de referencia usa 896 actualizaciones (128 frases × 7 decisiones válidas de media) para subir una heurística de 0,729 a 0,838 [A]. Para un asistente con retroalimentación esporádica de una persona, REINFORCE es una mala elección (véase `PROPUESTAS_ALGORÍTMICAS_JARVIS.md`, P5).

#### 4.5.5 Función de recompensa (escrita a mano)

[C] `scoreDarkPhrase` (líneas 208–243). Siete componentes interpretables en [0, 1]:

| Componente | Fórmula (resumida) | Peso |
|---|---|---|
| `lowRegister` | media de `clamp((76 − tono)/28)` | 0,22 |
| `sustain` | media de `clamp((min(dur, 3) − 0,1)/2,6)` | 0,20 |
| `sparsity` | `exp(−((densidad − 0,45)/0,7)²)` | 0,22 |
| `tension` | `1 − |fracción fuera de {0,3,5,7,10} − 0,12|/0,3` | 0,10 |
| `variety` | `(tonos distintos − 1)/4` | 0,14 |
| `softness` | media de `1 − clamp((vel − 36)/54)` | 0,12 |
| `presence` | `√clamp(cobertura/duración/0,65)` | multiplicador |

`score = clamp(Σ pesos · componentes × presence × (0,78 + 0,22·variety))`

[I] El diseño se protege contra soluciones degeneradas: el silencio puntúa 0 por `presence` y repetir una sola nota se penaliza con el multiplicador de `variety`. [A] El autor insiste en que la puntuación "measures the supplied heuristic, not how good the music sounds".

### 4.6 Entrenamiento y evaluación fuera de línea

[C] `scripts/train-dark.mjs`:
- Se niega a entrenar si el puerto del panel está abierto (líneas 13–19), para que una sesión en marcha no sobrescriba luego el modelo recién entrenado.
- **Trazas neuronales** de 4 semillas de entrenamiento (404, 1701, 2903, 3907): 1 s de calentamiento y luego 8 muestras, una cada 2 s.
- Entrena 128 frases (configurable de 1 a 4 096) alternando las trazas.
- **Evaluación:** 4 semillas neuronales **reservadas** (6101, 7207, 8311, 9403) × 8 repeticiones. La política inicial y la entrenada se evalúan **con la misma semilla aleatoria** en cada par (`resetRandom(50000 + semilla + rep·7919)`), ambas congeladas. Es decir, usa **números aleatorios comunes**.
- Guarda `model.json`, `report.json` y dos MIDI de ejemplo (antes y después) en `.local/dark-lab/`, carpeta ignorada por Git.

[A] Resultado declarado: media 0,7287 → 0,8376 en 32 pares. [A] El propio autor advierte que es **una sola semilla de entrenamiento** y que no demuestra robustez. [NV] No reproducido (ver Limitaciones).

[I] Lo bueno del protocolo: separa trazas de entrenamiento y de prueba, empareja la aleatoriedad, congela durante la evaluación, guarda todos los componentes y no solo la media, y documenta sus límites. Lo que falta: varias semillas de entrenamiento, intervalos de confianza o una prueba pareada, y comparar con una línea base trivial (por ejemplo, una política fija que elija siempre lo que la heurística prefiere sin mirar la actividad).

### 4.7 Otros mecanismos (sin aprendizaje)

| Mecanismo | Algoritmo | Fuente |
|---|---|---|
| Fly Tombola | Partículas a 5 ms en un hexágono giratorio; rebote con restitución; gravedad; enfriamiento de 0,15 s por pared; cada choque nuevo con ID creciente produce una nota | [C] `tombola-world.js`, `tombola-instrument.js` |
| Ambient | Progresión fija Cmaj9 → Am9 → Fmaj9 → G6/9; el promedio del enjambre (velocidad, altura, actividad, hambre, posición) modula brillo, densidad, espacio y paneo | [C] `ambient-instrument.js` `observe` |
| Fruit pads | Detección de flanco: nota solo en la **transición** a `feeding` (no mientras come) | [C] `fruit-instrument.js` |
| Strings | Prueba geométrica de cruce de segmento con umbral de altura 0,08 y radio 0,016 | [C] `string-instrument.js` |
| "Línea base de contacto" al cambiar de modo | `prime()` registra el estado actual para no disparar notas fantasma | [C] composers, `tests/controller.test.js` 325 |

### 4.8 Clasificación: aprendizaje real frente a reglas

| Componente | Tipo | ¿Cambia con la experiencia? |
|---|---|---|
| Conectoma (topología y conteos) | Datos medidos | No |
| Dinámica LIF y normalización de pesos | Modelo fijo (parámetros a mano) | No |
| Estímulo descendente | Regla + ruido sembrado | No |
| Hambre, búsqueda, comer, descansar, volar | Máquina de estados a mano | No |
| Rumbo hacia la fruta | Regla geométrica (`atan2`) | No |
| Física de Tombola | Simulación a mano | No |
| Mapeos de Ambient, Fruit y Strings | Reglas musicales a mano | No |
| Recompensa `scoreDarkPhrase` | Heurística a mano | No |
| **`DarkLearner` (70 pesos)** | **Aprendizaje automático real (REINFORCE)** | **Sí, solo si `learning = true`** |

---

## 5. Sistema de toma de decisiones

| Pregunta | Respuesta en Fly Lab |
|---|---|
| **¿Cómo recibe información?** | [C] Del usuario: 14 acciones cerradas por HTTP (`controller.js` línea 70), validadas antes de tocar el mundo (`tests/controller.test.js` 200). Del entorno: posición de la fruta y estado interno, todo simulado. **No hay sensores reales.** |
| **¿Cómo procesa los datos?** | [C] Por capas: reglas de conducta → estímulo → circuito fijo → 6 salidas suavizadas → composer. |
| **¿Cómo decide qué acción ejecutar?** | [C] Según el modo: (a) Dark: muestreo de una softmax entre 10 gestos cada 2 s; (b) los demás: reglas deterministas por eventos (choque, visita, cruce). En todos, la mosca se mueve por reglas reguladas por el circuito. |
| **¿Cómo modifica su comportamiento?** | [C] Solo en Dark y solo en el lector: REINFORCE con recompensa de frase y botones. El usuario también modifica el **entorno** (fruta, energía, física), no el modelo. |
| **¿Cómo gestiona lo inesperado?** | [C] (1) Validar todo antes de mutar (`importState`, `configure`, `setStimulus`). (2) `fail()`: detener y *panic* ante cualquier error del puente MIDI o del SDK. (3) Pánico prioritario aunque haya otra acción en curso. (4) Perro guardián: sin latido autenticado en 10 s, pausa automática. (5) Trabajo de simulación limitado a 250 ms por llamada. (6) Mensajes de error genéricos hacia el panel; los detalles solo van a la terminal local (`tests/controller.test.js` 214, 226). (7) Límites: 128 compases o el máximo de notas, y luego "Piece complete". |
| **¿Hay memoria o aprendizaje persistente?** | [C] Solo el punto de control del lector (`dark-checkpoint.js`): JSON versionado de 100 KB como máximo, validado al cargar y al guardar, escritura en un archivo temporal + `rename` con permisos `0600` y escrituras en serie. Se guarda al pausar, al cambiar de modo, al cambiar el aprendizaje y al cerrar. No hay memoria episódica. |

---

## 6. Calidad de ingeniería

### 6.1 Prácticas que valen la pena (todas [C])

| Práctica | Dónde | Por qué importa |
|---|---|---|
| **Validar todo y luego mutar** (atómico) | `DarkLearner.importState` 168–200; `FlyTombola.configure` 55–69 | Una importación mala no deja la política a medias. Prueba: `dark-learner.test.js` 70. |
| **Congelar sin efectos**: con el aprendizaje congelado, ni los pesos, ni las estadísticas, ni el PRNG cambian | `learn` línea 117 | Prueba: `dark-learner.test.js` 23. |
| **Sin entrenamiento retroactivo** | `DarkComposer.setLearning` 42–52 | Separa con claridad lo que el usuario autorizó a aprender. |
| **Entradas inválidas no envenenan el modelo** | `learn` 110–116 (valida forma, rango, suma de probabilidades = 1 ± 1e-8) | Prueba: `dark-learner.test.js` 119. |
| **Catálogo de acciones congelado** | `DARK_ACTIONS` con `Object.freeze` | El aprendizaje no puede crear acciones. |
| **Abstención ante silencio** | `dark-instrument.js` 88 | Sin señal no hay decisión, ni nota, ni dato de entrenamiento. Prueba: `dark-instrument.test.js` 26. |
| **PRNG sembrado con estado exportable** | `random`, `resetRandom` | Reproducibilidad y evaluación emparejada. Prueba: `dark-learner.test.js` 36, 52. |
| **Paso fijo con acumulador** | `brain.js`, `world.js`, `garden.js` | El resultado no depende de la frecuencia de refresco. Prueba: `world.test.js` 22. |
| **Trabajo limitado por llamada** | `controller.js` 218 | Ante una carga alta, el sistema se degrada en vez de bloquearse. Prueba: `controller.test.js` 99. |
| **Pánico prioritario** | `controller.js` 72–77 | Siempre hay una salida segura. Prueba: `controller.test.js` 255. |
| **Perro guardián por latido autenticado** | `controller.js` 211; `server.js` 27 | Si no hay nadie mirando, se detiene. Prueba: `server.test.js` 82; `controller.test.js` 180. |
| **Cambios de modo solo en pausa, con reversión ante fallo** | `controller.js` 79–117 | Las transiciones peligrosas solo ocurren en estado de reposo. Prueba: `controller.test.js` 85, 397. |
| **Escritura atómica y en serie del punto de control** | `dark-checkpoint.js` 27–35 | Sin archivos corruptos ni carreras entre escrituras. |
| **Servidor local endurecido** | `server.js` | Escucha en `127.0.0.1`; comprueba `Host` y `Origin` (contra *DNS rebinding*); token aleatorio de 32 bytes por arranque comparado con `timingSafeEqual`; cuerpo ≤ 2 KB; tiempos límite de 10 s; CSP, `X-Frame-Options: DENY`, `nosniff`. Prueba: `server.test.js` 52–113. |
| **Proceso hijo con protocolo estricto** | `midi-output.js` | Espera `ready` con tiempo límite, búfer acotado, falla ante JSON inválido y no filtra `stderr`. |
| **Revisión de privacidad antes de publicar** | `scripts/privacy-check.mjs` | Busca tokens de GitHub, claves `sk-`, claves privadas, rutas `/Users/` y correos personales en lo que está preparado o publicado en Git. |
| **Honestidad documental** | README, `DARK_LAB.md`, `THIRD_PARTY_NOTICES.md` | Distingue en cada sección qué es medido, qué es modelado y qué es inventado. Equivale a nuestras etiquetas [H]/[O]. |

### 6.2 Debilidades y observaciones

| # | Observación | Tipo | Severidad para Fly Lab [I] |
|---|---|---|---|
| D1 | `GET /api/state` devuelve el estado completo **sin token**; el token solo hace falta para el latido (`server.js` 26–29). Cualquier proceso local puede leerlo. | [C] | Baja (no hay datos sensibles). |
| D2 | La CSP permite `script-src 'unsafe-inline'` y el token se inyecta en el HTML con `replaceAll('__FLY_TOKEN__', …)` (línea 22). Un XSS en el panel podría robar el token. | [C] | Baja-media. |
| D3 | El servidor devuelve `error.message` al cliente (línea 47). Los mensajes del controlador están saneados, pero cualquier excepción de terceros que llegue ahí se mostraría tal cual. | [C] | Baja. |
| D4 | La recompensa humana se cuenta dos veces (4.5.4). | [C][I] | Baja (sesgo). |
| D5 | Una sola línea base para dos fuentes de recompensa. | [C][I] | Baja. |
| D6 | Crédito uniforme dentro de la frase. | [C][I] | Baja (varianza). |
| D7 | La evaluación usa una sola semilla de entrenamiento y no tiene prueba estadística. | [A][I] | Media para cualquier afirmación de "aprende". |
| D8 | Bucle sensorial desactivado de hecho; MDN y DNg11 nunca se estimulan. El circuito está "medio usado". | [C] | Ninguna para la música; relevante para cualquier afirmación biológica. |
| D9 | `engines.node >=24.16.0`, pero el JSON se importa con `with { type: 'json' }`, que ya funciona en Node 22. Requisito más estricto de lo necesario. | [C][I] | Ninguna. |
| D10 | Todo corre en el proceso de la extensión de Live, salvo el puente MIDI. | [C] | Aceptable para un instrumento. |

---

## 7. Rendimiento y escalabilidad

| Aspecto | Evaluación |
|---|---|
| **Complejidad neuronal** | [I] Por milisegundo simulado y mosca: O(N) actualizaciones (N = 1 045) más O(disparos × grado de salida) propagaciones (grado medio 16,5 [V]). En modo enjambre: 12 × 1 045 ≈ 12 500 actualizaciones de neurona por ms simulado, unos 12,5 millones por segundo. [NV] Sin medición; asumible en un núcleo de CPU moderno. |
| **Complejidad del lector** | [C] `choose` y `learn`: O(10 × 7) = 70 multiplicaciones-sumas. Despreciable. |
| **Memoria** | [I] Por mosca: 9 `Float64Array` de 1 045 elementos (≈ 75 KB) + CSR de 17 224 aristas (≈ 207 KB). El JSON del circuito (1,08 MB) se importa una vez y se comparte. Total del enjambre: pocos MB. |
| **GPU** | [C] No usa ninguna. La escena 3D usa WebGL en el navegador, que es aparte. |
| **Hardware y SO** | [C][A] macOS (CoreMIDI, `swiftc`, `open -a`), Ableton Live Suite beta. El núcleo (`src/` sin el adaptador) es JavaScript puro y portable. El modo ensayo funciona sin Live. |
| **Ejecución local** | [C][A] Totalmente local: sin red ni telemetría en ejecución. |
| **Límites** | [C] Hasta 12 moscas, 6 frutas, 128 compases y un máximo de notas (`midi-file.js`); simulación ≤ 250 ms por llamada; checkpoint ≤ 100 KB; cuerpo HTTP ≤ 2 KB. |
| **Escalabilidad** | [I] Lineal en el número de moscas. Para circuitos mayores (como el modelo de 165 122 neuronas que cita `OSS_OPTIONS.md` de *flyhard*) haría falta otra plataforma (PyTorch, GPU). La interfaz `Composer` permite añadir modos sin tocar el mundo. |

---

## 8. Licencias

| Elemento | Licencia | Implicación para JARVIS [I] |
|---|---|---|
| Código de Fly Lab | MIT | Se puede adaptar con atribución. En la práctica no se adaptará código: solo ideas. |
| DesktopFly (vendorizado) | MIT | Irrelevante para JARVIS. |
| Datos MaleCNS | CC BY 4.0 | Irrelevante para JARVIS. |
| Three.js | MIT | Irrelevante. |
| SDK de Ableton | Propietario | No se toca. |

[R] Si alguna idea se implementa en JARVIS, se anota en `THIRD_PARTY_NOTICES.md` como "inspirado en", aunque no se copie código, según la práctica fijada en el informe del ecosistema.

---

## 9. Fuentes examinadas

Todas en el commit `631ada7`, consultadas el 15-nov-2026 (`FL/…`).

- **Documentación:** `README.md`, `docs/DARK_LAB.md`, `docs/INSPIRATION.md`, `docs/OSS_OPTIONS.md`, `THIRD_PARTY_NOTICES.md`, `LICENSE`, `package.json`, `manifest.json`, `.gitignore`.
- **Núcleo neuronal:** `src/vendor/desktop-fly/locomotor.js` (completo), `src/vendor/desktop-fly/LICENSE`, `src/brain.js` (completo), `data/locomotor_circuit.json` (analizado con un script propio).
- **Aprendizaje:** `src/dark-learner.js`, `src/dark-instrument.js`, `src/dark-checkpoint.js` y `scripts/train-dark.mjs`, completos.
- **Mundo:** `src/world.js` y `src/garden.js` (completos), `src/tombola-world.js` (líneas 1–122 y firmas del resto).
- **Control y E/S:** `src/controller.js`, `src/server.js` y `src/extension.js` (completos), `src/midi-output.js` (líneas 1–80), `src/instrument-adapter.js` (firmas).
- **Música:** `src/ambient-instrument.js` (cabecera y `observe`), `src/tombola-instrument.js`, `src/fruit-instrument.js` y `src/string-instrument.js` (firmas y comentarios).
- **Scripts:** `scripts/privacy-check.mjs` (completo); usos de `child_process` en `setup.mjs`, `start.mjs` y `build-midi.mjs`.
- **Pruebas:** nombres de casos en `tests/brain`, `world`, `dark-*`, `server` y `controller`, y su recuento total.
- **Proyecto aguas arriba citado por el autor:** DesktopFly, commit `32b00011e83c3dc85fa3ea0b3934155b04f1635d` (no clonado).

**No consultado:** API de GitHub (issues, estrellas, releases); `native/midi-bridge.swift` en detalle; `ui/*` línea a línea; ejecución de pruebas y entrenamiento.
