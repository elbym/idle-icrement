"""Liniendiagramm aus Braille-Zeichen (ohne curses, damit es testbar bleibt).

Jedes Zeichen ist ein Raster aus 2 × 4 Punkten. Ein Diagramm mit
``width`` × ``height`` Zeichen hat also 2·width × 4·height Punkte.
"""

from __future__ import annotations

import math
from typing import Callable

# Bit des Braille-Punkts an (Spalte dx, Zeile dy) innerhalb eines Zeichens
_DOTS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))
BRAILLE_BASE = 0x2800

Series = Callable[[float], "float | None"]   # Wert zur Zeit t, None = keine Daten


def plot(series: list[Series], width: int, height: int,
         x0: float, x1: float, y0: float, y1: float) -> list[list[tuple[str, int]]]:
    """Zeichnet die Reihen ins Raster.

    Gibt Zeilen von oben nach unten zurück; jede Zelle ist (Zeichen, Reihe).
    Reihe ist der Index der zuletzt gezeichneten Reihe in dieser Zelle oder -1
    für leer. Spätere Reihen liegen also oben (für die Farbe).
    """
    cells = [[0] * width for _ in range(height)]
    owner = [[-1] * width for _ in range(height)]
    px_w, px_h = width * 2, height * 4
    if x1 <= x0:
        x1 = x0 + 1
    if y1 <= y0:
        y1 = y0 + 1

    def to_py(v: float) -> int:
        frac = (v - y0) / (y1 - y0)
        return max(0, min(px_h - 1, round((1 - frac) * (px_h - 1))))

    for si, f in enumerate(series):
        prev = None
        for px in range(px_w):
            t = x0 + (x1 - x0) * px / max(1, px_w - 1)
            v = f(t)
            if v is None:
                prev = None
                continue
            py = to_py(v)
            # senkrechte Lücken zum vorigen Punkt füllen, damit die Linie durchgeht
            lo, hi = (py, py) if prev is None else (min(prev, py), max(prev, py))
            for y in range(lo, hi + 1):
                cy, cx = y // 4, px // 2
                cells[cy][cx] |= _DOTS[y % 4][px % 2]
                owner[cy][cx] = si
            prev = py
    return [[(chr(BRAILLE_BASE + c) if c else " ", owner[r][i]) for i, c in enumerate(row)]
            for r, row in enumerate(cells)]


def interpolate(points: list[tuple[float, float]]) -> Series:
    """Reihe aus (t, Wert)-Punkten mit linearer Interpolation (aufsteigende t)."""
    def f(t: float) -> float | None:
        if not points or t < points[0][0] or t > points[-1][0]:
            return None
        lo, hi = 0, len(points) - 1
        while hi - lo > 1:  # binäre Suche
            mid = (lo + hi) // 2
            if points[mid][0] <= t:
                lo = mid
            else:
                hi = mid
        (ta, va), (tb, vb) = points[lo], points[hi]
        if tb == ta:
            return vb
        return va + (vb - va) * (t - ta) / (tb - ta)
    return f


# --- Logarithmische Achse ------------------------------------------------------
#
# Werte ab 0 sind erlaubt, deshalb wird log10(1 + v) aufgetragen.

def log_scale(v: float) -> float:
    return math.log10(1.0 + max(0.0, v))


def log_series(f: Series) -> Series:
    def g(t: float) -> float | None:
        v = f(t)
        return None if v is None else log_scale(v)
    return g


def log_ticks(v0: float, v1: float, min_ticks: int = 3) -> list[float]:
    """Runde Beschriftungswerte im Bereich [v0, v1]: 10er-Potenzen, bei Bedarf auch 2er und 5er."""
    for steps in ((1,), (1, 3), (1, 2, 5)):
        ticks = [0.0] if v0 <= 0 else []
        p = 1.0
        while p <= v1:
            ticks += [p * s for s in steps if v0 <= p * s <= v1]
            p *= 10
        if len(ticks) >= min_ticks:
            break
    return ticks
