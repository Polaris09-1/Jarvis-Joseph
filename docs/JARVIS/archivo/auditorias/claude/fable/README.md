# Auditorías de Claude · parte Fable

Informes escritos por Claude en la sesión que diseñó y desarrolló la rama `improvement/full-audit`.
Se publican aquí el 2026-12-03, con el contenido tal como se entregó en su fecha.

| Fecha | Informe | Qué es |
| --- | --- | --- |
| 2026-11-12 | [2026-11-12_jarvis-next/](2026-11-12_jarvis-next/) | Investigación y diseño de JARVIS-NEXT: cinco documentos |
| 2026-11-13 | [2026-11-13_estado-improvement-full-audit.md](2026-11-13_estado-improvement-full-audit.md) | Estado de la rama `improvement/full-audit` en `b848323` |

## Cómo leerlos

**2026-11-12 · Investigación y diseño de JARVIS-NEXT.** Se escribió **sin acceso al código**: la
sesión todavía no podía leer este repositorio privado.

- `AUDITORIA_TECNICA_JARVIS.md` dice que la auditoría del código no se hizo y por qué. No contiene
  hallazgos sobre el código.
- `INVESTIGACION_TECNOLOGIAS_JARVIS.md` es la parte más sólida: licencias y última actividad de 57
  repositorios comprobadas en GitHub ese día, con marcas de verificado, fuente secundaria e
  hipótesis.
- `ARQUITECTURA_JARVIS_NEXT.md`, `ROADMAP_JARVIS_NEXT.md` y `DECISIONES_TECNICAS_JARVIS.md` son
  borradores que el propio texto marca como preliminares.

La implementación posterior no siguió todo lo propuesto. Por ejemplo, la memoria quedó en JSON y no
en SQLite, y todo corre en un proceso en lugar de separar un broker de ejecución.

**2026-11-13 · Estado de `improvement/full-audit`.** Inspección de solo lectura con las pruebas
ejecutadas en ese momento.

## Límite de estos informes

Los escribió la misma sesión que hizo el desarrollo, así que **no son independientes**. La auditoría
independiente del PR #2 ([`../2026-12-03_PR2_integration-full-audit-obsidian.md`](../2026-12-03_PR2_integration-full-audit-obsidian.md))
revisó después la misma base de código y encontró bloqueadores que estos informes no detectaron.
Ante una contradicción, prevalece la auditoría independiente.

El código del que hablan está en la rama `improvement/full-audit`.
