# Auditorías de Claude

Carpeta reservada para las auditorías independientes que hace Claude sobre este repositorio.
Ningún otro proceso ni otra IA escribe aquí, y estas auditorías no modifican código del proyecto.

Reglas de la carpeta:

- Un archivo por auditoría: `AAAA-MM-DD_<objeto-auditado>.md`.
- Una auditoría publicada no se reescribe. Si se repite tras correcciones, se añade un archivo nuevo
  que enlaza al anterior.
- Cada informe indica qué se verificó de verdad y qué no se pudo inspeccionar.

## Índice

| Fecha | Objeto | Veredicto | Informe |
| --- | --- | --- | --- |
| 2026-12-03 | PR #2 `integration/full-audit-obsidian` → `main` (a23509e) | No apto todavía; apto con condiciones (A1-A3) | [2026-12-03_PR2_integration-full-audit-obsidian.md](2026-12-03_PR2_integration-full-audit-obsidian.md) |
| 2026-11-12 | Diseño de JARVIS-NEXT: investigación de tecnologías, arquitectura, hoja de ruta y decisiones. Escrito sin acceso al código | Auditoría del código no realizada (sin acceso al repositorio); diseño en borrador | [fable/2026-11-12_jarvis-next/](fable/2026-11-12_jarvis-next/) (parte Fable, 5 documentos) |
| 2026-11-13 | Rama `improvement/full-audit` (b848323) frente a `main` (86962da). Autoevaluación de la sesión que la desarrolló | 330 pruebas en verde; tres debilidades de la política sin corregir; sin prueba con Ollama real ni escritorio; no lista para `main` | [fable/2026-11-13_estado-improvement-full-audit.md](fable/2026-11-13_estado-improvement-full-audit.md) (parte Fable) |

## Investigaciones históricas

Son documentos de investigación que Claude entregó antes en el proyecto. Se publican aquí el 2026-12-03 **sin cambios** (copias idénticas a las originales) para que se puedan revisar junto a las auditorías. Describen el proyecto **en su fecha**: lo que ha cambiado después se anota en la tabla de vigencia de abajo, en lugar de reescribirlos.

| Fecha | Documento | Qué es | Base que examinó |
| --- | --- | --- | --- |
| 2026-11-15 | [investigaciones/2026-11-15_fly-lab/](investigaciones/2026-11-15_fly-lab/) (5 documentos) | Auditoría de Fly Lab (`Apolotary/fly-lab`, `631ada7`) y lo que JARVIS puede aprender de él: comparación, propuestas algorítmicas P1-P8, diseño arquitectónico y prioridades. Todo lo que propone es **[P]**: no hay nada implementado | JARVIS según el estado global del 2026-11-13 (`b848323`), sin acceso al código |
| 2026-11-13 | [investigaciones/2026-11-13_estado-global/ESTADO_GLOBAL_JARVIS_2026-11-13.md](investigaciones/2026-11-13_estado-global/ESTADO_GLOBAL_JARVIS_2026-11-13.md) | Estado global consolidado: decisiones, arquitectura prevista frente a implementada, contradicciones y prioridades | Rama `improvement/full-audit` en `b848323`; `main` en `86962da` |
| 2026-11 (sin fecha exacta) | `docs/investigaciones/INVESTIGACION_ASTRYX_JARVIS.md` y `docs/investigaciones/INVESTIGACION_ECOSISTEMA_JARVIS.md` | Investigaciones de Astryx y del ecosistema | **No se duplican aquí**: ya están en el repositorio, idénticas byte a byte. En `main` viven en `docs/investigaciones/`; el PR #2 las mueve a `docs/research/` |

El estado global del 2026-11-13 de esta sección y el informe de la parte Fable de la misma fecha ([fable/2026-11-13_estado-improvement-full-audit.md](fable/2026-11-13_estado-improvement-full-audit.md)) son documentos distintos sobre la misma revisión (`b848323`), escritos en sesiones diferentes. Coinciden en lo esencial: 330 pruebas en verde, motor sólido para herramientas de archivos, sin prueba con Ollama real ni escritorio, y JARVIS capaz de modificar su propio código con una confirmación simple.

### Vigencia: qué ha cambiado desde estos documentos

| Lo que dicen | Situación a 2026-12-03 | Fuente |
| --- | --- | --- |
| `main` está en `86962da` y el desarrollo va en `improvement/full-audit` (`b848323`) | `main` está en `8969ab7` (añade `OBSIDIAN.md`). `improvement/full-audit` se integró en la rama `integration/full-audit-obsidian` (`a23509e`), pendiente en el PR #2 | Auditoría del 2026-12-03 |
| Rutas como `tools/router.py`, `security/` o `ai/` | En el PR #2 viven bajo `src/jarvis/` (por ejemplo `src/jarvis/tools/router.py`) | PR #2 |
| Estado global §6, hallazgos 1-2: el texto del modelo y las rutas se imprimen como marcado de Rich (caída y confirmación que no muestra la ruta real) | **Sigue sin corregir** en `a23509e`. Reproducido de nuevo: es el bloqueador A2 | Auditoría del 2026-12-03, A2 |
| JARVIS puede modificar su propio código y scripts con R2 (estado global y parte Fable) | **Sigue sin corregir** en `a23509e`; ampliado a `jarvis.conf`, `niri/jarvis.kdl` y `.zshenv` | Auditoría del 2026-12-03, B1 |
| Estado global, C5: solo se pudo confirmar la suite en Python 3.13 | Confirmado también en 3.11 (330 pruebas); 3.14 solo lo declara el autor | Auditoría del 2026-12-03 |
| Fortalezas del motor, sin objeciones sobre lo que muestra la confirmación | La confirmación no muestra el contenido que se escribe (A1) y el presupuesto de 4096 tokens no cuenta los resultados de herramientas (A3). Ninguno de los dos documentos lo detectó | Auditoría del 2026-12-03, A1 y A3 |
| Comparación y diseño de Fly Lab: JARVIS descrito con base en el estado global, sin acceso al código | Las propuestas P1-P8 siguen siendo solo propuestas; nada de ellas está en el PR #2 | PR #2 |
| Estado global §4, C1-C3 (YOLO, base de datos en la nube, repositorio "JARVIS-NEXT" en `CONTEXTO_JARVIS.md`) | No revisado de nuevo en esta publicación; `CONTEXTO_JARVIS.md` cambió en el PR #2 | Pendiente |

Estos documentos no forman parte de la sincronización con Obsidian que describe `OBSIDIAN.md`, que solo lee `README.md`, `CONTEXTO_JARVIS.md`, `JARVIS.md` y `docs/`.
