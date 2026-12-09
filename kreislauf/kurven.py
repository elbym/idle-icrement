"""Ring-Kurven: wie schnell ein Ring abhängig von seinem Level dreht.

Heute wäre das Tempo proportional zum Level, also linear in x = Level / Obergrenze.
Jeder Ring bekommt stattdessen eine eigene Kurve f(x) mit f(0) = 0 und f(1) = 1,
die nie fällt (sonst würde ein gekauftes Level den Ring bremsen). Damit jeder Ring
über einen ganzen Level-Bereich im Mittel so schnell ist wie mit der Geraden, wird
auf **gleiche Fläche** normiert:

    g(x) = ½ · f(x) / Mittelwert von f über 0 … 1

Die Formstärke ``w`` mischt g mit der Geraden: w · g(x) + (1 − w) · x. Mit w = 0
ist alles linear wie früher.

Grund-Ringe 1–10: logistische S-Kurven mit wanderndem Wendepunkt (i − ½) / 10,
Rot steigt früh steil an und flacht ab, Weiß steigt spät und stark.

Urknall-Ringe: je eine eigene Form, passend zum Namen, aber **über die Zeit**:
x = Zeit seit dem letzten Urknall / ``URKNALL_DAUER`` (1 h). Ihr Tempo ist wieder
linear im Level, mal h(x) = f(x) / Mittelwert von f; über die erste Stunde ist h im
Mittel 1, danach bleibt es bei h(1).

Reine float-Rechnung ohne Import von ``game`` (testbar, billig).
"""

from __future__ import annotations

import math

S_STEIL = 10.0      # Steilheit k der S-Kurven der Grund-Ringe
FORM_STAERKE = 1.0  # w: 1 = volle Kurve, 0 = linear wie früher
GRUND_RINGE = 10

# Urknall-Ringe
GOMPERTZ_B, GOMPERTZ_C = 6.0, 6.0   # Nebel: e^(−b·e^(−c·x))
KOMET_BREITE = 0.06                 # Komet: Breite der Stufe (Standardabweichung)
PULSAR_TAKT = 4                     # Pulsar: Anzahl Pulse
QUASAR_POL = 0.95                   # Quasar: x / (1 − a·x), Pol knapp hinter der Obergrenze
CANTOR_TIEFE = 24                   # Kern: Rechentiefe der Teufelstreppe
URKNALL_DAUER = 3600.0              # Sekunden seit dem Urknall, bis die Kurve oben ist

_MITTEL_PUNKTE = 4000


def _sigma(z: float) -> float:
    if z < -700:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


def s_kurve(i: int, k: float = S_STEIL):
    """Logistische Kurve des Grund-Rings i (0 = Rot … 9 = Weiß), auf 0 … 1 gestreckt."""
    x0 = (i + 0.5) / GRUND_RINGE
    a, b = _sigma(-k * x0), _sigma(k * (1 - x0))
    return lambda x: (_sigma(k * (x - x0)) - a) / (b - a)


def gompertz(x: float) -> float:
    """Nebel: langes Verdichten, dann ein Anstieg, der weich ausläuft."""
    g0 = math.exp(-GOMPERTZ_B)
    g1 = math.exp(-GOMPERTZ_B * math.exp(-GOMPERTZ_C))
    return (math.exp(-GOMPERTZ_B * math.exp(-GOMPERTZ_C * x)) - g0) / (g1 - g0)


def komet(x: float) -> float:
    """Komet: schmale glatte Stufe in der Mitte (aufsummierte Gauß-Glocke)."""
    def phi(t: float) -> float:
        return 0.5 * (1 + math.erf((t - 0.5) / (KOMET_BREITE * math.sqrt(2))))
    lo, hi = phi(0.0), phi(1.0)
    return (phi(x) - lo) / (hi - lo)


def nova(x: float) -> float:
    """Nova: Smootherstep 6x⁵ − 15x⁴ + 10x³, ruhig an den Enden, Ausbruch dazwischen."""
    return x * x * x * (x * (6 * x - 15) + 10)


def pulsar(x: float) -> float:
    """Pulsar: gewellte Gerade x + sin(2π·n·x) / (2π·n); Steigung 1 + cos(…) ≥ 0."""
    w = 2 * math.pi * PULSAR_TAKT
    return x + math.sin(w * x) / w


def quasar(x: float) -> float:
    """Quasar: Hyperbel mit Pol knapp hinter der Obergrenze, extremer Anstieg am Ende."""
    return x / (1 - QUASAR_POL * x) * (1 - QUASAR_POL)


def kern(x: float) -> float:
    """Kern: Teufelstreppe (Cantor-Funktion), steigt nur in fraktalen Sprüngen."""
    if x >= 1:
        return 1.0
    r, stufe = 0.0, 0.5
    for _ in range(CANTOR_TIEFE):
        x *= 3
        d = int(x)
        x -= d
        if d == 1:
            return r + stufe
        if d == 2:
            r += stufe
        stufe *= 0.5
    return r


URKNALL_FORMEN = [gompertz, komet, nova, pulsar, quasar, kern]
FORM_NAMEN = ["S-Kurve"] * GRUND_RINGE + ["Gompertz", "Stufe", "Smootherstep", "Welle", "Hyperbel", "Teufelstreppe"]


def _mittel(f) -> float:
    n = _MITTEL_PUNKTE
    return sum(f((j + 0.5) / n) for j in range(n)) / n


class Form:
    """Kurve eines Rings mit Normierung auf gleiche Fläche."""

    def __init__(self, f):
        self.f = f
        self.faktor = 0.5 / _mittel(f)

    def g(self, x: float) -> float:
        return self.faktor * self.f(x)


def baue_formen(k: float = S_STEIL) -> list[Form]:
    return [Form(s_kurve(i, k)) for i in range(GRUND_RINGE)] + [Form(f) for f in URKNALL_FORMEN]


FORMEN = baue_formen()


def tempo_faktor(index: int, x: float, w: float | None = None) -> float:
    """Ersatz für x (= Level / Obergrenze) im Tempo: w · g(x) + (1 − w) · x.

    Nur Grund-Ringe; Urknall-Ringe sind im Level linear (ihre Kurve läuft über die Zeit).
    """
    if w is None:
        w = FORM_STAERKE
    x = 0.0 if x <= 0 else (1.0 if x >= 1 else x)
    if w <= 0 or not 0 <= index < GRUND_RINGE:
        return x
    return w * FORMEN[index].g(x) + (1 - w) * x


def zeit_x(sekunden: float) -> float:
    """Position auf der Zeit-Kurve: Sekunden seit dem Urknall / URKNALL_DAUER, 0 … 1."""
    if sekunden <= 0:
        return 0.0
    return min(1.0, sekunden / URKNALL_DAUER)


def zeit_faktor(index: int, sekunden: float, w: float | None = None) -> float:
    """Tempo-Faktor eines Urknall-Rings: w · f(x) / Mittel(f) + (1 − w), x aus der Zeit.

    Über die erste Stunde nach dem Urknall im Mittel 1. Grund-Ringe: immer 1.
    """
    if w is None:
        w = FORM_STAERKE
    if w <= 0 or not GRUND_RINGE <= index < len(FORMEN):
        return 1.0
    return w * 2 * FORMEN[index].g(zeit_x(sekunden)) + (1 - w)


def neu_einstellen(k: float | None = None, w: float | None = None) -> None:
    """Für Simulationen: Steilheit und Formstärke ändern und die Formen neu bauen."""
    global S_STEIL, FORM_STAERKE, FORMEN
    if k is not None:
        S_STEIL = k
    if w is not None:
        FORM_STAERKE = w
    FORMEN = baue_formen(S_STEIL)
    _SKIZZEN.clear()


_BLOECKE = "▁▂▃▄▅▆▇█"
_SKIZZEN: dict[tuple[int, int], str] = {}


def skizze(index: int, breite: int = 24) -> str:
    """Die Kurve f eines Rings als Zeile aus Blockzeichen (zwischengespeichert)."""
    key = (index, breite)
    if key not in _SKIZZEN:
        if index >= len(FORMEN):
            werte = [(j + 0.5) / breite for j in range(breite)]
        else:
            f = FORMEN[index].f
            werte = [f((j + 0.5) / breite) for j in range(breite)]
        _SKIZZEN[key] = "".join(_BLOECKE[min(7, int(v * 8))] for v in werte)
    return _SKIZZEN[key]


def form_name(index: int) -> str:
    return FORM_NAMEN[index] if index < len(FORM_NAMEN) else "Gerade"
