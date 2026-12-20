"""Segmentación incremental de la respuesta. Nunca se envían tokens sueltos a Piper."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator

# El índice en el texto original debe seguir siendo válido después de ocultar código.
_SKIP = re.compile(r"```.*?(?:```|\Z)|`[^`]*(?:`|\Z)|https?://\S+", re.S | re.I)
_END = re.compile(r"""[.!?;…]+["'»”)]*(?=\s|$|[¡¿])""")
_SHORT = re.compile(
    r"\b(?:sra?|srta|dr[a]?|prof|ud[s]?|pág|núm|aprox|ej|etc|av|tel|p|[A-Z])\.$", re.I
)
LIMIT = 390


def _clean(text: str) -> str:
    text = re.sub(r"[*_#\[\]<>|~`]", " ", text)
    text = re.sub(r"\bfriday\b", "Fráidei", text, flags=re.I)
    text = re.sub(r"°\s*C\b", " grados Celsius", text)
    return " ".join(text.split())


def spoken(text: str) -> str:
    """Vista previa acotada. El lector divide textos extensos sin omitir el resto."""
    text = _clean(_SKIP.sub(" ", text))
    if len(text) > 420:
        text = text[:LIMIT].rsplit(" ", 1)[0] + ". Continúo en pantalla."
    return text


def _parts(text: str) -> Iterator[str]:
    # Solo para oraciones patológicas sin punto. Preferir un límite de cláusula.
    while len(text) > LIMIT:
        cut = max(text.rfind(sep, 0, LIMIT) for sep in (", ", ": ", " — "))
        if cut < LIMIT // 2:
            cut = text.rfind(" ", 0, LIMIT)
        cut = cut + 1 if cut > 0 else LIMIT
        yield text[:cut].strip()
        text = text[cut:].lstrip()
    if text and any(c.isalnum() for c in text):
        yield text


def sentences(deltas: Iterable[str]) -> Iterator[str]:
    """Conserva puntuación y fragmentos incompletos entre entregas del modelo."""
    pending = ""
    for delta in deltas:
        deferred = pending.endswith(".")
        pending += delta
        if not deferred and not any(c in delta for c in ".?!;…"):
            continue
        visible = _SKIP.sub(lambda m: " " * len(m[0]), pending)
        start = 0
        for stop in _END.finditer(visible):
            segment = visible[start : stop.end()]
            if stop[0] == ".":
                if _SHORT.search(segment) and not segment.lower().endswith("°c."):
                    continue
                # Una entrega posterior puede completar 3.14 o una versión.
                if stop.end() == len(visible) and segment[-2:-1].isdigit():
                    continue
            yield from _parts(_clean(segment))
            start = stop.end()
        pending = pending[start:]
    yield from _parts(_clean(_SKIP.sub(" ", pending)))
