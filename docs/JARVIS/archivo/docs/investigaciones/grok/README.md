# Investigaciones de Grok — personalidad de JARVIS

**Autor:** Grok.
**Sección:** `docs/investigaciones/grok/`.
**Estado:** propuesta de investigación. No es la personalidad aprobada del proyecto. `CONTEXTO_JARVIS.md` §12 dice que la personalidad definitiva todavía debe diseñarse y validarse con el usuario.
**No modifica** código, `main`, ni los informes de otras investigaciones.

## Qué hay aquí

| Documento | Para qué sirve |
|---|---|
| [RECUPERACION_INVESTIGACION_ANTERIOR.md](RECUPERACION_INVESTIGACION_ANTERIOR.md) | Lo que se hizo el 11 y 12 de noviembre de 2026, qué se midió y qué no está en este repositorio |
| [INVESTIGACION_PERSONALIDAD_JARVIS.md](INVESTIGACION_PERSONALIDAD_JARVIS.md) | Auditoría, referencias, identidad ampliada, voz, iniciativa y evolución |
| [ESPECIFICACION_COMPORTAMIENTO.md](ESPECIFICACION_COMPORTAMIENTO.md) | Reglas de tono, humor y situaciones, con ejemplos |
| [ARQUITECTURA_PERSONALIDAD.md](ARQUITECTURA_PERSONALIDAD.md) | Cómo separar personalidad, memoria, contexto y seguridad en el núcleo real |
| [PROMPT_PERSONALIDAD_JARVIS.md](PROMPT_PERSONALIDAD_JARVIS.md) | Instrucciones base propuestas para Qwen. No están desplegadas |
| [REGISTRO_INVESTIGACIONES.md](REGISTRO_INVESTIGACIONES.md) | Fechas, fuentes y cambios |

## Lectura mínima

1. Recuperación, para no tomar como hecho lo que solo se propuso.
2. Especificación de comportamiento, si se va a probar la voz.
3. Prompt, si se va a hacer un ensayo con Ollama.
4. Arquitectura, si Claude va a integrar la capa sin darle permisos.

## Etiquetas

| Etiqueta | Significado |
|---|---|
| **[H]** | Hecho verificado en esta investigación, en una fuente citada o en el repositorio |
| **[O]** | Criterio razonado, no medido |
| **[R]** | Recomendación |
| **[P]** | Propuesta no implementada y no aprobada |
| **[NC]** | No confirmado |

## Fuera de alcance

Arquitectura de software, elección de ASR/TTS, GUI y el motor de seguridad. Esas líneas están en `CONTEXTO_JARVIS.md`, en `docs/investigaciones/INVESTIGACION_ECOSISTEMA_JARVIS.md` y en el trabajo de Claude. Aquí solo se dice qué debe respetar la personalidad.
