"""Predicción secuencial sin dependencias de aprendizaje automático."""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass


def positive(*numbers: float) -> None:
    if not all(math.isfinite(v) and v > 0 for v in numbers):
        raise ValueError("Se requieren valores positivos finitos.")


@dataclass(frozen=True)
class Bernoulli:
    """Posterior Beta para un evento binario en ventanas de tiempo comparables."""

    a: float = 1.0
    b: float = 1.0

    def __post_init__(self) -> None:
        positive(self.a, self.b, self.a + self.b)

    @property
    def p(self) -> float:
        return self.a / (self.a + self.b)

    @property
    def sd(self) -> float:
        return math.sqrt(self.p * (1 - self.p) / (self.a + self.b + 1))

    def update(self, event: int) -> Bernoulli:
        if event not in (0, 1):
            raise ValueError("Cada observación debe valer 0 o 1.")
        return Bernoulli(self.a + event, self.b + 1 - event)


def evaluate(events: Iterable[int]) -> dict[str, float]:
    """Pronostica antes de observar. Compara contra 0.5 y persistencia."""
    model = Bernoulli()
    # Dos posteriores condicionales, uno después del 0 y otro después del 1.
    transitions = [Bernoulli(), Bernoulli()]
    previous: int | None = None
    total = naive = conditional = 0.0
    last = 0.5
    n = 0
    for event in events:
        markov = transitions[previous].p if previous is not None else 0.5
        conditional += (event - markov) ** 2
        total += (event - model.p) ** 2
        naive += (event - last) ** 2
        model = model.update(event)
        if previous is not None:
            transitions[previous] = transitions[previous].update(event)
        previous = event
        n += 1
        last = event
    if previous is None:
        raise ValueError("Serie vacía.")
    return dict(
        n=n,
        siguiente=model.p,
        desviacion_p=model.sd,
        brier=total / n,
        siguiente_markov=transitions[previous].p,
        brier_markov=conditional / n,
        brier_persistencia=naive / n,
        brier_fijo=0.25,
    )


@dataclass(frozen=True)
class Trend:
    """Kalman escalar con nivel, pendiente y covarianza 2x2 simétrica."""

    level: float
    rate: float = 0
    xx: float = 1
    xv: float = 0
    vv: float = 1

    def __post_init__(self) -> None:
        if not all(map(math.isfinite, (self.level, self.rate, self.xx, self.xv, self.vv))):
            raise ValueError("Estado no finito.")
        if min(self.xx, self.vv) < 0 or self.xx * self.vv < self.xv**2 - 1e-10:
            raise ValueError("Covarianza inválida.")

    def predict(self, dt: float, q: float) -> Trend:
        """q es la densidad espectral del ruido blanco de aceleración."""
        positive(dt)
        if q < 0 or not math.isfinite(q):
            raise ValueError("Ruido de proceso inválido.")
        return Trend(
            self.level + dt * self.rate,
            self.rate,
            self.xx + 2 * dt * self.xv + dt**2 * self.vv + q * dt**3 / 3,
            self.xv + dt * self.vv + q * dt**2 / 2,
            self.vv + q * dt,
        )

    def correct(self, reading: float, variance: float) -> Trend:
        positive(variance)
        innovation = reading - self.level
        s = self.xx + variance
        return Trend(
            self.level + self.xx / s * innovation,
            self.rate + self.xv / s * innovation,
            self.xx * variance / s,
            self.xv * variance / s,
            self.vv - self.xv**2 / s,
        )

    def exceedance(self, limit: float) -> float:
        """P(nivel latente >= umbral) en este instante, bajo hipótesis gaussiana."""
        if not math.isfinite(limit):
            raise ValueError("Umbral no finito.")
        if self.xx == 0:
            return float(self.level >= limit)
        return math.erfc((limit - self.level) / math.sqrt(2 * self.xx)) / 2


def forecast(
    values: Sequence[float], limit: float, dt: float = 1, q: float = 0.02, variance: float = 1.0
) -> dict[str, float]:
    """Serie regular. RMSE de un paso sin usar valores futuros."""
    if len(values) < 2:
        raise ValueError("Se requieren al menos dos observaciones.")
    positive(variance, dt)
    state = Trend(values[0], xx=variance)
    squared = naive = 0.0
    for old, new in itertools.pairwise(values):
        ahead = state.predict(dt, q)
        squared += (ahead.level - new) ** 2
        naive += (old - new) ** 2
        state = ahead.correct(new, variance)
    future = state.predict(dt, q)
    return dict(
        n=len(values),
        siguiente=future.level,
        desviacion_nivel=math.sqrt(future.xx),
        p_al_menos=future.exceedance(limit),
        pendiente=state.rate,
        rmse=math.sqrt(squared / (len(values) - 1)),
        rmse_persistencia=math.sqrt(naive / (len(values) - 1)),
    )


def wilson(matches: int, n: int) -> tuple[float, float]:
    """Intervalo binomial de Wilson al 95% para ensayos independientes."""
    if not 0 <= matches <= n or n == 0:
        raise ValueError("Recuento inválido.")
    z = 1.959963984540054
    p = matches / n
    middle = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0, (middle - half) / (1 + z * z / n)), min(1, (middle + half) / (1 + z * z / n))
