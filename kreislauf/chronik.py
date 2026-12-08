"""Verlauf eines Spiels und Vergleich mit der Referenz-Strategie ("Schatten").

Der Fortschritt wird als eine einzige, nur steigende Zahl gemessen:

    Fortschritt = Stellen des Punkte-Rekords + UP_WEIGHT · Stellen der insgesamt verdienten UP
                  + SPARK_WEIGHT · Stellen der insgesamt verdienten Funken

Vor der ersten Unendlichkeit sind das einfach die Stellen des Rekords (bis 308).
Danach steht der Rekord lange an der Grenze; dann steigt der Wert über die
verdienten UP weiter. Nach dem Grenzbruch wachsen beide Anteile.

Der Verlauf wird in festen Zeitabständen gespeichert. Wird die Liste zu lang,
wird jeder zweite Wert verworfen und der Abstand verdoppelt. So bleibt der
Spielstand klein, egal wie lange gespielt wird.
"""

from __future__ import annotations

import functools
import json
import os
from dataclasses import dataclass, field

from .numbers import D, log10

UP_WEIGHT = 50.0
SPARK_WEIGHT = 500.0
HISTORY_STEP = 60.0     # Sekunden zwischen zwei Werten (am Anfang)
HISTORY_MAX = 2000      # danach wird ausgedünnt

# Ereignisse, die in Chronik und Schatten markiert werden (Schlüssel, Name)
EVENTS = [
    ("prestige", "Erstes Prestige"),
    ("promotion", "Erste Beförderung"),
    ("infinity", "Erste Unendlichkeit"),
    ("challenges", "Alle Herausforderungen"),
    ("grenzbruch", "Grenzbruch"),
    ("urknall", "Erster Urknall"),
]

REFERENCE_PATH = os.path.join(os.path.dirname(__file__), "referenz.json")


@functools.lru_cache(maxsize=16)   # UP und Funken insgesamt ändern sich selten, progress() läuft jedes Bild
def digits(x: D) -> float:
    """Anzahl Stellen als Kommazahl: log10(1 + x)."""
    return float(log10(x + 1))


def progress_index(best_score: D, up_total: D, funken_total: D = D(0)) -> float:
    return digits(best_score) + UP_WEIGHT * digits(up_total) + SPARK_WEIGHT * digits(funken_total)


@dataclass
class History:
    """Gleichmäßig abgetastete Fortschrittswerte ab dem Zeitpunkt ``start``."""

    step: float = HISTORY_STEP
    start: float = 0.0
    values: list[float] = field(default_factory=list)

    def next_time(self) -> float:
        return self.start + len(self.values) * self.step

    def record(self, now: float, value: float) -> None:
        """Alle fälligen Werte bis ``now`` anhängen."""
        while now >= self.next_time():
            self.values.append(round(value, 3))
            if len(self.values) > HISTORY_MAX:
                self.values = self.values[::2]
                self.step *= 2

    def points(self) -> list[tuple[float, float]]:
        return [(self.start + i * self.step, v) for i, v in enumerate(self.values)]

    def to_dict(self) -> dict:
        return {"step": self.step, "start": self.start, "values": self.values}

    @classmethod
    def from_dict(cls, d: dict | None, now: float) -> "History":
        if not d:  # alter Spielstand: Aufzeichnung beginnt jetzt
            return cls(start=now)
        return cls(step=float(d["step"]), start=float(d["start"]), values=[float(v) for v in d["values"]])


@dataclass
class Reference:
    """Verlauf der Referenz-Strategie (erzeugt mit tools/referenz.py)."""

    step: float
    values: list[float]
    events: dict[str, float]

    @property
    def duration(self) -> float:
        return (len(self.values) - 1) * self.step

    def value_at(self, t: float) -> float:
        if t <= 0 or not self.values:
            return self.values[0] if self.values else 0.0
        i = t / self.step
        k = int(i)
        if k >= len(self.values) - 1:
            return self.values[-1]
        frac = i - k
        return self.values[k] + (self.values[k + 1] - self.values[k]) * frac

    def time_for(self, value: float) -> float | None:
        """Wann der Schatten ``value`` zum ersten Mal erreicht hat (None: nie)."""
        prev = None
        for k, v in enumerate(self.values):
            if v >= value:
                if prev is None or v == prev:
                    return k * self.step
                frac = (value - prev) / (v - prev)
                return (k - 1 + frac) * self.step
            prev = v
        return None

    def lead(self, now: float, value: float) -> float | None:
        """Vorsprung in Sekunden (positiv: du bist vorne, None: über die Referenz hinaus)."""
        t = self.time_for(value)
        if t is None:
            return None
        return t - now


_reference: Reference | None = None


def reference() -> Reference:
    global _reference
    if _reference is None:
        with open(REFERENCE_PATH, encoding="utf-8") as f:
            d = json.load(f)
        _reference = Reference(step=float(d["step"]), values=[float(v) for v in d["values"]], events=d["events"])
    return _reference


def plain_lead(seconds: float | None) -> str:
    """'12 min voraus', '1 h 05 min zurück', 'gleichauf', 'hinter dir gelassen'."""
    if seconds is None:
        return "hinter dir gelassen"
    m = int(abs(seconds) // 60)
    if m == 0:
        return "gleichauf"
    text = f"{m // 60} h {m % 60:02} min" if m >= 60 else f"{m} min"
    return f"{text} {'voraus' if seconds > 0 else 'zurück'}"
