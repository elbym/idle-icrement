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

Alle Boni, die Ringe beeinflussen, werden in ``Game.modifiers()`` gesammelt.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field

from .numbers import D, ONE, ZERO, floor, log10

SAVE_VERSION = 2

# name, Grundkosten, Kostenfaktor, Runden/s pro Level, Farbe (curses)
RING_DEFS = [
    ("Rot", D(5), D("1.18"), 0.25, "red"),
    ("Orange", D(150), D("1.22"), 0.125, "orange"),
    ("Gelb", D(2_500), D("1.26"), 0.083, "yellow"),
    ("Grün", D(50_000), D("1.30"), 0.0625, "green"),
    ("Türkis", D("5e6"), D("1.34"), 0.05, "turquoise"),
    ("Cyan", D("5e9"), D("1.38"), 0.0417, "cyan"),
    ("Blau", D("1e13"), D("1.42"), 0.0357, "blue"),
    ("Violett", D("5e16"), D("1.46"), 0.03125, "purple"),
    ("Pink", D("1e21"), D("1.50"), 0.0278, "pink"),
    ("Weiß", D("1e28"), D("1.54"), 0.025, "white"),
]

START_LEVEL = 5          # Rot startet mit 5 Leveln, Ascension setzt auf 5 zurück
UNLOCK_LEVEL = 10        # nächster Ring wird bei Level 10 des vorigen freigeschaltet
BASE_CAP = 100           # Level-Obergrenze vor der ersten Ascension
CAP_PER_ASC = 10         # +10 Level-Obergrenze pro Ascension
COST_RATIO_PER_ASC = D("0.1")
BASE_MULT_GAIN = D("0.05")
ASC_POWER = 10.0

# Meilensteine: gekaufte Level eines Rings im aktuellen Prestige-Durchlauf
# (zählen über Ascensions hinweg). 25, 50, dann alle 100.
MILESTONE_FIRST = (25, 50)
MILESTONE_EVERY = 100
MILESTONE_SPEED = 1.5

PRESTIGE_MIN = D("1e10")
PRESTIGE_BASE = D(2)     # Prestige-Mult = 2 ^ (log10(Punkte) - 9)
PRESTIGE_EXP_DIV = D(200)  # Exponent = 1 + (log10(Punkte) - 9) / 200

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

OFFLINE_MAX_SECONDS = 24 * 3600
OFFLINE_MAX_STEPS = 2000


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
    gain: D = ONE          # Faktor auf den Mult-Zuwachs
    speed: float = 1.0     # Faktor auf Runden/s
    asc_power: D = D(10)   # Faktor pro Ascension


@dataclass
class Ring:
    index: int
    level: int = 0
    asc: int = 0
    mult: D = ONE
    progress: float = 0.0
    cost_base: D = ZERO  # Kosten des ersten Levels in der aktuellen Ascension
    bought: int = 0      # gekaufte Level in diesem Prestige-Durchlauf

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
        return BASE_CAP + CAP_PER_ASC * self.asc

    @property
    def cost_ratio(self) -> D:
        return RING_DEFS[self.index][2] + COST_RATIO_PER_ASC * self.asc

    @property
    def cost(self) -> D:
        return self.cost_base * self.cost_ratio ** (self.level - self.start_level)

    @property
    def milestones(self) -> int:
        return milestones_for(self.bought)

    @property
    def milestone_mult(self) -> float:
        return MILESTONE_SPEED ** self.milestones

    @property
    def next_milestone(self) -> int:
        return next_milestone(self.bought)

    def base_speed(self) -> float:
        """Runden pro Sekunde ohne globale Boni (inkl. Meilensteine)."""
        return RING_DEFS[self.index][3] * self.level * self.milestone_mult

    def base_gain(self, asc_power: D) -> D:
        return BASE_MULT_GAIN * asc_power ** self.asc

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
class Game:
    score: D = ZERO
    rings: list[Ring] = field(default_factory=new_rings)
    p_mult: D = ONE
    p_exp: D = ONE
    prestiges: int = 0
    promo_xp: dict[str, int] = field(default_factory=new_promo_xp)
    promotions: int = 0
    best_score: D = ZERO
    total_time: float = 0.0
    run_time: float = 0.0
    last_saved: float = field(default_factory=time.time)

    # --- Boni -----------------------------------------------------------------
    def promo_levels(self) -> dict[str, int]:
        return {k: promotion_level(xp) for k, xp in self.promo_xp.items()}

    def promo_effects(self) -> dict[str, float]:
        return promotion_effects(self.promo_levels())

    def modifiers(self) -> Modifiers:
        """Sammelt alle globalen Boni (später: Upgrades, Generatoren …)."""
        eff = self.promo_effects()
        return Modifiers(
            gain=D(repr(eff["ertrag"])),
            speed=eff["tempo"],
            asc_power=D(repr(eff["aufstieg"])),
        )

    def ring_speed(self, r: Ring, mods: Modifiers | None = None) -> float:
        mods = mods or self.modifiers()
        return r.base_speed() * mods.speed

    def ring_gain(self, r: Ring, mods: Modifiers | None = None) -> D:
        mods = mods or self.modifiers()
        return r.base_gain(mods.asc_power) * mods.gain

    # --- abgeleitete Werte ------------------------------------------------
    def mult_product(self) -> D:
        prod = ONE
        for r in self.rings:
            prod *= r.mult
        return prod

    def income_per_lap(self) -> D:
        return (self.mult_product() * self.p_mult) ** self.p_exp

    def laps_per_second(self) -> float:
        mods = self.modifiers()
        return sum(self.ring_speed(r, mods) for r in self.rings)

    def income_per_second(self) -> D:
        return self.income_per_lap() * D(repr(self.laps_per_second()))

    def is_unlocked(self, i: int) -> bool:
        if i == 0:
            return True
        r = self.rings[i]
        prev = self.rings[i - 1]
        return r.level > 0 or r.asc > 0 or prev.level >= UNLOCK_LEVEL or prev.asc > 0

    def unlocked_rings(self) -> list[Ring]:
        return [r for r in self.rings if self.is_unlocked(r.index)]

    # --- Zeit ---------------------------------------------------------------
    def tick(self, dt: float) -> None:
        if dt <= 0:
            return
        mods = self.modifiers()
        income = self.income_per_lap()
        laps = 0
        for r in self.rings:
            if r.level <= 0:
                continue
            p = r.progress + self.ring_speed(r, mods) * dt
            n = int(p)
            r.progress = p - n
            if n:
                r.mult += self.ring_gain(r, mods) * n
                laps += n
        if laps:
            self.score += income * laps
            if self.score > self.best_score:
                self.best_score = self.score
        self.total_time += dt
        self.run_time += dt

    def catch_up(self, seconds: float, max_steps: int = OFFLINE_MAX_STEPS) -> D:
        """Offline-Fortschritt in wenigen großen Schritten nachrechnen."""
        seconds = max(0.0, min(seconds, OFFLINE_MAX_SECONDS))
        before = self.score
        if seconds <= 0:
            return ZERO
        steps = max(1, min(max_steps, int(seconds)))
        dt = seconds / steps
        for _ in range(steps):
            self.tick(dt)
        return self.score - before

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
        """Kauft immer das günstigste Level, bis nichts mehr bezahlbar ist."""
        n = 0
        while True:
            options = [r for r in self.unlocked_rings() if not r.at_cap]
            if not options:
                break
            cheapest = min(options, key=lambda r: r.cost)
            if not self.buy(cheapest.index):
                break
            n += 1
        return n

    def can_ascend(self, i: int) -> bool:
        return self.rings[i].at_cap

    def ascend(self, i: int) -> bool:
        if not self.can_ascend(i):
            return False
        self.rings[i].ascend()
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
        lg = log10(self.score) - 9
        return PRESTIGE_BASE ** lg, ONE + lg / PRESTIGE_EXP_DIV

    def can_prestige(self) -> bool:
        if self.score < PRESTIGE_MIN:
            return False
        mult, exp = self.prestige_gain()
        return mult > self.p_mult or exp > self.p_exp

    def _reset_run(self) -> None:
        self.score = ZERO
        self.rings = new_rings()
        self.run_time = 0.0

    def prestige(self) -> bool:
        if not self.can_prestige():
            return False
        mult, exp = self.prestige_gain()
        self.p_mult = max(self.p_mult, mult)
        self.p_exp = max(self.p_exp, exp)
        self.prestiges += 1
        self._reset_run()
        return True

    # --- Beförderung ------------------------------------------------------------
    def promotion_basis(self) -> D:
        """Der höhere Wert aus aktuellem und nächstem Prestige-Mult."""
        return max(self.p_mult, self.prestige_gain()[0])

    def promotion_unlocked(self) -> bool:
        return self.promotions > 0 or self.promotion_basis() >= PROMOTION_MIN

    def promotion_xp_gain(self) -> int:
        basis = self.promotion_basis()
        if basis < PROMOTION_MIN:
            return 0
        return int(floor((basis / PROMOTION_MIN) ** PROMOTION_XP_POWER))

    def promotion_preview(self, key: str) -> tuple[int, int]:
        """(Level jetzt, Level nach Beförderung) für einen Bonus."""
        xp = self.promo_xp[key]
        return promotion_level(xp), promotion_level(xp + self.promotion_xp_gain())

    def can_promote(self, key: str) -> bool:
        now, after = self.promotion_preview(key)
        return after > now

    def promote(self, key: str) -> bool:
        if key not in self.promo_xp or not self.can_promote(key):
            return False
        self.promo_xp[key] += self.promotion_xp_gain()
        self.promotions += 1
        self.p_mult = ONE
        self.p_exp = ONE
        self._reset_run()
        return True

    # --- Speichern --------------------------------------------------------------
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
            "best_score": str(self.best_score),
            "total_time": self.total_time,
            "run_time": self.run_time,
            "last_saved": self.last_saved,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Game":
        # Version 1 kannte noch keine Meilensteine und Beförderungen:
        # fehlende Felder bekommen Startwerte.
        rings = new_rings()
        for i, rd in enumerate(d.get("rings", [])[: len(rings)]):
            rings[i] = Ring.from_dict(i, rd)
        promo_xp = new_promo_xp()
        for k, v in d.get("promo_xp", {}).items():
            if k in promo_xp:
                promo_xp[k] = int(v)
        return cls(
            score=D(d["score"]),
            rings=rings,
            p_mult=D(d["p_mult"]),
            p_exp=D(d["p_exp"]),
            prestiges=int(d["prestiges"]),
            promo_xp=promo_xp,
            promotions=int(d.get("promotions", 0)),
            best_score=D(d["best_score"]),
            total_time=float(d["total_time"]),
            run_time=float(d["run_time"]),
            last_saved=float(d["last_saved"]),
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


def default_save_path() -> str:
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "kreislauf-idle", "save.json")
