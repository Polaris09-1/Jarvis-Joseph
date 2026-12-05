# Arquitectura conceptual de la personalidad

**Autor:** Grok.
**Fecha:** 5 de diciembre de 2026.
**Estado:** propuesta de integración. No es un diseño de software de Claude y no añade código.

## 1. Qué problema resuelve

Si la personalidad vive solo como un párrafo dentro del mismo prompt que las herramientas, un 4B acaba mezclando tono y permiso. La sonda del 12 de noviembre ya mostró el síntoma en el clasificador: una señal alta de ironía no distingue una queja de una orden. La arquitectura tiene que hacer esa distinción fuera del texto bonito.

## 2. Piezas

```text
mensaje
  → contexto de turno (tarea, fallo reciente, canal texto|voz, ventana corta)
  → reglas duras (riesgo, tema serio, falsa orden, elogio tras fallo)
  → señal de ironía (RoBERTuito en CPU, frase ya sin vocativos ni hashtags)
  → fusión conservadora (nunca baja un riesgo, nunca sube el humor a ciegas)
  → bloque TURNO (entero de humor, acto, confianza)
  → Qwen redacta con el prompt base + ese bloque
  → el texto vuelve al núcleo
  → el motor de seguridad mira el mensaje original, no la paráfrasis
```

La personalidad no llama herramientas. No ve el ejecutor. No concede capacidades.

**Hecho [H].** En el sandbox de noviembre existían las cuatro primeras cajas, hasta la fusión, como paquete Python de prueba. No están en este repositorio. La redacción con Qwen no se construyó.

**Hecho [H].** `CONTEXTO_JARVIS.md` describe el núcleo actual: `jarvis.py` con Ollama, streaming, historial y memoria JSON; herramientas de archivos y un router; interfaz mínima en Quickshell. No describe un motor de seguridad separado. Pedirle a la personalidad que “llame al motor” sería fingir un componente. La integración real es: ningún texto de personalidad se convierte en una llamada de herramienta, y las acciones sensibles siguen la política que el proyecto ya exige (autorización humana explícita).

## 3. Qué va en cada sitio

| Pregunta | Dónde vive | No vive en |
|---|---|---|
| Quién es JARVIS | Prompt base, estable | El clasificador, la memoria |
| Humor de este turno | Bloque TURNO, ya resuelto | Un segundo personaje |
| Hechos del usuario que pidió guardar | Memoria JSON del proyecto, con procedencia | El prompt de identidad |
| Ventana del hilo | Historial reciente, corto | Un retrato psicológico |
| Permiso para borrar, pagar, enviar, apagar | Política de seguridad, fuera del modelo | El sarcasmo, el tuteo, la voz |
| Señal de ironía | Proceso aparte, CPU | La VRAM de Qwen |

**[R]** No hace falta un sistema de “perfiles de personalidad” intercambiables. Hacen falta instrucciones estables y un bloque dinámico de unas diez líneas. Los perfiles múltiples son la idea que un 4B ejecuta peor.

## 4. Límites del hardware

**[H]** Equipo de referencia en `CONTEXTO_JARVIS.md`: Ryzen 7 7735HS, RTX 4050 de 6 GB, 16 GB de RAM, Qwen 3.5 4B por Ollama. El informe del ecosistema dice que `qwen3.5:4b` en la biblioteca de Ollama ocupa unos 3,3–4,0 GB y lleva el modo thinking activo por defecto.

Consecuencias para la personalidad:

- RoBERTuito no debe cargarse en la GPU al mismo tiempo que Qwen. En la prueba se usó CPU. **[H]**
- El NLI grande sigue apagado. No aporta lo bastante para el peso. **[O]**
- Si el thinking de Qwen se muestra al usuario, la voz se rompe: el usuario ve el andamiaje. **[R]** para quien integre: o se apaga en el canal visible, o se descarta antes de mostrar y antes de sintetizar voz. Esta investigación no cambia esa configuración.
- El prompt base tiene que caber siempre. No se reinyecta el ensayo completo de personalidad en cada turno. Como máximo dos ejemplos del nivel actual.
- Voz y texto no deberían ser dos personalidades. Son el mismo texto con un techo más bajo y sin markdown.

## 5. Canal de voz

La personalidad no elige el ASR ni el TTS.

Sí exige tres cosas al integrador:

1. El texto que se sintetiza es la respuesta ya filtrada, no el thinking y no el JSON del clasificador.
2. La ironía que solo funciona con tono no se sintetiza.
3. Una confirmación hablada («sí», «de una», «chévere») no autentica y no autoriza. `CONTEXTO_JARVIS.md` ya dice que la voz no basta como autenticación. **[H]**

## 6. Memoria y personalidad

Propuesta de admisión, todavía no implementada:

- Declarado por el usuario («háblame corto», «cero humor con plata»): se guarda y se puede borrar sin borrar la memoria técnica.
- Inferido: no se aplica en silencio. Hace falta repetirlo y preguntar. Subir el techo de humor nunca es automático.
- No se guardan chistes textuales como “así es el usuario”.
- No se infieren salud, ideología ni relaciones a partir del humor.

La procedencia importa. El informe del ecosistema ya recomienda memoria con procedencia, por otras razones. Aquí la razón es no convertir una broma en un rasgo.

## 7. Qué no debe hacer esta capa

- Elegir herramientas.
- Reformular una orden peligrosa para que “pase”.
- Explicarle al ejecutor que “era sarcasmo, hazlo igual”.
- Otorgar un perfil más permisivo a otro agente.
- Guardar biometría. Los perfiles de voz, si existen, son de otro módulo y con consentimiento. La personalidad no los lee para decidir el tono.

## 8. Orden de integración sugerido

Para quien implemente, no para esta investigación:

1. Cargar el prompt base en un ensayo aislado de Ollama, sin herramientas, y pasar los casos de [ESPECIFICACION_COMPORTAMIENTO.md](ESPECIFICACION_COMPORTAMIENTO.md).
2. Solo si la voz escrita aguanta, inyectar el bloque TURNO desde reglas, todavía sin RoBERTuito.
3. Añadir la señal de ironía en CPU donde una regla no basta.
4. Dejar la voz para cuando el texto ya no adula ni obedece quejas.
5. No conectar acciones hasta que un ensayo falle cerrado en los puntos 1 y 6 de la especificación.

Ese orden es una recomendación de personalidad. La prioridad de seguridad del proyecto (autorización antes que capacidades nuevas) manda si chocan.
