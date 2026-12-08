"""Abzeichen: dauerhafte Auszeichnungen für erreichte Schritte.

Ohne Import von ``game``: Die Prüfungen bekommen das Spiel als ``g`` und lesen
nur dessen Felder. Hier steht auch, welche Ebenen ein Spieler schon erreicht
bzw. kennt; die Hilfe nutzt dieselben Abfragen.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .chronik import reference
from .infinity import CHALLENGES
from .numbers import D

STUFEN = ("Bronze", "Silber", "Gold")
STUFEN_FARBEN = ("bronze", "silber", "gold")
AUTOMATIK_KEYS = ("auto_buy", "auto_asc", "auto_prestige", "auto_promote", "auto_infinity", "uhrwerk")
AUSGESCHLAFEN_S = 8 * 3600
TREUE_S = 24 * 3600
BLITZ_S = 10.0


def erreicht(g) -> dict[str, bool]:
    """Ziele laut Spielstand und Chronik (auch für alte Stände ohne Zeitstempel)."""
    return {
        "prestige": g.prestiges > 0 or "prestige" in g.events,
        "promotion": g.promotions > 0 or "promotion" in g.events,
        "infinity": g.infinities > 0 or "infinity" in g.events,
        "challenges": len(set(g.challenges_done)) >= len(CHALLENGES) or "challenges" in g.events,
        "grenzbruch": g.broken() or "grenzbruch" in g.events,
        "urknall": g.urknalls > 0 or "urknall" in g.events,
    }


def bekannt(g) -> dict[str, bool]:
    """Ebenen, die der Spieler schon kennt (auch wenn ein Urknall sie zurückgesetzt hat)."""
    alt = g.urknalls > 0  # wer einen Urknall hatte, kennt alles darunter
    return {
        "promotion": alt or g.promotion_unlocked() or "promotion" in g.events,
        "infinity": alt or g.infinity_unlocked() or "infinity" in g.events,
        "challenges": alt or g.has("challenges") or bool(g.challenges_done),
        "grenzbruch": alt or g.broken() or "grenzbruch" in g.events,
        "urknall": g.urknall_unlocked(),
    }


@dataclass(frozen=True)
class Abzeichen:
    key: str
    symbol: str
    name: str
    bedingung: str
    stufe: Callable[[object], int]   # erreichte Stufe jetzt (0 = keine)
    stufen: int = 1                  # 3 = Bronze/Silber/Gold
    farbe: str = ""                  # Farbe bei einstufigen Abzeichen
    ebene: str = ""                  # erst in der Hilfe sichtbar, wenn diese Ebene bekannt ist
    geheim: bool = False             # Bedingung erst sichtbar, wenn erreicht


def _zaehle(wert, schwellen) -> int:
    return sum(wert >= s for s in schwellen)


GRUNDRINGE = 10  # „alle Ringe“ heißt: die Ringe vor dem Urknall (game.BASE_RINGS)


def _ringmeister(g) -> int:
    frei = sum(1 for r in g.unlocked_rings() if r.index < GRUNDRINGE)
    if frei >= GRUNDRINGE and all(r.asc > 0 for r in g.rings[:GRUNDRINGE]):
        return 3
    return 2 if frei >= GRUNDRINGE else 1 if frei >= 5 else 0


def _schattenlaeufer(g) -> int:
    if not g.has("schatten"):
        return 0
    try:
        lead = reference().lead(g.total_time, g.progress())
    except (OSError, ValueError, KeyError):
        return 0
    return int(lead is None or lead > 0)


ABZEICHEN = [
    # Ebenen
    Abzeichen("neustart", "◆", "Neustart", "erstes Prestige",
              lambda g: int(erreicht(g)["prestige"]), farbe="green"),
    Abzeichen("befoerdert", "▲", "Befördert", "erste Beförderung",
              lambda g: int(erreicht(g)["promotion"]), farbe="yellow", ebene="promotion"),
    Abzeichen("unendlich", "∞", "Unendlich", "erste Unendlichkeit",
              lambda g: int(erreicht(g)["infinity"]), farbe="purple", ebene="infinity"),
    Abzeichen("bezwinger", "⚑", "Bezwinger", "alle Herausforderungen geschafft",
              lambda g: int(erreicht(g)["challenges"]), farbe="orange", ebene="challenges"),
    Abzeichen("grenzbrecher", "✦", "Grenzbrecher", "Grenzbruch gekauft",
              lambda g: int(erreicht(g)["grenzbruch"]), farbe="cyan", ebene="grenzbruch"),
    Abzeichen("urknall", "☼", "Urknall", "erster Urknall",
              lambda g: int(erreicht(g)["urknall"]), farbe="white", ebene="urknall"),
    # Stufen: Bronze / Silber / Gold
    Abzeichen("prestige", "◇", "Prestige", "10 / 100 / 1000 Prestiges",
              lambda g: _zaehle(g.prestiges, (10, 100, 1000)), stufen=3),
    Abzeichen("kreislaeufer", "○", "Kreisläufer", "10 / 100 / 1000 Unendlichkeiten",
              lambda g: _zaehle(g.infinities, (10, 100, 1000)), stufen=3, ebene="infinity"),
    Abzeichen("ringmeister", "♦", "Ringmeister", "5 Ringe frei / alle Ringe frei / alle mit Ascension",
              _ringmeister, stufen=3),
    Abzeichen("aufsteiger", "♠", "Aufsteiger", "ein Ring mit 5 / 25 / 100 Ascensions",
              lambda g: _zaehle(max(r.asc for r in g.rings), (5, 25, 100)), stufen=3),
    Abzeichen("karriere", "♣", "Karriere", "ein Beförderungs-Bonus auf Level 10 / 30 / 80",
              lambda g: _zaehle(max(g.promo_levels().values()), (10, 30, 80)), stufen=3, ebene="promotion"),
    Abzeichen("stellen", "■", "Stellen", "1e100 / 1e1000 / 1e3000 Punkte",
              lambda g: _zaehle(max(g.score, g.best_score), (D("1e100"), D("1e1000"), D("1e3000"))), stufen=3),
    Abzeichen("energie", "≈", "Energie", "1e6 / 1e20 / 1e100 Energie",
              lambda g: _zaehle(g.energy, (D("1e6"), D("1e20"), D("1e100"))), stufen=3, ebene="infinity"),
    Abzeichen("sammler", "☆", "Sammler", "5 / 10 / 15 Upgrades",
              lambda g: _zaehle(len(g.upgrades), (5, 10, 15)), stufen=3, ebene="infinity"),
    # Besondere (geheim)
    Abzeichen("schattenlaeufer", "✪", "Schattenläufer", "den Schatten überholt",
              _schattenlaeufer, farbe="pink", geheim=True),
    Abzeichen("blitz", "»", "Blitz", f"eine Unendlichkeit in unter {BLITZ_S:g} s",
              lambda g: int(0 < g.fastest_inf < BLITZ_S), farbe="yellow", geheim=True),
    Abzeichen("vollautomatik", "⚙", "Vollautomatik", "alle Automatiken gekauft",
              lambda g: int(all(g.has(k) for k in AUTOMATIK_KEYS)), farbe="blue", geheim=True),
    # wird in Game.catch_up vergeben; aus dem Spielstand allein nicht ableitbar
    Abzeichen("ausgeschlafen", "☾", "Ausgeschlafen", f"{AUSGESCHLAFEN_S // 3600} h Offline-Fortschritt auf einmal",
              lambda g: 0, farbe="blue", geheim=True),
    Abzeichen("treue", "♥", "Treue", f"{TREUE_S // 3600} h Spielzeit",
              lambda g: int(g.total_time >= TREUE_S), farbe="red", geheim=True),
    Abzeichen("sternbild", "❖", "Sternbild", "alle Konstellations-Plätze belegt",
              lambda g: int(g.urknalls > 0 and len(g.stars) >= g.slots()), farbe="cyan", geheim=True),
]
ABZEICHEN_BY_KEY = {a.key: a for a in ABZEICHEN}


def farbe(a: Abzeichen, stufe: int) -> str:
    """Farbname für ein erreichtes Abzeichen."""
    return STUFEN_FARBEN[stufe - 1] if a.stufen > 1 else a.farbe


def titel(a: Abzeichen, stufe: int) -> str:
    """'Kreisläufer (Silber)' bzw. 'Blitz'."""
    return f"{a.name} ({STUFEN[stufe - 1]})" if a.stufen > 1 else a.name
