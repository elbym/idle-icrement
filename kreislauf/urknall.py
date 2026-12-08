"""Inhalte der Urknall-Ebene: Meilensteine, Funken-Baum, Konstellationen, Herausforderungen.

Der Urknall ist die dritte Reset-Ebene. Er setzt fast alles zurück, was die
Unendlichkeit übrig lässt (auch UP, Upgrades und Beförderungen), und gibt
Funken. Funken kauft man im Funken-Baum. Konstellationen sind dauerhafte
Boni, von denen nur so viele wirken, wie es Plätze gibt.
"""

from __future__ import annotations

from dataclasses import dataclass

from .numbers import D

# Urknall möglich ab so vielen Stellen im aktuellen Durchlauf (nach dem Grenzbruch)
URKNALL_LOG = D(3000)
URKNALL_MIN = D(10) ** URKNALL_LOG
# Funken = SPARK_BASE × (Stellen / URKNALL_LOG) ^ SPARK_POWER, abgerundet
SPARK_BASE = D(3)
SPARK_POWER = D(4)
# Anteil der Beförderungs-Level, der einen Urknall übersteht
KEEP_LEVELS = {1: 0.5, 12: 0.9}   # Meilenstein (Anzahl Urknalls) → Anteil
KEEP_LEVELS_NODE = 0.75           # Funken-Knoten „Erinnerung“
# Auto-Unendlichkeit wartet nach einem Urknall so lange, solange Konstellations-Plätze frei sind
STAR_GRACE = 120.0
LEHRER_LEVELS = 10            # Konstellation „Lehrer“
GEDAECHTNIS_LEVELS = 5        # Belohnung „Gedächtnislos“


@dataclass(frozen=True)
class Milestone:
    urknalls: int
    text: str


MILESTONES = [
    Milestone(1, "Automatik-Upgrades, Chronik und Schatten bleiben; die Hälfte der Beförderungs-Level bleibt"),
    Milestone(2, "Start mit 100 UP nach jedem Urknall"),
    Milestone(3, "3. Konstellations-Platz"),
    Milestone(5, "Herausforderungen bleiben geschafft"),
    Milestone(8, "4. Konstellations-Platz"),
    Milestone(12, "90 % der Beförderungs-Level bleiben erhalten"),
    Milestone(20, "Grenzbruch bleibt gekauft"),
]

# Upgrades, die mit dem ersten Meilenstein einen Urknall überstehen
KEPT_UPGRADES = {"auto_buy", "auto_asc", "auto_prestige", "auto_promote", "auto_infinity", "auto_upgrade", "chronik", "schatten"}


@dataclass(frozen=True)
class Node:
    key: str
    name: str
    desc: str
    cost: D
    requires: tuple[str, ...] = ()


# Funken-Baum. Reihenfolge = Anzeige-Reihenfolge.
NODES = [
    Node("glut", "Glut", "Runden/s ×3 und Mult-Zuwachs ×3", D(1)),
    Node("erinnerung", "Erinnerung", "beim Urknall bleiben drei Viertel der Beförderungs-Level", D(1)),
    Node("nachgluehen", "Nachglühen", "UP-Gewinn ×3", D(2), ("glut",)),
    Node("funkenflug", "Funkenflug", "Funken-Gewinn ×2", D(2), ("glut",)),
    Node("sternenstaub", "Sternenstaub", "+1 Konstellations-Platz", D(3), ("erinnerung",)),
    Node("uhrwerk", "Uhrwerk", "Auto-Urknall (in der Automatik-Ansicht)", D(3), ("nachgluehen",)),
    Node("kernkraft", "Kernkraft", "alle Generatoren ×100", D(5), ("nachgluehen",)),
    Node("tiefenzeit", "Tiefenzeit", "Exponent +0,05", D(8), ("funkenflug",)),
    Node("grenzgaenger", "Grenzgänger", "Grenzbruch-Bonus ^3 → ^3,5", D(15), ("tiefenzeit",)),
    Node("urfeuer", "Urfeuer", "Mult-Zuwachs × (1 + Funken insgesamt)", D(25), ("tiefenzeit", "kernkraft")),
    Node("sternenstaub2", "Sternenstaub II", "+1 Konstellations-Platz", D(50), ("sternenstaub", "urfeuer")),
    Node("blasebalg", "Blasebalg", "Auto-Schmiede (in der Automatik-Ansicht)", D(10), ("uhrwerk",)),
    Node("kartenspiel", "Kartenspiel", "schaltet den Roguelike-Lauf frei (eigener Spielstand, Reiter „Roguelike“)", D(1)),
]
NODE_BY_KEY = {n.key: n for n in NODES}


@dataclass(frozen=True)
class Star:
    key: str
    name: str
    desc: str


STARS = [
    Star("schmied", "Schmied", "Kostenfaktor aller Ringe −0,03"),
    Star("laeufer", "Läufer", "Runden/s × (1 + Urknalls)"),
    Star("sammler", "Sammler", "Mult-Zuwachs × (1 + Funken insgesamt)^0,5"),
    Star("lehrer", "Lehrer", "+10 Level auf jeden Beförderungs-Bonus"),
    Star("waechter", "Wächter", "Herausforderungen zählen doppelt für UP"),
    Star("dynamo", "Dynamo", "alle Generatoren ×1000"),
    Star("ausdauer", "Ausdauer", "Prestige über der Grenze: Stellen^0,6 statt Wurzel"),
    Star("schatz", "Schatz", "UP × (1 + log10(1 + Funken insgesamt))"),
]
STAR_BY_KEY = {s.key: s for s in STARS}
BASE_SLOTS = 2


@dataclass(frozen=True)
class UChallenge:
    key: str
    name: str
    handicap: str
    reward: str


U_CHALLENGES = [
    UChallenge("stillstand", "Stillstand", "keine Generatoren", "Energie-Hochzahl +0,1"),
    UChallenge("einsamkeit", "Einsamkeit", "nur die ersten 6 Ringe", "+1 Konstellations-Platz"),
    UChallenge("gegenwind", "Gegenwind", "Exponent ×0,8", "Exponent +0,05"),
    UChallenge("gedaechtnislos", "Gedächtnislos", "Beförderungs-Boni wirken nicht", "+5 Level auf jeden Beförderungs-Bonus"),
]
U_CHALLENGE_BY_KEY = {c.key: c for c in U_CHALLENGES}


# --- Sternenschmiede (Ansicht „Schmiede“) ---------------------------------------
# Schmieden kosten Funken und bleiben über den Urknall. Jede erzeugt Asche:
#   Asche/s = Schmieden · ASCHE_RATE · (Stellen des Urknall-Rekords / 1000)^ASCHE_POWER
# Der Urknall-Rekord sind die besten Punkte im laufenden Urknall-Durchlauf.
SCHMIEDE_KOSTEN = D(5)          # erste Schmiede, in Funken
SCHMIEDE_FAKTOR = D(2)          # jede weitere ×2 …
SCHMIEDE_AUFSCHLAG = D("1.1")   # … mit wachsendem Aufschlag (wie REBUY_GROWTH)
ASCHE_RATE = 0.1
ASCHE_POWER = 2.0

# Veredeln: Ring-Mult^(1 + VEREDEL_STUFE · Stufe). Kosten in Asche:
#   VEREDEL_KOSTEN · VEREDEL_RING^Ring · VEREDEL_FAKTOR^Stufe
VEREDEL_STUFE = 0.1
VEREDEL_KOSTEN = D(50)
VEREDEL_RING = D("1.5")
VEREDEL_FAKTOR = D(3)


@dataclass(frozen=True)
class Stufe:
    """Zweite Stufe eines Unendlichkeits-Upgrades: dauerhaft, wirkt, solange das Upgrade gekauft ist."""
    key: str      # Schlüssel des Upgrades
    name: str
    desc: str
    cost: D       # Asche


STUFEN = [
    Stufe("exp1", "Exponent I+", "+0,03 statt +0,01 auf den Exponenten", D(200)),
    Stufe("prestige_time", "Geduld+", "Hochzahl 0,1 statt 0,05 je Verdopplung der Laufzeit", D(500)),
    Stufe("inf_speed", "Erfahrung zählt+", "Runden/s × (1 + Unendlichkeiten)^0,6 statt ^0,3", D(1000)),
    Stufe("exp2", "Exponent II+", "+0,06 statt +0,02 auf den Exponenten", D(2000)),
    Stufe("asc_plus", "Aufwind+", "+6 statt +2 Aufstiegskraft", D(3000)),
    Stufe("up_mult", "Doppelte Punkte+", "UP ×10 statt ×2", D(5000)),
]
STUFE_BY_KEY = {s.key: s for s in STUFEN}
