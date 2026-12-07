"""Inhalte der Unendlichkeits-Ebene: Upgrades, Generatoren, Herausforderungen."""

from __future__ import annotations

from dataclasses import dataclass

from .numbers import D

# Grenze eines Durchlaufs: 2^1024 ≈ 1.79e308 (größte normale Gleitkommazahl)
INF_LIMIT = D(2) ** 1024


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
    Upgrade("gens", "Generatoren", "schaltet die Generator-Kette frei", D(2), ("auto_buy",)),
    Upgrade("auto_prestige", "Auto-Prestige", "Prestige, sobald der neue Mult groß genug ist", D(3), ("auto_asc",)),
    Upgrade("prestige_time", "Geduld", "Prestige-Mult wächst mit der Dauer des Durchlaufs", D(3), ("exp1",)),
    Upgrade("asc_plus", "Aufwind", "+2 Aufstiegskraft", D(5), ("speed1",)),
    Upgrade("challenges", "Herausforderungen", "schaltet Herausforderungen frei", D(8), ("gens",)),
    Upgrade("inf_speed", "Erfahrung zählt", "Runden/s × (1 + Unendlichkeiten)^0,3", D(15), ("speed1",)),
    Upgrade("auto_promote", "Auto-Beförderung", "befördert automatisch den schwächsten Bonus", D(20), ("auto_prestige",)),
    Upgrade("exp2", "Exponent II", "+0,02 auf den Exponenten", D(40), ("asc_plus",)),
    Upgrade("gen_boost", "Überspannung", "Generator 1 erzeugt ×3 Energie", D(60), ("gens",)),
    Upgrade("keep_promo", "Seniorität", "Beförderungs-Erfahrung ×3", D(100), ("auto_promote",)),
    Upgrade("up_mult", "Doppelte Punkte", "Unendlichkeits-Punkte ×2", D(150), ("challenges",)),
    Upgrade("auto_infinity", "Auto-Unendlichkeit", "löst Unendlichkeit automatisch aus", D(300), ("auto_promote",)),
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
