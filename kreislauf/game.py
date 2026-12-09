"""Spiellogik von Kreislauf Idle (ohne Oberfläche).

Kern-Mechanik:
  * Ringe drehen Runden. Jede Runde bringt Punkte und erhöht den
    Multiplikator des Rings.
  * Punkte pro Runde = (Produkt aller Ring-Mults * Prestige-Mult) ^ Exponent
  * Level kaufen macht einen Ring schneller.
  * Meilensteine: Je mehr Level eines Rings im Durchlauf gekauft wurden,
    desto schneller dreht er (×1,5 pro Meilenstein).
  * Ascension: Bei Level-Obergrenze zurück auf Level 5, dafür steigt der
    Mult-Zuwachs pro Runde stark.
  * Prestige: Setzt Punkte und Ringe zurück, gibt dauerhaft Mult + Exponent.
  * Beförderung: Setzt zusätzlich Prestige zurück, gibt Erfahrung für einen
    von vier dauerhaften Boni.
  * Unendlichkeit: Bei 1.79e308 endet der Durchlauf. Setzt Ringe und Prestige
    zurück (Beförderungs-Erfahrung, Generatoren und Energie bleiben) und gibt
    Unendlichkeits-Punkte (UP) für Upgrades, Generatoren und Herausforderungen.
  * Grenzbruch (Upgrade): Danach wachsen Punkte über die Grenze, mehr Punkte
    geben mehr UP; wiederholbare Upgrades verbrauchen UP dauerhaft.

  * Urknall: Ab 1e2500 Punkten nach dem Grenzbruch. Setzt auch UP, Upgrades
    und Beförderungen zurück und gibt Funken für den Funken-Baum; dazu
    Meilensteine, Konstellationen (Boni mit begrenzten Plätzen) und
    Urknall-Herausforderungen.

Alle Boni, die Ringe beeinflussen, werden in ``Game.modifiers()`` gesammelt.
"""

from __future__ import annotations

import bisect
import heapq
import json
import math
import os
import random
import time
from dataclasses import dataclass, field

from .abzeichen import ABZEICHEN, ABZEICHEN_BY_KEY, AUSGESCHLAFEN_S
from .kurven import GRUND_RINGE, tempo_faktor, zeit_faktor
from .chronik import History, progress_index
from .diagramm import FUELL_ASC
from .karten import (
    AUTO_FRIST,
    BONUS,
    GLUECK_MAX,
    HAND,
    KARTE,
    KEINE,
    MALUS,
    MALUS_FRIST,
    MIN_ABSTAND,
    ZIEHUNG_VOR_INF,
    Aktiv,
    Rogue,
    Wirkung,
    naechste_art,
    neuer_lauf,
    summe,
    ziehe,
)
from .infinity import (
    BREAK_UP_POWER,
    CHALLENGE_BY_KEY,
    ENERGY_POWER,
    GEN_MULT_PER_BUY,
    GENERATORS,
    GRENZ_WARTEN,
    INF_LIMIT,
    REBUY_BY_KEY,
    REBUY_GROWTH,
    REBUYS,
    UPGRADE_BY_KEY,
    UPGRADES,
)
from .numbers import D, ONE, ZERO, floor, flog10, fpow10, log10, plain, plain_time
from . import urknall as ur
from .urknall import (
    BASE_SLOTS,
    GEDAECHTNIS_LEVELS,
    KEEP_LEVELS,
    KEEP_LEVELS_NODE,
    KEPT_UPGRADES,
    LEHRER_LEVELS,
    NODE_BY_KEY,
    NODES,
    SPARK_BASE,
    SPARK_POWER,
    STAR_BY_KEY,
    STAR_GRACE,
    STUFE_BY_KEY,
    STUFEN,
    U_CHALLENGE_BY_KEY,
    URKNALL_LOG,
    URKNALL_MIN,
)

SAVE_VERSION = 16

# name, Grundkosten, Kostenfaktor, Runden/s pro Level, Farbe (curses), Faktor auf den Mult-Zuwachs,
# ab so vielen Urknalls verfügbar
RING_DEFS = [
    ("Rot", D(5), D("1.18"), 0.25, "red", ONE, 0),
    ("Orange", D(150), D("1.22"), 0.125, "orange", ONE, 0),
    ("Gelb", D(2_500), D("1.26"), 0.083, "yellow", ONE, 0),
    ("Grün", D(50_000), D("1.30"), 0.0625, "green", ONE, 0),
    ("Türkis", D("5e6"), D("1.34"), 0.05, "turquoise", ONE, 0),
    ("Cyan", D("5e9"), D("1.38"), 0.0417, "cyan", ONE, 0),
    ("Blau", D("1e13"), D("1.42"), 0.0357, "blue", ONE, 0),
    ("Violett", D("5e16"), D("1.46"), 0.03125, "purple", ONE, 0),
    ("Pink", D("1e21"), D("1.50"), 0.0278, "pink", ONE, 0),
    ("Weiß", D("1e28"), D("1.54"), 0.025, "white", ONE, 0),
    # Urknall-Ringe: einer nach dem anderen über die Urknall-Meilensteine, teurer,
    # mit eigenem Zuwachs-Faktor. Feste Punkte-Kosten bremsen sie spät kaum (ein
    # Prestige-Lauf dauert dann Sekunden), daher die Freischaltung über Urknalls.
    ("Nebel", D("1e300"), D(2), 0.0227, "nebel", D(3), 1),
    ("Komet", D("1e500"), D(3), 0.0208, "komet", D(10), 2),
    ("Nova", D("1e800"), D(5), 0.0192, "nova", D(30), 3),
    ("Pulsar", D("1e1200"), D(8), 0.0179, "pulsar", D(100), 5),
    ("Quasar", D("1e1800"), D(12), 0.0167, "quasar", D(300), 8),
    ("Kern", D("1e2500"), D(20), 0.0156, "kern", D(1000), 12),
]
RING_AB = [d[6] for d in RING_DEFS]   # aufsteigend, für bisect
BASE_RINGS = 10          # so viele Ringe gibt es vor dem ersten Urknall

START_LEVEL = 5          # Rot startet mit 5 Leveln, Ascension setzt auf 5 zurück
UNLOCK_LEVEL = 10        # nächster Ring wird bei Level 10 des vorigen freigeschaltet
BASE_CAP = 100           # Level-Obergrenze vor der ersten Ascension
CAP_PER_ASC = 10         # +10 Level-Obergrenze pro Ascension
COST_RATIO_PER_ASC = D("0.1")
MIN_COST_RATIO = D("1.01")
BASE_MULT_GAIN = D("0.08")
ASC_POWER = 10.0

# Meilensteine: gekaufte Level eines Rings im aktuellen Prestige-Durchlauf
# (zählen über Ascensions hinweg). 25, 50, dann alle 100.
MILESTONE_FIRST = (25, 50)
MILESTONE_EVERY = 100
MILESTONE_SPEED = 1.5

PRESTIGE_MIN = D("1e10")
PRESTIGE_BASE = D(2)     # Prestige-Mult = 2 ^ (log10(Punkte) - 9)
PRESTIGE_EXP_DIV = D(130)  # Exponent = 1 + (log10(Punkte) - 9) / 130

# Beförderung: ab Prestige-Mult ×1e8 (aktuell oder beim nächsten Prestige)
PROMOTION_MIN = D("1e8")
PROMOTION_XP_POWER = D("0.3")  # Erfahrung = floor((P.Mult / 1e8) ^ 0.3)

# key, Name, Beschreibung
PROMOTIONS = [
    ("ertrag", "Ertrag", "Mult-Zuwachs aller Ringe"),
    ("tempo", "Tempo", "Runden pro Sekunde aller Ringe"),
    ("aufstieg", "Aufstiegskraft", "Faktor pro Ascension (Standard ×10)"),
    ("verstaerker", "Verstärker", "verstärkt die drei anderen Boni"),
]
PROMOTION_KEYS = [p[0] for p in PROMOTIONS]

UP_BASE = D(1)
GEDULD_POWER = 0.05     # Upgrade Geduld: Hochzahl je Verdopplung der Laufzeit (in Minuten + 1)
LOG_INF_LIMIT = log10(INF_LIMIT)
MAX_SPEED = 1e250  # Schutz vor Überlauf der Gleitkommazahl für Runden/s

AUTO_TAKT = 1.0   # s Spielzeit: so oft entscheidet die Automatik (wie der Referenz-Bot), unabhängig von der Bildrate
AUTO_RESETS = ("prestige", "promote", "infinity", "urknall")   # Reihenfolge wie die Zähler in tick()
OFFLINE_MAX_SECONDS = 24 * 3600
OFFLINE_MAX_STEPS = 2000

# Verbund (mehrere Rechner teilen ihren Fortschritt, siehe pool.py)
VB_PARTNER = 0.75    # Runden/s × (1 + 0,75 · aktive Partner)
VB_MAX_N = 4         # höchstens so viele Partner zählen
# Sog: Anteil s = min(Rückstand zum besten Partner, VB_SOG_MAX) / VB_SOG_MAX
VB_SOG_MAX = 400.0   # Rückstand in Fortschrittspunkten, ab dem der Sog voll wirkt
VB_SOG_DIGITS = 1.0  # Mult-Zuwachs × 10^(VB_SOG_DIGITS · s)
VB_SOG_UP = 2.0      # UP × (1 + VB_SOG_UP · s)


def milestones_for(bought: int) -> int:
    n = sum(1 for m in MILESTONE_FIRST if bought >= m)
    return n + bought // MILESTONE_EVERY


def next_milestone(bought: int) -> int:
    for m in MILESTONE_FIRST:
        if bought < m:
            return m
    return (bought // MILESTONE_EVERY + 1) * MILESTONE_EVERY


def promotion_level(xp: int) -> int:
    """Level L braucht insgesamt 2^L - 1 Erfahrung."""
    return (xp + 1).bit_length() - 1


def promotion_xp_for(level: int) -> int:
    return (1 << level) - 1


def promotion_effects(levels: dict[str, int]) -> dict[str, float]:
    """Wirkung der Beförderungs-Boni bei gegebenen Leveln."""
    v = 1.0 + 0.06 * levels.get("verstaerker", 0) ** 0.5
    return {
        "ertrag": 1.0 + 0.5 * levels.get("ertrag", 0) * v,
        "tempo": 1.0 + 0.25 * levels.get("tempo", 0) ** 0.5 * v,
        "aufstieg": ASC_POWER + 0.3 * levels.get("aufstieg", 0) ** 0.8 * v,
        "verstaerker": v,
    }


@dataclass
class Modifiers:
    gain: D = ONE            # Faktor auf den Mult-Zuwachs
    speed: float = 1.0       # Faktor auf Runden/s
    asc_power: D = D(10)     # Faktor pro Ascension
    milestone: float = MILESTONE_SPEED
    exp_add: D = ZERO        # Summand auf den Exponenten
    p_mult: D = ONE          # Faktor auf den Prestige-Mult


@dataclass
class Ring:
    index: int
    level: int = 0
    asc: int = 0
    mult: D = ONE
    progress: float = 0.0
    cost_base: D = ZERO  # Kosten des ersten Levels in der aktuellen Ascension
    bought: int = 0      # gekaufte Level in diesem Prestige-Durchlauf
    # Regeln, die Herausforderungen ändern (werden nicht gespeichert)
    cap_base: int = BASE_CAP
    cap_step: int = CAP_PER_ASC
    ratio_add: D = ZERO
    cost_mult: D = ONE   # Roguelike-Karten
    runden: int = 0      # gedrehte Runden, nur für den Füllbalken (nicht gespeichert)

    def __post_init__(self) -> None:
        if self.cost_base == 0:
            self.cost_base = RING_DEFS[self.index][1]

    # --- Werte -----------------------------------------------------------
    @property
    def name(self) -> str:
        return RING_DEFS[self.index][0]

    @property
    def color(self) -> str:
        return RING_DEFS[self.index][4]

    @property
    def start_level(self) -> int:
        """Level, ab dem die Kostenzählung beginnt (geschenkte Level)."""
        if self.asc > 0 or self.index == 0:
            return START_LEVEL
        return 0

    @property
    def cap(self) -> int:
        return self.cap_base + self.cap_step * self.asc

    @property
    def cost_ratio(self) -> D:
        return max(MIN_COST_RATIO, RING_DEFS[self.index][2] + COST_RATIO_PER_ASC * self.asc + self.ratio_add)

    @property
    def cost(self) -> D:
        return self.cost_base * self.cost_ratio ** (self.level - self.start_level) * self.cost_mult

    @property
    def milestones(self) -> int:
        return milestones_for(self.bought)

    @property
    def next_milestone(self) -> int:
        return next_milestone(self.bought)

    @property
    def at_cap(self) -> bool:
        return self.level >= self.cap

    # --- Aktionen ----------------------------------------------------------
    def ascend(self) -> None:
        # Neue Grundkosten = Kosten bei der alten Obergrenze
        self.cost_base = self.cost_base * self.cost_ratio ** (self.cap - self.start_level)
        self.asc += 1
        self.level = START_LEVEL
        self.progress = 0.0

    def to_dict(self) -> dict:
        return {
            "level": self.level,
            "asc": self.asc,
            "mult": str(self.mult),
            "progress": self.progress,
            "cost_base": str(self.cost_base),
            "bought": self.bought,
        }

    @classmethod
    def from_dict(cls, index: int, d: dict) -> "Ring":
        return cls(
            index=index,
            level=int(d["level"]),
            asc=int(d["asc"]),
            mult=D(d["mult"]),
            progress=float(d["progress"]),
            cost_base=D(d["cost_base"]),
            bought=int(d.get("bought", 0)),
        )


def new_rings() -> list[Ring]:
    rings = [Ring(i) for i in range(len(RING_DEFS))]
    rings[0].level = START_LEVEL
    return rings


def new_promo_xp() -> dict[str, int]:
    return {k: 0 for k in PROMOTION_KEYS}


@dataclass
class Generator:
    index: int
    amount: D = ZERO   # aktuelle Anzahl (gekauft + erzeugt)
    bought: int = 0

    @property
    def name(self) -> str:
        return GENERATORS[self.index].name

    @property
    def cost(self) -> D:
        g = GENERATORS[self.index]
        return g.base_cost * g.cost_factor ** self.bought

    @property
    def mult(self) -> D:
        return GEN_MULT_PER_BUY ** self.bought


def new_generators() -> list[Generator]:
    return [Generator(i) for i in range(len(GENERATORS))]


def default_auto() -> dict:
    return {
        "buy": True,
        "asc": True,
        "prestige": True,
        "prestige_factor": 10.0,   # Prestige, wenn neuer Mult ≥ Faktor × aktueller
        "promote": True,
        "promote_levels": 1,       # mindestens so viele Level Gewinn
        "infinity": True,
        "infinity_factor": 1.0,    # nach Grenzbruch: erst wenn UP-Gewinn ≥ Faktor × aktuelle UP
        "urknall": True,
        "urknall_factor": 1.0,     # erst wenn Funken-Gewinn ≥ Faktor × Funken des letzten Urknalls
        "schmiede": True,
        "upgrade": True,
        "gens": True,
    }


def new_rebuy() -> dict[str, int]:
    return {r.key: 0 for r in REBUYS}


@dataclass
class Game:
    score: D = ZERO
    rings: list[Ring] = field(default_factory=new_rings)
    p_mult: D = ONE
    p_exp: D = ONE
    prestiges: int = 0
    promo_xp: dict[str, int] = field(default_factory=new_promo_xp)
    promotions: int = 0
    # Unendlichkeit
    up: D = ZERO
    infinities: int = 0
    upgrades: set[str] = field(default_factory=set)
    gens: list[Generator] = field(default_factory=new_generators)
    energy: D = ZERO
    challenge: str | None = None
    challenges_done: set[str] = field(default_factory=set)
    auto: dict = field(default_factory=default_auto)
    rebuy: dict[str, int] = field(default_factory=new_rebuy)
    up_total: D = ZERO             # insgesamt verdiente UP (für die Chronik)
    # Urknall
    funken: D = ZERO               # ausgebbar
    funken_total: D = ZERO         # insgesamt verdient
    last_funken: D = ZERO          # Gewinn des letzten Urknalls außerhalb einer Herausforderung
    urknalls: int = 0
    nodes: set[str] = field(default_factory=set)       # gekaufte Knoten des Funken-Baums
    stars: set[str] = field(default_factory=set)       # aktive Konstellationen
    stars_next: set[str] | None = None                  # vorgemerkt für den nächsten Urknall-Durchlauf
    u_challenge: str | None = None
    u_challenges_done: set[str] = field(default_factory=set)
    urknall_infs: int = 0          # Unendlichkeiten seit dem letzten Urknall
    urknall_time: float = 0.0      # seit dem letzten Urknall
    urknall_rekord: D = ZERO       # beste Punkte im laufenden Urknall-Durchlauf (für die Asche)
    # Sternenschmiede: bleibt über den Urknall
    schmieden: int = 0
    asche: D = ZERO
    veredelung: list[int] = field(default_factory=lambda: [0] * len(RING_DEFS))   # Stufe je Ring
    stufen: dict[str, int] = field(default_factory=dict)   # weitere Stufen von Upgrades (Schlüssel -> Anzahl)
    # Statistik
    best_score: D = ZERO
    total_time: float = 0.0
    run_time: float = 0.0          # seit letztem Prestige
    inf_time: float = 0.0          # seit letzter Unendlichkeit
    grenz_zeit: float = 0.0        # davon an der Grenze gewartet (vor dem Grenzbruch)
    fastest_inf: float = 0.0
    events: dict[str, float] = field(default_factory=dict)   # erstes Auftreten (Spielzeit)
    history: History = field(default_factory=History)
    wirkung_verlauf: dict[str, History] = field(default_factory=dict)  # Anteil (%) je Teil der Formel
    last_saved: float = field(default_factory=time.time)
    abzeichen: dict[str, int] = field(default_factory=dict)   # Schlüssel -> höchste Stufe, nie zurückgesetzt
    ascensions: int = 0            # alle Ascensions zusammen, nie zurückgesetzt (Füllbalken)
    rogue: Rogue | None = None     # nur im Roguelike-Lauf (eigener Spielstand)
    # nicht gespeichert: neu vergebene Abzeichen für eine Meldung, Zeit bis zur nächsten Prüfung
    neue_abzeichen: list = field(default_factory=list, repr=False, compare=False)
    abzeichen_timer: float = field(default=0.0, repr=False, compare=False)
    auto_timer: float = field(default=0.0, repr=False, compare=False)
    # nicht gespeichert: Füllstände der zurücksetzenden Automatiken je Takt (Zeit, {Art: Füllstand}, gezündet);
    # nur wenn die Oberfläche eine deque einsetzt (Bot und Offline-Nachrechnen messen nicht)
    auto_verlauf: object = field(default=None, repr=False, compare=False)
    # nicht gespeichert: Summe der Anteile seit dem letzten Verlaufswert (eine Stichprobe pro Sekunde)
    wirkung_summe: dict = field(default_factory=dict, repr=False, compare=False)
    wirkung_n: int = field(default=0, repr=False, compare=False)
    # nicht gespeichert: zusammengerechnete Wirkung der Karten (Schlüssel, Wirkung) und Änderungszähler
    _karten: tuple = field(default=((), None), repr=False, compare=False)
    _prestige_cache: tuple = field(default=(None, None), repr=False, compare=False)
    _einkommen_cache: tuple = field(default=(None, None), repr=False, compare=False)
    _karten_version: int = field(default=0, repr=False, compare=False)
    # Verbund
    pool_id: str = ""              # Kennung dieses Rechners im Pool ("" = nie benutzt)
    pool_name: str = ""
    partners: list[dict] = field(default_factory=list)   # letzter Schnappschuss der aktiven Partner
    vb_speed: float = field(default=1.0, repr=False, compare=False)   # abgeleitet, nicht gespeichert
    vb_gain: D = field(default=ONE, repr=False, compare=False)
    vb_up: D = field(default=ONE, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.apply_rules()
        self.update_verbund()

    # --- Regeln aus Herausforderungen ---------------------------------------
    def apply_rules(self) -> None:
        ratio = D("-0.02") if "teuer" in self.challenges_done else ZERO
        if self.challenge == "teuer":
            ratio += D("0.1")
        if self.star("schmied"):
            ratio -= D("0.03")
        short = self.challenge == "kurz"
        w = self.karten()
        for r in self.rings:
            r.ratio_add = ratio + w.ratio_add
            r.cap_base = max(20, (50 if short else BASE_CAP) + w.cap_add)
            r.cap_step = 5 if short else CAP_PER_ASC
            r.cost_mult = w.cost

    # --- Boni -----------------------------------------------------------------
    def has(self, upgrade: str) -> bool:
        """Unendlichkeits-Upgrade oder Knoten des Funken-Baums gekauft."""
        return upgrade in self.upgrades or upgrade in self.nodes

    def karten(self) -> Wirkung:
        """Wirkung der aktiven Roguelike-Karten (außerhalb eines Laufs: keine)."""
        r = self.rogue
        if r is None or not r.aktiv:
            return KEINE
        key = (int(self.total_time), self.infinities, self._karten_version)
        if self._karten[0] != key:  # höchstens einmal pro Sekunde neu zusammenrechnen
            self._karten = (key, summe(r.aktiv, self.total_time, self.infinities))
        return self._karten[1]

    def star(self, key: str) -> bool:
        """Konstellation aktiv."""
        return key in self.stars

    def u_done(self, key: str) -> bool:
        return key in self.u_challenges_done

    def promo_levels(self) -> dict[str, int]:
        return {k: promotion_level(xp) for k, xp in self.promo_xp.items()}

    def promo_bonus_levels(self) -> int:
        """Geschenkte Level auf jeden Beförderungs-Bonus (Lehrer, Gedächtnislos)."""
        return (LEHRER_LEVELS if self.star("lehrer") else 0) + (GEDAECHTNIS_LEVELS if self.u_done("gedaechtnislos") else 0)

    def promo_boni_aktiv(self) -> bool:
        return self.challenge != "ohne_bef" and self.u_challenge != "gedaechtnislos"

    def promo_effects(self, levels: dict[str, int] | None = None) -> dict[str, float]:
        """Wirkung der Boni; ``levels`` (Level aus Erfahrung) für Vorschauen, sonst die aktuellen."""
        if not self.promo_boni_aktiv():
            return promotion_effects({})
        bonus = self.promo_bonus_levels() + self.karten().promo_levels
        levels = self.promo_levels() if levels is None else levels
        return promotion_effects({k: max(0, v + bonus) for k, v in levels.items()})

    def broken(self) -> bool:
        """Grenzbruch gekauft: Punkte dürfen über die Grenze wachsen."""
        return self.has("grenzbruch")

    def energy_power(self) -> D:
        power = ENERGY_POWER + D("0.02") * self.rebuy["energiefluss"] + self.karten().energy_add
        if self.u_done("stillstand"):
            power += D("0.1")
        return power

    def energy_effect(self) -> D:
        # ponytail: über float-Logarithmen, eine Decimal-Potenz kostete pro Aufruf ~0,2 ms
        return fpow10(float(self.energy_power()) * flog10(ONE + self.energy))

    def gen_factor(self) -> D:
        f = D(2) ** self.rebuy["gen_plus"] * self.karten().gens
        if self.has("kernkraft"):
            f *= 100
        if self.star("dynamo"):
            f *= 1000
        return f

    def wirkung(self) -> dict[str, float]:
        """Stellen, die jeder wirksame Teil der Formel zu den Punkten/s beiträgt.

        Punkte/s = (Ringe·Prestige·Zeit)^Exp · Runden/s, also
        log = Exp·(log Ringe + log Prestige + log Zeit) + log Runden/s. Beim Exponenten
        zählt, was er über ^1 hinaus bringt. Energie vervielfacht den Zuwachs jedes
        Rings, also ungefähr jeden Ring-Mult; ihr Teil wird bei den Ringen abgezogen.
        Reihenfolge wie in der Formel.
        """
        mods = self.modifiers()
        e = float(self.exponent(mods))
        lr = float(log10(self.mult_product()))
        lp = float(log10(self.p_mult))
        lz = float(log10(mods.p_mult))
        s = self.laps_per_second(mods)
        le = 0.0
        if self.gens_active():
            le = min(lr, len(self.unlocked_rings()) * float(log10(self.energy_effect())))
        w = {"Ringe": e * (lr - le)}
        if self.gens_active():
            w["Energie"] = e * le
        if self.prestiges:
            w["Prestige"] = e * lp
        if self.has("prestige_time"):
            w["Zeit"] = e * lz
        if e != 1:
            w["Exp"] = (e - 1) * (lr + lp + lz)
        w["Runden/s"] = math.log10(s) if s > 0 else 0.0
        return w

    def wirkung_anteile(self) -> dict[str, float]:
        """Wirkung je Teil im Verhältnis zum stärksten Teil (0–1)."""
        w = self.wirkung()
        top = max(max(w.values()), 1e-9)
        return {k: max(0.0, min(1.0, v / top)) for k, v in w.items()}

    def gens_active(self) -> bool:
        return self.has("gens") and self.u_challenge != "stillstand" and "gens_off" not in self.karten()

    def modifiers(self) -> Modifiers:
        """Sammelt alle globalen Boni."""
        eff = self.promo_effects()
        speed = eff["tempo"]
        if self.has("speed1"):
            speed *= 1.5
        if self.has("inf_speed"):
            speed *= (1 + self.infinities) ** (0.3 * (1 + self.plus("inf_speed")))
        if "fuenf" in self.challenges_done:
            speed *= 1.5
        if self.has("glut"):
            speed *= 3
        if self.star("laeufer"):
            speed *= 1 + self.urknalls
        w = self.karten()
        speed = min(MAX_SPEED, speed * w.speed * 1.5 ** min(self.rebuy["tempo_plus"], 1000) * self.vb_speed)
        aufwind = 2.0 + 4.0 * self.plus("asc_plus") if self.has("asc_plus") else 0.0
        asc_power = (eff["aufstieg"] + aufwind + w.asc_add) * w.asc_mult
        exp_add = ZERO
        if self.has("exp1"):
            exp_add += D("0.01") + D("0.02") * self.plus("exp1")
        if self.has("exp2"):
            exp_add += D("0.02") + D("0.04") * self.plus("exp2")
        exp_add += D("0.005") * self.rebuy["exp_plus"]
        if self.has("tiefenzeit"):
            exp_add += D("0.05")
        if self.u_done("gegenwind"):
            exp_add += D("0.05")
        exp_add += w.exp_add
        gain = D(repr(eff["ertrag"])) * self.energy_effect() * D(2) ** self.rebuy["ertrag_plus"]
        if self.has("glut"):
            gain *= 3
        if self.star("sammler"):
            gain *= fpow10(0.5 * flog10(1 + self.funken_total))
        if self.has("urfeuer"):
            gain *= 1 + self.funken_total
        gain *= w.gain
        gain *= self.vb_gain
        p_mult = ONE
        if self.has("prestige_time"):
            p_mult = self.geduld()
        return Modifiers(
            gain=gain,
            speed=speed,
            asc_power=D(repr(asc_power)),
            milestone=(1.6 if "kurz" in self.challenges_done else MILESTONE_SPEED) + w.milestone_add,
            exp_add=exp_add,
            p_mult=p_mult,
        )

    # --- Verbund ------------------------------------------------------------
    def set_partners(self, partners: list[dict]) -> None:
        """Schnappschuss der aktiven Partner übernehmen (aus pool.py, über die Oberfläche)."""
        self.partners = [
            {"id": str(p["id"]), "name": str(p.get("name", "")), "fortschritt": float(p["fortschritt"]),
             "urknalls": int(p.get("urknalls", 0)), "zeit": float(p.get("zeit", 0.0))}
            for p in partners
        ]
        self.update_verbund()

    def verbund_lag(self) -> float:
        """Rückstand zum besten Partner in Fortschrittspunkten (0, wenn man vorn liegt)."""
        if not self.partners:
            return 0.0
        best = max(p["fortschritt"] for p in self.partners)
        return max(0.0, best - self.progress())

    def update_verbund(self) -> None:
        """Partner-Bonus und Sog neu berechnen (einmal pro Tick, nicht pro Ring)."""
        if not self.partners:
            self.vb_speed, self.vb_gain, self.vb_up = 1.0, ONE, ONE
            return
        self.vb_speed = 1.0 + VB_PARTNER * min(len(self.partners), VB_MAX_N)
        s = round(min(self.verbund_lag(), VB_SOG_MAX) / VB_SOG_MAX, 6)
        self.vb_gain = D(10) ** D(repr(VB_SOG_DIGITS * s)) if s > 0 else ONE
        self.vb_up = D(repr(1 + VB_SOG_UP * s)) if s > 0 else ONE
    def geduld(self) -> D:
        """Teil „Zeit“ (Upgrade Geduld): max(√(1 + m), Prestige-Mult^(GEDULD_POWER · log2(1 + m))),
        m = Minuten des Prestige-Laufs. Früh zählt die Wurzel, später wächst er mit dem Prestige-Mult."""
        m = 1 + self.run_time / 60
        power = GEDULD_POWER * (1 + self.plus("prestige_time"))
        return max(D(repr(m ** 0.5)), fpow10(power * math.log2(m) * flog10(self.p_mult)))

    def ring_speed(self, r: Ring, mods: Modifiers | None = None) -> float:
        mods = mods or self.modifiers()
        w = self.karten()
        if ("nur_rot" in w and r.index) or r.index == w.ring_aus:
            return 0.0
        if r.level <= 0:
            return 0.0
        # Ring-Kurve (kurven.py): Grund-Ringe zählen Obergrenze · Kurve(Level / Obergrenze),
        # Urknall-Ringe Level · Kurve(Zeit seit dem Urknall / 1 h)
        if r.index < GRUND_RINGE:
            cap = r.cap
            stufe = cap * tempo_faktor(r.index, r.level / cap)
        else:
            stufe = r.level * zeit_faktor(r.index, self.urknall_time)
        speed = RING_DEFS[r.index][3] * stufe * mods.milestone ** r.milestones * mods.speed
        return min(speed, MAX_SPEED)

    def ring_gain(self, r: Ring, mods: Modifiers | None = None) -> D:
        mods = mods or self.modifiers()
        return BASE_MULT_GAIN * mods.asc_power ** r.asc * mods.gain * RING_DEFS[r.index][5]

    # --- abgeleitete Werte ------------------------------------------------
    def ring_mult(self, r: Ring) -> D:
        """Mult eines Rings mit Veredelung: Mult^(1 + VEREDEL_STUFE · Stufe)."""
        v = self.veredelung[r.index]
        if not v or r.mult <= ONE:
            return r.mult
        return fpow10((1 + ur.VEREDEL_STUFE * v) * flog10(r.mult))

    def mult_product(self) -> D:
        prod = ONE
        for r in self.rings:
            prod *= self.ring_mult(r)
        return prod

    def exponent(self, mods: Modifiers | None = None) -> D:
        mods = mods or self.modifiers()
        exp = self.p_exp + mods.exp_add
        if self.u_challenge == "gegenwind":
            exp *= D("0.8")
        w = self.karten()
        return max(D("0.1"), exp * w.exp_mult * w.income_pow)

    def income_per_lap(self, mods: Modifiers | None = None) -> D:
        mods = mods or self.modifiers()
        prod = self.mult_product()
        w = self.karten()
        if "doppelgaenger" in w:
            prod *= max(self.ring_mult(r) for r in self.rings)
        # Die Potenz kostet ~100 µs. Das Bild rechnet sie mit demselben Stand, mit dem der
        # nächste Tick beginnt: einmal rechnen, beim zweiten Mal nehmen.
        key = (prod * self.p_mult * mods.p_mult, self.exponent(mods), w.punkte)
        if self._einkommen_cache[0] != key:
            self._einkommen_cache = (key, key[0] ** key[1] * key[2])
        return self._einkommen_cache[1]

    def laps_per_second(self, mods: Modifiers | None = None) -> float:
        mods = mods or self.modifiers()
        return sum(self.ring_speed(r, mods) for r in self.rings)

    def income_per_second(self, mods: Modifiers | None = None) -> D:
        mods = mods or self.modifiers()
        if self.score >= INF_LIMIT and not self.broken():
            return ZERO
        return self.income_per_lap(mods) * D(repr(self.laps_per_second(mods)))

    def ringe_verfuegbar(self) -> int:
        """Ringe, die es bei dieser Anzahl Urknalls gibt (ohne Sperren durch Herausforderungen)."""
        return bisect.bisect_right(RING_AB, self.urknalls)

    def max_rings(self) -> int:
        n = self.ringe_verfuegbar()
        if self.karten().ringe_max:
            n = min(n, self.karten().ringe_max)
        if self.u_challenge == "einsamkeit":
            n = 6
        if self.challenge == "fuenf":
            n = min(n, 5)
        return n

    def is_unlocked(self, i: int) -> bool:
        if i >= self.max_rings():
            return False
        if i == 0 or "alle_frei" in self.karten():
            return True
        r = self.rings[i]
        prev = self.rings[i - 1]
        return r.level > 0 or r.asc > 0 or prev.level >= UNLOCK_LEVEL or prev.asc > 0

    def unlocked_rings(self) -> list[Ring]:
        """Wie is_unlocked für jeden Ring, aber max_rings() und die Karten nur einmal."""
        rings = self.rings
        alle = "alle_frei" in self.karten()
        return [r for r in rings[: self.max_rings()]
                if r.index == 0 or alle or r.level > 0 or r.asc > 0
                or rings[r.index - 1].level >= UNLOCK_LEVEL or rings[r.index - 1].asc > 0]

    # --- Zeit ---------------------------------------------------------------
    def tick(self, dt: float) -> None:
        if dt <= 0:
            return
        echt, dt = dt, dt * self.karten().zeit   # Zeitraffer: das Spiel läuft schneller, die Uhr nicht
        if "leck" in self.karten():
            self.energy *= D(repr(0.98 ** (echt / 60)))
        self._tick_generators(dt)
        # Erst ab dem Bild nach dem Erreichen der Grenze: sofortige Auto-Unendlichkeit bekommt genau ×1
        if self.score >= INF_LIMIT and not self.broken():
            self.grenz_zeit += dt
        if self.partners:
            self.update_verbund()
        mods = self.modifiers()
        income = self.income_per_lap(mods)
        laps = 0
        for r in self.rings:
            if r.level <= 0:
                continue
            p = r.progress + self.ring_speed(r, mods) * dt
            n = int(p)
            r.progress = p - n
            if n:
                r.runden += n
                r.mult += self.ring_gain(r, mods) * n
                laps += n
        if laps:
            self.score += income * laps
            if self.score > INF_LIMIT and not self.broken():
                self.score = INF_LIMIT
            if self.score > self.best_score:
                self.best_score = self.score
            if self.score > self.urknall_rekord:
                self.urknall_rekord = self.score
        self.total_time += echt
        self.run_time += dt
        self.inf_time += dt
        if self.schmieden:
            self.asche += D(repr(self.asche_rate() * dt))
        self.urknall_time += echt
        if self.total_time >= self.history.next_time():
            self.zeichne_wirkung_auf()
            self.history.record(self.total_time, self.progress())
        # Automatik im festen Takt: Spät steigt jeder Aufruf alle Ringe einmal auf. Pro Bild hinge
        # das Tempo sonst an der Bildrate (4 Bilder/s ≈ 4× so viele Ascensions wie der Bot).
        self.auto_timer += dt
        if self.auto_timer >= AUTO_TAKT:
            self.auto_timer = (self.auto_timer - AUTO_TAKT) % AUTO_TAKT
            if self.auto_verlauf is None:
                self.automate()
            else:
                stand = self.auto_fuellstand()   # vor der Entscheidung: zeigt die Spitze beim Zünden
                vorher = (self.prestiges, self.promotions, self.infinities, self.urknalls)
                self.automate()
                nachher = (self.prestiges, self.promotions, self.infinities, self.urknalls)
                gezuendet = next((k for k, a, b in zip(AUTO_RESETS, vorher, nachher) if b > a), None)
                self.auto_verlauf.append((self.total_time, stand, gezuendet))
        self.abzeichen_timer += echt
        if self.abzeichen_timer >= 1.0:  # Abzeichen, Anteile und Karten höchstens einmal pro Sekunde
            self.abzeichen_timer = 0.0
            self.pruefe_abzeichen()
            self.rogue_tick()
            for name, anteil in self.wirkung_anteile().items():
                self.wirkung_summe[name] = self.wirkung_summe.get(name, 0.0) + anteil
            self.wirkung_n += 1

    def wirkung_mittel(self) -> dict[str, float]:
        """Mittlere Anteile seit dem letzten Verlaufswert (ohne Stichprobe: die jetzigen)."""
        if not self.wirkung_n:
            return self.wirkung_anteile()
        return {k: v / self.wirkung_n for k, v in self.wirkung_summe.items()}

    def zeichne_wirkung_auf(self) -> None:
        """Mittlere Anteile seit dem letzten Verlaufswert aufzeichnen, im Takt des Fortschritts.

        Mittelwert statt Momentaufnahme: Innerhalb eines Prestige-Zyklus springen die
        Anteile stark (direkt danach sind die Ring-Mults klein).
        """
        for name, anteil in self.wirkung_mittel().items():
            # neue Teile beginnen am selben Zeitpunkt wie der nächste Fortschrittswert
            h = self.wirkung_verlauf.setdefault(name, History(start=self.history.next_time(), step=self.history.step))
            h.record(self.total_time, anteil * 100)
        self.wirkung_summe, self.wirkung_n = {}, 0

    # --- Abzeichen ---------------------------------------------------------------
    def pruefe_abzeichen(self) -> None:
        """Vergibt neu erreichte Stufen; schon volle Abzeichen werden nicht mehr geprüft."""
        for a in ABZEICHEN:
            if self.abzeichen.get(a.key, 0) < a.stufen:
                self.vergib_abzeichen(a.key, min(a.stufen, a.stufe(self)))

    def vergib_abzeichen(self, key: str, stufe: int) -> None:
        """Hebt ein Abzeichen auf ``stufe`` (nie zurück) und merkt es für eine Meldung vor."""
        if stufe > self.abzeichen.get(key, 0):
            self.abzeichen[key] = stufe
            self.neue_abzeichen.append((key, stufe))

    def _tick_generators(self, dt: float) -> None:
        if not self.gens_active():
            return
        step = D(repr(dt))
        # von oben nach unten: Generator k erzeugt Generator k-1
        for k in range(len(self.gens) - 1, 0, -1):
            g = self.gens[k]
            if g.amount > 0:
                self.gens[k - 1].amount += self.gen_production(k) * step
        self.energy += self.energy_per_second() * step

    def gen_production(self, k: int) -> D:
        """Was Generator k pro Sekunde erzeugt (k=0: Energie, sonst Generator k-1)."""
        g = self.gens[k]
        prod = g.amount * g.mult * self.gen_factor()
        if k == 0 and self.has("gen_boost"):
            prod *= 3
        return prod

    def energy_per_second(self) -> D:
        return self.gen_production(0)

    def catch_up(self, seconds: float, max_steps: int = OFFLINE_MAX_STEPS) -> D:
        """Offline-Fortschritt in wenigen großen Schritten nachrechnen.

        Automatisierung läuft dabei mit. Gibt die Punkte-Differenz zurück
        (0, falls zwischendurch ein Reset passiert ist).
        """
        seconds = max(0.0, min(seconds, OFFLINE_MAX_SECONDS))
        before = self.score
        if seconds <= 0:
            return ZERO
        steps = max(1, min(max_steps, int(seconds)))
        dt = seconds / steps
        for _ in range(steps):
            self.tick(dt)
        if seconds >= AUSGESCHLAFEN_S:
            self.vergib_abzeichen("ausgeschlafen", 1)
        return max(ZERO, self.score - before)

    # --- Chronik ----------------------------------------------------------------
    def progress(self) -> float:
        """Fortschrittswert für Chronik und Schatten (steigt nur)."""
        return progress_index(self.best_score, self.up_total, self.funken_total)

    def mark(self, event: str) -> None:
        """Merkt sich, wann ein Ereignis zum ersten Mal passiert ist."""
        self.events.setdefault(event, round(self.total_time, 1))

    # --- Automatisierung --------------------------------------------------------
    def auto_on(self, name: str) -> bool:
        upgrade = {
            "buy": "auto_buy",
            "asc": "auto_asc",
            "prestige": "auto_prestige",
            "promote": "auto_promote",
            "infinity": "auto_infinity",
            "urknall": "uhrwerk",
            "schmiede": "blasebalg",
            "upgrade": "auto_upgrade",
            "gens": "auto_gens",
        }[name]
        return self.has(upgrade) and bool(self.auto.get(name))

    def automate(self) -> None:
        if not self.upgrades and not self.nodes:
            return
        if self.auto_on("urknall") and self.can_urknall() and self.auto_urknall_ready():
            self.urknall()
            return
        if self.auto_on("schmiede"):
            self.schmiede_auto()   # gibt nur Funken und Asche aus, setzt nichts zurück
        if self.auto_on("upgrade"):
            self.upgrade_auto()    # gibt nur UP aus
        if self.auto_on("gens"):
            self.generatoren_kaufen()   # nach den Upgrades: gibt nur übrige UP aus
        if self.can_infinity():
            # Nach dem Urknall kurz warten, damit freie Konstellations-Plätze belegt werden können.
            sterne_warten = self.sterne_frei() and self.urknall_time < STAR_GRACE
            if self.auto_on("infinity") and self.auto_infinity_ready() and not sterne_warten:
                self.infinity()
                return
            if not self.broken():
                # An der Grenze nichts zurücksetzen: sonst wäre die Unendlichkeit verloren.
                return
        if self.auto_on("promote"):
            key = self.auto_promote_choice()
            if key:
                self.promote(key)
                return
        if self.auto_on("prestige") and self.can_prestige():
            mult, _ = self.prestige_gain()
            if mult >= self.p_mult * D(repr(self.auto["prestige_factor"])):
                self.prestige()
                return
        if self.auto_on("asc"):
            self.ascend_all()
        if self.auto_on("buy"):
            self.buy_all()

    def auto_fuellstand(self) -> dict[str, float]:
        """Wie nah jede eingeschaltete, zurücksetzende Automatik an ihrer Schwelle ist (≥ 1: löst aus).

        In Stellen gemessen (log); bei mehreren Bedingungen zählt die schwächste. Nur für die Anzeige.
        """
        def anteil(gain, need) -> float:   # Stellen von gain / Stellen von need, ≥ 1 genau wenn gain ≥ need
            return flog10(ONE + gain) / flog10(ONE + need) if need > 0 else 1.0

        stand = {}
        if self.auto_on("prestige"):
            stand["prestige"] = min(anteil(self.score, PRESTIGE_MIN),
                                    anteil(self.prestige_gain()[0], self.p_mult * D(repr(self.auto["prestige_factor"]))))
        if self.auto_on("promote"):
            if self.promotion_allowed():
                levels = self.promo_levels()
                key = min(PROMOTION_KEYS, key=lambda k: levels[k])
                ziel = max(1, int(self.auto.get("promote_levels", 1)))
                stand["promote"] = (math.log2(self.promo_xp[key] + self.promotion_xp_gain() + 1) - levels[key]) / ziel
            else:
                stand["promote"] = 0.0
        if self.auto_on("infinity"):
            f = anteil(self.score, INF_LIMIT)
            if self.broken():
                f = min(f, anteil(self.up_gain(), self.up * D(repr(self.auto.get("infinity_factor", 1.0)))))
            stand["infinity"] = f
        if self.auto_on("urknall"):
            stand["urknall"] = 0.0 if not self.broken() else min(anteil(self.urknall_basis(), URKNALL_MIN),
                                                                  anteil(self.funken_gain(), self.urknall_need()))
        return stand

    def auto_infinity_ready(self) -> bool:
        """Vor dem Grenzbruch sofort, danach erst bei genug UP-Gewinn."""
        if not self.broken():
            return True
        return self.up_gain() >= self.up * D(repr(self.auto.get("infinity_factor", 1.0)))

    def urknall_need(self) -> D:
        """Funken, ab denen Auto-Urknall auslöst; in einer Urknall-Herausforderung reicht einer."""
        if self.u_challenge:
            return ONE
        return max(ONE, self.last_funken * D(repr(self.auto.get("urknall_factor", 1.0))))

    def auto_urknall_ready(self) -> bool:
        return self.funken_gain() >= self.urknall_need()

    def auto_promote_choice(self) -> str | None:
        """Der Bonus mit dem niedrigsten Level, falls er genug Level gewinnt."""
        if not self.promotion_allowed():
            return None
        levels = self.promo_levels()
        key = min(PROMOTION_KEYS, key=lambda k: levels[k])
        now, after = self.promotion_preview(key)
        if after - now >= max(1, int(self.auto.get("promote_levels", 1))):
            return key
        return None

    # --- Kaufen ---------------------------------------------------------------
    def can_buy(self, i: int) -> bool:
        r = self.rings[i]
        return self.is_unlocked(i) and not r.at_cap and self.score >= r.cost

    def buy(self, i: int) -> bool:
        if not self.can_buy(i):
            return False
        r = self.rings[i]
        self.score -= r.cost
        r.level += 1
        r.bought += 1
        return True

    def buy_max(self, i: int) -> int:
        n = 0
        while self.buy(i):
            n += 1
        return n

    def buy_all(self) -> int:
        """Kauft immer das günstigste Level, bis nichts mehr bezahlbar ist.

        Nutzt eine Prioritätswarteschlange: Nach einem Kauf wird nur der
        Preis des gekauften Rings neu berechnet (alter Preis × Kostenfaktor).
        """
        n = self._alles_bis_cap()
        if n:
            return n
        heap = [(r.cost, r.index) for r in self.unlocked_rings() if not r.at_cap]
        heapq.heapify(heap)
        queued = {i for _, i in heap}
        ratio = {r.index: r.cost_ratio for r in self.rings}
        naechste = 64
        while heap and self.score >= heap[0][0]:
            if n >= naechste:   # viele Käufe: auf einmal bis zur Preisschwelle, dann wieder einzeln
                n += self._bis_schwelle()
                naechste = n + 64
                heap = [(r.cost, r.index) for r in self.unlocked_rings() if not r.at_cap]
                heapq.heapify(heap)
                queued = {i for _, i in heap}
                if not heap or self.score < heap[0][0]:
                    break
            cost, i = heapq.heappop(heap)
            r = self.rings[i]
            self.score -= cost
            r.level += 1
            r.bought += 1
            n += 1
            if not r.at_cap:
                heapq.heappush(heap, (cost * ratio[i], i))
            else:
                queued.discard(i)
            # Der Kauf kann den nächsten Ring freischalten
            j = i + 1
            if j < len(self.rings) and j not in queued and self.is_unlocked(j) and not self.rings[j].at_cap:
                heapq.heappush(heap, (self.rings[j].cost, j))
                queued.add(j)
        return n

    def _alles_bis_cap(self) -> int:
        """Reicht das Geld, um jeden offenen Ring bis zur Obergrenze zu kaufen, kauft „immer das
        günstigste“ genau das: Dann alles auf einmal, ohne Heap und Schwelle. Im Spätspiel ist das
        fast jedes Bild so (nach Auto-Ascension). Nur wenn kein weiterer Ring frei werden kann, sonst
        würde dessen billiges Level dazwischen gekauft."""
        frei = self.unlocked_rings()
        if len(frei) < self.max_rings():
            return 0
        kauf = []
        for r in frei:
            k = r.cap - r.level
            if k > 0:
                q = r.cost_ratio
                kauf.append((r, k, r.cost * (q ** k - 1) / (q - 1)))
        if not kauf or sum(c for *_, c in kauf) > self.score:
            return 0
        for r, k, c in kauf:
            self.score -= c
            r.level += k
            r.bought += k
        return sum(k for _, k, _ in kauf)

    def _bis_schwelle(self) -> int:
        """Kauft auf einmal alle Level unter einer Preisschwelle, also dasselbe wie „immer das
        günstigste“, nur ohne Tausende Einzelkäufe pro Bild. Die Schwelle wird über Logarithmen
        gesucht (mit etwas Abstand, weil float); den Rest erledigt der Heap in buy_all."""
        frei = self.unlocked_rings()
        offen = [r for r in frei if not r.at_cap]
        if not offen or self.score <= 0:
            return 0
        ls = flog10(self.score) - 1e-6
        # je Ring: (Ring, log Kosten, log Faktor, freie Level, log(Faktor - 1), Faktor), einmal berechnet
        daten = []
        for r in offen:
            q = r.cost_ratio
            lq = flog10(q)
            daten.append((r, flog10(r.cost), lq, r.cap - r.level, math.log10(10 ** lq - 1), q))

        def anzahl(t: float) -> list[int]:
            return [0 if t < lc else min(n, int((t - lc) / lq) + 1) for _, lc, lq, n, _, _ in daten]

        def log_summe(ks: list[int]) -> float:
            terme = [lc + k * lq + math.log10(1 - 10 ** (-k * lq)) - lq1
                     for (_, lc, lq, _, lq1, _), k in zip(daten, ks) if k]
            if not terme:
                return -math.inf
            m = max(terme)
            return m + math.log10(sum(10 ** (x - m) for x in terme))

        lo, hi = min(d[1] for d in daten), ls
        # Schaltet ein Ring auf Level UNLOCK_LEVEL den nächsten frei, endet die Schwelle bei diesem
        # Level: Danach konkurriert der neue Ring mit, das erledigt der Heap (wie „immer das günstigste“).
        last = frei[-1]
        if len(frei) < self.max_rings() and last.level < UNLOCK_LEVEL and not last.asc:
            hi = min(hi, flog10(last.cost) + (UNLOCK_LEVEL - 1 - last.level) * flog10(last.cost_ratio))
        if lo > hi or log_summe(anzahl(lo)) > ls:
            return 0
        for _ in range(25):   # Breite/2^25 reicht: Reste unter der Schwelle kauft der Heap
            if anzahl(lo) == anzahl(hi):   # Treppenfunktion: dazwischen ändert sich nichts mehr
                break
            mid = (lo + hi) / 2
            if log_summe(anzahl(mid)) <= ls:
                lo = mid
            else:
                hi = mid
        kauf = [(r, k, q) for (r, *_, q), k in zip(daten, anzahl(lo)) if k]
        kosten = [r.cost * (q ** k - 1) / (q - 1) for r, k, q in kauf]
        if sum(kosten) > self.score:   # float lag daneben: lieber einzeln kaufen
            return 0
        for (r, k, _), c in zip(kauf, kosten):
            self.score -= c
            r.level += k
            r.bought += k
        return sum(k for _, k, _ in kauf)

    def can_ascend(self, i: int) -> bool:
        return self.rings[i].at_cap and "no_asc" not in self.karten()

    def ascend(self, i: int) -> bool:
        if not self.can_ascend(i):
            return False
        self.rings[i].ascend()
        self.ascensions += 1
        return True

    def ascend_all(self) -> int:
        n = 0
        for r in self.rings:
            if self.ascend(r.index):
                n += 1
        return n

    # --- Prestige -------------------------------------------------------------
    def prestige_gain(self) -> tuple[D, D]:
        """(Mult, Exponent) die ein Prestige jetzt bringen würde."""
        if self.score < PRESTIGE_MIN:
            return ONE, ONE
        # Genau in Decimal (float verschob Entscheidungen der Automatik und des Bots), dafür
        # zwischengespeichert: Pro Bild fragen Oberfläche und Automatik mehrmals nach demselben Stand.
        w = self.karten()
        key = (self.score, self.star("ausdauer"), "ungebremst" in w, w.p_gain)
        if self._prestige_cache[0] == key:
            return self._prestige_cache[1]
        lg = log10(self.score)
        if lg > LOG_INF_LIMIT:
            # Über der Grenze zählen nur √(zusätzliche Stellen), sonst schaukelt
            # sich Prestige → Punkte → Prestige ins Unendliche auf.
            power = D("0.6") if self.star("ausdauer") else D("0.5")
            if "ungebremst" in w:
                power = ONE
            lg = LOG_INF_LIMIT + (lg - LOG_INF_LIMIT) ** power
        lg -= 9
        ergebnis = (PRESTIGE_BASE ** lg * w.p_gain, ONE + lg / PRESTIGE_EXP_DIV)
        self._prestige_cache = (key, ergebnis)
        return ergebnis

    def can_prestige(self) -> bool:
        if self.score < PRESTIGE_MIN:
            return False
        mult, exp = self.prestige_gain()
        return mult > self.p_mult or exp > self.p_exp

    def _reset_run(self) -> None:
        self.score = ZERO
        self.rings = new_rings()
        self.rings[0].level = max(START_LEVEL, self.karten().start_level)
        self.run_time = 0.0
        self.apply_rules()

    def prestige(self) -> bool:
        if not self.can_prestige():
            return False
        mult, exp = self.prestige_gain()
        self.p_mult = max(self.p_mult, mult)
        self.p_exp = max(self.p_exp, exp)
        self.prestiges += 1
        self.mark("prestige")
        if "goldregen" in self.karten():
            self.up += 1
            self.up_total += 1
        self._reset_run()
        return True

    # --- Beförderung ------------------------------------------------------------
    def promotion_allowed(self) -> bool:
        return self.challenge != "ohne_bef" and "no_promote" not in self.karten()

    def promotion_basis(self) -> D:
        """Der höhere Wert aus aktuellem und nächstem Prestige-Mult."""
        return max(self.p_mult, self.prestige_gain()[0])

    def promotion_unlocked(self) -> bool:
        return (
            self.promotions > 0
            or self.infinities > 0
            or any(self.promo_xp.values())
            or self.promotion_basis() >= PROMOTION_MIN
        )

    def promotion_xp_gain(self) -> int:
        basis = self.promotion_basis()
        if basis < PROMOTION_MIN or not self.promotion_allowed():
            return 0
        xp = int(floor((basis / PROMOTION_MIN) ** PROMOTION_XP_POWER))
        if "ohne_bef" in self.challenges_done:
            xp *= 2
        if self.has("keep_promo"):
            xp *= 3
        return xp

    def promotion_preview(self, key: str) -> tuple[int, int]:
        """(Level jetzt, Level nach Beförderung) für einen Bonus."""
        xp = self.promo_xp[key]
        return promotion_level(xp), promotion_level(xp + self.promotion_xp_gain())

    def can_promote_any(self) -> bool:
        gain = self.promotion_xp_gain()
        return gain > 0 and any(promotion_level(x + gain) > promotion_level(x) for x in self.promo_xp.values())

    def can_promote(self, key: str) -> bool:
        now, after = self.promotion_preview(key)
        return after > now

    def promote(self, key: str) -> bool:
        if key not in self.promo_xp or not self.can_promote(key):
            return False
        self.promo_xp[key] += self.promotion_xp_gain()
        self.promotions += 1
        self.mark("promotion")
        self.p_mult = ONE
        self.p_exp = ONE
        self._reset_run()
        return True

    # --- Unendlichkeit ------------------------------------------------------------
    def infinity_unlocked(self) -> bool:
        return self.infinities > 0 or self.up > 0 or bool(self.upgrades)

    def can_infinity(self) -> bool:
        return self.score >= INF_LIMIT

    def up_gain(self) -> D:
        done = set(self.challenges_done)
        if self.challenge and self.can_infinity():
            done.add(self.challenge)  # wird mit dieser Unendlichkeit geschafft
        gain = UP_BASE * (1 + len(done) * (2 if self.star("waechter") else 1))
        if self.has("up_mult"):
            gain *= 2 * D(5) ** self.plus("up_mult")
        if self.has("nachgluehen"):
            gain *= 3
        if self.star("schatz"):
            gain *= 1 + log10(1 + self.funken_total)
        gain *= D(2) ** self.rebuy["up_plus"]
        return floor(gain * self.vb_up * self.break_bonus() * self.grenz_faktor() * self.karten().up)

    def grenz_faktor(self) -> D:
        """UP-Faktor fürs Warten an der Grenze: wächst langsam bis höchstens ×2."""
        t = self.grenz_zeit
        return ONE + D(repr(t / (GRENZ_WARTEN + t))) if t > 0 else ONE

    def break_bonus(self) -> D:
        """UP-Faktor für Punkte über der Grenze (nur nach dem Grenzbruch)."""
        if not self.broken() or self.score <= INF_LIMIT:
            return ONE
        power = D("3.5") if self.has("grenzgaenger") else BREAK_UP_POWER
        return (log10(self.score) / LOG_INF_LIMIT) ** power

    def rebuy_cost(self, key: str) -> D:
        r = REBUY_BY_KEY[key]
        n = self.rebuy[key]
        return r.base_cost * r.cost_factor ** n * REBUY_GROWTH ** (n * (n - 1) // 2)

    def can_buy_rebuy(self, key: str) -> bool:
        return self.broken() and self.up >= self.rebuy_cost(key)

    def buy_rebuy(self, key: str) -> bool:
        if key not in REBUY_BY_KEY or not self.can_buy_rebuy(key):
            return False
        self.up -= self.rebuy_cost(key)
        self.rebuy[key] += 1
        return True

    def _reset_infinity(self) -> None:
        self.p_mult = ONE
        self.p_exp = ONE
        self.inf_time = 0.0
        self.grenz_zeit = 0.0
        self._reset_run()

    def infinity(self) -> D:
        """Löst Unendlichkeit aus. Gibt die gewonnenen UP zurück."""
        if not self.can_infinity():
            return ZERO
        if self.challenge:
            self.challenges_done.add(self.challenge)
            self.challenge = None
        gain = self.up_gain()
        self.up += gain
        self.up_total += gain
        self.mark("infinity")
        if len(self.challenges_done) == len(CHALLENGE_BY_KEY):
            self.mark("challenges")
        self.infinities += 1
        self.urknall_infs += 1
        self._rogue_unendlichkeit()
        if self.fastest_inf == 0 or self.inf_time < self.fastest_inf:
            self.fastest_inf = self.inf_time
        self._reset_infinity()
        return gain

    def can_buy_upgrade(self, key: str) -> bool:
        u = UPGRADE_BY_KEY[key]
        return (
            key not in self.upgrades
            and all(r in self.upgrades for r in u.requires)
            and self.up >= u.cost
        )

    def buy_upgrade(self, key: str) -> bool:
        if not self.can_buy_upgrade(key):
            return False
        self.up -= UPGRADE_BY_KEY[key].cost
        self.upgrades.add(key)
        if key == "grenzbruch":
            self.mark("grenzbruch")
        return True

    def upgrade_auto(self) -> int:
        """Auto-Upgrade (und [b] in „Upgrades“): Upgrades in Listen-Reihenfolge, dann wiederholbare
        (günstigstes zuerst). Gibt die Anzahl der Käufe zurück."""
        n = sum(1 for u in UPGRADES if u.key not in self.upgrades and self.buy_upgrade(u.key))
        if self.broken():
            while self.buy_rebuy(min(self.rebuy, key=self.rebuy_cost)):
                n += 1
        return n

    def buy_generator(self, i: int) -> bool:
        g = self.gens[i]
        if not self.gens_active() or self.up < g.cost:
            return False
        self.up -= g.cost
        g.bought += 1
        g.amount += 1
        return True

    def generatoren_kaufen(self) -> int:
        """[b] in „Generatoren“ (und der Bot): immer den günstigsten, bis die UP nicht mehr reichen."""
        n = 0
        while self.buy_generator(min(self.gens, key=lambda x: x.cost).index):
            n += 1
        return n

    def start_challenge(self, key: str) -> bool:
        if not self.has("challenges") or key not in CHALLENGE_BY_KEY or self.challenge:
            return False
        self.challenge = key
        self._reset_infinity()
        return True

    def abort_challenge(self) -> bool:
        if not self.challenge:
            return False
        self.challenge = None
        self._reset_infinity()
        return True

    # --- Urknall ------------------------------------------------------------------
    def urknall_unlocked(self) -> bool:
        return self.urknalls > 0 or self.can_urknall()

    def urknall_basis(self) -> D:
        """Beste Punkte im Urknall-Durchlauf: Prestige und Beförderung senken die Funken nicht."""
        return max(self.score, self.urknall_rekord)

    def can_urknall(self) -> bool:
        return self.broken() and self.urknall_basis() >= URKNALL_MIN

    def funken_gain(self) -> D:
        """Funken, die ein Urknall jetzt bringen würde."""
        if not self.can_urknall():
            return ZERO
        gain = SPARK_BASE * (log10(self.urknall_basis()) / URKNALL_LOG) ** SPARK_POWER
        if self.has("funkenflug"):
            gain *= 2
        return floor(gain)

    def slots(self) -> int:
        n = BASE_SLOTS
        n += sum(1 for m in (3, 8) if self.urknalls >= m)
        n += sum(1 for k in ("sternenstaub", "sternenstaub2") if self.has(k))
        if self.u_done("einsamkeit"):
            n += 1
        return n

    def sterne_frei(self) -> int:
        """Freie Konstellations-Plätze, solange sie sich noch belegen lassen."""
        return self.slots() - len(self.stars) if self.stars_editable() else 0

    def stars_editable(self) -> bool:
        """Konstellationen und Urknall-Herausforderungen: nur bis zur ersten Unendlichkeit nach einem Urknall."""
        return self.urknalls > 0 and self.urknall_infs == 0

    def toggle_star(self, key: str) -> bool:
        if key not in STAR_BY_KEY or not self.stars_editable():
            return False
        if key in self.stars:
            self.stars.discard(key)
        elif len(self.stars) < self.slots():
            self.stars.add(key)
        else:
            return False
        self.apply_rules()
        return True

    def slots_naechste(self) -> int:
        """Plätze im nächsten Durchlauf (Meilenstein beim nächsten Urknall, laufende „Einsamkeit“)."""
        n = self.slots() + sum(1 for m in (3, 8) if self.urknalls + 1 == m)
        if self.u_challenge == "einsamkeit" and not self.u_done("einsamkeit"):
            n += 1
        return n

    def toggle_star_next(self, key: str) -> bool:
        """Konstellation für den nächsten Durchlauf vormerken (solange die jetzige feststeht)."""
        if key not in STAR_BY_KEY or not self.urknalls or self.stars_editable():
            return False
        plan = set(self.stars) if self.stars_next is None else self.stars_next
        if key in plan:
            plan.discard(key)
        elif len(plan) < self.slots_naechste():
            plan.add(key)
        else:
            return False
        self.stars_next = plan
        return True

    def can_buy_node(self, key: str) -> bool:
        n = NODE_BY_KEY[key]
        return key not in self.nodes and all(r in self.nodes for r in n.requires) and self.funken >= n.cost

    def buy_node(self, key: str) -> bool:
        if key not in NODE_BY_KEY or not self.can_buy_node(key):
            return False
        self.funken -= NODE_BY_KEY[key].cost
        self.nodes.add(key)
        return True

    def urknall(self) -> D:
        """Löst den Urknall aus. Gibt die gewonnenen Funken zurück."""
        if not self.can_urknall():
            return ZERO
        gain = self.funken_gain()
        if self.u_challenge:
            self.u_challenges_done.add(self.u_challenge)
            self.u_challenge = None
        else:
            self.last_funken = gain
        self.funken += gain
        self.funken_total += gain
        self.urknalls += 1
        self.mark("urknall")
        self._reset_urknall()
        return gain

    def _reset_urknall(self) -> None:
        """Setzt alles zurück, was die Meilensteine nicht schützen."""
        n = self.urknalls
        keep = set(KEPT_UPGRADES) if n >= 1 else set()
        if n >= 20:
            keep.add("grenzbruch")
        self.upgrades &= keep
        self.up = D(100) if n >= 2 else ZERO
        self.rebuy = new_rebuy()
        self.gens = new_generators()
        self.energy = ZERO
        if n < 5:
            self.challenges_done = set()
        self.challenge = None
        keep = max([f for m, f in KEEP_LEVELS.items() if n >= m] + [KEEP_LEVELS_NODE if self.has("erinnerung") else 0.0])
        levels = self.promo_levels()
        self.promo_xp = {k: promotion_xp_for(int(levels[k] * keep)) for k in self.promo_xp}
        self.urknall_infs = 0
        self.urknall_time = 0.0
        self.urknall_rekord = ZERO
        if self.stars_next is not None:   # Vormerkung gilt ab jetzt (Anzeige-Reihenfolge, so viele Plätze wie da)
            self.stars = set([k for k in STAR_BY_KEY if k in self.stars_next][: self.slots()])
            self.stars_next = None
        self._reset_infinity()

    # --- Sternenschmiede ----------------------------------------------------------
    def plus(self, key: str) -> int:
        """Weitere Stufen eines Upgrades; zählen nur, solange das Upgrade selbst gekauft ist."""
        return self.stufen.get(key, 0) if self.has(key) else 0

    def stufe_kosten(self, key: str) -> D:
        n = self.stufen.get(key, 0)
        return STUFE_BY_KEY[key].cost * ur.STUFE_FAKTOR ** n * ur.STUFE_AUFSCHLAG ** (n * (n - 1) // 2)

    def schmiede_kosten(self) -> D:
        n = self.schmieden
        return ur.SCHMIEDE_KOSTEN * ur.SCHMIEDE_FAKTOR ** n * ur.SCHMIEDE_AUFSCHLAG ** (n * (n - 1) // 2)

    def baue_schmiede(self) -> bool:
        if not self.urknalls or self.funken < self.schmiede_kosten():
            return False
        self.funken -= self.schmiede_kosten()
        self.schmieden += 1
        return True

    def asche_rate(self) -> float:
        """Asche pro Sekunde (aus dem Rekord des laufenden Urknall-Durchlaufs)."""
        if not self.schmieden or self.urknall_rekord <= ONE:
            return 0.0
        return self.schmieden * ur.ASCHE_RATE * (flog10(self.urknall_rekord) / 1000) ** ur.ASCHE_POWER

    def veredel_kosten(self, i: int) -> D:
        return ur.VEREDEL_KOSTEN * ur.VEREDEL_RING ** i * ur.VEREDEL_FAKTOR ** self.veredelung[i]

    def veredeln(self, i: int) -> bool:
        if not 0 <= i < self.ringe_verfuegbar() or self.asche < self.veredel_kosten(i):
            return False
        self.asche -= self.veredel_kosten(i)
        self.veredelung[i] += 1
        return True

    def kaufe_stufe(self, key: str) -> bool:
        if key not in STUFE_BY_KEY or self.asche < self.stufe_kosten(key):
            return False
        self.asche -= self.stufe_kosten(key)
        self.stufen[key] = self.stufen.get(key, 0) + 1
        return True

    def schmiede_auto(self, bauen: bool = False) -> int:
        """Auto-Schmiede (und [b] in „Schmiede“ mit bauen=True): baut Schmieden – automatisch erst,
        wenn alle Funken-Knoten mit Wirkung gekauft sind, damit keine Funken fehlen – und kauft mit
        Asche immer das Günstigste. Gibt die Anzahl der Käufe zurück."""
        n = 0
        if bauen or all(k.key in self.nodes for k in NODES if k.key != "kartenspiel"):
            while self.baue_schmiede():
                n += 1
        while True:
            wahl = [(self.veredel_kosten(i), i) for i in range(self.ringe_verfuegbar())]
            wahl += [(self.stufe_kosten(s.key), s.key) for s in STUFEN]
            if not wahl:
                return n
            kosten, was = min(wahl, key=lambda x: x[0])
            if self.asche < kosten:
                return n
            if isinstance(was, int):
                self.veredeln(was)
            else:
                self.kaufe_stufe(was)
            n += 1

    def start_u_challenge(self, key: str) -> bool:
        """Jederzeit nach dem ersten Urknall. Am Anfang des Durchlaufs (vor der ersten Unendlichkeit)
        setzt sie nur Ringe und Prestige zurück, später den ganzen Urknall-Durchlauf (ohne Funken)."""
        if key not in U_CHALLENGE_BY_KEY or self.u_challenge or not self.urknalls:
            return False
        if self.stars_editable():
            self._reset_infinity()
        else:
            self._reset_urknall()
        self.u_challenge = key
        return True

    def abort_u_challenge(self) -> bool:
        if not self.u_challenge:
            return False
        self.u_challenge = None
        self.apply_rules()
        return True

    # --- Speichern --------------------------------------------------------------
    # --- Roguelike ---------------------------------------------------------------
    @classmethod
    def neuer_rogue(cls, alt: "Game | None" = None) -> "Game":
        """Neuer Roguelike-Lauf; Einstellungen und Bestenliste des alten Laufs bleiben."""
        g = cls()
        g.rogue = neuer_lauf(random.randrange(2**32), alt.rogue if alt else None)
        return g

    def rogue_tick(self) -> None:
        """Einmal pro Sekunde: Karten ablaufen lassen, Ziel prüfen, offene Hand, nächste Ziehung."""
        r = self.rogue
        if r is None:
            return
        jetzt = self.total_time
        abgelaufen = [a for a in r.aktiv if a.bis is not None and a.bis <= jetzt]
        if abgelaufen:
            r.aktiv = [a for a in r.aktiv if a not in abgelaufen]
            self._rogue_geaendert()
            for a in abgelaufen:
                if KARTE[a.key].danach:
                    self._rogue_aktiviere(KARTE[a.key].danach)
        self._rogue_ziel()
        if r.hand:
            offen = jetzt - r.hand_seit
            if r.hand_art == MALUS and offen >= MALUS_FRIST:
                self.rogue_waehle(r.rng("frist").randrange(len(r.hand)))
            elif r.hand_art == BONUS and r.auto_wahl and offen >= AUTO_FRIST:
                self.rogue_waehle(max(range(len(r.hand)), key=lambda i: KARTE[r.hand[i]].stufe))
        elif self.rogue_faellig():
            self.rogue_ziehe()

    def rogue_faellig(self) -> bool:
        """Zum Start sofort; vor der ersten Unendlichkeit alle 20 min, danach alle X Unendlichkeiten
        mit mindestens 5 min Abstand."""
        r = self.rogue
        if r.ziehungen == 0:
            return True
        seit = self.total_time - r.letzte_zeit
        if self.infinities == 0:
            return seit >= ZIEHUNG_VOR_INF
        return self.infinities - r.letzte_infs >= r.intervall and seit >= MIN_ABSTAND

    def rogue_naechste(self) -> str:
        """Kurzer Text, wann die nächste Ziehung kommt (für die Anzeige)."""
        r = self.rogue
        seit = self.total_time - r.letzte_zeit
        if self.infinities == 0:
            return f"in {max(0, int((ZIEHUNG_VOR_INF - seit) // 60))} min (vor der ersten Unendlichkeit alle 20 min)"
        rest = max(0, r.intervall - (self.infinities - r.letzte_infs))
        warten = max(0, int((MIN_ABSTAND - seit) // 60))
        return f"nach {rest} Unendlichkeit(en), frühestens in {warten} min"

    def rogue_ziehe(self) -> None:
        r = self.rogue
        art = naechste_art(r)
        fuenf = art == BONUS and r.fuenfte_karte > 0
        r.fuenfte_karte -= 1 if fuenf else 0
        r.hand = ziehe(r, art, HAND + (1 if fuenf else 0))
        r.hand_waehlen = 2 if fuenf else 1
        if art == BONUS:
            r.glueck = 0   # das Glück ist in diese Hand geflossen
        r.hand_art, r.hand_seit = art, self.total_time
        r.ziehungen += 1
        r.letzte_art = (r.letzte_art + [art])[-5:]
        r.letzte_zeit, r.letzte_infs = self.total_time, self.infinities

    def rogue_waehle(self, i: int) -> bool:
        """Karte i der offenen Hand nehmen."""
        r = self.rogue
        if r is None or not 0 <= i < len(r.hand):
            return False
        key = r.hand.pop(i)
        if r.hand_art == MALUS:
            r.glueck = min(GLUECK_MAX, r.glueck + 1)
        r.genommen.append(key)
        self._rogue_aktiviere(key, gewaehlt=True)
        r.hand_waehlen -= 1
        if r.hand_waehlen <= 0:
            r.hand = []
        return True

    def rogue_verwerfen(self) -> bool:
        """Offene Malus-Hand verwerfen („Zweite Chance“)."""
        r = self.rogue
        if r is None or r.hand_art != MALUS or not r.hand or r.zweite_chance <= 0:
            return False
        r.zweite_chance -= 1
        r.hand = []
        return True

    def _rogue_aktiviere(self, key: str, gewaehlt: bool = False) -> None:
        r = self.rogue
        k = KARTE[key]
        if k.zufall:
            k = KARTE[r.rng("zufall").choice(k.zufall)]
        stapel = 1
        if gewaehlt and r.domino > 0 and k.art == BONUS and key != "domino":
            stapel, r.domino = 2, r.domino - 1
        w = k.wirkung
        for zaehler in ("domino", "zweite_chance", "fuenfte_karte"):
            if zaehler in w:
                setattr(r, zaehler, getattr(r, zaehler) + w[zaehler] * stapel)
        if "sofort" in w:
            for _ in range(stapel):
                self._rogue_sofort(w["sofort"])
        if k.minuten != 0:
            daten = {}
            if w.get("ring_aus"):
                daten["ring"] = r.rng("ring").randrange(max(1, len(self.unlocked_rings())))
            if w.get("zinseszins"):
                daten["infs"] = self.infinities
            bis = None if k.minuten is None else self.total_time + k.minuten * 60
            r.aktiv.append(Aktiv(k.key, bis, stapel, daten))
        self._rogue_geaendert()

    def _rogue_sofort(self, aktion: str) -> None:
        r = self.rogue
        if aktion == "sparschwein":
            self.score *= D("1e10")
            if not self.broken():
                self.score = min(self.score, INF_LIMIT)
        elif aktion == "abkuerzung":
            offen = sorted(c for c in CHALLENGE_BY_KEY if c not in self.challenges_done)
            if self.has("challenges") and offen:
                self.challenges_done.add(r.rng("abkuerzung").choice(offen))
            else:
                self.up *= 2
        elif aktion == "klon":
            m = max(x.mult for x in self.rings)
            for x in self.rings:
                x.mult = m
        elif aktion == "jackpot":
            neu = max(self.up * 100, D(100))
            self.up_total += neu - self.up
            self.up = neu
        elif aktion == "schwarzes_loch":
            r.aktiv = [a for a in r.aktiv if KARTE[a.key].art != MALUS]
        elif aktion == "echo":
            frueher = [k for k in r.genommen[:-1] if KARTE[k].art == BONUS and k != "echo"]
            if frueher:
                self._rogue_aktiviere(frueher[-1])
        elif aktion == "pfaendung":
            self.up = floor(self.up / 2)

    def _rogue_unendlichkeit(self) -> None:
        """Karten, die bei jeder Unendlichkeit wirken: Taschendieb, Würfelglück."""
        r = self.rogue
        if r is None:
            return
        w = self.karten()
        if "taschendieb" in w:
            self.up = floor(self.up * D("0.95"))
        for a in r.aktiv:
            if KARTE[a.key].wirkung.get("wuerfel"):
                a.daten["faktor"] = 10 ** r.rng(f"wuerfel{self.infinities}").uniform(-1, 4)
                self._karten_version += 1

    def _rogue_geaendert(self) -> None:
        self._karten_version += 1
        self.apply_rules()

    def rogue_ziel_erreicht(self) -> bool:
        return {"infinity": self.infinities > 0, "grenzbruch": self.broken(),
                "urknall": self.urknalls > 0}.get(self.rogue.ziel, False)

    def _rogue_ziel(self) -> None:
        r = self.rogue
        if r.geschafft is None and self.rogue_ziel_erreicht():
            r.geschafft = round(self.total_time)
            r.bestenliste.append({"ziel": r.ziel, "zeit": r.geschafft, "karten": len(r.genommen)})
            r.bestenliste = sorted(r.bestenliste, key=lambda e: e["zeit"])[:30]

    def to_dict(self) -> dict:
        return {
            "version": SAVE_VERSION,
            "score": str(self.score),
            "rings": [r.to_dict() for r in self.rings],
            "p_mult": str(self.p_mult),
            "p_exp": str(self.p_exp),
            "prestiges": self.prestiges,
            "promo_xp": {k: str(v) for k, v in self.promo_xp.items()},
            "promotions": self.promotions,
            "up": str(self.up),
            "infinities": self.infinities,
            "upgrades": sorted(self.upgrades),
            "gens": [{"amount": str(g.amount), "bought": g.bought} for g in self.gens],
            "energy": str(self.energy),
            "challenge": self.challenge,
            "challenges_done": sorted(self.challenges_done),
            "auto": self.auto,
            "rebuy": self.rebuy,
            "up_total": str(self.up_total),
            "funken": str(self.funken),
            "funken_total": str(self.funken_total),
            "last_funken": str(self.last_funken),
            "urknalls": self.urknalls,
            "nodes": sorted(self.nodes),
            "stars": sorted(self.stars),
            "stars_next": None if self.stars_next is None else sorted(self.stars_next),
            "u_challenge": self.u_challenge,
            "u_challenges_done": sorted(self.u_challenges_done),
            "urknall_infs": self.urknall_infs,
            "urknall_time": self.urknall_time,
            "best_score": str(self.best_score),
            "total_time": self.total_time,
            "run_time": self.run_time,
            "inf_time": self.inf_time,
            "grenz_zeit": self.grenz_zeit,
            "fastest_inf": self.fastest_inf,
            "events": self.events,
            "history": self.history.to_dict(),
            "wirkung_verlauf": {k: h.to_dict() for k, h in self.wirkung_verlauf.items()},
            "last_saved": self.last_saved,
            "abzeichen": dict(self.abzeichen),
            "urknall_rekord": str(self.urknall_rekord),
            "schmieden": self.schmieden,
            "asche": str(self.asche),
            "veredelung": list(self.veredelung),
            "stufen": dict(self.stufen),
            "ascensions": self.ascensions,
            "rogue": self.rogue.to_dict() if self.rogue else None,
            "pool_id": self.pool_id,
            "pool_name": self.pool_name,
            "partners": self.partners,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Game":
        # Ältere Versionen kennen manche Felder noch nicht:
        # fehlende Felder bekommen Startwerte.
        rings = new_rings()
        for i, rd in enumerate(d.get("rings", [])[: len(rings)]):
            rings[i] = Ring.from_dict(i, rd)
        promo_xp = new_promo_xp()
        for k, v in d.get("promo_xp", {}).items():
            if k in promo_xp:
                promo_xp[k] = int(v)
        gens = new_generators()
        for i, gd in enumerate(d.get("gens", [])[: len(gens)]):
            gens[i] = Generator(i, amount=D(gd["amount"]), bought=int(gd["bought"]))
        auto = default_auto()
        auto.update({k: v for k, v in d.get("auto", {}).items() if k in auto})
        rebuy = new_rebuy()
        rebuy.update({k: int(v) for k, v in d.get("rebuy", {}).items() if k in rebuy})
        challenge = d.get("challenge")
        upgrades = {u for u in d.get("upgrades", []) if u in UPGRADE_BY_KEY}
        up = D(d.get("up", "0"))
        # Ältere Stände kennen up_total nicht: grob aus UP und Upgrade-Preisen schätzen
        up_total = D(d["up_total"]) if "up_total" in d else up + sum(UPGRADE_BY_KEY[u].cost for u in upgrades)
        total_time = float(d["total_time"])
        return cls(
            score=D(d["score"]),
            rings=rings,
            p_mult=D(d["p_mult"]),
            p_exp=D(d["p_exp"]),
            prestiges=int(d["prestiges"]),
            promo_xp=promo_xp,
            promotions=int(d.get("promotions", 0)),
            up=up,
            infinities=int(d.get("infinities", 0)),
            upgrades=upgrades,
            gens=gens,
            energy=D(d.get("energy", "0")),
            challenge=challenge if challenge in CHALLENGE_BY_KEY else None,
            challenges_done={c for c in d.get("challenges_done", []) if c in CHALLENGE_BY_KEY},
            auto=auto,
            rebuy=rebuy,
            up_total=up_total,
            funken=D(d.get("funken", "0")),
            funken_total=D(d.get("funken_total", "0")),
            last_funken=D(d.get("last_funken", "0")),
            urknalls=int(d.get("urknalls", 0)),
            nodes={k for k in d.get("nodes", []) if k in NODE_BY_KEY},
            stars={k for k in d.get("stars", []) if k in STAR_BY_KEY},
            stars_next=None if d.get("stars_next") is None else {k for k in d["stars_next"] if k in STAR_BY_KEY},
            u_challenge=d.get("u_challenge") if d.get("u_challenge") in U_CHALLENGE_BY_KEY else None,
            u_challenges_done={k for k in d.get("u_challenges_done", []) if k in U_CHALLENGE_BY_KEY},
            urknall_infs=int(d.get("urknall_infs", 0)),
            urknall_time=float(d.get("urknall_time", 0.0)),
            best_score=D(d["best_score"]),
            total_time=total_time,
            run_time=float(d["run_time"]),
            inf_time=float(d.get("inf_time", d["total_time"])),
            grenz_zeit=float(d.get("grenz_zeit", 0.0)),
            fastest_inf=float(d.get("fastest_inf", 0.0)),
            events={k: float(v) for k, v in d.get("events", {}).items()},
            history=History.from_dict(d.get("history"), total_time),
            wirkung_verlauf={k: History.from_dict(v, total_time) for k, v in d.get("wirkung_verlauf", {}).items()},
            last_saved=float(d["last_saved"]),
            # vor Version 7 leer: Die erste Prüfung vergibt dann alles, was der Stand schon erfüllt
            abzeichen={k: min(int(v), ABZEICHEN_BY_KEY[k].stufen)
                       for k, v in d.get("abzeichen", {}).items() if k in ABZEICHEN_BY_KEY and int(v) > 0},
            rogue=Rogue.from_dict(d["rogue"]) if d.get("rogue") else None,
            # vor Version 13 unbekannt: der Rekord füllt sich im laufenden Durchlauf neu
            urknall_rekord=D(d.get("urknall_rekord", "0")),
            schmieden=int(d.get("schmieden", 0)),
            asche=D(d.get("asche", "0")),
            veredelung=(list(map(int, d.get("veredelung", []))) + [0] * len(RING_DEFS))[: len(RING_DEFS)],
            # Version 13/14: Liste gekaufter Stufen (je eine)
            stufen=({k: 1 for k in d.get("stufen", []) if k in STUFE_BY_KEY} if isinstance(d.get("stufen"), list)
                    else {k: int(v) for k, v in d.get("stufen", {}).items() if k in STUFE_BY_KEY and int(v) > 0}),
            # vor Version 11 unbekannt: Wer schon eine Unendlichkeit hatte, ist über die
            # Füllbalken-Phase hinaus
            ascensions=int(d.get("ascensions", FUELL_ASC if int(d.get("infinities", 0)) else 0)),
            pool_id=str(d.get("pool_id", "")),
            pool_name=str(d.get("pool_name", "")),
            partners=_load_partners(d.get("partners", [])),
        )

    def save(self, path: str) -> None:
        self.last_saved = time.time()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=1)
        os.replace(tmp, path)  # atomar: kein kaputter Spielstand bei Absturz

    @classmethod
    def load(cls, path: str) -> "Game":
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))


def _load_partners(data) -> list[dict]:
    """Gespeicherte Partner; kaputte Einträge werden übergangen."""
    out = []
    for p in data if isinstance(data, list) else []:
        try:
            out.append({"id": str(p["id"]), "name": str(p.get("name", "")), "fortschritt": float(p["fortschritt"]),
                        "urknalls": int(p.get("urknalls", 0)), "zeit": float(p.get("zeit", 0.0))})
        except (KeyError, TypeError, ValueError):
            continue
    return out
def rogue_save_path(path: str) -> str:
    """Spielstand des Roguelike-Laufs neben dem normalen: save.json → save-roguelike.json."""
    return os.path.splitext(path)[0] + "-roguelike.json"


def oeffne(path: str, hinweis=None, verbund: bool = False) -> tuple[Game, str]:
    """Spielstand laden und die Zeit seit dem Speichern nachrechnen: (Spiel, Meldung).

    ``hinweis(text)`` wird vor dem Nachrechnen aufgerufen (nach langer Pause dauert es spät im
    Spiel einige Sekunden). Ohne ``verbund`` (Option --pool) gibt es keine Verbund-Boni: Die
    gespeicherten Partner werden vor dem Nachrechnen vergessen."""
    game = Game.load(path)
    if not verbund:
        game.set_partners([])
    away = time.time() - game.last_saved
    message = ""
    if away > 10:
        if hinweis:
            hinweis(f"{plain_time(away)} offline – Fortschritt wird nachgerechnet …")
        infs, up = game.infinities, game.up
        gained = game.catch_up(away)
        message = f"Willkommen zurück! {plain_time(away)} offline"
        if game.infinities > infs:
            message += f" → {game.infinities - infs}× Unendlichkeit, +{plain(game.up - up)} UP"
        else:
            message += f" → +{plain(gained)} Punkte"
    return game, message


def default_save_path() -> str:
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "kreislauf-idle", "save.json")
