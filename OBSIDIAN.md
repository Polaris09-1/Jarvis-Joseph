# Notas de Jarvis en Obsidian

Instrucciones para **Claude Code en la terminal de Joseph**. Las demás IAs que trabajan en Jarvis
solo editan este repo; Claude Code lee el repo y pasa lo importante a la bóveda de Obsidian.

```
Otras IAs ──editan──▶ repo Jarvis ──lee──▶ Claude Code ──escribe──▶ bóveda Obsidian
```

## Dónde está la bóveda

```
/home/joseph/obsidian/polarjarv/
```

Es una carpeta normal de archivos `.md`. Obsidian muestra solo lo que se escribe ahí; no hace falta abrir Obsidian.

## Qué carpetas puedes tocar

Escribe **solo** dentro de `polarjarv/ia/`. Todo lo que esté fuera de `ia/` (por ejemplo `Ideas.md`)
son notas de Joseph: se pueden leer y enlazar, pero **nunca editar, mover ni borrar**.

```
polarjarv/
├── Ideas.md                     ← de Joseph (no tocar)
└── ia/
    ├── resumen.md               ← qué es Jarvis hoy y en qué estado está (se reescribe)
    ├── arquitectura.md          ← cómo se conectan las piezas (src/jarvis/, integracion/, Ollama; ver docs/architecture/arquitectura.md)
    ├── investigaciones/         ← una nota corta por cada archivo de docs/research/
    ├── bitacora/                ← una nota por sesión: AAAA-MM-DD-tema.md
    ├── pendientes.md            ← tareas abiertas con casillas: - [ ] tarea
    └── ultima-sincronizacion.md ← commit del repo que ya se pasó a la bóveda
```

Si una carpeta o archivo no existe, créalo.

## Cómo sincronizar (cuando Joseph lo pida)

1. `git pull` en el repo de Jarvis.
2. Lee `ia/ultima-sincronizacion.md` para saber el último commit ya revisado.
   Si no existe, es la primera vez: lee `README.md`, `CONTEXTO_JARVIS.md`, `JARVIS.md` y `docs/` (`architecture/`, `development/`, `security/`, `research/`).
3. Mira qué cambió desde ese commit: `git log --oneline <commit>..HEAD` y `git diff --stat <commit>..HEAD`.
4. Actualiza las notas de `ia/` según lo que cambió y escribe una entrada nueva en `ia/bitacora/`.
5. Guarda el commit actual (`git rev-parse --short HEAD`) en `ia/ultima-sincronizacion.md`.
6. Dile a Joseph en 3–5 líneas qué notas cambiaste.

## Cómo escribir las notas

- En español, claro y corto. Son notas para entender el proyecto, no copias del código.
- **Resume, no copies.** Si algo está en el repo, enlaza la ruta (`src/jarvis/tools/router.py`) en vez de pegar el archivo.
- Para enlazar entre notas usa `[[nombre-de-la-nota]]` (sin `.md`). Ej.: `ver [[arquitectura]]`.
- Al inicio de cada entrada de bitácora: **qué cambió**, **qué archivos**, **qué quedó pendiente**.
- Nada de contraseñas, tokens, claves ni contenido de `.env`.

## Lo que no debes hacer

- No metas la bóveda dentro de este repo ni hagas commit de nada de `polarjarv/`.
- No edites `.obsidian/` (es la configuración de Obsidian de Joseph).
- No borres notas de `ia/` sin preguntar; si algo quedó viejo, márcalo como obsoleto.
