"""Roguelike-Lauf: Karten, Stapel, Ziehung und Wirkung (ohne Import von ``game``).

Ein Roguelike-Lauf ist ein eigener Spielstand. Von Zeit zu Zeit liegen 4 Karten
offen (mal Boni, mal Mali); man wählt eine. Karten wirken eine Zeit lang
(Spielzeit) oder dauerhaft. Pakte sind Boni mit Haken und liegen in beiden
Händen. Jeder genommene Malus gibt Glück: Die nächste Bonus-Hand bringt dann
eher seltene Karten.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .numbers import D, ONE, ZERO

# --- Ablauf -------------------------------------------------------------------
HAND = 4                    # Karten pro Ziehung
ZIEHUNG_VOR_INF = 20 * 60   # vor der ersten Unendlichkeit: alle 20 min eine Ziehung
MIN_ABSTAND = 5 * 60        # danach alle X Unendlichkeiten, aber mindestens 5 min Abstand
MALUS_FRIST = 60.0          # offene Malus-Hand: nach so vielen Sekunden zufällig gezogen
AUTO_FRIST = 60.0           # Auto-Wahl: offene Bonus-Hand nach so vielen Sekunden
INTERVALLE = [1, 2, 3, 5, 10, 25]   # Auswahl für „alle X Unendlichkeiten“
ZIELE = [("infinity", "erste Unendlichkeit"), ("grenzbruch", "Grenzbruch"), ("urknall", "erster Urknall")]

BONUS, MALUS, PAKT = "bonus", "malus", "pakt"
STUFEN = {
    BONUS: ["gewöhnlich", "selten", "episch", "legendär"],
    MALUS: ["leicht", "mittel", "schwer"],
    PAKT: ["gewöhnlich", "selten", "episch", "legendär"],
}
GEWICHTE = {BONUS: [60, 28, 10, 2], MALUS: [55, 35, 10]}
GLUECK_PLUS = [0, 4, 4, 2]   # je Glückspunkt mehr Gewicht für selten / episch / legendär
GLUECK_MAX = 10


@dataclass(frozen=True)
class Karte:
    key: str
    name: str
    art: str                 # bonus, malus, pakt
    stufe: int               # Index in STUFEN[art]
    minuten: float | None    # Dauer in Spielzeit-Minuten; None = dauerhaft, 0 = sofort
    text: str
    wirkung: dict = field(default_factory=dict)
    danach: str = ""         # Karte, die nach Ablauf wirkt (verborgen)
    zufall: tuple[str, ...] = ()   # eine davon wirkt (verborgen)


def K(key, name, art, stufe, minuten, text, danach="", zufall=(), **wirkung) -> Karte:
    return Karte(key, name, art, stufe, minuten, text, wirkung, danach, tuple(zufall))


# Wirkungs-Felder: × = multiplizieren, + = addieren, ^ = Potenz, sonst Schalter
# speed×  gain×  cost×  up×  gens×  p_gain×  punkte×  zeit×  income_pow^  exp_add+  exp_mult×
# asc_add+  cap_add+  ratio_add+  energy_add+  promo_levels+  milestone_add+  ringe_max (Minimum)
# Schalter: no_promote no_asc gens_off nur_rot blind spiegel kopfstand ungebremst doppelgaenger
#           goldregen taschendieb leck ebbe_flut wuerfel zinseszins nebel ring_aus alle_frei
# Sofort:   sofort=<Aktion>     Zähler: domino, zweite_chance, fuenfte_karte

KARTEN = [
    # --- Boni: gewöhnlich --------------------------------------------------------------
    K("rueckenwind", "Rückenwind", BONUS, 0, 30, "Runden/s ×3", speed=3),
    K("kraftfutter", "Kraftfutter", BONUS, 0, 30, "Mult-Zuwachs ×3", gain=D(3)),
    K("rabatt", "Rabatt", BONUS, 0, 30, "Ringkosten ÷100", cost=D("0.01")),
    K("schwung", "Schwung", BONUS, 0, None, "Runden/s ×1,5", speed=1.5),
    K("duenger", "Dünger", BONUS, 0, None, "Mult-Zuwachs ×1,5", gain=D("1.5")),
    K("fruehstart", "Frühstart", BONUS, 0, None, "Rot startet nach jedem Prestige mit Level 50", start_level=50),
    K("hoehenluft", "Höhenluft", BONUS, 0, None, "Level-Obergrenze +20", cap_add=20),
    K("werkbank", "Werkbank", BONUS, 0, None, "Generatoren ×10", gens=D(10)),
    K("fleiss", "Fleißkärtchen", BONUS, 0, None, "UP-Gewinn ×1,5", up=D("1.5")),
    K("nachhilfe", "Nachhilfe", BONUS, 0, None, "+5 Level auf jeden Beförderungs-Bonus", promo_levels=5),
    K("taktgefuehl", "Taktgefühl", BONUS, 0, None, "Meilensteine ×1,6 statt ×1,5", milestone_add=0.1),
    K("sparfuchs", "Sparfuchs", BONUS, 0, None, "Kostenfaktor aller Ringe −0,02", ratio_add=D("-0.02")),
    K("energieriegel", "Energieriegel", BONUS, 0, None, "Energie-Hochzahl +0,05", energy_add=D("0.05")),
    K("aufwind", "Aufwind", BONUS, 0, 30, "Prestige-Mult beim Prestige ×5", p_gain=D(5)),
    K("espresso", "Doppelter Espresso", BONUS, 0, 10, "Spiel läuft 1,5× so schnell", zeit=1.5),
    K("sparschwein", "Sparschwein", BONUS, 0, 0, "Punkte ×1e10", sofort="sparschwein"),
    # --- Boni: selten ------------------------------------------------------------------
    K("turbo", "Turbo", BONUS, 1, 10, "Runden/s ×20", speed=20),
    K("hebel", "Hebel", BONUS, 1, None, "Aufstiegskraft +3", asc_add=3.0),
    K("feinschliff", "Feinschliff", BONUS, 1, None, "Exponent +0,02", exp_add=D("0.02")),
    K("zinseszins", "Zinseszins", BONUS, 1, None, "Mult-Zuwachs +1 % je Unendlichkeit seit der Karte",
      zinseszins=True),
    K("praemie", "Prestige-Prämie", BONUS, 1, 30, "Prestige-Mult beim Prestige ×100", p_gain=D(100)),
    K("energiefeld", "Energiefeld", BONUS, 1, None, "Energie-Hochzahl +0,1", energy_add=D("0.1")),
    K("magnet", "Magnet", BONUS, 1, 30, "UP-Gewinn ×3", up=D(3)),
    K("sprungbrett", "Sprungbrett", BONUS, 1, 30, "Level-Obergrenze +50", cap_add=50),
    K("goldregen", "Goldregen", BONUS, 1, None, "jedes Prestige gibt 1 UP", goldregen=True),
    K("fuenfte_karte", "Fünfte Karte", BONUS, 1, 0, "nächste Ziehung: 5 Karten, du wählst 2", fuenfte_karte=1),
    K("zweite_chance", "Zweite Chance", BONUS, 1, 0, "die nächste Malus-Hand darfst du verwerfen", zweite_chance=1),
    K("abkuerzung", "Abkürzung", BONUS, 1, 0, "eine offene Herausforderung gilt als geschafft (sonst UP ×2)",
      sofort="abkuerzung"),
    # --- Boni: episch ------------------------------------------------------------------
    K("zeitraffer", "Zeitraffer", BONUS, 2, 15, "Spiel läuft doppelt so schnell", zeit=2.0),
    K("doppelgaenger", "Doppelgänger", BONUS, 2, None, "der stärkste Ring zählt im Produkt doppelt",
      doppelgaenger=True),
    K("domino", "Domino", BONUS, 2, 0, "die nächsten 3 Bonus-Karten wirken doppelt", domino=3),
    K("kometenschweif", "Kometenschweif", BONUS, 2, None, "Aufstiegskraft ×2", asc_mult=2.0),
    K("generalschluessel", "Generalschlüssel", BONUS, 2, None, "alle Ringe sind von Anfang an frei",
      alle_frei=True),
    K("echo", "Echo", BONUS, 2, 0, "deine letzte Bonus-Karte noch einmal", sofort="echo"),
    K("hamsterrad", "Hamsterrad", BONUS, 2, 10, "Runden/s ×1000, aber nur Rot läuft", speed=1000, nur_rot=True),
    K("kopiergeraet", "Kopiergerät", BONUS, 2, 10, "Mult-Zuwachs ×100", gain=D(100)),
    K("ueberdruck", "Überdruck", BONUS, 2, 30, "Exponent +0,05", exp_add=D("0.05")),
    # --- Boni: legendär ----------------------------------------------------------------
    K("ungebremst", "Ungebremst", BONUS, 3, 10, "Prestige über der Grenze ohne Dämpfung", ungebremst=True),
    K("midas", "Midas", BONUS, 3, 5, "Punkte pro Runde hoch 1,1", income_pow=D("1.1")),
    K("klon", "Klon", BONUS, 3, 0, "alle Ringe bekommen den Mult des stärksten Rings", sofort="klon"),
    K("jackpot", "Jackpot", BONUS, 3, 0, "UP ×100 (mindestens 100 UP)", sofort="jackpot"),
    K("schwarzes_loch", "Schwarzes Loch", BONUS, 3, 0, "alle aktiven Mali sind sofort weg", sofort="schwarzes_loch"),
    K("goldene_hand", "Goldene Hand", BONUS, 3, 2, "Ringe kosten nichts", cost=ZERO),
    K("wuerfelglueck", "Würfelglück", BONUS, 3, 30, "jede Unendlichkeit würfelt ×0,1 bis ×10.000 auf Punkte/s",
      wuerfel=True),
    K("supernova", "Supernova", BONUS, 3, 3, "Exponent ×1,5", exp_mult=D("1.5")),
    K("zeitmaschine", "Zeitmaschine", BONUS, 3, 5, "Spiel läuft 10× so schnell", zeit=10.0),
    # --- Mali: leicht ------------------------------------------------------------------
    K("gegenwind", "Gegenwind", MALUS, 0, 20, "Runden/s ×0,5", speed=0.5),
    K("inflation", "Inflation", MALUS, 0, 20, "Ringkosten ×100", cost=D(100)),
    K("rost", "Rost", MALUS, 0, 20, "Mult-Zuwachs ×0,3", gain=D("0.3")),
    K("buerokratie", "Bürokratie", MALUS, 0, 20, "Beförderungen gesperrt", no_promote=True),
    K("steuer", "Steuer", MALUS, 0, 30, "UP-Gewinn ×0,7", up=D("0.7")),
    K("stromausfall", "Stromausfall", MALUS, 0, 15, "Generatoren stehen still", gens_off=True),
    K("kurze_leine", "Kurze Leine", MALUS, 0, 20, "Level-Obergrenze −20", cap_add=-20),
    K("sackgasse", "Sackgasse", MALUS, 0, 10, "Ascensions gesperrt", no_asc=True),
    K("muedigkeit", "Müdigkeit", MALUS, 0, None, "Runden/s ×0,8", speed=0.8),
    K("verschleiss", "Verschleiß", MALUS, 0, None, "Mult-Zuwachs ×0,8", gain=D("0.8")),
    K("knauser", "Knauser", MALUS, 0, 20, "Prestige-Mult beim Prestige ×0,5", p_gain=D("0.5")),
    # --- Mali: mittel ------------------------------------------------------------------
    K("schwerkraft", "Schwerkraft", MALUS, 1, 20, "Exponent −0,05", exp_add=D("-0.05")),
    K("zoll", "Zoll", MALUS, 1, 20, "Kostenfaktor aller Ringe +0,05", ratio_add=D("0.05")),
    K("wackelkontakt", "Wackelkontakt", MALUS, 1, 20, "ein zufälliger Ring steht still", ring_aus=True),
    K("engpass", "Engpass", MALUS, 1, 15, "nur 7 Ringe nutzbar", ringe_max=7),
    K("taschendieb", "Taschendieb", MALUS, 1, 20, "jede Unendlichkeit kostet 5 % deiner UP", taschendieb=True),
    K("leck", "Leck", MALUS, 1, 20, "die Energie verliert 2 % pro Minute", leck=True),
    K("ebbe_flut", "Ebbe und Flut", MALUS, 1, 20, "Punkte/s schwanken zwischen ×0,1 und ×10", ebbe_flut=True),
    K("bleifuesse", "Bleifüße", MALUS, 1, 10, "Runden/s ×0,2", speed=0.2),
    K("gedaechtnisluecke", "Gedächtnislücke", MALUS, 1, 20, "−3 Level auf jeden Beförderungs-Bonus",
      promo_levels=-3),
    # --- Mali: schwer ------------------------------------------------------------------
    K("eiszeit", "Eiszeit", MALUS, 2, 5, "Runden/s ×0,05", speed=0.05),
    K("nebel", "Nebel des Vergessens", MALUS, 2, 10, "alle aktiven Boni pausieren", nebel=True),
    K("blindflug", "Blindflug", MALUS, 2, 10, "alle Zahlen werden verdeckt", blind=True),
    K("spiegelschrift", "Spiegelschrift", MALUS, 2, 10, "die Tasten 1–0 sind vertauscht", spiegel=True),
    K("kopfstand", "Kopfstand", MALUS, 2, 10, "die Ringliste steht kopf", kopfstand=True),
    K("zahlendreher", "Zahlendreher", MALUS, 2, 10, "Punkte pro Runde hoch 0,9", income_pow=D("0.9")),
    K("duerre", "Dürre", MALUS, 2, 5, "Mult-Zuwachs ×0,01", gain=D("0.01")),
    K("pfaendung", "Pfändung", MALUS, 2, 0, "die Hälfte deiner UP ist weg", sofort="pfaendung"),
    # --- Pakte (Bonus mit Haken, in beiden Händen) ------------------------------------------
    K("teufelspakt", "Teufelspakt", PAKT, 2, None, "Exponent +0,1, aber Runden/s ×0,1",
      exp_add=D("0.1"), speed=0.1),
    K("glaskanone", "Glaskanone", PAKT, 1, None, "Mult-Zuwachs ×1000, aber Ringkosten ×1e6",
      gain=D(1000), cost=D("1e6")),
    K("raubbau", "Raubbau", PAKT, 1, None, "UP-Gewinn ×5, aber Generatoren ×0,1", up=D(5), gens=D("0.1")),
    K("hochrisiko", "Hochrisiko", PAKT, 2, 30, "Punkte/s ×1e20, aber Level-Obergrenze −50",
      punkte=D("1e20"), cap_add=-50),
    K("sprint", "Sprint", PAKT, 0, 10, "Runden/s ×100, danach 30 min ×0,5", speed=100, danach="erschoepfung"),
    K("alles_oder_nichts", "Alles oder nichts", PAKT, 3, 0, "50 %: Exponent +0,1 dauerhaft, sonst −0,05",
      zufall=("gewinn", "verlust")),
    K("schnaeppchen", "Schnäppchenjagd", PAKT, 0, 30, "Ringkosten ÷1e6, aber Mult-Zuwachs ×0,5",
      cost=D("1e-6"), gain=D("0.5")),
]
# Verborgene Karten: kommen nur über ``danach`` und ``zufall`` ins Spiel
VERBORGEN = [
    K("erschoepfung", "Erschöpfung", MALUS, 0, 30, "Runden/s ×0,5", speed=0.5),
    K("gewinn", "Gewonnen!", BONUS, 3, None, "Exponent +0,1", exp_add=D("0.1")),
    K("verlust", "Verloren", MALUS, 1, None, "Exponent −0,05", exp_add=D("-0.05")),
]
KARTE = {k.key: k for k in KARTEN + VERBORGEN}


# --- Zustand eines Laufs --------------------------------------------------------------
@dataclass
class Aktiv:
    key: str
    bis: float | None        # Spielzeit, ab der die Karte nicht mehr wirkt; None = dauerhaft
    stapel: int = 1          # Domino: wirkt mehrfach
    daten: dict = field(default_factory=dict)   # z. B. Ring für Wackelkontakt, Würfelwert

    def to_dict(self) -> dict:
        return {"key": self.key, "bis": self.bis, "stapel": self.stapel, "daten": self.daten}

    @classmethod
    def from_dict(cls, d: dict) -> "Aktiv":
        return cls(d["key"], d.get("bis"), int(d.get("stapel", 1)), dict(d.get("daten", {})))


@dataclass
class Rogue:
    """Alles, was nur ein Roguelike-Lauf hat (wird mit dem Spielstand gespeichert)."""

    seed: int = 0
    ziehungen: int = 0               # bisherige Ziehungen (für den Zufall und die Bestenliste)
    stapel: dict = field(default_factory=dict)   # Art -> noch nicht gezogene Karten
    hand: list = field(default_factory=list)     # offene Karten
    hand_art: str = ""
    hand_seit: float = 0.0           # Spielzeit, seit der die Hand offen liegt
    hand_waehlen: int = 1            # so viele Karten darf man aus der Hand nehmen
    aktiv: list = field(default_factory=list)    # list[Aktiv]
    genommen: list = field(default_factory=list)  # Schlüssel aller genommenen Karten (Reihenfolge)
    glueck: int = 0
    letzte_art: list = field(default_factory=list)  # Arten der letzten Ziehungen
    letzte_zeit: float = 0.0         # Spielzeit der letzten Ziehung
    letzte_infs: int = 0             # Unendlichkeiten bei der letzten Ziehung
    domino: int = 0
    zweite_chance: int = 0
    fuenfte_karte: int = 0
    intervall: int = 2               # alle X Unendlichkeiten
    auto_wahl: bool = False
    ziel: str = "infinity"
    geschafft: float | None = None   # Spielzeit, zu der das Ziel erreicht wurde
    bestenliste: list = field(default_factory=list)  # [{ziel, zeit, karten}] über Läufe hinweg

    def rng(self, zweck: str) -> random.Random:
        """Eigener Zufall je Ziehung: Neu laden würfelt nicht neu."""
        return random.Random(f"{self.seed}:{self.ziehungen}:{zweck}")

    def to_dict(self) -> dict:
        d = {k: getattr(self, k) for k in self.__dataclass_fields__ if k != "aktiv"}
        d["aktiv"] = [a.to_dict() for a in self.aktiv]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Rogue":
        r = cls()
        for k in cls.__dataclass_fields__:
            if k in d and k != "aktiv":
                setattr(r, k, d[k])
        r.aktiv = [Aktiv.from_dict(a) for a in d.get("aktiv", []) if a.get("key") in KARTE]
        r.hand = [k for k in r.hand if k in KARTE]
        r.stapel = {a: [k for k in ks if k in KARTE] for a, ks in r.stapel.items()}
        return r


def neuer_lauf(seed: int, alt: Rogue | None = None) -> Rogue:
    """Neuer Lauf; Einstellungen und Bestenliste bleiben."""
    r = Rogue(seed=seed)
    if alt:
        r.intervall, r.auto_wahl, r.ziel, r.bestenliste = alt.intervall, alt.auto_wahl, alt.ziel, alt.bestenliste
    return r


# --- Ziehen -------------------------------------------------------------------------
def gewichte(art: str, glueck: int) -> list[int]:
    w = list(GEWICHTE[art])
    if art == BONUS:
        for i in range(1, len(w)):
            w[i] += GLUECK_PLUS[i] * glueck
        w[0] = max(10, 100 - sum(w[1:]))
    return w


def ziehe(r: Rogue, art: str, n: int) -> list[str]:
    """n verschiedene Karten aus dem Stapel der Art (mit Pakten); leerer Stapel wird neu gemischt."""
    rng = r.rng("hand")
    hand: list[str] = []
    for _ in range(n):
        stapel = [k for k in r.stapel.get(art, []) if k not in hand]
        if not stapel:
            stapel = [k.key for k in KARTEN if k.art in (art, PAKT) and k.key not in hand]
            r.stapel[art] = list(stapel)
        w = gewichte(art, r.glueck)
        stufe = rng.choices(range(len(w)), weights=w)[0]
        # gewünschte Stufe, sonst die nächstgelegene, die im Stapel noch liegt
        nach_stufe = sorted(stapel, key=lambda k: (abs(min(KARTE[k].stufe, len(w) - 1) - stufe), k))
        beste = abs(min(KARTE[nach_stufe[0]].stufe, len(w) - 1) - stufe)
        wahl = rng.choice([k for k in nach_stufe if abs(min(KARTE[k].stufe, len(w) - 1) - stufe) == beste])
        hand.append(wahl)
        r.stapel[art].remove(wahl)
    return hand


def naechste_art(r: Rogue) -> str:
    """Bonus oder Malus, zufällig, aber nie dreimal dasselbe hintereinander; die erste ist ein Bonus."""
    if not r.letzte_art:
        return BONUS
    if len(r.letzte_art) >= 2 and r.letzte_art[-1] == r.letzte_art[-2]:
        return MALUS if r.letzte_art[-1] == BONUS else BONUS
    return r.rng("art").choice([BONUS, MALUS])


# --- Wirkung --------------------------------------------------------------------------
@dataclass
class Wirkung:
    speed: float = 1.0
    gain: D = ONE
    cost: D = ONE
    up: D = ONE
    gens: D = ONE
    p_gain: D = ONE
    punkte: D = ONE
    zeit: float = 1.0
    income_pow: D = ONE
    exp_add: D = ZERO
    exp_mult: D = ONE
    asc_add: float = 0.0
    asc_mult: float = 1.0
    cap_add: int = 0
    ratio_add: D = ZERO
    energy_add: D = ZERO
    promo_levels: int = 0
    milestone_add: float = 0.0
    start_level: int = 0
    ringe_max: int | None = None
    ring_aus: int | None = None
    schalter: set = field(default_factory=set)

    def __contains__(self, schalter: str) -> bool:
        return schalter in self.schalter


MAL = {"speed", "gain", "cost", "up", "gens", "p_gain", "punkte", "zeit", "income_pow", "exp_mult", "asc_mult"}
PLUS = {"exp_add", "asc_add", "cap_add", "ratio_add", "energy_add", "promo_levels", "milestone_add"}
KEINE = Wirkung()


def summe(aktiv: list[Aktiv], jetzt: float, infinities: int) -> Wirkung:
    """Wirkung aller aktiven Karten zusammen."""
    w = Wirkung()
    nebel = any(KARTE[a.key].wirkung.get("nebel") for a in aktiv)
    for a in aktiv:
        karte = KARTE[a.key]
        if nebel and karte.art == BONUS:
            continue
        for feld, wert in karte.wirkung.items():
            if feld in MAL:
                if feld == "cost" and wert == 0:
                    w.cost = ZERO
                else:
                    setattr(w, feld, getattr(w, feld) * wert ** a.stapel)
            elif feld in PLUS:
                setattr(w, feld, getattr(w, feld) + wert * a.stapel)
            elif feld == "start_level":
                w.start_level = max(w.start_level, wert)
            elif feld == "ringe_max":
                w.ringe_max = wert if w.ringe_max is None else min(w.ringe_max, wert)
            elif feld == "ring_aus":
                w.ring_aus = a.daten.get("ring", 0)
            elif feld == "zinseszins":
                n = min(5000, max(0, infinities - a.daten.get("infs", infinities)))
                w.gain *= D("1.01") ** (n * a.stapel)
            elif feld == "wuerfel":
                w.punkte *= D(repr(a.daten.get("faktor", 1.0)))
            elif feld == "ebbe_flut":
                w.punkte *= D(repr(10 ** math.sin(2 * math.pi * jetzt / 120)))
            elif feld not in ("sofort", "domino", "zweite_chance", "fuenfte_karte"):
                w.schalter.add(feld)
    return w
