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


# --- Fortschrittsbalken aus Blockelementen (U+2580–U+259F) -------------------
BLOCK_VOLL = "█"
BLOCK_LEER = "░"
_ACHTEL = " ▏▎▍▌▋▊▉"   # Index = Achtel des Feldes; 0 kommt nicht vor (dann ░)
SCHATTEN = "░▒▓█"     # hell → voll; Index = Helligkeit 0…3
# Läuft eine Runde schneller ab als RUNDE_SICHTBAR_S oder als so viele Bilder,
# springt der Füllstand nur noch unruhig hin und her: Dann ist der Balken voll,
# und eine Welle pendelt darin (Sinus). Unter BLOCK_AB Runden/s aus ASCII-Zeichen
# (FRUEH_STUFEN), danach aus Schattierungen (LAUF_STUFEN, nach dem Grenzbruch).
RUNDE_SICHTBAR_S = 2.0
RUNDE_SICHTBAR_BILDER = 8
# Füllbalken-Phase am Anfang: In den ersten FUELL_ASC Ascensions (alle zusammen)
# bleibt der Balken ein Füllbalken. Ist eine Runde zu kurz, füllt er sich einmal
# je Paket aus N Runden (N eine Zweierpotenz), sodass eine Füllung etwa
# fuell_dauer() Sekunden dauert: anfangs FUELL_S_START, alle FUELL_SCHRITT
# Ascensions etwas weniger, zuletzt FUELL_S_ENDE.
FUELL_ASC = 100
FUELL_SCHRITT = 10
FUELL_S_START = 8.0
FUELL_S_ENDE = 2.0
# Frühe Stufen, eine je halbe Zehnerpotenz, schnellste zuerst:
# (ab Runden/s, Grundmuster (gekachelt), Wellenprofil, Art).
# Art: "pendel" = Profil mittig am Pendel, "komet" = Profil endet am Pendel und
# zeigt in die Laufrichtung, "zwei" = zweites, gespiegeltes Pendel.
FRUEH_STUFEN = (
    (3e5, "*", "#", "zwei"),
    (1e5, "*.", "#", "pendel"),
    (3e4, "#:.", "*", "pendel"),
    (1e4, "#", "_:*", "komet"),
    (3e3, "#_", "*", "pendel"),
    (1e3, ":", "#*#", "pendel"),
    (3e2, ":.", "#", "pendel"),
    (1e2, "_", ":#:", "pendel"),
    (3e1, "_", ":", "pendel"),
    (1e1, "._", ":", "pendel"),
    (3e0, ".", "_:_", "pendel"),
    (0.0, ".", "_", "pendel"),
)
FRUEH_DAUER = 150.0   # Pendel-Dauer der frühen Stufen in s
# Ab hier Schattierungen: je mehr Runden/s, desto heller und ruhiger.
# (ab Runden/s, Grund 0–3 als Index in SCHATTEN, Tiefe der Welle (negativ = dunkler),
#  Radius in Feldern, Pendel-Dauer in s), schnellste Stufe zuerst.
# Ganzzahlige Radien halten die Form der Welle beim Gleiten fast gleich.
LAUF_STUFEN = (
    (1e150, 0, -1, 1, 270.0),  # ░ mit ▒
    (1e60, 1, 1, 1, 220.0),    # ▒ mit ░
    (1e20, 2, 1, 1, 180.0),    # ▓ mit ▒
    (1e6, 3, 2, 2, 150.0),     # █ mit ▓▒▓
)
BLOCK_AB = LAUF_STUFEN[-1][0]
# Jeder Ring pendelt um diesen Anteil schneller als der vorige und mit eigener
# Phase: Die Wellen laufen auseinander und überlagern sich ab und zu (Schwebung).
PENDEL_VERSATZ = 0.06
PENDEL_PHASE = 2.4   # Radiant je Ring (etwa der goldene Winkel)


def fuell_dauer(ascensions: int) -> float | None:
    """Sekunden je Füllung in der Füllbalken-Phase, danach None."""
    if ascensions >= FUELL_ASC:
        return None
    stufen = FUELL_ASC // FUELL_SCHRITT - 1
    return FUELL_S_START * (FUELL_S_ENDE / FUELL_S_START) ** (ascensions // FUELL_SCHRITT / stufen)


def pendel_x(width: int, dauer: float, t: float, ring: int = 0) -> float:
    """Mitte der Welle (0 … width−1) zur Uhrzeit t."""
    return (width - 1) * (0.5 - 0.5 * math.cos(_winkel(dauer, t, ring)))


def _winkel(dauer: float, t: float, ring: int) -> float:
    return 2 * math.pi * (1 + PENDEL_VERSATZ * ring) * t / dauer + PENDEL_PHASE * ring


def _frueh(speed: float, width: int, t: float, ring: int) -> str:
    """Innenteil eines Balkens der frühen Stufen (ASCII), genau ``width`` Zeichen."""
    _, muster, profil, art = next(st for st in FRUEH_STUFEN if speed >= st[0])
    zellen = [muster[c % len(muster)] for c in range(width)]
    x = round(pendel_x(width, FRUEH_DAUER, t, ring))
    if art == "komet":
        if math.sin(_winkel(FRUEH_DAUER, t, ring)) < 0:   # läuft nach links: Kopf links
            starts, profil = [x], profil[::-1]
        else:
            starts = [x - len(profil) + 1]
    else:
        starts = [x - len(profil) // 2]
        if art == "zwei":
            starts.append(width - 1 - x - len(profil) // 2)
    for start in starts:
        for i, z in enumerate(profil):
            if 0 <= start + i < width:
                zellen[start + i] = z
    return "".join(zellen)


def balken(progress: float, speed: float, width: int, fps: float, t: float, ring: int = 0,
           runden: int = 0, fuell_s: float | None = None) -> str:
    """Balken mit genau ``width`` + 2 Zeichen.

    Mit ``fuell_s`` (Füllbalken-Phase) zeigt er bei kurzen Runden den Fortschritt
    eines Pakets aus N Runden (``runden`` = bisher gedrehte Runden des Rings).

    Ist eine Runde zu kurz, um ihren Fortschritt zu sehen, ist der Balken voll
    und eine Welle zeigt die Aktivität; das Zeichen hängt von den Runden/s ab (``t`` = Uhrzeit in Sekunden, ``ring`` verstimmt das Pendel).
    """
    if fuell_s is not None:
        if speed * fuell_s > 1.0:
            n = 1 << math.ceil(math.log2(speed * fuell_s))
            progress = (runden % n + progress) / n
    elif speed * RUNDE_SICHTBAR_S >= 1.0 or speed / fps * RUNDE_SICHTBAR_BILDER >= 1.0:
        if speed < BLOCK_AB:
            return "[" + _frueh(speed, width, t, ring) + "]"
        grund, tiefe, radius, dauer = next(st[1:] for st in LAUF_STUFEN if speed >= st[0])
        x = pendel_x(width, dauer, t, ring)
        # außerhalb des Radius ist die Senke 0: nur die Felder um die Welle rechnen
        zellen = [SCHATTEN[min(3, max(0, grund))]] * width
        for c in range(max(0, math.ceil(x - radius)), min(width, math.floor(x + radius) + 1)):
            senke = tiefe * max(0.0, 1 - abs(c - x) / radius)
            zellen[c] = SCHATTEN[min(3, max(0, grund - math.floor(senke + 0.5)))]
        return "[" + "".join(zellen) + "]"
    voll, rest = divmod(int(min(max(progress, 0.0), 1.0) * width * 8), 8)
    if voll >= width:
        return "[" + BLOCK_VOLL * width + "]"
    teil = _ACHTEL[rest] if rest else BLOCK_LEER
    return "[" + BLOCK_VOLL * voll + teil + BLOCK_LEER * (width - voll - 1) + "]"
