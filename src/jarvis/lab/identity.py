"""Conjunto abierto. Una similitud no es una probabilidad ni concede permisos."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

Vector = list[float]
Gallery = dict[str, dict[str, Vector]]
# Umbrales exploratorios, no validados para una casa o un idioma.
RULES = {"cara": (0.50, 0.08), "voz": (0.55, 0.10)}


def unit(values: Sequence[float]) -> Vector:
    norm = math.hypot(*values)
    if not math.isfinite(norm) or norm < 1e-10:
        raise ValueError("Vector inválido.")
    return [float(v / norm) for v in values]


def cosine(a: Vector, b: Vector) -> float:
    return math.fsum(x * y for x, y in zip(unit(a), unit(b), strict=True))


def template(samples: Sequence[Vector], kind: str) -> Vector:
    if len(samples) < 3:
        raise ValueError("Faltan muestras.")
    normalized = [unit(v) for v in samples]
    for i, current in enumerate(normalized):
        if any(cosine(current, prev) < RULES[kind][0] for prev in normalized[:i]):
            raise ValueError("Muestras inconsistentes. Repite la captura en mejores condiciones.")
    return unit([math.fsum(column) for column in zip(*normalized, strict=True)])


@dataclass(frozen=True)
class Match:
    alias: str | None
    score: float
    reason: str


def identify(query: Vector, gallery: Mapping[str, dict[str, Vector]], kind: str) -> Match:
    threshold, margin = RULES[kind]
    ranked = sorted(
        (
            (cosine(query, profile[kind]), alias)
            for alias, profile in gallery.items()
            if kind in profile
        ),
        reverse=True,
    )
    if not ranked:
        return Match(None, 0, "sin perfiles")
    best, alias = ranked[0]
    if best < threshold:
        return Match(None, best, "desconocido")
    if len(ranked) > 1 and best - ranked[1][0] < margin:
        return Match(None, best, "ambiguo")
    return Match(alias, best, "candidato")


def agreement(face: Match, speaker: Match) -> str:
    if not face.alias or not speaker.alias:
        return "Evidencia insuficiente"
    if face.alias != speaker.alias:
        return "Señales en conflicto"
    return f"Coincidencia tentativa de ambas señales con {face.alias}"
