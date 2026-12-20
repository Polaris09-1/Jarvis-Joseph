"""Catálogo de lectura local. El usuario elige un número, nunca una ruta."""

from __future__ import annotations

import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PAGE = 2200
CATALOG = (
    "docs/JARVIS/README.md",
    "CONTINUAR_EN_CODEX.md",
    "JARVIS.md",
    "docs/research/LABORATORIO.md",
    "docs/development/estado.md",
    "docs/architecture/arquitectura.md",
    "docs/security/seguridad.md",
    "CONTEXTO_JARVIS.md",
    "README.md",
    "docs/development/desarrollo.md",
    "THIRD_PARTY_NOTICES.md",
    "docs/research/INVESTIGACION_ASTRYX_JARVIS.md",
    "docs/research/INVESTIGACION_ECOSISTEMA_JARVIS.md",
    "OBSIDIAN.md",
    "docs/entregas/integracion-full-audit-obsidian.md",
    "docs/JARVIS/archivo/auditorias/claude/2026-12-03_PR2_integration-full-audit-obsidian.md",
    "docs/JARVIS/archivo/auditorias/claude/README.md",
    "docs/JARVIS/archivo/auditorias/claude/fable/2026-11-12_jarvis-next/ARQUITECTURA_JARVIS_NEXT.md",
    "docs/JARVIS/archivo/auditorias/claude/fable/2026-11-12_jarvis-next/AUDITORIA_TECNICA_JARVIS.md",
    "docs/JARVIS/archivo/auditorias/claude/fable/2026-11-12_jarvis-next/DECISIONES_TECNICAS_JARVIS.md",
    "docs/JARVIS/archivo/auditorias/claude/fable/2026-11-12_jarvis-next/INVESTIGACION_TECNOLOGIAS_JARVIS.md",
    "docs/JARVIS/archivo/auditorias/claude/fable/2026-11-12_jarvis-next/ROADMAP_JARVIS_NEXT.md",
    "docs/JARVIS/archivo/auditorias/claude/fable/2026-11-13_estado-improvement-full-audit.md",
    "docs/JARVIS/archivo/auditorias/claude/fable/README.md",
    "docs/JARVIS/archivo/auditorias/claude/investigaciones/2026-11-13_estado-global/ESTADO_GLOBAL_JARVIS_2026-11-13.md",
    "docs/JARVIS/archivo/auditorias/claude/investigaciones/2026-11-15_fly-lab/AUDITORÍA_FLY_LAB.md",
    "docs/JARVIS/archivo/auditorias/claude/investigaciones/2026-11-15_fly-lab/COMPARACIÓN_FLY_LAB_JARVIS.md",
    "docs/JARVIS/archivo/auditorias/claude/investigaciones/2026-11-15_fly-lab/CONCLUSIONES_Y_PRIORIDADES.md",
    "docs/JARVIS/archivo/auditorias/claude/investigaciones/2026-11-15_fly-lab/DISEÑO_ARQUITECTÓNICO.md",
    "docs/JARVIS/archivo/auditorias/claude/investigaciones/2026-11-15_fly-lab/PROPUESTAS_ALGORÍTMICAS_JARVIS.md",
    "docs/JARVIS/archivo/docs/investigaciones/antecedentes/GUIA_JARVIS_INICIAL.md",
    "docs/JARVIS/archivo/docs/investigaciones/gemini/INVESTIGACION_SEGURIDAD_ANTIGRAVITY.md",
    "docs/JARVIS/archivo/docs/investigaciones/gemini/README.md",
    "docs/JARVIS/archivo/docs/investigaciones/gemini/REGISTRO_RECUPERACION_SESIONES.md",
    "docs/JARVIS/archivo/docs/investigaciones/grok/ARQUITECTURA_PERSONALIDAD.md",
    "docs/JARVIS/archivo/docs/investigaciones/grok/ESPECIFICACION_COMPORTAMIENTO.md",
    "docs/JARVIS/archivo/docs/investigaciones/grok/INVESTIGACION_PERSONALIDAD_JARVIS.md",
    "docs/JARVIS/archivo/docs/investigaciones/grok/PROMPT_PERSONALIDAD_JARVIS.md",
    "docs/JARVIS/archivo/docs/investigaciones/grok/README.md",
    "docs/JARVIS/archivo/docs/investigaciones/grok/RECUPERACION_INVESTIGACION_ANTERIOR.md",
    "docs/JARVIS/archivo/docs/investigaciones/grok/REGISTRO_INVESTIGACIONES.md",
)


def title(name: str) -> str:
    if name in ("docs/JARVIS/README.md", "JARVIS.md"):
        return "Friday" if name.endswith("README.md") else "Panel de Friday"
    path = Path(name)
    label = path.stem if path.stem != "README" else path.parent.name or "Guía general"
    return label.replace("_", " ")


def read(index: int) -> str:
    if index < 1 or index > len(CATALOG):
        raise ValueError("Consulta los números con /proyecto.")
    path = ROOT / CATALOG[index - 1]
    if path.resolve() != path or not path.is_file() or path.stat().st_size > 500_000:
        raise ValueError("Documento no disponible en esta copia del proyecto.")
    return path.read_text(encoding="utf-8")


def normalize(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c)
    )


def show(command: str, arg: str) -> str:
    if command == "/doc":
        parts = arg.split()
        if not 1 <= len(parts) <= 2 or not all(x.isdecimal() and len(x) <= 4 for x in parts):
            raise ValueError("Usa /doc 1 o /doc 1 2 para la segunda página.")
        index = int(parts[0])
        data = read(index)
        page = int(parts[1]) if len(parts) == 2 else 1
        count = max(1, (len(data) + PAGE - 1) // PAGE)
        if not 1 <= page <= count:
            raise ValueError(f"Elige una página entre 1 y {count}.")
        after = f"\n\nSiguiente · /doc {index} {page + 1}" if page < count else ""
        return (
            f"Documento {index} · {page}/{count}\n\n"
            + data[(page - 1) * PAGE : page * PAGE]
            + after
        )
    if command == "/buscar":
        term = normalize(arg.strip())
        if not 2 <= len(term) <= 100:
            raise ValueError("Usa /buscar seguido de 2 a 100 caracteres.")
        matches = []
        for i, name in enumerate(CATALOG, 1):
            data = read(i)
            pos = normalize(data).find(term)
            if pos >= 0:
                excerpt = " ".join(data[max(0, pos - 34) : pos + 72].split())
                matches.append(f"/doc {i} {pos // PAGE + 1} · {title(name)}\n…{excerpt}…")
        return "\n\n".join(matches) or "Sin coincidencias en el proyecto."
    intro = (
        "Documentación local · /doc 1 para abrir la guía.\n"
        "/buscar Kalman para encontrar un tema.\n"
        "Desde el 16 son antecedentes históricos.\n"
    )
    return intro + "\n".join(f"{i} · {title(name)}" for i, name in enumerate(CATALOG, 1))
