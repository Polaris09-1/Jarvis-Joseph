# Registro de investigaciones — Grok

**Autor:** Grok.
**Repositorio inspeccionado:** `Polaris09-1/Jarvis-Joseph`, `HEAD` `8969ab7c555f24a1848d9b6101140288058b8904`, 5 de diciembre de 2026.
**Rama publicada:** `investigacion/grok-personalidad`, creada desde `main` el 5 de diciembre de 2026. `main` no se modifica desde esta investigación. El pull request, si se abre, no se fusiona.

## Cronología

| Fecha | Qué ocurrió | Dónde quedó |
|---|---|---|
| 11 nov 2026 | Diseño de identidad, personalidad, inteligencia social, arquitectura conceptual, prompt y 32 casos | Conversación y archivos de un sandbox. No estaban en git |
| 12 nov 2026 | Medición de `pysentimiento/robertuito-irony` y mitigación de vocativos latinoamericanos. 18 tests en ese sandbox | Igual, fuera del repositorio |
| 11 nov 2026 | Informes de ecosistema y de Astryx, de otra línea de investigación | `docs/investigaciones/`. No son trabajo de personalidad y no se reescribieron |
| 5 dic 2026 | Recuperación, auditoría y ampliación (voz, iniciativa, referencias, transparencia). Publicación en `investigacion/grok-personalidad` | Esta carpeta |

## Fuentes

- Conversación de diseño del 11 y 12 de noviembre de 2026. No hay otra conversación de Grok sobre JARVIS en el material disponible.
- `CONTEXTO_JARVIS.md` de este repositorio, en especial §3, §4 y §12.
- Ortega-Bueno et al., overview de IroSvA, IberLEF 2019, CEUR-WS Vol-2421: <https://ceur-ws.org/Vol-2421/IroSvA_overview.pdf>
- Artículos de equipos en el mismo volumen (tablas de 2 400/800 y 600/200).
- Oprea y Magdy, *iSarcasm*, ACL 2020: <https://aclanthology.org/2020.acl-main.118/>
- Ficha de modelo: <https://huggingface.co/pysentimiento/robertuito-irony>
- Ficha NLI, no usada en runtime: <https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7>
- `docs/investigaciones/INVESTIGACION_ECOSISTEMA_JARVIS.md`, solo para el dato de que Qwen 3.5 4B en Ollama ocupa unos 3,3–4,0 GB y trae thinking por defecto. Ese informe no es una fuente de personalidad.

## Decisiones de esta carpeta

- No se copió el código del sandbox al repositorio.
- No se declaró aprobada la personalidad. §12 del contexto dice que falta validarla con el usuario.
- La identidad de noviembre se conserva y se corrige en tres puntos: paciencia al aprender, voz más literal que el texto, iniciativa de una sola frase.
- IroSvA no se usa para entrenar nada.

## Pendiente

- Ensayo ciego del prompt v2 con `qwen3.5:4b`, sin herramientas.
- Pasar los 32 casos de noviembre y los de la especificación. Anotar fallos literales, no impresiones.
- Confirmar con el usuario si el registro sobrio le sirve o lo siente frío.
- Saber qué TTS hay instalado antes de afinar la voz. Hoy es **[NC]**.
- Recién después, y en otra responsabilidad, integrar el bloque TURNO sin darle herramientas a la personalidad.
