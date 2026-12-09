"""Inhalte der Unendlichkeits-Ebene: Upgrades, Generatoren, Herausforderungen."""

from __future__ import annotations

from dataclasses import dataclass

from .numbers import D

# Grenze eines Durchlaufs: 2^1024 ≈ 1.79e308 (größte normale Gleitkommazahl)
INF_LIMIT = D(2) ** 1024
# Warten an der Grenze (vor dem Grenzbruch) lässt den UP-Gewinn langsam wachsen:
# × (1 + t / (GRENZ_WARTEN + t)), also +50 % nach GRENZ_WARTEN, nie mehr als ×2.
# Lohnt sich nie gegenüber [u]: dafür müsste eine Unendlichkeit länger als GRENZ_WARTEN dauern.
GRENZ_WARTEN = 4 * 3600.0


@dataclass(frozen=True)
class Upgrade:
    key: str
    name: str
    desc: str
    cost: D
    requires: tuple[str, ...] = ()


# Reihenfolge = Anzeige-Reihenfolge. Voraussetzungen bilden den Baum.
UPGRADES = [
    Upgrade("auto_buy", "Auto-Kauf", "kauft automatisch Ring-Level (günstigste zuerst)", D(1)),
    Upgrade("exp1", "Exponent I", "+0,01 auf den Exponenten", D(1)),
    Upgrade("auto_asc", "Auto-Ascension", "löst Ascensions automatisch aus", D(1), ("auto_buy",)),
    Upgrade("speed1", "Schwung", "Runden/s aller Ringe ×1,5", D(2), ("exp1",)),
    Upgrade("chronik", "Chronik", "Ansicht „Verlauf“: dein Fortschritt als Kurve", D(2), ("auto_buy",)),
    Upgrade("gens", "Generatoren", "schaltet die Generator-Kette frei", D(2), ("auto_buy",)),
    Upgrade("auto_prestige", "Auto-Prestige", "Prestige, sobald der neue Mult groß genug ist", D(3), ("auto_asc",)),
    Upgrade("prestige_time", "Geduld", "Prestige-Mult wächst mit der Dauer des Durchlaufs", D(3), ("exp1",)),
    Upgrade("asc_plus", "Aufwind", "+2 Aufstiegskraft", D(5), ("speed1",)),
    Upgrade("auto_gens", "Auto-Generatoren", "kauft Generatoren automatisch (günstigster zuerst)", D(10), ("gens",)),
    Upgrade("challenges", "Herausforderungen", "schaltet Herausforderungen frei", D(8), ("gens",)),
    Upgrade("inf_speed", "Erfahrung zählt", "Runden/s × (1 + Unendlichkeiten)^0,3", D(15), ("speed1",)),
    Upgrade("auto_promote", "Auto-Beförderung", "befördert automatisch den schwächsten Bonus", D(20), ("auto_prestige",)),
    Upgrade("exp2", "Exponent II", "+0,02 auf den Exponenten", D(40), ("asc_plus",)),
    Upgrade("gen_boost", "Überspannung", "Generator 1 erzeugt ×3 Energie", D(60), ("gens",)),
    Upgrade("keep_promo", "Seniorität", "Beförderungs-Erfahrung ×3", D(100), ("auto_promote",)),
    Upgrade("schatten", "Schatten", "vergleicht dich mit einer Referenz-Strategie", D(25), ("chronik",)),
    Upgrade("up_mult", "Doppelte Punkte", "Unendlichkeits-Punkte ×2", D(150), ("challenges",)),
    Upgrade("auto_infinity", "Auto-Unendlichkeit", "löst Unendlichkeit automatisch aus", D(300), ("auto_promote",)),
    Upgrade("grenzbruch", "Grenzbruch", "Punkte wachsen über 1,8e308 hinaus, mehr Punkte geben mehr UP", D(1000), ("auto_infinity", "up_mult")),
    Upgrade("auto_upgrade", "Auto-Upgrade", "kauft Upgrades und wiederholbare Upgrades automatisch (bleibt beim Urknall)", D(5000), ("grenzbruch",)),
]
UPGRADE_BY_KEY = {u.key: u for u in UPGRADES}


@dataclass(frozen=True)
class GeneratorDef:
    name: str
    base_cost: D
    cost_factor: D


# Generator 1 erzeugt Energie, Generator k erzeugt Generator k-1.
GENERATORS = [
    GeneratorDef("Generator 1", D(1), D(2)),
    GeneratorDef("Generator 2", D(5), D(3)),
    GeneratorDef("Generator 3", D(50), D(4)),
    GeneratorDef("Generator 4", D(500), D(5)),
]
GEN_MULT_PER_BUY = D(2)      # jeder Kauf verdoppelt die Produktion des Generators
ENERGY_POWER = D("0.4")      # Mult-Zuwachs × (1 + Energie)^0,4


@dataclass(frozen=True)
class Challenge:
    key: str
    name: str
    handicap: str
    reward: str


CHALLENGES = [
    Challenge("kurz", "Kurzer Atem", "Level-Obergrenze 50 (+5 je Ascension)", "Meilensteine ×1,6 statt ×1,5"),
    Challenge("ohne_bef", "Ohne Beförderung", "Beförderungen gesperrt, ihre Boni wirken nicht", "Beförderungs-Erfahrung ×2"),
    Challenge("fuenf", "Fünf Ringe", "nur die ersten 5 Ringe", "Runden/s aller Ringe ×1,5"),
    Challenge("teuer", "Teure Ringe", "Kostenfaktor aller Ringe +0,1", "Kostenfaktor aller Ringe −0,02"),
]
CHALLENGE_BY_KEY = {c.key: c for c in CHALLENGES}


# Wiederholbare Upgrades nach dem Grenzbruch: beliebig oft kaufbar,
# jeder Kauf macht das nächste um cost_factor teurer.
@dataclass(frozen=True)
class Rebuy:
    key: str
    name: str
    desc: str
    base_cost: D
    cost_factor: D


REBUYS = [
    Rebuy("ertrag_plus", "Ertrag+", "Mult-Zuwachs ×2", D(1000), D(10)),
    Rebuy("tempo_plus", "Tempo+", "Runden/s ×1,5", D(1000), D(10)),
    Rebuy("exp_plus", "Exponent+", "Exponent +0,005", D(10_000), D(10)),
    Rebuy("up_plus", "UP+", "UP-Gewinn ×2", D(10_000), D(10)),
    Rebuy("gen_plus", "Generator+", "alle Generatoren ×2", D(1000), D(10)),
    Rebuy("energiefluss", "Energiefluss", "Energie-Hochzahl +0,02", D(100_000), D(10)),
]
REBUY_BY_KEY = {r.key: r for r in REBUYS}

# Preis eines wiederholbaren Upgrades nach n Käufen:
#   Grundpreis × cost_factor^n × REBUY_GROWTH^(n·(n−1)/2)
# Der Aufschlag pro Kauf wächst also selbst mit jedem Kauf.
REBUY_GROWTH = D(2)

# UP-Gewinn nach dem Grenzbruch: × (log10(Punkte) / log10(Grenze)) ^ BREAK_UP_POWER
BREAK_UP_POWER = D(3)
