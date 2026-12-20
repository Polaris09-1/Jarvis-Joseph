# Conclusiones y prioridades: Fly Lab para JARVIS

**Fecha:** 15 de noviembre de 2026
**Documentos de esta investigación:** `AUDITORÍA_FLY_LAB.md` · `COMPARACIÓN_FLY_LAB_JARVIS.md` · `PROPUESTAS_ALGORÍTMICAS_JARVIS.md` · `DISEÑO_ARQUITECTÓNICO.md` · este documento.
**Revisiones:** Fly Lab `631ada7` (11-sep-2026). JARVIS `b848323`, según el estado global del 13-nov-2026.

---

## 1. Respuesta corta

**Fly Lab es un instrumento musical, no un sistema de IA de propósito general.** Su "cerebro" es una simulación fija sin aprendizaje. Su conducta, reglas escritas a mano. Lo único que aprende son 70 pesos que eligen entre 10 notas predefinidas.

**Lo que JARVIS puede aprender de él no es un algoritmo, sino una disciplina:** cómo poner un aprendizaje pequeño *después* de un núcleo que nunca aprende, y cómo garantizar que ese aprendizaje no toque el núcleo, solo elija entre opciones escritas a mano, se pueda congelar sin efectos y se pueda evaluar con honestidad.

---

## 2. ¿Qué puede aprender JARVIS de Fly Lab?

1. **Contención del aprendizaje por construcción.** El lector recibe una copia de 6 números y devuelve un índice dentro de un catálogo congelado. No tiene referencias al núcleo [C]. Para JARVIS: catálogo cerrado (P1) y aprendizaje solo de presentación (P5), con cinco barreras comprobables (B1–B5).
2. **Congelar sin efectos y no entrenar de forma retroactiva.** Con el aprendizaje congelado, ni los pesos ni el PRNG cambian, y lo decidido en congelado nunca se entrena después [C]. Para JARVIS: congelado por defecto, invariantes I7 e I9.
3. **Abstención.** Sin señal suficiente, no se decide nada ni se generan datos de entrenamiento [C]. Para JARVIS: la base de la puerta de fricción y de la regla de evidencia mínima (P2, P5).
4. **Evaluación honesta.** Componentes interpretables, protección contra soluciones degeneradas, semillas reservadas, aleatoriedad emparejada, todo guardado y los límites declarados [C][A]. Para JARVIS: es la mejora más inmediata, porque refuerza **E2** (P3, P4).
5. **Supervisión con salida segura.** Pánico que se salta la cola, perro guardián por latido, trabajo acotado por ciclo, cualquier fallo → estado seguro, cambios de modo solo en reposo [C]. Para JARVIS: P6, con una diferencia deliberada: sin latido, lo pendiente se **deniega**.
6. **Proceso hijo con protocolo estricto** (`midi-output.js`): `ready` con tiempo límite, búfer acotado, JSON inválido = fallo, `stderr` sin filtrar a la interfaz [C]. Para JARVIS: referencia directa para el puente de trabajadores de E11.
7. **Validar todo y luego mutar** al importar estado [C]. JARVIS ya lo hace en memoria; se extiende al estado aprendido y al del monitor.

## 3. ¿Qué no debería adoptar?

| No adoptar | Por qué |
|---|---|
| Simulación neuronal, conectoma, cualquier "decisión bioinspirada" | No da ninguna capacidad nueva a un asistente; solo añade opacidad (ADR-FL-6). |
| REINFORCE | Necesita cientos de recompensas y una recompensa automática; tiene mucha varianza y no se puede inspeccionar. Con poca retroalimentación de una persona, un conteo Beta por contexto es mejor (ADR-FL-3). |
| Muestrear acciones en ejecución | Rompe las autorizaciones deterministas y la auditoría reproducible. |
| Recompensa automática de "buena respuesta" | En un asistente invita a hacerle trampa a la métrica. Fly Lab puede porque la música no tiene consecuencias. |
| Los defectos que encontré en Fly Lab | Recompensa humana contada dos veces, línea base compartida, crédito uniforme, una sola semilla de entrenamiento, lectura del estado sin token, CSP con `'unsafe-inline'` (auditoría §6.2). |
| La pila técnica | Node, Three.js, Swift, SDK de Ableton: ajenos a JARVIS. |

## 4. ¿Qué posibilidades técnicas nuevas descubrimos?

1. **Puerta de fricción monótona (P2).** Ni Fly Lab ni los informes anteriores la formulaban así. Cualquier señal blanda (procedencia, anomalías, en el futuro una confianza) puede entrar al motor de seguridad **solo para subir** el veredicto, con una propiedad algebraica fácil de probar. Así JARVIS puede incorporar señales nuevas sin abrir la puerta a relajar permisos.
2. **Evaluación pareada con control A contra A (P4).** Convierte "Qwen va mejor con este prompt" en evidencia con incertidumbre, y detecta si la plataforma (Ollama en GPU) es demasiado ruidosa para concluir nada. Encaja directamente en E2.
3. **Monitor de anomalías que solo vuelve a JARVIS más prudente (P7).** Usa los mismos datos del evaluador, sin aprendizaje y con umbrales fijos. Cierra el hallazgo 4 del estado global (reescritura completa de la auditoría) al entrar en modo seguro si falla la verificación externa del último hash.
4. **Un camino realista hacia la personalización (P5)** que no contradice "el modelo no escribe memoria" ni "el modelo propone, el núcleo dispone".

---

## 5. Clasificación final

| Elemento | Decisión | Cuándo |
|---|---|---|
| P3 Evaluador determinista de turnos | **IMPLEMENTAR en el futuro próximo** | Con E2 |
| P4 Protocolo de evaluación pareada | **IMPLEMENTAR en el futuro próximo** | Con E2 |
| Prueba de grafo de importaciones (G3) | **IMPLEMENTAR en el futuro próximo** | Con E7 (o antes: es barata) |
| P6-1 Pánico + tope de tiempo por turno | **IMPLEMENTAR en el futuro próximo** | E5b, tras E5 |
| P2 Puerta de fricción monótona | **IMPLEMENTAR** (requiere revisión independiente) | Con E6 |
| P6-2 Protocolo del puente de trabajadores | **IMPLEMENTAR** | Con E11 |
| P7 Monitor de anomalías | **INVESTIGAR y luego implementar en modo "solo aviso"** | E10b, cuando haya datos de E0 y E2 |
| P1 Catálogo cerrado de opciones | **INVESTIGAR** | E12, solo si P5 se aprueba |
| P5 Selector de preferencias | **INVESTIGAR** (utilidad dudosa; quizá basta con `SOUL.md` o la configuración) | E12, solo con evidencia de uso real |
| P8 Prioridad por envejecimiento | **ANOTAR** | Fases 7–8, cuando exista una cola |
| Simulación neuronal, REINFORCE, muestreo de acciones, recompensa automática | **DESCARTAR** | — |

---

## 6. Prioridades

Encajadas en el plan actual **sin cambiar su orden**. Lo primero sigue siendo E0 (verificación en tu equipo).

1. **E2 + P3 + P4:** batería de evaluación con evaluador determinista y comparación pareada. Es lo que más valor aporta de esta investigación, y no tiene riesgo de seguridad.
2. **E5b (P6-1):** pánico y tope de tiempo por turno. Es pequeño y da una salida de emergencia real.
3. **E6 + P2:** procedencia por turno con la puerta de fricción como forma de integrarla en el motor.
4. **G3 (I2):** prueba del grafo de importaciones, para que la separación entre inteligencia y seguridad quede bajo una prueba automática y no solo en un documento.
5. **E10b (P7)** y, solo si se justifica, **E12 (P1 + P5)**.

---

## 7. Riesgos de esta investigación

- **No ejecuté Fly Lab.** El entorno bloqueó correr código de terceros. Las cifras del aprendizaje (0,729 → 0,838) son del autor y no las reproduje. Los conteos del conectoma sí los verifiqué con un script propio.
- **No tengo acceso al repositorio de JARVIS.** Todo lo que digo del estado actual sale del informe del 13-nov. En particular, el grafo real de importaciones (DISEÑO §3) está por comprobar.
- **No es una revisión independiente:** la escribe la misma IA que desarrolla JARVIS. P2, P6 y P7 tocan el motor de seguridad y deberían pasar por ChatGPT o DeepSeek, según el reparto, o por ti, antes de aprobarse.
- **Riesgo de "tecnología interesante":** P5 es la propuesta más atractiva y la menos necesaria. Por eso queda al final y condicionada a evidencia.

## 8. Preguntas para ti

1. ¿Apruebas incorporar **P3 y P4** al alcance de E2? Cambia E2 de "unos 25 casos con informe de aciertos" a "25 casos con componentes, casos reservados y comparación pareada".
2. ¿Quieres la entrega pequeña **E5b (pánico + tope de turno)** antes de E6, o prefieres mantener el orden estricto?
3. Para **P2/P6/P7**, que tocan el motor de seguridad, ¿quién hace la revisión independiente?
4. ¿Te interesa que JARVIS **aprenda** tu estilo de respuesta (P5), o prefieres fijarlo a mano en la configuración o en `SOUL.md`? Si la respuesta es "a mano", P1 y P5 se descartan.
