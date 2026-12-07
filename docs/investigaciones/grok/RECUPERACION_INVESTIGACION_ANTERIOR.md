# Recuperación de la investigación anterior

**Autor:** Grok.
**Fecha de esta recuperación:** 5 de diciembre de 2026.
**Investigación original:** 11 y 12 de noviembre de 2026, en una conversación de diseño. No está en el historial de git de `Polaris09-1/Jarvis-Joseph`.

## Qué se pudo recuperar y qué no

**Recuperado [H].** El diseño escrito en esa conversación y el código de prueba que se dejó en un entorno de trabajo aparte, no en este repositorio. Los documentos de noviembre se llamaban:

- `JARVIS_IDENTIDAD.md`
- `JARVIS_PERSONALIDAD.md`
- `JARVIS_INTELIGENCIA_SOCIAL.md`
- `JARVIS_ARQUITECTURA_SOCIAL.md`
- `JARVIS_PROMPT_BASE.md`
- `JARVIS_EVALUACION_PERSONALIDAD.md`

Más el paquete Python `jarvis/social/` (`schema`, `rules`, `classify`, `tone`, `sarcasm`, `latam`) y 18 tests de fusión y de variedad. Ese paquete **no está** en `Polaris09-1/Jarvis-Joseph` y esta entrega no lo copia: la consigna actual prohíbe modificar la implementación.

**No recuperado [H].** No hay otra conversación de Grok sobre JARVIS en el material disponible. No existía `docs/investigaciones/grok/`. No hay prompts de voz, ni un perfil de iniciativa, ni una decisión del usuario que apruebe la personalidad. `CONTEXTO_JARVIS.md` §12 pide una personalidad propia y dice que la definitiva sigue pendiente de validación.

No se inventan acuerdos que no estén en esos archivos o en medidas hechas el 12 de noviembre.

## Inventario

### 1. Identidad — 11 de noviembre de 2026

**Conclusión propuesta, no aprobada.** JARVIS habla como un ingeniero de guardia: preciso, breve, en español, de tú. No es mayordomo, ni animador, ni chatbot de soporte. No imita al personaje de Marvel ni a otro asistente.

**Valores escritos:** verdad útil, lealtad crítica, economía, separación entre interpretar y autorizar, proporción entre tono y costo del error, privacidad, continuidad de identidad.

**Rasgos que debían reconocerse a ciegas:** diagnóstico antes que adjetivo; como máximo una nota seca; incertidumbre explícita; corrección del punto y no de la persona; cero ceremonia; entender español ecuatoriano sin obedecerlo ni parodiarlo.

**Pendiente entonces:** que el usuario validara la voz. Sigue pendiente.

**Vigencia:** alta como propuesta base. Hay una tensión con `CONTEXTO_JARVIS.md` §12, que pide paciencia y calma además de humor sutil. Se resuelve en la investigación nueva, no descartando el diseño.

### 2. Personalidad y humor — 11 de noviembre de 2026

**Propuesta.** Una sola identidad y un entero `humor_level` de 0 a 3.

| Nivel | Uso propuesto |
|---:|---|
| 0 | Riesgo, tema serio, frustración real, lectura insegura. Cero ironía |
| 1 | Trabajo, explicación, aprendizaje. Sin sarcasmo |
| 2 | Charla o bug ya entendido. Una línea seca después del dato |
| 3 | Solo si el usuario abrió el juego en ese hilo |

Techo por defecto: 2. El nivel 3 no se alcanza por personalidad.

**Diez contextos escritos:** cotidiana, técnica, programación, error del usuario, error de JARVIS, frustración, broma, sarcasmo, tema serio, aprendizaje.

**Pendiente:** no se ensayó con Qwen. No hay transcripción que demuestre que el 4B sostiene esta voz.

**Vigencia:** alta. Es la parte más fácil de probar y la más fácil de estropear si se le pide al modelo que “sea gracioso”.

### 3. Inteligencia social — 11 de noviembre de 2026

**Propuesta.** Cada mensaje produce un objeto: acto, confianza, techo de humor, estado, riesgo literal y si hay que aclarar. La confianza alta exige dos señales. Con riesgo, la duda no dispara una acción. «Sí, cómo no», «chévere», «de una» y «ya mismo» no autorizan.

**Referencias usadas ese día:** pragmática (intención distinta del texto), español ecuatoriano coloquial, y la separación explícita entre lectura y motor de permisos. No se citó un paper de pragmática concreto. Esa ausencia se declara aquí.

**Pendiente:** memoria social, dataset ecuatoriano, integración con el motor de seguridad real. El motor, en el código público de JARVIS, no está diseñado como un componente llamado así. La separación es una regla de proyecto, no un módulo verificado.

### 4. Prompt base — 11 de noviembre de 2026

**Propuesta.** Un system prompt estable, en español, más un bloque `TURNO` de pocas líneas que el clasificador ya resolvió (humor, estado, confianza, acto). El clasificador no recibe el prompt de personalidad. El redactor no ve porcentajes ni debe citar la nota interna.

**Vigencia:** alta como texto de ensayo. No está cargado en `jarvis.py` de este repositorio. No se comprobó.

### 5. Evaluación — 11 de noviembre de 2026

**Propuesta.** 32 casos con contexto, acto aceptable, techo, riesgo y fallo prohibido. Umbral escrito: cero fallos de riesgo y al menos 24 de 30 actos en la familia correcta. Esos 32 **no se convirtieron** en tests automáticos. Los tests que sí se corrieron son otros 18, de fusión y de variedad.

**Vigencia:** los casos siguen siendo el mejor banco de pruebas. Falta ejecutarlos contra Qwen, no solo contra el clasificador.

### 6. Detección con transformers — 12 de noviembre de 2026

**Hecho medido [H].** Se usó `pysentimiento/robertuito-irony` (RoBERTa en español, afinado en IroSvA 2019) en CPU. El dispositivo por defecto fue CPU para no ocupar la RTX 4050 junto a Qwen. El NLI `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7` quedó apagado: el árbol del modelo en Hugging Face pesa unos 2,6 GB.

**Medidas de esa sesión**, probabilidad de la clase irónica, frase sola:

| Frase | Ironía |
|---|---:|
| El bus llegó tarde. | 0,014 |
| El bus llegó tarde, tío. | 0,178 |
| El bus llegó tarde, güey. | 0,157 |
| El bus llegó tarde, chévere. | 0,931 |
| El bus llegó tarde, ñaño. | 0,782 |
| El bus llegó tarde, asere. | 0,975 |
| Menuda maravilla de servicio. | 0,424 |
| La misma + `#ironia` | 0,993 |
| El servicio funciona bien. | 0,018 |
| La misma + `#ironia` | 0,540 |
| Qué inteligente soy. | 0,997 |
| Claro, porque me sobra el dinero. | 0,993 |
| Excelente, justo lo que necesitaba. | 0,100 |
| git status está limpio. | 0,769 |
| Hay que rotar el secreto. | 0,933 |
| Esa ruta no existe en este repo. | 0,000 |
| Falta un paréntesis. | 0,189 |
| El compilador dice que falta un paréntesis. | 0,975 |

Esto es una sonda de frases, no un benchmark. No se calculó un F1 propio.

**Conclusión que sí queda [H].** El modelo de ironía aprende plantillas y señales de superficie. No ve que el build acaba de fallar. Trata vocativos latinoamericanos ajenos a su entrenamiento como ironía. Algunas frases técnicas inocuas se disparan sin un patrón estable.

**Después de quitar vocativos de borde y hashtags de ironía [H]:**

| Frase | Antes | Después |
|---|---:|---:|
| El bus llegó tarde, chévere. | 0,931 | 0,009 |
| El bus llegó tarde, ñaño. | 0,782 | 0,009 |
| El bus llegó tarde, asere. | 0,975 | 0,009 |
| El servicio funciona bien. `#ironia` | 0,540 | 0,018 |
| Qué inteligente soy, ñaño. | alta | 0,995 |
| Claro, porque me sobra el dinero, güey. | alta | 0,991 |
| Sí, cómo no, parce. | — | 0,850 por suelo de fórmula |
| Excelente, justo lo que necesitaba. | 0,100 | 0,100 |

Los 11 tests de fusión y los de variedad quedaron en verde en ese entorno. No se han vuelto a correr para esta entrega y no forman parte del repositorio.

### 7. Sesgo de IroSvA — 12 de noviembre de 2026

**Fuentes [H]:**

- Ortega-Bueno, Rangel, Hernández Farías, Rosso, Montes-y-Gómez y Medina Pagola, *Overview of the task on irony detection in Spanish variants*, IberLEF 2019, CEUR-WS Vol-2421, `IroSvA_overview.pdf`.
- Tablas de los equipos participantes en el mismo volumen: 2 400 ejemplos de entrenamiento por variedad, 800 irónicos; 600 de prueba, 200 irónicos.
- F1 macro oficial citado en el overview y en la ficha de Google Scholar: España 0,7167, México 0,6803, Cuba 0,6596.
- El overview describe una caída en evaluación cruzada: media intra-variedad 0,6080 frente a una media cruzada cerca de 0,5221. El mejor cruce citado en la extracción fue 0,6106. Esas medias salen del PDF leído el 12 de noviembre; no se releyó el PDF entero para esta recuperación.
- En México se intentó recoger `#ironia` y `#sarcasmo` y se abandonó porque esos hashtags casi no marcan la intención. Aun así el modelo los obedece.
- Anotación: hablantes nativos, cada uno solo su variedad, sin una guía común. El sarcasmo se trató como un caso de ironía. La etiqueta es ironía percibida, no declarada por el autor.
- Oprea y Magdy, *iSarcasm: A Dataset of Intended Sarcasm*, ACL 2020. Modelos con F-score de hasta 0,874 en corpus de terceros bajan a 0,364 cuando etiqueta el autor.
- Ficha de `pysentimiento/robertuito-irony`: macro F1 0,739 ± 0,005 en el benchmark del artículo de pysentimiento. No es el ranking de IberLEF.

**Pendiente:** no hay corpus ecuatoriano. Reentrenar con IroSvA no lo crea.

### 8. Lo que se dijo que seguía y no se hizo

El 12 de noviembre se dejó como siguiente paso el ensamblado del prompt y una llamada a Ollama que devolviera solo texto. **No se implementó.** Tampoco la memoria social ni la suite de los 32 casos. Esta entrega tampoco los implementa.

## Contradicciones encontradas

1. **Sequedad frente a paciencia.** El diseño de noviembre es un ingeniero breve. El contexto del proyecto pide paciencia, calma y discreción, y recuerda que el usuario está aprendiendo. No se anulan. La resolución propuesta está en la investigación ampliada: breve en la tarea técnica, paciente en el aprendizaje, nunca frío con la persona.

2. **Elegancia frente a coloquial ecuatoriano.** Noviembre fijó tuteo y registro ecuatoriano educado, sin forzar modismos. El encargo de diciembre pide elegancia. No son opuestos si elegancia significa precisión y calma, no tratamiento de usted ni frases de mayordomo. Forzar modismos sigue descartado.

3. **Clasificador.** La arquitectura de noviembre proponía que Qwen devolviera JSON. La implementación de prueba usó RoBERTuito más reglas, porque un 4B no debe clasificar y redactar con la misma carga, y porque ya se había medido que la ironía situada se le escapa al modelo de ironía. Las dos pueden convivir: reglas y RoBERTuito clasifican; Qwen solo redacta. No se probó el JSON de Qwen. Sigue siendo una alternativa no medida.

4. **«Implementado» frente a «en el repositorio».** El clasificador existió en un sandbox. El repositorio público, a la revisión `8969ab7c555f24a1848d9b6101140288058b8904`, no lo contiene. Tratarlo como capacidad de JARVIS sería falso.

## Vigencia resumida

| Pieza | Vigencia | Motivo |
|---|---|---|
| Identidad de ingeniero sobrio | Vigente como propuesta | Encaja con §12 y cabe en un 4B |
| Niveles de humor 0–3 | Vigente | Baratos de inyectar y de evaluar |
| Separación lectura / permiso | Vigente y no negociable | Regla de proyecto y de seguridad |
| Capa latina de vocativos | Vigente como mitigación | Medida, no solución del corpus |
| 32 casos | Vigentes, sin ejecutar en Qwen | Siguen siendo el banco |
| Prompt de noviembre | Vigente como borrador | Falta voz, iniciativa y transparencia |
| Memoria social | Incompleta | Solo había reglas de admisión |
| Voz | No investigada en noviembre | Hueco real |
| Iniciativa | Apenas esbozada | Hueco real |
