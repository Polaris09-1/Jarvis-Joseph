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
