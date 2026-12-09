"""Terminal-Oberfläche mit curses.

Sparsam mit der CPU: Das Programm blockiert in ``getch()`` mit Zeitlimit
(standardmäßig 4 Aktualisierungen pro Sekunde). Dazwischen schläft der
Prozess. curses überträgt beim Neuzeichnen nur geänderte Zeichen.
"""

from __future__ import annotations

import curses
import os
from collections import deque
import textwrap
import time
from itertools import groupby

from .chronik import EVENTS, plain_lead, reference
from . import hilfe, numbers
from .abzeichen import ABZEICHEN, ABZEICHEN_BY_KEY, farbe, titel
from .diagramm import balken, fuell_dauer, interpolate, log_scale, log_series, log_ticks, plot
from .game import (
    PRESTIGE_MIN,
    PROMOTION_MIN,
    PROMOTIONS,
    RING_DEFS,
    UNLOCK_LEVEL,
    Game,
    oeffne,
    promotion_xp_for,
    rogue_save_path,
)
from .infinity import CHALLENGE_BY_KEY, CHALLENGES, INF_LIMIT, REBUYS, UPGRADE_BY_KEY, UPGRADES
from .karten import BONUS, INTERVALLE, KARTE, MALUS, MALUS_FRIST, STUFEN, ZIELE
from .urknall import MILESTONES, NODE_BY_KEY, NODES, STARS, U_CHALLENGE_BY_KEY, U_CHALLENGES, URKNALL_MIN
from . import urknall as ur
from .urknall import STUFEN as SCHMIEDE_STUFEN, VEREDEL_STUFE
from .numbers import NUM_WIDTH, ZERO, D, fmt, fmt_exp, fmt_int, fmt_time, log10, plain, plain_int, plain_time
from .pool import ACTIVE_SECONDS, Pool, entry_for, partner_dicts
from .kurven import GRUND_RINGE, URKNALL_DAUER, form_name, skizze, tempo_faktor, zeit_faktor, zeit_x

AUTOSAVE_SECONDS = 30
PUBLISH_SECONDS = 10   # so oft bekommt der Verbund-Thread den eigenen Stand
CONFIRM_SECONDS = 3
TOP = 5  # erste Zeile des Inhaltsbereichs
MAIN_W = 120  # Breite der Ansichten; was rechts übrig ist, bekommt das Diagramm
SIDE_MIN = 40  # so breit muss das Diagramm rechts mindestens werden
RING_HALT = 10.0  # s: so lange nach einem Zurücksetzen zeigt „Ringe“ höchstens den Stand davor (gegen Flackern)

# Skala Grau → Lila für den Einfluss der Teile der Formel (256 Farben, Ersatz bei 8)
LILA = [(244, curses.COLOR_WHITE), (103, curses.COLOR_WHITE), (140, curses.COLOR_MAGENTA),
        (135, curses.COLOR_MAGENTA), (129, curses.COLOR_MAGENTA)]

# Farbe -> (256-Farben-Code, Ersatz bei 8 Farben)
COLORS = {
    "red": (196, curses.COLOR_RED),
    "orange": (208, curses.COLOR_YELLOW),
    "yellow": (226, curses.COLOR_YELLOW),
    "green": (46, curses.COLOR_GREEN),
    "turquoise": (37, curses.COLOR_CYAN),
    "cyan": (51, curses.COLOR_CYAN),
    "blue": (33, curses.COLOR_BLUE),
    "purple": (135, curses.COLOR_MAGENTA),
    "pink": (213, curses.COLOR_MAGENTA),
    "white": (255, curses.COLOR_WHITE),
    # Urknall-Ringe
    "nebel": (183, curses.COLOR_MAGENTA),
    "komet": (117, curses.COLOR_CYAN),
    "nova": (220, curses.COLOR_YELLOW),
    "pulsar": (201, curses.COLOR_MAGENTA),
    "quasar": (48, curses.COLOR_GREEN),
    "kern": (202, curses.COLOR_RED),
}

GLOBAL_HELP = "[Tab] Ansicht  [b] alles kaufen  [A] alle Ascensions  [p] Prestige  [u] Unendlichkeit  [s] speichern  [q] beenden"
GLOBAL_HELP_K = "[Tab] Ansicht  [b] alles kaufen  [A] Ascensions  [p] Prestige  [u] Unendlichkeit  [k] Urknall  [s] sichern  [q] Ende"

# key, Titel, Hilfezeile
VIEWS = [
    ("ringe", "Ringe", "[1-0] Ring kaufen  [↑↓] wählen  [Enter] kaufen  [m] max  [a] Ascension"),
    ("befoerderung", "Beförderung", "[1-4]/[↑↓] Bonus wählen  [Enter] befördern (2× drücken)  [b] schwächsten Bonus befördern"),
    ("upgrades", "Upgrades", "[↑↓] wählen  [Enter] kaufen  [m] wiederholbares Upgrade max kaufen  [b] alles kaufen"),
    ("generatoren", "Generatoren", "[1-4]/[↑↓] wählen  [Enter] kaufen  [m] max kaufen  [b] alles kaufen (günstigster zuerst)"),
    ("herausforderungen", "Herausforderungen", "[1-4]/[↑↓] wählen  [Enter] starten (2× drücken)  [x] abbrechen"),
    ("automatik", "Automatik", "[1-8]/[↑↓] wählen  [Enter] an/aus (oder kaufen)  [+]/[-] Einstellung ändern"),
    ("verlauf", "Verlauf", "[z] Zeitraum wechseln (alles, letzte 4 h, letzte Stunde)  [f] Fortschritt / Anteile der Formel"),
    ("urknall", "Urknall", "[↑↓] wählen  [Enter] Knoten kaufen / Herausforderung starten (2× drücken)  [x] abbrechen"),
    ("schmiede", "Schmiede", "[↑↓] wählen  [Enter] Schmiede bauen (Funken) / Ring veredeln / Stufe kaufen (Asche)  [b] alles kaufen"),
    ("sterne", "Sterne", "[1-8]/[↑↓] wählen  [Enter] Konstellation an/aus (nur bis zur ersten Unendlichkeit nach dem Urknall)"),
    ("roguelike", "Roguelike", "[1-5] Karte nehmen  [v] Malus verwerfen  [↑↓] Option  [+/-] ändern  [n] neuer Lauf  [w] Spielstand wechseln"),
    ("verbund", "Verbund", "[a] jetzt abgleichen"),
]
# Kurznamen, wenn die Reiter-Leiste nicht in die Zeile passt
VIEW_SHORT = {
    "ringe": "Ringe", "befoerderung": "Bef.", "upgrades": "Upgr.", "generatoren": "Gen.",
    "herausforderungen": "Hrsf.", "automatik": "Auto", "verlauf": "Verl.", "urknall": "Urkn.", "schmiede": "Schm.", "sterne": "Sterne",
    "roguelike": "Rogue",
    "verbund": "Verb.",
}
VIEW_TITLES = {k: t for k, t, _ in VIEWS}
VIEW_HELP = {k: h for k, _, h in VIEWS}

# Stufen für [+]/[-]; spät hat der Prestige-Mult hunderte Stellen, daher reichen die Faktoren weit
PRESTIGE_FACTORS = [1.5, 2.0, 3.0, 5.0, 10.0, 20.0, 50.0, 100.0, 1e3, 1e6, 1e9, 1e12, 1e15, 1e20, 1e30, 1e50, 1e100]
PROMOTE_LEVELS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30, 40, 50, 75, 100]
INFINITY_FACTORS = [0.0, 0.01, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 1e3, 1e4, 1e6, 1e9, 1e12]

# Zeiträume der Verlauf-Ansicht: (Name, Sekunden; 0 = alles)
WINDOWS = [("alles", 0), ("letzte 4 h", 4 * 3600), ("letzte Stunde", 3600)]
SIDE_WINDOW = 2  # Diagramm rechts neben den Ansichten: letzte Stunde
# Linienfarben der Teile der Formel im Verlauf (Reihenfolge wie in der Formel)
FORMEL_FARBEN = {"Ringe": "orange", "Energie": "yellow", "Prestige": "green", "Zeit": "cyan",
                 "Exp": "purple", "Runden/s": "blue"}
# Diagramm unter der Automatik-Liste: Nummer, Name, Farbe, Marke beim Zünden
AUTO_KURVEN = {"prestige": ("3", "Prestige", "green", "P"), "promote": ("4", "Beförderung", "yellow", "B"),
               "infinity": ("5", "Unendlichkeit", "purple", "∞"), "urknall": ("6", "Urknall", "orange", "U")}
AUTO_FENSTER = 300   # s: so weit reicht das Diagramm zurück
EVENT_MARK = {"prestige": "P", "promotion": "B", "infinity": "∞", "challenges": "H", "grenzbruch": "G", "urknall": "U"}

# key, Name, zugehöriges Upgrade
AUTOMATIONS = [
    ("buy", "Auto-Kauf", "auto_buy"),
    ("asc", "Auto-Ascension", "auto_asc"),
    ("prestige", "Auto-Prestige", "auto_prestige"),
    ("promote", "Auto-Beförderung", "auto_promote"),
    ("infinity", "Auto-Unendlichkeit", "auto_infinity"),
    ("urknall", "Auto-Urknall", "uhrwerk"),
    ("schmiede", "Auto-Schmiede", "blasebalg"),
    ("upgrade", "Auto-Upgrade", "auto_upgrade"),
    ("gens", "Auto-Generatoren", "auto_gens"),
]


class App:
    def __init__(self, stdscr, game: Game, save_path: str, fps: float, message: str = "", pool: Pool | None = None):
        self.scr = stdscr
        self.game = game
        self.pool = pool
        self.pool_version = -1
        self.last_publish = 0.0
        self.save_path = save_path
        self.fps = max(0.5, min(fps, 30.0))
        self.view = "ringe"
        self.sel = {k: 0 for k, _, _ in VIEWS}  # Auswahl je Ansicht
        self.message = message
        self.message_until = time.monotonic() + 8 if message else 0.0
        self.confirm_action = ""
        self.confirm_until = 0.0
        self.pairs: dict[str, int] = {}
        self.window = 0  # Index in WINDOWS
        self.formel_diagramm = False  # Verlauf: Anteile der Formel statt Fortschritt
        self._formel_cache: tuple = (-1, [])  # (Sekunde, Stücke der Formel in der Kopfzeile)
        self.beste_gewinne: dict = {}  # bester UP-/Funken-Gewinn im laufenden Durchlauf (nur Anzeige)
        self.hilfe: int | None = None  # offene Hilfe-Seite, None = zu
        self.hilfe_scroll = 0
        self._hilfe_cache: tuple = ((), [])  # (Schlüssel, Zeilen): nicht jedes Bild neu umbrechen
        self.clip = 0  # rechter Rand der Ansicht, 0 = Fensterbreite
        self._diagramm_cache: tuple = ((), [])  # (Schlüssel, Zeichenbefehle): nicht jedes Bild neu plotten
        # Ringe-Ansicht: Werte des letzten Bilds, des Stands vor dem letzten Zurücksetzen, Laufzeit
        self._ring_letzt: tuple = ({}, 0.0)
        self._ring_halt: tuple = ({}, 0.0)
        self._ring_lauf = 0.0
        # meiste Ringe, die seit dem letzten Urknall frei waren: hält die Auswahl über Prestige,
        # Beförderung und Unendlichkeit (danach ist kurz nur Rot frei)
        self._ringe_n = 1
        self.mods = None  # Modifiers des laufenden Bilds (setzt draw)
        self._auto_cache: tuple = ((), [])  # (Schlüssel, Zeichenbefehle) des Automatik-Diagramms
        self._init_curses()

    # --- Setup ------------------------------------------------------------
    def _init_curses(self) -> None:
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        self.scr.keypad(True)
        try:
            curses.set_escdelay(25)  # Esc sonst erst nach 1 s
        except (AttributeError, curses.error):
            pass
        self.scr.timeout(int(1000 / self.fps))
        if curses.has_colors():
            curses.start_color()
            try:
                curses.use_default_colors()
                bg = -1
            except curses.error:
                bg = curses.COLOR_BLACK
            many = curses.COLORS >= 256
            for i, (name, (c256, c8)) in enumerate(COLORS.items(), start=1):
                curses.init_pair(i, c256 if many else c8, bg)
                self.pairs[name] = curses.color_pair(i)
            base = len(COLORS) + 1
            curses.init_pair(base, curses.COLOR_GREEN, bg)
            curses.init_pair(base + 1, curses.COLOR_YELLOW, bg)
            curses.init_pair(base + 2, curses.COLOR_MAGENTA, bg)
            self.pairs["ok"] = curses.color_pair(base)
            self.pairs["warn"] = curses.color_pair(base + 1)
            self.pairs["inf"] = curses.color_pair(base + 2)
            # Abzeichen-Stufen: Bronze, Silber, Gold (Ersatz bei 8 Farben)
            for j, (name, c256, c8) in enumerate((("bronze", 130, curses.COLOR_YELLOW),
                                                   ("silber", 250, curses.COLOR_WHITE),
                                                   ("gold", 220, curses.COLOR_YELLOW)), start=base + 3):
                curses.init_pair(j, c256 if many else c8, bg)
                self.pairs[name] = curses.color_pair(j)
            # Einfluss in der Formel: Grau → Lila
            for k, (c256, c8) in enumerate(LILA):
                curses.init_pair(base + 6 + k, c256 if many else c8, bg)
                self.pairs[f"lila{k}"] = curses.color_pair(base + 6 + k)

    def lila(self, anteil: float) -> int:
        """Farbe auf der Skala Grau → Lila, je größer der Anteil (0–1), desto kräftiger."""
        stufe = round(anteil * (len(LILA) - 1))
        attr = self.color(f"lila{stufe}")
        if stufe == 0:
            attr |= curses.A_DIM
        if stufe == len(LILA) - 1:
            attr |= curses.A_BOLD
        return attr

    def color(self, name: str) -> int:
        return self.pairs.get(name, 0)

    def flash(self, text: str, seconds: float = 4) -> None:
        self.message = text
        self.message_until = time.monotonic() + seconds

    # --- Hauptschleife ------------------------------------------------------
    def run(self) -> None:
        last = time.monotonic()
        last_save = last
        while True:
            now = time.monotonic()
            before = (self.game.infinities, self.game.up)
            self.game.tick(now - last)
            last = now
            if self.game.infinities > before[0]:
                n = self.game.infinities - before[0]
                self.flash(f"∞ Unendlichkeit erreicht ({n}×)! Jetzt {plain(self.game.up)} UP", 6)
            if self.game.neue_abzeichen:
                self.melde_abzeichen()
            if now - last_save >= AUTOSAVE_SECONDS:
                self.save()
                last_save = now
            if self.pool:
                self.pool_step(now)
            self.draw()
            key = self.scr.getch()  # blockiert bis Taste oder Zeitlimit
            if key == -1:
                continue
            if not self.handle(key):
                break
        self.save()

    def pool_step(self, now: float) -> None:
        """Eigenen Stand weitergeben und neuen Schnappschuss übernehmen (beides billig).

        Nur das normale Spiel nimmt am Verbund teil, der Roguelike-Lauf nicht."""
        if self.game.rogue is not None:
            return
        if now - self.last_publish >= PUBLISH_SECONDS:
            self.pool.publish(entry_for(self.game))
            self.last_publish = now
        if self.pool.version != self.pool_version:
            self.pool_version = self.pool.version
            self.game.set_partners(partner_dicts(self.pool.partners()))

    def melde_abzeichen(self) -> None:
        """Eine Meldung für alle neuen Abzeichen; eine laufende Meldung wird ergänzt, nicht verdrängt."""
        neu = [titel(ABZEICHEN_BY_KEY[k], st) for k, st in self.game.neue_abzeichen]
        self.game.neue_abzeichen.clear()
        text = "★ Abzeichen: " + ", ".join(neu[:3]) + (f" und {len(neu) - 3} weitere" if len(neu) > 3 else "")
        if self.message and time.monotonic() < self.message_until:
            text = f"{self.message}  ·  {text}"
        self.flash(text, 8)

    def save(self) -> None:
        try:
            self.game.save(self.save_path)
        except OSError as e:
            self.flash(f"Speichern fehlgeschlagen: {e}", 8)

    # --- Ansichten ------------------------------------------------------------
    def visible_views(self) -> list[str]:
        g = self.game
        views = ["ringe"]
        if g.promotion_unlocked():
            views.append("befoerderung")
        if g.infinity_unlocked():
            views.append("upgrades")
        if g.has("gens"):
            views.append("generatoren")
        if g.has("challenges"):
            views.append("herausforderungen")
        if any(g.has(u) for _, _, u in AUTOMATIONS):
            views.append("automatik")
        if g.has("chronik"):
            views.append("verlauf")
        if g.urknall_unlocked():
            views.append("urknall")
        if g.urknalls > 0:
            views.append("schmiede")
            views.append("sterne")
        if g.rogue or g.has("kartenspiel"):
            views.append("roguelike")
        if self.pool and g.rogue is None:
            views.append("verbund")
        return views

    def switch_view(self, step: int) -> None:
        views = self.visible_views()
        if len(views) == 1:
            self.flash(f"Weitere Ansichten gibt es ab Prestige-Mult ×{plain(PROMOTION_MIN)}")
            return
        i = views.index(self.view) if self.view in views else 0
        self.view = views[(i + step) % len(views)]

    def _ringe_anzahl(self) -> int:
        """Wählbare Ringe: die meisten seit dem letzten Urknall freien, höchstens so viele, wie es gibt."""
        g = self.game
        self._ringe_n = min(max(self._ringe_n, len(g.unlocked_rings())), g.max_rings())
        return self._ringe_n

    def _ringe_auswahl_zurueck(self) -> None:
        """Nach Urknall oder Herausforderung: Auswahl auf Rot, Ringzahl neu zählen."""
        self.sel["ringe"], self._ringe_n = 0, 1

    def view_size(self) -> int:
        """Anzahl wählbarer Zeilen in der aktuellen Ansicht."""
        return {
            "ringe": self._ringe_anzahl(),
            "befoerderung": len(PROMOTIONS),
            "upgrades": len(UPGRADES) + (len(REBUYS) if self.game.broken() else 0),
            "generatoren": len(self.game.gens),
            "herausforderungen": len(CHALLENGES),
            "automatik": len(AUTOMATIONS),
            "verlauf": 1,
            "urknall": len(NODES) + len(U_CHALLENGES),
            "sterne": len(STARS),
            "schmiede": 1 + self.game.ringe_verfuegbar() + len(SCHMIEDE_STUFEN),
            "roguelike": 3 if self.game.rogue else 1,
            "verbund": 1,
        }[self.view]

    # --- Eingabe ----------------------------------------------------------
    def handle(self, key: int) -> bool:
        g = self.game
        if self.hilfe is not None:
            self._key_hilfe(key)  # die Hilfe schluckt alle Tasten, nichts erreicht das Spiel
            return True
        if key in (ord("?"), ord("h"), ord("H")):
            self.hilfe, self.hilfe_scroll, self._hilfe_cache = 0, 0, ((), [])
            return True
        if key in (ord("q"), ord("Q")):
            return False
        if key == ord("\t"):
            self.switch_view(1)
        elif key == curses.KEY_BTAB:
            self.switch_view(-1)
        elif key in (ord("p"), ord("P")):
            self._prestige()
        elif key in (ord("u"), ord("U")):
            self._infinity()
        elif key in (ord("k"), ord("K")):
            self._urknall()
        elif key in (ord("f"), ord("F")):   # Verlauf und Diagramm rechts
            self.formel_diagramm = not self.formel_diagramm
        elif key in (ord("s"), ord("S")):
            self.save()
            self.flash("Gespeichert")
        elif key == ord("b"):
            self._alles_kaufen()
        elif key == ord("A"):
            n = g.ascend_all()
            self.flash(f"{n} Ring(e) aufgestiegen" if n else "Kein Ring bereit")
        elif key in (curses.KEY_UP, ord("k")):
            self.sel[self.view] = (self.sel[self.view] - 1) % self.view_size()
        elif key in (curses.KEY_DOWN, ord("j")):
            self.sel[self.view] = (self.sel[self.view] + 1) % self.view_size()
        else:
            getattr(self, "_key_" + self.view)(key)
        self.sel[self.view] = max(0, min(self.sel[self.view], self.view_size() - 1))
        return True

    def _key_hilfe(self, key: int) -> None:
        if key in (27, ord("q"), ord("Q"), ord("?"), ord("h"), ord("H")):
            self.hilfe = None
            return
        page = self.hilfe
        if key in (ord("\t"), curses.KEY_RIGHT, ord("l")):
            page = (page + 1) % len(hilfe.SEITEN)
        elif key in (curses.KEY_BTAB, curses.KEY_LEFT):
            page = (page - 1) % len(hilfe.SEITEN)
        elif ord("1") <= key < ord("1") + len(hilfe.SEITEN):
            page = key - ord("1")
        elif key in (curses.KEY_UP, ord("k")):
            self.hilfe_scroll -= 1
        elif key in (curses.KEY_DOWN, ord("j")):
            self.hilfe_scroll += 1
        elif key == curses.KEY_PPAGE:
            self.hilfe_scroll -= 10
        elif key in (curses.KEY_NPAGE, ord(" ")):
            self.hilfe_scroll += 10
        if page != self.hilfe:
            self.hilfe, self.hilfe_scroll = page, 0
        # nach unten begrenzt draw_hilfe, das die Zeilenzahl kennt
        self.hilfe_scroll = max(0, self.hilfe_scroll)

    def _number(self, key: int) -> int | None:
        i = self._ziffer(key)
        if i is not None and "spiegel" in self.game.karten():   # Malus „Spiegelschrift“
            i = 9 - i
        return i

    def _ziffer(self, key: int) -> int | None:
        """Zifferntaste -> Index (1 -> 0, …, 0 -> 9)."""
        if ord("0") <= key <= ord("9"):
            i = (key - ord("1")) % 10
            if i < self.view_size():
                return i
        return None

    @staticmethod
    def _enter(key: int) -> bool:
        return key in (10, 13, curses.KEY_ENTER, ord(" "))

    def _confirmed(self, action: str, text: str) -> bool:
        """True beim zweiten Druck innerhalb von CONFIRM_SECONDS."""
        now = time.monotonic()
        if self.confirm_action == action and now <= self.confirm_until:
            self.confirm_action = ""
            return True
        self.confirm_action = action
        self.confirm_until = now + CONFIRM_SECONDS
        self.flash(text, CONFIRM_SECONDS)
        return False

    # Ringe
    def _key_ringe(self, key: int) -> None:
        g = self.game
        i = self._number(key)
        if i is not None:
            self.sel["ringe"] = i
            self._buy_ring(i)
        elif self._enter(key):
            self._buy_ring(self.sel["ringe"])
        elif key == ord("m"):
            n = g.buy_max(self.sel["ringe"])
            self.flash(f"{n} Level gekauft" if n else "Nicht genug Punkte")
        elif key == ord("a"):
            r = g.rings[self.sel["ringe"]]
            if g.ascend(r.index):
                self.flash(f"{r.name} aufgestiegen! Ascension {r.asc}")
            else:
                self.flash(f"{r.name} braucht Level {r.cap} für die Ascension")

    def _buy_ring(self, i: int) -> None:
        g = self.game
        r = g.rings[i]
        if g.buy(i):
            return
        if not g.is_unlocked(i):
            self.flash(f"{r.name} ist noch gesperrt")
        elif r.at_cap:
            self.flash(f"{r.name} ist am Limit – [a] für Ascension")
        else:
            self.flash(f"Nicht genug Punkte ({plain(r.cost)} benötigt)")

    # Beförderung
    def _key_befoerderung(self, key: int) -> None:
        i = self._number(key)
        if i is not None:
            self.sel["befoerderung"] = i
        elif self._enter(key):
            self._promote(PROMOTIONS[self.sel["befoerderung"]][0])

    def _alles_kaufen(self) -> None:
        """[b]: kauft, was die Ansicht anbietet; sonst alle Ring-Level."""
        g = self.game
        if self.view == "upgrades":
            n = g.upgrade_auto()
            self.flash(f"{n} Upgrade(s) gekauft" if n else "Nicht genug UP für ein weiteres Upgrade")
        elif self.view == "generatoren":
            n = g.generatoren_kaufen()
            self.flash(f"{n} Generator(en) gekauft" if n else "Nicht genug UP für einen Generator")
        elif self.view == "schmiede":
            n = g.schmiede_auto(bauen=True)
            self.flash(f"{n}× gebaut oder gekauft" if n else "Nicht genug Funken oder Asche")
        elif self.view == "befoerderung":
            # „alles“ heißt hier: der schwächste Bonus, der ein Level gewinnt (setzt zurück, daher Bestätigung)
            levels = g.promo_levels()
            moeglich = [k for k, _, _ in PROMOTIONS if g.can_promote(k)]
            if not moeglich:
                self.flash("Keine Beförderung möglich")
                return
            key = min(moeglich, key=lambda k: levels[k])
            self.sel["befoerderung"] = [k for k, _, _ in PROMOTIONS].index(key)
            self._promote(key, "[b]")
        else:
            n = g.buy_all()
            self.flash(f"{n} Level gekauft" if n else "Nicht genug Punkte")

    def _promote(self, key: str, taste: str = "[Enter]") -> None:
        g = self.game
        name = {k: n for k, n, _ in PROMOTIONS}[key]
        if not g.can_promote(key):
            gain = g.promotion_xp_gain()
            if not g.promotion_allowed():
                self.flash("In dieser Herausforderung sind Beförderungen gesperrt")
            elif gain == 0:
                self.flash(f"Beförderung erst ab Prestige-Mult ×{plain(PROMOTION_MIN)}")
            else:
                self.flash(f"+{plain_int(gain)} Erfahrung reicht noch nicht für das nächste Level von {name}")
            return
        if not self._confirmed("promote:" + key, f"Nochmal {taste}: Beförderung für {name} (setzt Ringe und Prestige zurück)"):
            return
        before, after = g.promotion_preview(key)
        g.promote(key)
        self.save()
        self.flash(f"Beförderung! {name}: Level {before} → {after}")

    # Upgrades
    def _key_upgrades(self, key: int) -> None:
        g = self.game
        i = self.sel["upgrades"]
        if i >= len(UPGRADES):
            self._key_rebuy(key, REBUYS[i - len(UPGRADES)])
            return
        if not self._enter(key):
            return
        self._kaufen(UPGRADES[i].key)

    def _kaufen(self, key: str) -> bool:
        """Kauft ein Upgrade oder einen Funken-Knoten; sonst sagt eine Meldung, warum nicht."""
        g = self.game
        ist_upgrade = key in UPGRADE_BY_KEY
        katalog = UPGRADE_BY_KEY if ist_upgrade else NODE_BY_KEY
        item = katalog[key]
        besitz = g.upgrades if ist_upgrade else g.nodes
        fehlt = [katalog[r].name for r in item.requires if r not in besitz]
        if key in besitz:
            self.flash(f"{item.name} ist schon gekauft")
        elif fehlt:
            self.flash(f"{item.name} braucht zuerst: {', '.join(fehlt)}")
        elif not (g.buy_upgrade(key) if ist_upgrade else g.buy_node(key)):
            name, hat = ("UP", g.up) if ist_upgrade else ("Funken", g.funken)
            self.flash(f"Nicht genug {name}: {item.name} kostet {plain(item.cost)}, du hast {plain(hat)}")
        else:
            self.flash(f"{item.name} gekauft!")
            return True
        return False

    def kauf_hinweis(self, key: str) -> str:
        """Kurzer Text, was zum Kauf eines Upgrades oder Funken-Knotens fehlt."""
        g = self.game
        ist_upgrade = key in UPGRADE_BY_KEY
        katalog = UPGRADE_BY_KEY if ist_upgrade else NODE_BY_KEY
        item = katalog[key]
        besitz = g.upgrades if ist_upgrade else g.nodes
        fehlt = [katalog[r].name for r in item.requires if r not in besitz]
        preis = f"{plain(item.cost)} {'UP' if ist_upgrade else 'Funken'}"
        if fehlt:
            return f"nicht gekauft – braucht zuerst {', '.join(fehlt)} (dann {preis})"
        return f"nicht gekauft – [Enter] kaufen für {preis}"

    def _key_rebuy(self, key: int, rb) -> None:
        g = self.game
        if self._enter(key):
            if g.buy_rebuy(rb.key):
                self.flash(f"{rb.name} gekauft – jetzt Stufe {g.rebuy[rb.key]}")
            else:
                self.flash(f"Nicht genug UP ({plain(g.rebuy_cost(rb.key))} benötigt)")
        elif key == ord("m"):
            n = 0
            while g.buy_rebuy(rb.key):
                n += 1
            self.flash(f"{rb.name}: {n}× gekauft" if n else "Nicht genug UP")

    # Generatoren
    def _key_generatoren(self, key: int) -> None:
        g = self.game
        i = self._number(key)
        if i is not None:
            self.sel["generatoren"] = i
        elif self._enter(key):
            gen = g.gens[self.sel["generatoren"]]
            if not g.buy_generator(gen.index):
                self.flash(f"Nicht genug UP ({plain(gen.cost)} benötigt)")
        elif key == ord("m"):
            n = 0
            while g.buy_generator(self.sel["generatoren"]):
                n += 1
            self.flash(f"{n} gekauft" if n else "Nicht genug UP")

    # Herausforderungen
    def _key_herausforderungen(self, key: int) -> None:
        g = self.game
        i = self._number(key)
        if i is not None:
            self.sel["herausforderungen"] = i
        elif self._enter(key):
            c = CHALLENGES[self.sel["herausforderungen"]]
            if g.challenge:
                self.flash("Es läuft schon eine Herausforderung – [x] bricht sie ab")
            elif self._confirmed("challenge:" + c.key, f"Nochmal [Enter]: „{c.name}“ starten (setzt Ringe und Prestige zurück)"):
                g.start_challenge(c.key)
                self._ringe_auswahl_zurueck()
                self.flash(f"Herausforderung „{c.name}“ läuft: Erreiche {plain(INF_LIMIT)} Punkte")
        elif key in (ord("x"), ord("X")):
            if not g.challenge:
                self.flash("Keine Herausforderung aktiv")
            elif self._confirmed("abort", "Nochmal [x]: Herausforderung abbrechen (setzt Ringe und Prestige zurück)"):
                g.abort_challenge()
                self.flash("Herausforderung abgebrochen")

    # Automatik
    def _key_automatik(self, key: int) -> None:
        g = self.game
        i = self._number(key)
        if i is not None:
            self.sel["automatik"] = i
            return
        name, title, upgrade = AUTOMATIONS[self.sel["automatik"]]
        if not g.has(upgrade):
            # hier direkt kaufen, statt nur auf die Ansicht Upgrades bzw. Urknall zu verweisen
            if self._enter(key):
                if self._kaufen(upgrade):
                    self.flash(f"{title} gekauft und eingeschaltet" if g.auto.get(name) else f"{title} gekauft – [Enter] schaltet ein")
            elif key in (ord("+"), ord("-")):
                self.flash(f"{title} erst kaufen ([Enter])")
            return
        if self._enter(key):
            g.auto[name] = not g.auto.get(name)
        elif key in (ord("+"), ord("-")):
            einstellung = {"prestige": ("prestige_factor", PRESTIGE_FACTORS), "promote": ("promote_levels", PROMOTE_LEVELS),
                           "infinity": ("infinity_factor", INFINITY_FACTORS), "urknall": ("urknall_factor", INFINITY_FACTORS)}
            if name in einstellung and (name != "infinity" or g.broken()):
                feld, stufen = einstellung[name]
                cur = g.auto[feld]   # nächste Stufe auf der Liste, auch wenn der Wert dazwischen liegt
                idx = min(range(len(stufen)), key=lambda j: abs(stufen[j] - cur))
                idx = max(0, min(len(stufen) - 1, idx + (1 if key == ord("+") else -1)))
                g.auto[feld] = stufen[idx]

    # Urknall
    def _key_urknall(self, key: int) -> None:
        g = self.game
        i = self.sel["urknall"]
        if key in (ord("x"), ord("X")):
            if not g.u_challenge:
                self.flash("Keine Urknall-Herausforderung aktiv")
            elif self._confirmed("u_abort", "Nochmal [x]: Urknall-Herausforderung abbrechen (der Durchlauf läuft normal weiter)"):
                g.abort_u_challenge()
                self.flash("Urknall-Herausforderung abgebrochen")
            return
        if not self._enter(key):
            return
        if i < len(NODES):
            self._kaufen(NODES[i].key)
            return
        c = U_CHALLENGES[i - len(NODES)]
        if g.u_challenge:
            self.flash("Es läuft schon eine Urknall-Herausforderung – [x] bricht sie ab")
        elif self._confirmed("u_challenge:" + c.key, f"Nochmal [Enter]: „{c.name}“ starten (setzt "
                             + ("Ringe und Prestige zurück)" if g.stars_editable() else "den Urknall-Durchlauf zurück, ohne Funken)")
                             + (" – erst [k]: der Urknall ist schon möglich!" if g.can_urknall() else "")):
            g.start_u_challenge(c.key)
            self.flash(f"„{c.name}“ läuft: Erreiche {plain(URKNALL_MIN)} Punkte und löse den Urknall aus")

    # Sterne
    def _key_sterne(self, key: int) -> None:
        g = self.game
        i = self._number(key)
        if i is not None:
            self.sel["sterne"] = i
            return
        if not self._enter(key):
            return
        st = STARS[self.sel["sterne"]]
        if not g.stars_editable():
            if g.toggle_star_next(st.key):
                gemerkt = st.key in g.stars_next
                self.flash(f"{st.name} {'vorgemerkt' if gemerkt else 'nicht mehr vorgemerkt'} für den nächsten Durchlauf")
            else:
                self.flash(f"Alle {g.slots_naechste()} Plätze der nächsten Runde vorgemerkt – erst eine abwählen")
        elif st.key not in g.stars and len(g.stars) >= g.slots():
            self.flash(f"Alle {g.slots()} Plätze belegt – erst eine andere Konstellation abwählen")
        else:
            g.toggle_star(st.key)

    # Globale Aktionen
    def _prestige(self) -> None:
        g = self.game
        if not g.can_prestige():
            if g.score < PRESTIGE_MIN:
                self.flash(f"Prestige erst ab {plain(PRESTIGE_MIN)} Punkten")
            else:
                self.flash("Prestige würde dir gerade nichts bringen")
            return
        if not self._confirmed("prestige", "Nochmal [p] drücken, um Prestige auszulösen (setzt Ringe zurück)"):
            return
        g.prestige()
        self.save()
        self.flash(f"Prestige! Jetzt ×{plain(g.p_mult)} ^{fmt_exp(g.p_exp)}")

    def _infinity(self) -> None:
        g = self.game
        if not g.can_infinity():
            self.flash(f"Unendlichkeit erst bei {plain(INF_LIMIT)} Punkten")
            return
        if not self._confirmed("infinity", "Nochmal [u]: Unendlichkeit auslösen (setzt Ringe und Prestige zurück)"):
            return
        challenge = g.challenge
        gain = g.infinity()
        self.save()
        extra = f" Herausforderung „{CHALLENGE_BY_KEY[challenge].name}“ geschafft!" if challenge else ""
        self.flash(f"∞ Unendlichkeit! +{plain(gain)} UP.{extra}", 6)

    def _urknall(self) -> None:
        g = self.game
        if not g.can_urknall():
            if g.broken():
                self.flash(f"Urknall erst ab {plain(URKNALL_MIN)} Punkten")
            else:
                self.flash("Urknall erst nach dem Grenzbruch")
            return
        if not self._confirmed("urknall", "Nochmal [k]: URKNALL (setzt auch UP, Upgrades und Beförderungen zurück)"):
            return
        challenge = g.u_challenge
        gain = g.urknall()
        self._ringe_auswahl_zurueck()
        self.view = "sterne" if "sterne" in self.visible_views() else self.view
        self.save()
        extra = f" „{U_CHALLENGE_BY_KEY[challenge].name}“ geschafft!" if challenge else ""
        self.flash(f"✦ URKNALL! +{plain(gain)} Funken. Wähle jetzt deine Konstellationen.{extra}", 8)

    # --- Zeichnen -----------------------------------------------------------
    def put(self, y: int, x: int, text: str, attr: int = 0) -> int:
        """Schreibt abgeschnitten; gibt die neue x-Position zurück."""
        h, w = self.scr.getmaxyx()
        if self.clip:   # wie width(), ohne zweites getmaxyx (≈160 Aufrufe pro Bild)
            w = min(w, self.clip)
        if y >= h or x >= w - 1 or y < 0:
            return x
        text = text[: w - 1 - x]
        try:
            self.scr.addstr(y, x, text, attr)
        except curses.error:
            pass
        return x + len(text)

    def width(self) -> int:
        """Nutzbare Breite: das Fenster oder, mit Diagramm rechts, nur der Ansichtsbereich."""
        w = self.scr.getmaxyx()[1]
        return min(w, self.clip) if self.clip else w

    def draw(self) -> None:
        g = self.game
        scr = self.scr
        scr.erase()
        h, w = scr.getmaxyx()
        self.mods = mods = g.modifiers()   # einmal pro Bild; draw ändert das Spiel nicht
        # Füllstände der Automatiken nur messen, solange ihre Ansicht offen ist
        if self.view != "automatik":
            g.auto_verlauf = None
        elif g.auto_verlauf is None:
            g.auto_verlauf = deque(maxlen=AUTO_FENSTER + 10)
        bold = curses.A_BOLD
        dim = curses.A_DIM

        # Zeile 0: Titel und Punkte
        numbers.VERDECKT = "blind" in g.karten()   # Malus „Blindflug“
        if g.rogue:
            self.put(0, 1, "KREISLAUF ROGUE", self.color("warn") | bold)   # gleich breit wie der Titel
        else:
            self.put(0, 1, "KREISLAUF IDLE", bold)
        if g.can_infinity() and not g.broken():
            rate = f"{'(Grenze erreicht)':<{NUM_WIDTH + 4}}"
        else:
            rate = f"(+{fmt(g.income_per_second(mods))}/s)"
        score = f"Punkte: {fmt(g.score)}  {rate}"
        x_score = max(18, w - len(score) - 2)
        self.put(0, x_score, score, bold)
        x = 17
        if self._formel_cache[0] != int(g.total_time):  # Anteile höchstens einmal pro Sekunde rechnen
            self._formel_cache = (int(g.total_time), hilfe.formel(g))
        formel = self._formel_cache[1]
        if x + sum(len(t) for t, _ in formel) + 2 <= x_score:
            for text, anteil in formel:
                x = self.put(0, x, text, dim if anteil is None else self.lila(anteil))
            x += 3
        lead = self.shadow_lead()
        schatten = f"Schatten: {plain_lead(lead):<22}"
        if lead is not False and x + len(schatten) + 2 <= x_score:
            attr = self.color("ok") if lead is None or lead >= 0 else self.color("warn")
            x = self.put(0, x, schatten, attr)
            if g.partners and x + 11 <= x_score:
                self.put(0, x + 1, "⚭ Verbund", self.color("inf"))

        # Zeile 1: Ansichten
        x = 1
        views = self.visible_views()
        titles = VIEW_TITLES
        if sum(len(VIEW_TITLES[v]) + 3 for v in views) > w - 2:
            titles = VIEW_SHORT
        for v in views:
            attr = bold | curses.A_REVERSE if v == self.view else dim
            x = self.put(1, x, f" {titles[v]} ", attr) + 1

        # Zeile 2: Prestige / Unendlichkeit
        x = self.put(2, 1, f"Prestige: ×{fmt(g.p_mult)} ^{fmt_exp(g.exponent(mods))}   ")
        if g.can_urknall():
            x = self.put(2, x, f"[u] ∞ → +{fmt(g.up_gain())} UP", self.color("inf") | bold)
            self.put(2, x + 3, f"[k] URKNALL → +{fmt(g.funken_gain())} Funken", self.color("warn") | bold | curses.A_REVERSE)
        elif g.can_infinity() and not g.broken():
            self.put(2, x, f"[u] UNENDLICHKEIT → +{fmt(g.up_gain())} UP", self.color("inf") | bold | curses.A_REVERSE)
        elif g.score >= PRESTIGE_MIN:
            m, e = g.prestige_gain()
            attr = self.color("ok") | bold if g.can_prestige() else dim
            x = self.put(2, x, f"[p] Prestige → ×{fmt(m)} ^{fmt_exp(e + mods.exp_add)}", attr)
            if g.can_infinity():
                self.put(2, x + 3, f"[u] ∞ → +{fmt(g.up_gain())} UP", self.color("inf") | bold | curses.A_REVERSE)
        else:
            pct = 0.0
            if g.score > 1:
                pct = max(0.0, float(log10(g.score)) / float(log10(PRESTIGE_MIN))) * 100
            self.put(2, x, f"Prestige ab {plain(PRESTIGE_MIN)}: {pct:3.0f} %", dim)

        # Zeile 3: Statistik
        # Feste Breiten; was später freigeschaltet wird, steht am Ende.
        if g.urknall_unlocked():
            parts = [f"Lauf: {fmt_time(g.run_time)}", f"Prestige: {g.prestiges:>7}", f"Bef.: {g.promotions:>6}",
                     f"∞: {g.infinities:>7}", f"UP: {fmt(g.up)}", f"Funken: {fmt(g.funken)}"]
        else:
            parts = [f"Durchlauf: {fmt_time(g.run_time)}", f"Prestiges: {g.prestiges:>7}", f"Beförderungen: {g.promotions:>6}"]
            if g.infinity_unlocked():
                parts += [f"∞: {g.infinities:>7}", f"UP: {fmt(g.up)}"]
        x = self.put(3, 1, "  ".join(parts), dim)
        flags = [CHALLENGE_BY_KEY[c].name for c in (g.challenge,) if c]
        flags += [U_CHALLENGE_BY_KEY[c].name for c in (g.u_challenge,) if c]
        if g.rogue and g.rogue.hand and self.view != "roguelike":
            self.put(3, x + 2, "▣ Karten wählen", self.color("warn") | bold | curses.A_REVERSE)
        elif flags:
            self.put(3, x + 2, "⚑ " + " + ".join(flags), self.color("warn") | bold)
        elif self.view != "sterne" and g.sterne_frei():
            self.put(3, x + 2, "☆ Sterne frei", self.color("ok") | bold)
        elif self.view != "befoerderung" and g.can_promote_any():
            self.put(3, x + 2, "★ Beförderung" if g.urknall_unlocked() else "★ Beförderung möglich", self.color("ok") | bold)
        self.put(4, 0, "─" * (w - 1), dim)

        if self.hilfe is None:
            side = self.view != "verlauf" and g.has("chronik") and w >= MAIN_W + 1 + SIDE_MIN
            self.clip = MAIN_W if side else 0
            getattr(self, "draw_" + self.view)(TOP, h - 5)
            self.clip = 0
            if side:
                for y in range(TOP, h - 5):
                    self.put(y, MAIN_W - 1, "│", dim)
                self.draw_seitendiagramm(MAIN_W + 1, w - MAIN_W - 2, h - 5)
            self.draw_abzeichen(h - 5)

        # Fußzeile
        self.put(h - 4, 0, "─" * (w - 1), dim)
        if self.message and time.monotonic() < self.message_until:
            self.put(h - 3, 1, self.message, self.color("warn"))
        if self.hilfe is not None:
            self.draw_hilfe(TOP - 1, h - 4)
            self.put(h - 2, 1, hilfe.DIALOG_TASTEN, dim)
            self.put(h - 1, 1, "Das Spiel läuft im Hintergrund weiter.", dim)
        else:
            x = self.put(h - 2, 1, VIEW_HELP[self.view], dim)
            if x + 2 <= w - 11:
                self.put(h - 2, w - 11, "[?] Hilfe", dim)
            self.put(h - 1, 1, self.global_help(), dim)
        numbers.VERDECKT = False
        scr.refresh()

    def draw_abzeichen(self, y: int) -> None:
        """Leiste über dem unteren Trennstrich: erreichte Abzeichen farbig, fehlende als ·."""
        w = self.scr.getmaxyx()[1]
        x = 1
        for a in ABZEICHEN:
            stufe = self.game.abzeichen.get(a.key, 0)
            if stufe:
                x = self.put(y, x, a.symbol, self.color(farbe(a, stufe)) | curses.A_BOLD) + 1
            else:
                x = self.put(y, x, "·", curses.A_DIM) + 1
        n = sum(1 for a in ABZEICHEN if self.game.abzeichen.get(a.key))
        info = f"Abzeichen {n:>2}/{len(ABZEICHEN)}"
        if x + 2 <= w - 2 - len(info):
            self.put(y, w - 2 - len(info), info, curses.A_DIM)

    def global_help(self) -> str:
        return GLOBAL_HELP_K if self.game.urknall_unlocked() else GLOBAL_HELP

    def draw_hilfe(self, top: int, bottom: int) -> None:
        """Hilfe-Dialog als Rahmen von Zeile top bis bottom über die ganze Breite."""
        w = self.scr.getmaxyx()[1]
        bold, dim = curses.A_BOLD, curses.A_DIM
        inner = w - 5
        rows = bottom - top - 1
        if inner < 20 or rows < 1:
            return
        key = (self.hilfe, inner)
        if self._hilfe_cache[0] != key:
            views = [(VIEW_TITLES[v], VIEW_HELP[v]) for v in self.visible_views()]
            self._hilfe_cache = (key, hilfe.zeilen(self.hilfe, self.game, inner, self.global_help(), views))
        lines = self._hilfe_cache[1]
        self.hilfe_scroll = min(self.hilfe_scroll, max(0, len(lines) - rows))
        first = self.hilfe_scroll

        # Oberer Rand mit Reitern
        x = self.put(top, 0, "┌─ ", dim)
        x = self.put(top, x, "Hilfe", bold)
        x = self.put(top, x, " ─", dim)
        for i, name in enumerate(hilfe.SEITEN):
            attr = bold | curses.A_REVERSE if i == self.hilfe else dim
            x = self.put(top, x, f" {i + 1} {name} ", attr)
            x = self.put(top, x, "─", dim)
        self.put(top, x, "─" * (w - 2 - x) + "┐", dim)
        # Inhalt
        styles = {"h": bold | curses.A_UNDERLINE, "ok": self.color("ok"), "dim": dim, "": 0}
        for r in range(rows):
            y = top + 1 + r
            self.put(y, 0, "│", dim)
            if first + r < len(lines):
                stil, text = lines[first + r]
                self.put(y, 2, text, styles[stil])
            self.put(y, w - 2, "│", dim)
        # Unterer Rand mit Position
        info = ""
        if len(lines) > rows:
            last = min(len(lines), first + rows)
            info = f" {'▲' if first else ' '}{'▼' if last < len(lines) else ' '} Zeile {first + 1}–{last} von {len(lines)} "
        self.put(bottom, 0, "└" + "─" * (w - 3 - len(info) - 2) + info + "──┘", dim)

    # --- Verlauf ------------------------------------------------------------
    def shadow_lead(self):
        """Vorsprung zum Schatten in Sekunden, None = Referenz überholt, False = nicht verfügbar."""
        g = self.game
        if not g.has("schatten"):
            return False
        try:
            ref = reference()
        except (OSError, ValueError, KeyError):
            return False
        return ref.lead(g.total_time, g.progress())

    def _key_verlauf(self, key: int) -> None:
        if key in (ord("z"), ord("Z")):
            self.window = (self.window + 1) % len(WINDOWS)
            self.flash(f"Zeitraum: {WINDOWS[self.window][0]}")

    def _ref(self):
        """Referenz für den Schatten oder None."""
        if not self.game.has("schatten"):
            return None
        try:
            return reference()
        except (OSError, ValueError, KeyError):
            return None

    def draw_verlauf(self, y: int, bottom: int) -> None:
        w = self.width()
        dim = curses.A_DIM
        ref = self._ref()
        # Legende
        if self.formel_diagramm:
            x = self.put(y, 1, "Anteile der Formel", curses.A_BOLD)
            self.put(y, x, f" = Stellen je Teil in % des stärksten Teils, Mittel je Minute   Zeitraum: {WINDOWS[self.window][0]}", dim)
            x = 1
            for name in FORMEL_FARBEN:
                if name in self.game.wirkung_verlauf:
                    x = self.put(y + 1, x, f"⣿ {name}", self.color(FORMEL_FARBEN[name]) | curses.A_BOLD) + 3
        else:
            x = self.put(y, 1, "Fortschritt", curses.A_BOLD)
            x = self.put(y, x, f" = Stellen des Rekords + 50 × Stellen der verdienten UP   (logarithmisch)   Zeitraum: {WINDOWS[self.window][0]}", dim)
            x = self.put(y + 1, 1, "⣿ du", self.color("ok") | curses.A_BOLD)
            if ref:
                self.put(y + 1, x + 3, "⣿ Schatten (Referenz-Strategie)", dim)
        # Rechte Spalte mit Wendepunkten, wenn Platz ist
        side = 46 if ref and w >= 110 else 0
        width = w - side - 3
        self.draw_diagramm(y + 3, 0, width, bottom, self.window, self.formel_diagramm)
        if side:
            self.draw_turning_points(y + 3, width + 3, ref)

    def draw_seitendiagramm(self, x: int, width: int, bottom: int) -> None:
        """Kompaktes Diagramm rechts neben den anderen Ansichten; [f] wechselt auf die Anteile der Formel."""
        if self.formel_diagramm:
            x2 = self.put(TOP, x, "Anteile der Formel", curses.A_BOLD)
            self.put(TOP, x2 + 2, f"({WINDOWS[SIDE_WINDOW][0]}, [f])", curses.A_DIM)
            x2 = x
            for name in FORMEL_FARBEN:
                if name in self.game.wirkung_verlauf:
                    x2 = self.put(TOP + 1, x2, f"⣿ {name}", self.color(FORMEL_FARBEN[name]) | curses.A_BOLD) + 1
        else:
            x2 = self.put(TOP, x, "Fortschritt", curses.A_BOLD)
            x2 = self.put(TOP, x2 + 2, "⣿ du", self.color("ok") | curses.A_BOLD)
            if self._ref():
                x2 = self.put(TOP, x2 + 2, "⣿ Schatten", curses.A_DIM)
            self.put(TOP, x2 + 2, f"({WINDOWS[SIDE_WINDOW][0]}, [f])", curses.A_DIM)
        self.draw_diagramm(TOP + 2, x, width, bottom, SIDE_WINDOW, self.formel_diagramm)

    def draw_diagramm(self, top: int, x: int, width: int, bottom: int, window: int, formel: bool = False) -> None:
        """Fortschritt (oder Anteile der Formel) mit Achsen und Ereignis-Marken ab Spalte x, width breit, bis vor Zeile bottom."""
        g = self.game
        # ponytail: höchstens alle 5 s Spielzeit neu rechnen; eine Spalte ist ohnehin Minuten breit
        key = (top, x, width, bottom, window, formel, g.has("schatten"), int(g.total_time // 5), len(g.events))
        if self._diagramm_cache[0] != key:
            self._diagramm_cache = (key, self._diagramm_ops(top, x, width, bottom, window, formel))
        for args in self._diagramm_cache[1]:
            self.put(*args)

    def _diagramm_ops(self, top: int, x: int, width: int, bottom: int, window: int, formel: bool) -> list[tuple]:
        """Zeichenbefehle (y, x, Text, Attribut) für draw_diagramm."""
        g = self.game
        ops = []
        dim = curses.A_DIM
        now = g.total_time
        ref = None if formel else self._ref()

        # Zeitraum: bei "alles" etwas Platz rechts, damit der Schatten vorausläuft
        span = WINDOWS[window][1]
        if span:
            t0, t1 = max(0.0, now - span), max(now, span)
        else:
            t0, t1 = 0.0, max(600.0, now * (1.15 if ref else 1.0))
        if formel:
            # Anteile in %, lineare Achse; jeder Teil eine eigene Linie (nur fertige Minutenmittel)
            names = [n for n in FORMEL_FARBEN if n in g.wirkung_verlauf]
            series = [interpolate(g.wirkung_verlauf[n].points()) for n in names]
            attrs = [self.color(FORMEL_FARBEN[n]) | curses.A_BOLD for n in names]
            l0, l1 = 0.0, 103.0
            ticks = [(f"{v:>5} % ┤", v) for v in (0, 25, 50, 75, 100)]
        else:
            mine_pts = g.history.points() + [(now, g.progress())]
            series = []
            if ref:
                series.append(lambda t: ref.value_at(t) if t <= ref.duration else None)
            series.append(interpolate(mine_pts))
            visible = [v for t, v in mine_pts if t >= t0]
            if ref:
                visible += [ref.value_at(t0), ref.value_at(min(t1, ref.duration))]
            # Logarithmische y-Achse: frühe und späte Phase sind gleich gut lesbar
            v0 = min(visible) if span else 0.0
            v1 = max(visible)
            l0 = log_scale(v0)
            l1 = log_scale(v1) + 0.03 * (log_scale(v1) - l0) + 1e-9
            series = [log_series(f) for f in series]
            attrs = [dim] * (len(series) - 1) + [self.color("ok") | curses.A_BOLD]
            ticks = [(f"{v:>7.0f} ┤", log_scale(v)) for v in log_ticks(v0, v1)]

        left = x + 9
        cw = max(10, width - 9)
        ch = max(3, bottom - top - 3)
        rows = plot(series, cw, ch, t0, t1, l0, l1)
        for r, row in enumerate(rows):
            c = 0
            for owner, run in groupby(row, key=lambda cell: cell[1]):
                text = "".join(char for char, _ in run)
                if owner >= 0:
                    ops.append((top + r, left + c, text, attrs[owner]))
                c += len(text)
        # Achsen
        used = set()
        for label, pos in ticks:
            r = round((1 - (pos - l0) / (l1 - l0)) * (ch - 1))
            if 0 <= r < ch and not used & {r - 1, r, r + 1}:  # Beschriftungen nicht aneinanderkleben
                used.add(r)
                ops.append((top + r, x, label, dim))
        if not formel and not used & {0, 1}:  # oberen Rand mit dem Höchstwert beschriften
            ops.append((top, x, f"{v1:>7.0f} ┤", dim))
        ops.append((top + ch, left - 1, "└" + "─" * cw, dim))
        for frac, align in ((0.0, "<"), (0.5, "^"), (1.0, ">")):
            label = self._clock(t0 + (t1 - t0) * frac)
            pos = left + int((cw - 1) * frac)
            pos = {"<": pos, "^": pos - len(label) // 2, ">": pos - len(label) + 1}[align]
            ops.append((top + ch + 1, pos, label, dim))
        # Ereignis-Marken unter der Achse: deine kräftig, die des Schattens blass
        marks = [(g.events, curses.A_BOLD | self.color("ok"))]
        if ref:
            marks.insert(0, (ref.events, dim))
        for events, attr in marks:
            for key, t in events.items():
                if t0 <= t <= t1 and key in EVENT_MARK:
                    pos = left + int((cw - 1) * (t - t0) / (t1 - t0))
                    ops.append((top + ch + 2, pos, EVENT_MARK[key], attr))
        return ops

    def draw_turning_points(self, y: int, x: int, ref) -> None:
        g = self.game
        dim = curses.A_DIM
        lead = ref.lead(g.total_time, g.progress())
        attr = self.color("ok") if lead is None or lead >= 0 else self.color("warn")
        self.put(y, x, f"Schatten: {plain_lead(lead)}", attr | curses.A_BOLD)
        self.put(y + 2, x, f"{'Ereignis':<24}{'du':>7}{'Sch.':>7}{'±':>7}", dim)
        for i, (key, title) in enumerate(EVENTS):
            mine, theirs = g.events.get(key), ref.events.get(key)
            row = f"{EVENT_MARK[key]} {title:<22}{self._clock(mine):>7}{self._clock(theirs):>7}"
            if mine is not None and theirs is not None:
                diff = round((theirs - mine) / 60)
                row += f"{diff:>+6}'"
            self.put(y + 3 + i, x, row, 0 if mine is not None else dim)
        self.put(y + 4 + len(EVENTS), x, "± in Minuten, + = du warst schneller", dim)
        if g.partners:
            self.put(y + 1, x, "⚭ Verbund aktiv, der Schatten spielt allein", self.color("inf"))

    @staticmethod
    def _clock(t) -> str:
        """Spielzeit kurz als 'h:mm' (feste Breite durch Ausrichtung beim Aufrufer)."""
        if t is None:
            return "–"
        m = int(t // 60)
        return f"{m // 60}:{m % 60:02}"

    def cursor(self, y: int, selected: bool) -> int:
        return self.put(y, 1, "▶" if selected else " ", curses.A_BOLD) + 1

    def scroll(self, top: int, bottom: int, count: int) -> tuple[int, int]:
        """Sichtbarer Bereich (erster Index, Anzahl), damit die Auswahl sichtbar bleibt."""
        rows = max(1, bottom - top)
        sel = self.sel[self.view]
        first = max(0, min(sel - rows // 2, count - rows))
        return first, min(rows, count)

    def draw_ringe(self, y: int, bottom: int) -> None:
        g = self.game
        w = self.width()
        dim = curses.A_DIM
        mods = self.mods
        bar_w = max(6, min(20, w - 101))
        nw = NUM_WIDTH
        # Spaltenüberschrift mit denselben Breiten wie die Zeilen
        head = (
            f"   {'Ring':<10} {'Level':>9} {'Asc':>3} {'Runde':<{bar_w + 2}}"
            f" {'Runden/s':>{nw - 4}}{'':4} {'Mult':>{nw - 4}}{'':4} {'Zuwachs':>{nw - 4}}{'':4}"
            f" {'★':>3} {'nächst.':>7} {'Kosten':>{nw - 4}}"
        )
        self.put(y, 1, head, dim)
        y += 1
        werte = self._ring_werte(g.unlocked_rings(), mods)
        frei = [g.rings[i] for i in sorted(werte)]
        self._ringe_n = min(max(self._ringe_n, len(frei)), g.max_rings())   # Auswahl übersteht Prestige
        # Zeile für den nächsten gesperrten Ring (oder die Sperre durch eine Herausforderung)
        hinweis = ""
        n = len(frei)
        if n < g.max_rings():
            hinweis = f"   ? {g.rings[n].name}: gesperrt – {g.rings[n - 1].name} auf Level {UNLOCK_LEVEL} bringen"
        elif n < g.ringe_verfuegbar():
            hinweis = "   ✕ weitere Ringe sind in dieser Herausforderung gesperrt"
        elif g.urknalls and n < len(g.rings):
            ab = RING_DEFS[n][6]
            hinweis = f"   ? {g.rings[n].name}: erst ab {ab} Urknalls (×{plain(RING_DEFS[n][5])} Mult-Zuwachs)"
        # unterste Zeile: Kurve des ausgewählten Rings
        first, count = self.scroll(y, bottom - 1 - (1 if hinweis else 0), len(frei))
        zeilen = frei[first:first + count]
        if "kopfstand" in g.karten():   # Malus „Kopfstand“
            zeilen = zeilen[::-1]
        for r in zeilen:
            sel = r.index == self.sel["ringe"]
            col = self.color(r.color)
            x = self.cursor(y, sel)
            taste = (r.index + 1) % 10 if r.index < 10 else " "
            x = self.put(y, x, f"{taste} {r.name:<8}", col | curses.A_BOLD if sel else col)
            level, cap, asc, speed, mult, gain, sterne, naechst, voll, cost, afford = werte[r.index]
            x = self.put(y, x, f" {level:>4}/{cap:<4} {asc:>3} ")
            x = self.put(y, x, self.bar(r, g.ring_speed(r, mods), bar_w), col)
            x = self.put(y, x, f" {fmt(speed)} {fmt(mult)} {fmt(gain)}")
            x = self.put(y, x, f" {sterne:>3} {naechst:>7} ", self.color("warn") if sterne else dim)
            if voll:
                self.put(y, x, f"{'[a] ASCEND':<{nw}}", self.color("warn") | curses.A_BOLD)
            else:
                self.put(y, x, fmt(cost), self.color("ok") if afford else dim)
            y += 1
        if hinweis and y < bottom - 1:
            self.put(y, 2, hinweis, dim)
        if self.sel["ringe"] in werte:
            self.draw_kurve(bottom - 1, g.rings[self.sel["ringe"]], werte[self.sel["ringe"]])

    def draw_kurve(self, y: int, r, werte) -> None:
        """Form der Ring-Kurve mit der aktuellen Stelle und dem Tempo-Faktor gegenüber gleichmäßig.
        Grund-Ringe: Stelle aus Level / Obergrenze; Urknall-Ringe: aus der Zeit seit dem Urknall."""
        dim = curses.A_DIM
        level, cap = werte[0], werte[1]
        zeit = r.index >= GRUND_RINGE
        x_rel = zeit_x(self.game.urknall_time) if zeit else (level / cap if cap else 0.0)
        breite = 24
        sk = skizze(r.index, breite)
        pos = min(breite - 1, int(x_rel * breite))
        x = self.put(y, 3, f"Kurve {r.name:<8} {form_name(r.index):<13} ", dim)
        x = self.put(y, x, sk[:pos], dim)
        x = self.put(y, x, sk[pos], self.color(r.color) | curses.A_BOLD | curses.A_REVERSE)
        x = self.put(y, x, sk[pos + 1:], dim)
        if zeit:
            faktor = zeit_faktor(r.index, self.game.urknall_time)
            x = self.put(y, x + 2, f"Tempo ×{fmt(faktor)}", dim)
            self.put(y, x + 2, f"{fmt_time(min(self.game.urknall_time, URKNALL_DAUER))} von 1 h seit Urknall", dim)
        else:
            faktor = tempo_faktor(r.index, x_rel) / x_rel if x_rel > 0 else 1.0
            self.put(y, x + 2, f"Tempo ×{fmt(faktor)} gegenüber gleichmäßig", dim)

    def _ring_werte(self, frei, mods) -> dict:
        """Zahlen je Ring für die Ansicht. Kurz nach einem Zurücksetzen (Prestige fast jede Sekunde)
        der Stand davor, damit die Zeilen nicht flackern; das Spiel selbst ändert sich nicht."""
        g = self.game
        jetzt = time.monotonic()
        werte = {r.index: (r.level, r.cap, r.asc, g.ring_speed(r, mods), g.ring_mult(r), g.ring_gain(r, mods),
                           r.milestones, r.next_milestone, r.at_cap, r.cost, g.score >= r.cost) for r in frei}
        letzt, letzt_t = self._ring_letzt
        if g.run_time < self._ring_lauf and jetzt - letzt_t < 1.0:   # seit dem letzten Bild zurückgesetzt
            self._ring_halt = (letzt, jetzt)
        self._ring_lauf, self._ring_letzt = g.run_time, (werte, jetzt)
        halt, halt_t = self._ring_halt
        if g.run_time < RING_HALT and jetzt - halt_t < RING_HALT + 1:
            # je Ring der weitere Stand (Ascensions, dann Level); Ringe von vorher bleiben in der Liste
            for i, h in halt.items():
                if i not in werte or (h[2], h[0]) > (werte[i][2], werte[i][0]):
                    werte[i] = h
        return werte

    def draw_befoerderung(self, y: int, bottom: int) -> None:
        g = self.game
        bold = curses.A_BOLD
        dim = curses.A_DIM
        gain = g.promotion_xp_gain()
        basis = g.promotion_basis()
        if not g.promotion_allowed():
            self.put(y, 1, "Beförderungen sind in dieser Herausforderung gesperrt.", self.color("warn"))
        elif gain:
            self.put(y, 1, f"Basis: Prestige-Mult ×{fmt(basis)} →  +{fmt_int(gain)} Erfahrung   (setzt Ringe, Punkte und Prestige zurück)", self.color("ok"))
        else:
            self.put(y, 1, f"Basis: Prestige-Mult ×{fmt(basis)} →  Erfahrung erst ab ×{plain(PROMOTION_MIN)}", dim)
        y += 1
        bonus = g.promo_bonus_levels()
        if not g.promo_boni_aktiv():
            self.put(y, 1, "Die Boni wirken in dieser Herausforderung nicht (Faktoren ×1).", self.color("warn"))
            y += 1
        elif bonus:
            self.put(y, 1, f"Level und Faktoren enthalten +{bonus} geschenkte Level (Lehrer, Gedächtnislos).", dim)
            y += 1
        y += 1
        # Spalten: Überschrift mit denselben Breiten wie die Zeilen; Zahlen bündig zur Ziffer vor dem Exponenten
        self.put(y, 1, f"    {'Bonus':<15}{'Level':>6}{'nächstes':>9}{'Faktor':>11}{'':5}{'nächster':>10}{'':5}"
                       f"{'Erfahrung':>10}{'':5}{'fehlt':>8}{'':5}  nach Beförderung", dim)
        y += 1
        levels = g.promo_levels()
        effects = g.promo_effects()
        for i, (key, name, desc) in enumerate(PROMOTIONS):
            if y + 1 >= bottom:
                break
            sel = i == self.sel["befoerderung"]
            lv, lv_after = g.promotion_preview(key)
            nxt = g.promo_effects({**levels, key: lv + 1})[key]
            fehlt = promotion_xp_for(lv + 1) - g.promo_xp[key]
            x = self.cursor(y, sel)
            x = self.put(y, x, f"{i + 1} {name:<15}", bold if sel else 0)
            x = self.put(y, x, f" {lv + bonus:>5} {lv + bonus + 1:>8}")
            x = self.put(y, x, f"   ×{fmt(effects[key])}", bold)
            x = self.put(y, x, f"  ×{fmt(nxt)}")
            x = self.put(y, x, f"   {fmt_int(g.promo_xp[key])} {fmt_int(fehlt)}", dim)
            if gain:
                after = g.promo_effects({**levels, key: lv_after})[key]
                attr = self.color("ok") | bold if lv_after > lv else dim
                self.put(y, x, f"  → {lv_after + bonus:>4} ×{fmt(after)}", attr)
            self.put(y + 1, 7, desc, dim)
            y += 2

    def draw_upgrades(self, y: int, bottom: int) -> None:
        g = self.game
        dim = curses.A_DIM
        x = self.put(y, 1, f"Unendlichkeits-Punkte: {fmt(g.up)} UP    pro Unendlichkeit: +{fmt(g.up_gain())} UP", curses.A_BOLD)
        if g.grenz_zeit > 0:
            self.put(y, x, f"   (Warten an der Grenze: +{(g.grenz_faktor() - 1) * 100:.0f} %)", dim)
        y += 2
        first, n = self.scroll(y, bottom, self.view_size())
        for i in range(first, first + n):
            sel = i == self.sel["upgrades"]
            if i >= len(UPGRADES):
                self.draw_rebuy(y, REBUYS[i - len(UPGRADES)], sel)
                y += 1
                continue
            u = UPGRADES[i]
            x = self.cursor(y, sel)
            if u.key in g.upgrades:
                x = self.put(y, x, f"✔ {u.name:<20} {'gekauft':<{NUM_WIDTH + 3}}  ", self.color("ok"))
            elif all(r in g.upgrades for r in u.requires):
                attr = self.color("ok") | curses.A_BOLD if g.up >= u.cost else 0
                x = self.put(y, x, f"  {u.name:<20} {fmt(u.cost)} UP  ", attr)
            else:
                needs = ", ".join(UPGRADE_BY_KEY[r].name for r in u.requires if r not in g.upgrades)
                x = self.put(y, x, f"· {u.name:<20} {fmt(u.cost)} UP  ", dim)
                self.put(y, x, f"(braucht {needs})", dim)
                y += 1
                continue
            self.put(y, x, u.desc, dim)
            y += 1

    def draw_rebuy(self, y: int, rb, sel: bool) -> None:
        g = self.game
        n = g.rebuy[rb.key]
        cost = g.rebuy_cost(rb.key)
        x = self.cursor(y, sel)
        attr = self.color("ok") | curses.A_BOLD if g.up >= cost else 0
        x = self.put(y, x, f"↻ {rb.name:<14} Stufe {n:>4} {fmt(cost)} UP  ", attr)
        self.put(y, x, rb.desc, curses.A_DIM)

    def draw_generatoren(self, y: int, bottom: int) -> None:
        g = self.game
        dim = curses.A_DIM
        self.put(y, 1, f"Energie: {fmt(g.energy)} (+{fmt(g.energy_per_second())}/s)", curses.A_BOLD)
        self.put(y + 1, 1, f"→ Mult-Zuwachs aller Ringe ×{fmt(g.energy_effect())}    UP: {fmt(g.up)}", self.color("ok"))
        self.put(y + 2, 1, "Generator 1 erzeugt Energie, jeder weitere Generator erzeugt den vorherigen. Jeder Kauf verdoppelt die Leistung.", dim)
        y += 4
        for i, gen in enumerate(g.gens):
            sel = i == self.sel["generatoren"]
            if i == 0:
                prod = f"{fmt(g.energy_per_second())} {'Energie':<11}/s"
            else:
                prod = f"{fmt(gen.amount * gen.mult)} {g.gens[i - 1].name:<11}/s"
            x = self.cursor(y, sel)
            x = self.put(y, x, f"{i + 1} {gen.name:<12}", curses.A_BOLD if sel else 0)
            x = self.put(y, x, f" Anzahl {fmt(gen.amount)} gekauft {gen.bought:>4} ×{fmt(gen.mult)} {prod}  ")
            self.put(y, x, f"Kosten {fmt(gen.cost)} UP", self.color("ok") if g.up >= gen.cost else dim)
            y += 1

    def draw_herausforderungen(self, y: int, bottom: int) -> None:
        g = self.game
        dim = curses.A_DIM
        done = len(g.challenges_done)
        self.put(y, 1, f"Ziel: {plain(INF_LIMIT)} Punkte unter Erschwernis.  Jede geschaffte Herausforderung: +1 UP pro Unendlichkeit ({done}/{len(CHALLENGES)})", curses.A_BOLD)
        y += 2
        for i, c in enumerate(CHALLENGES):
            sel = i == self.sel["herausforderungen"]
            if g.challenge == c.key:
                status, attr = "⚑ läuft", self.color("warn") | curses.A_BOLD
            elif c.key in g.challenges_done:
                status, attr = "✔ geschafft", self.color("ok")
            else:
                status, attr = "offen", 0
            x = self.cursor(y, sel)
            x = self.put(y, x, f"{i + 1} {c.name:<18}", curses.A_BOLD if sel else 0)
            self.put(y, x, f"{status:<12}", attr)
            self.put(y + 1, 5, f"Erschwernis: {c.handicap}", dim)
            self.put(y + 2, 5, f"Belohnung:   {c.reward}", dim)
            y += 3

    def draw_automatik(self, y: int, bottom: int) -> None:
        g = self.game
        dim = curses.A_DIM
        self.put(y, 1, "Automatik läuft auch offline mit.", dim)
        y += 2
        for i, (name, title, upgrade) in enumerate(AUTOMATIONS):
            sel = i == self.sel["automatik"]
            x = self.cursor(y, sel)
            x = self.put(y, x, f"{i + 1} {title:<20}", curses.A_BOLD if sel else 0)
            if not g.has(upgrade):
                self.put(y, x, self.kauf_hinweis(upgrade), dim)
                y += 1
                continue
            on = bool(g.auto.get(name))
            x = self.put(y, x, "[AN] " if on else "[AUS]", self.color("ok") | curses.A_BOLD if on else dim)
            if name == "prestige":
                self.put(y, x + 2, f"wenn neuer Prestige-Mult ≥ ×{fmt(g.auto['prestige_factor'])} × aktueller   [+/-]")
            elif name == "promote":
                self.put(y, x + 2, f"wenn der schwächste Bonus mind. +{g.auto['promote_levels']:>3} Level gewinnt   [+/-]")
            elif name == "infinity":
                if g.broken():
                    status = self._schwelle("infinity", g.infinities, g.up_gain(),
                                            g.up * D(repr(g.auto["infinity_factor"])), g.can_infinity(), "UP")
                    self.put(y, x + 2, f"wenn UP-Gewinn ≥ ×{fmt(g.auto['infinity_factor'])} × aktuelle UP   [+/-]",
                             status[1] if status[2] else 0)
                    y += 1
                    self.put(y, x + 2, status[0], status[1])
                else:
                    self.put(y, x + 2, "sobald die Grenze erreicht ist (Schwelle erst nach dem Grenzbruch)", dim)
            elif name == "upgrade":
                self.put(y, x + 2, "kauft Upgrades (Liste von oben) und wiederholbare (günstigstes zuerst)", dim)
            elif name == "gens":
                self.put(y, x + 2, "kauft Generatoren mit den übrigen UP (günstigster zuerst)", dim)
            elif name == "schmiede":
                self.put(y, x + 2, "baut Schmieden (nach allen Funken-Knoten), kauft mit Asche das Günstigste", dim)
            elif name == "urknall":
                status = self._schwelle("urknall", g.urknalls, g.funken_gain(), g.urknall_need(), g.can_urknall(), "Funken")
                self.put(y, x + 2, f"wenn Funken-Gewinn ≥ ×{fmt(g.auto['urknall_factor'])} × Gewinn des letzten Urknalls   [+/-]",
                         status[1] if status[2] else 0)
                y += 1
                self.put(y, x + 2, status[0], status[1])
            y += 1
        if bottom - y >= 8:
            self.draw_auto_kurven(y + 1, bottom)

    def draw_auto_kurven(self, top: int, bottom: int) -> None:
        """Füllstand der zurücksetzenden Automatiken über die letzten Minuten (100 % = löst aus)."""
        verlauf = self.game.auto_verlauf
        if not verlauf:
            self.put(top, 1, "Wer zündet zuerst? Das Diagramm misst ab jetzt einmal pro Sekunde …", curses.A_DIM)
            return
        arten = [a for a in AUTO_KURVEN if a in verlauf[-1][1]]
        if not arten:
            return
        width = self.width()
        key = (top, bottom, width, verlauf[-1][0], tuple(arten))
        if self._auto_cache[0] != key:   # neue Messung nur einmal pro Sekunde
            self._auto_cache = (key, self._auto_kurven_ops(top, bottom, width, arten))
        for args in self._auto_cache[1]:
            self.put(*args)

    def _auto_kurven_ops(self, top: int, bottom: int, width: int, arten: list[str]) -> list[tuple]:
        dim, bold = curses.A_DIM, curses.A_BOLD
        verlauf = self.game.auto_verlauf
        ops = [(top, 1, "Wer zündet zuerst? 100 % = löst aus (Nähe zur Schwelle in Stellen; "
                        "gleichzeitig: Urknall vor ∞ vor Bef. vor Prestige)", dim)]
        x = 1
        for a in arten:
            nr, name, farbe, marke = AUTO_KURVEN[a]
            text = f"⣿ {nr} {name} ({marke})"
            ops.append((top + 1, x, text, self.color(farbe) | bold))
            x += len(text) + 3
        t1 = verlauf[-1][0]
        t0 = t1 - AUTO_FENSTER
        left, cw, ch = 10, max(10, width - 12), bottom - top - 5
        series = [interpolate([(t, min(1.0, max(0.0, s.get(a, 0.0)))) for t, s, _ in verlauf]) for a in arten]
        for r, row in enumerate(plot(series, cw, ch, t0, t1, 0.0, 1.03)):
            c = 0
            for owner, run in groupby(row, key=lambda cell: cell[1]):
                text = "".join(char for char, _ in run)
                if owner >= 0:
                    ops.append((top + 2 + r, left + c, text, self.color(AUTO_KURVEN[arten[owner]][2]) | bold))
                c += len(text)
        for v in (0, 50, 100):
            ops.append((top + 2 + round((1 - v / 103) * (ch - 1)), 1, f"{v:>5} % ┤", dim))
        ops.append((top + 2 + ch, left - 1, "└" + "─" * cw, dim))
        for t, _, gezuendet in verlauf:
            if gezuendet in AUTO_KURVEN and t >= t0:
                _, _, farbe, marke = AUTO_KURVEN[gezuendet]
                ops.append((top + 3 + ch, left + int((cw - 1) * (t - t0) / AUTO_FENSTER), marke, self.color(farbe) | bold))
        ops.append((top + 4 + ch, left, f"vor {AUTO_FENSTER // 60} min", dim))
        ops.append((top + 4 + ch, left + cw - 5, "jetzt", dim))
        return ops

    def _schwelle(self, art: str, runde: int, gain, need, moeglich: bool, einheit: str) -> tuple[str, int, bool]:
        """Stand einer Automatik-Schwelle: (Text, Farbe, kaum erreichbar).

        Kaum erreichbar heißt: nötig ist mehr als das Zehnfache des besten Gewinns
        aus laufendem und vorigem Durchlauf. Geurteilt wird erst nach einem ganzen
        Durchlauf oder 60 s Beobachtung (gemerkt nur für die Anzeige).
        """
        jetzt = time.monotonic()
        m = self.beste_gewinne.get(art)
        if m is None:
            m = self.beste_gewinne[art] = {"runde": runde, "jetzt": gain, "vorher": None, "seit": jetzt}
        elif m["runde"] != runde:
            m.update(runde=runde, vorher=m["jetzt"], jetzt=gain)
        m["jetzt"] = max(m["jetzt"], gain)
        warn = self.color("warn")
        if not moeglich:
            text = "Punkte noch unter der Grenze" if art == "infinity" else f"erst ab {plain(URKNALL_MIN)} Punkten"
            return text, curses.A_DIM, False
        if gain >= need:
            return f"bereit: +{fmt(gain)} {einheit}", self.color("ok") | curses.A_BOLD, False
        beste = max(m["jetzt"], m["vorher"] or ZERO)
        geurteilt = m["vorher"] is not None or jetzt - m["seit"] >= 60
        if geurteilt and need > beste * 10:
            return (f"kaum erreichbar: nötig {fmt(need)} {einheit}, bisher max. +{fmt(beste)} – [-] senken",
                    warn | curses.A_BOLD, True)
        return f"wartet: jetzt +{fmt(gain)} von nötigen {fmt(need)} {einheit}", warn, False

    def draw_urknall(self, y: int, bottom: int) -> None:
        g = self.game
        bold, dim = curses.A_BOLD, curses.A_DIM
        if g.can_urknall():
            self.put(y, 1, f"[k] Urknall jetzt → +{fmt(g.funken_gain())} Funken", self.color("warn") | bold)
        else:
            self.put(y, 1, f"Urknall ab {plain(URKNALL_MIN)} Punkten nach dem Grenzbruch", dim)
        self.put(y + 1, 1, f"Urknalls: {g.urknalls:>4}   Funken: {fmt(g.funken)}   insgesamt: {fmt(g.funken_total)}", dim)
        # Alle Zeilen der Ansicht; ausgewählt werden nur Knoten und Herausforderungen
        rows: list[tuple[str, object]] = [("head", "Meilensteine (nach Anzahl Urknalls)")]
        rows += [("ms", m) for m in MILESTONES]
        rows += [("head", "Funken-Baum")]
        rows += [("node", n) for n in NODES]
        hint = "starten bis zur ersten Unendlichkeit nach einem Urknall"
        rows += [("head", f"Urknall-Herausforderungen (bis {plain(URKNALL_MIN)}, {hint})")]
        rows += [("uch", c) for c in U_CHALLENGES]
        selectable = [i for i, (kind, _) in enumerate(rows) if kind in ("node", "uch")]
        sel_row = selectable[self.sel["urknall"]]
        top = y + 3
        height = max(1, bottom - top)
        first = max(0, min(sel_row - height // 2, len(rows) - height))
        for i, (kind, item) in enumerate(rows[first:first + height], start=first):
            yy = top + i - first
            if kind == "head":
                self.put(yy, 1, item, bold)
            elif kind == "ms":
                done = g.urknalls >= item.urknalls
                self.put(yy, 3, f"{'✔' if done else ' '} {item.urknalls:>3}  {item.text}", self.color("ok") if done else dim)
            elif kind == "node":
                sel = i == sel_row
                x = self.cursor(yy, sel)
                owned = item.key in g.nodes
                ready = all(r in g.nodes for r in item.requires)
                mark = "✔" if owned else ("·" if ready else "✕")
                attr = self.color("ok") if owned else (bold if sel else (0 if ready else dim))
                cost = "gekauft" if owned else f"{plain(item.cost):>3} Funken"
                x = self.put(yy, x, f"{mark} {item.name:<16} {cost:<11}  {item.desc}", attr)
                if not owned and not ready:
                    self.put(yy, x + 2, "braucht " + ", ".join(NODE_BY_KEY[r].name for r in item.requires), dim)
            else:
                sel = i == sel_row
                x = self.cursor(yy, sel)
                done = g.u_done(item.key)
                running = g.u_challenge == item.key
                mark = "▶" if running else ("✔" if done else " ")
                attr = self.color("warn") | bold if running else (self.color("ok") if done else (bold if sel else 0))
                self.put(yy, x, f"{mark} {item.name:<16} {item.handicap:<31} Belohnung: {item.reward}", attr)

    # Schmiede
    def _key_schmiede(self, key: int) -> None:
        g = self.game
        if not self._enter(key):
            return
        i = self.sel["schmiede"]
        n = g.ringe_verfuegbar()
        if i == 0:
            ok, text = g.baue_schmiede(), f"Schmiede {g.schmieden} gebaut"
            fehlt = f"Nicht genug Funken ({plain(g.schmiede_kosten())} nötig)"
        elif i <= n:
            r = g.rings[i - 1]
            ok, text = g.veredeln(i - 1), f"{r.name} veredelt: Stufe {g.veredelung[i - 1]}"
            fehlt = f"Nicht genug Asche ({plain(g.veredel_kosten(i - 1))} nötig)"
        else:
            s = SCHMIEDE_STUFEN[i - 1 - n]
            fehlt = f"Nicht genug Asche ({plain(g.stufe_kosten(s.key))} nötig)"
            ok = g.kaufe_stufe(s.key)
            text = f"{s.name}: Stufe {g.stufen.get(s.key, 0)}" + ("" if g.has(s.key) else " (wirkt mit dem Upgrade)")
        self.flash(text if ok else fehlt)

    def draw_schmiede(self, y: int, bottom: int) -> None:
        g = self.game
        bold, dim = curses.A_BOLD, curses.A_DIM
        self.put(y, 1, f"Asche: {fmt(g.asche)}   +{fmt(g.asche_rate())}/s   Schmieden: {g.schmieden:>3}   "
                       f"Funken: {fmt(g.funken)}   Rekord im Durchlauf: {fmt(g.urknall_rekord)}", bold)
        self.put(y + 1, 1, f"Asche/s = Schmieden × {plain(D(repr(ur.ASCHE_RATE)))} × (Stellen des Rekords / 1000)^"
                           f"{plain(D(repr(ur.ASCHE_POWER)))}   Veredeln: Ring-Mult hoch (1 + {plain(D(repr(VEREDEL_STUFE)))} × Stufe)", dim)
        y += 3
        n = g.ringe_verfuegbar()
        sel_row = self.sel["schmiede"]
        rows = [("schmiede", None)] + [("ring", i) for i in range(n)] + [("stufe", s) for s in SCHMIEDE_STUFEN]
        first, count = self.scroll(y, bottom, len(rows))
        for i in range(first, first + count):
            art, item = rows[i]
            sel = i == sel_row
            x = self.cursor(y, sel)
            if art == "schmiede":
                kann = g.funken >= g.schmiede_kosten()
                x = self.put(y, x, f"{'Schmiede bauen':<20} Kosten {fmt(g.schmiede_kosten())} Funken", bold if sel else 0)
                self.put(y, x + 3, "bleibt über den Urknall" if kann else "zu wenig Funken", self.color("ok") if kann else dim)
            elif art == "ring":
                r = g.rings[item]
                v = g.veredelung[item]
                kann = g.asche >= g.veredel_kosten(item)
                x = self.put(y, x, f"{r.name + ' veredeln':<20} Stufe {v:>3}  ", bold if sel else 0)
                hoch = [f"{1 + VEREDEL_STUFE * k:5.2f}".replace(".", ",") for k in (v, v + 1)]
                x = self.put(y, x, f"Mult^{hoch[0]} → ^{hoch[1]}  ", self.color(r.color) | bold)
                self.put(y, x, f"Kosten {fmt(g.veredel_kosten(item))} Asche", 0 if kann else dim)
            else:
                n_st = g.stufen.get(item.key, 0)
                kann = g.asche >= g.stufe_kosten(item.key)
                x = self.put(y, x, f"{item.name:<20} Stufe {n_st:>3}  ", bold if sel else 0)
                x = self.put(y, x, f"{item.desc:<52} ", (self.color("ok") if g.has(item.key) else dim) if n_st else 0)
                self.put(y, x, f"Kosten {fmt(g.stufe_kosten(item.key))} Asche", 0 if kann else dim)
            y += 1

    def draw_sterne(self, y: int, bottom: int) -> None:
        g = self.game
        bold, dim = curses.A_BOLD, curses.A_DIM
        jetzt, naechste = self.color("warn") | bold, self.color("ok") | bold
        self.put(y, 1, f"Plätze: {len(g.stars)}/{g.slots()}", bold)
        plan = None
        if g.stars_editable():
            self.put(y, 16, "änderbar bis zur ersten Unendlichkeit nach dem Urknall", self.color("ok"))
        else:
            plan = g.stars if g.stars_next is None else g.stars_next
            x = self.put(y, 16, "festgelegt bis zum nächsten Urknall · [Enter] merkt für die nächste Runde vor ", dim)
            self.put(y, x, f"({len(plan)}/{g.slots_naechste()})", naechste)
            x = self.put(y + 1, 16, "[✦]", jetzt)
            x = self.put(y + 1, x + 1, "gilt jetzt", dim)
            x = self.put(y + 1, x + 3, "→✦", naechste)
            self.put(y + 1, x + 1, "gilt ab der nächsten Runde" + ("" if g.stars_next is not None else " (wie jetzt)"), dim)
        y += 3 if plan is not None else 2
        for i, st in enumerate(STARS):
            if y >= bottom:
                break
            sel = i == self.sel["sterne"]
            x = self.cursor(y, sel)
            on = st.key in g.stars
            x = self.put(y, x, f"{i + 1} ", bold if sel else 0)
            x = self.put(y, x, "[✦]" if on else "[ ]", jetzt if on else dim)
            if plan is not None:
                x = self.put(y, x + 1, "→✦" if st.key in plan else "→ ·", naechste if st.key in plan else dim)
            self.put(y, x + 1, f"{st.name:<10} {st.desc}", bold if sel or on else 0)
            y += 1

    # --- Verbund ------------------------------------------------------------
    def _key_verbund(self, key: int) -> None:
        if key in (ord("a"), ord("A")) and self.pool:
            self.pool.publish(entry_for(self.game))
            self.pool.sync_now()
            self.flash("Abgleich gestartet")

    def draw_verbund(self, y: int, bottom: int) -> None:
        from .game import VB_MAX_N, VB_SOG_MAX
        g, pool = self.game, self.pool
        bold, dim = curses.A_BOLD, curses.A_DIM
        self.put(y, 1, f"Ordner: {pool.root}", dim)
        self.put(y + 1, 1, f"Dieser Rechner: {g.pool_name} ({g.pool_id})", dim)
        if pool.busy:
            state, attr = "Abgleich läuft …", dim
        elif pool.last_ok is None:
            state, attr = "noch kein erfolgreicher Abgleich", self.color("warn")
        else:
            state, attr = f"letzter Abgleich vor {fmt_time(time.time() - pool.last_ok).strip()}", self.color("ok")
        x = self.put(y + 2, 1, state, attr)
        if pool.last_error:
            self.put(y + 2, x + 3, f"Fehler: {pool.last_error}", self.color("warn"))

        n = len(g.partners)
        self.put(y + 4, 1, "Boni", bold)
        self.put(y + 5, 3, f"Partner-Bonus  Runden/s ×{fmt(g.vb_speed)}   {n} aktive Partner (zählen bis {VB_MAX_N})")
        lag = g.verbund_lag()
        self.put(y + 6, 3, f"Sog            Ertrag   ×{fmt(g.vb_gain)}   UP ×{fmt(g.vb_up)}"
                           f"   Rückstand zum Besten {fmt(lag)} (voll ab {VB_SOG_MAX:.0f})")

        self.put(y + 8, 1, f"  {'Name':<17}{'Fortschritt':>12}  {'Urknalls':>12}  {'zuletzt':>12}", bold)
        rows = [(g.pool_name + " (du)", g.progress(), g.urknalls, None)]
        rows += [(p["name"], p["fortschritt"], p["urknalls"], p["zeit"])
                 for p in sorted(g.partners, key=lambda p: -p["fortschritt"])]
        now = time.time()
        yy = y + 9
        for name, prog, urk, zeit in rows:
            if yy >= bottom:
                break
            ago = "jetzt" if zeit is None else fmt_time(max(0.0, now - zeit))
            self.put(yy, 1, f"  {name:<17}{fmt(prog)}  {fmt_int(urk)}  {ago:>12}", bold if zeit is None else 0)
            yy += 1
        if not g.partners and yy < bottom:
            self.put(yy + 1, 3, f"Noch keine aktiven Partner (Eintrag nicht älter als {ACTIVE_SECONDS // 3600} h).", dim)

    # --- Roguelike ----------------------------------------------------------------
    def _normal_path(self) -> str:
        p = self.save_path
        return p[: -len("-roguelike.json")] + ".json" if p.endswith("-roguelike.json") else p

    def wechsle(self, game: Game, path: str, text: str) -> None:
        """Anderen Spielstand übernehmen (der bisherige ist schon gespeichert)."""
        self.game, self.save_path = game, path
        self.pool_version = -1   # Partner beim nächsten Bild neu übernehmen
        self._diagramm_cache, self._formel_cache, self._hilfe_cache = ((), []), (-1, []), ((), [])
        self.beste_gewinne = {}
        self.sel = {k: 0 for k, _, _ in VIEWS}
        self.view = "roguelike"
        self.flash(text, 6)

    def _wechsel(self) -> None:
        """Zwischen normalem Spiel und Roguelike-Lauf wechseln."""
        self.save()
        normal = self._normal_path()
        if self.game.rogue:
            ziel, name = normal, "normales Spiel"
        else:
            ziel, name = rogue_save_path(normal), "Roguelike-Lauf"
        try:
            if os.path.exists(ziel):
                game, text = oeffne(ziel, verbund=self.pool is not None and ziel == normal)
            elif self.game.rogue:
                game, text = Game(), ""
            else:
                game, text = Game.neuer_rogue(), "Neuer Roguelike-Lauf – die erste Hand liegt gleich offen."
        except (OSError, ValueError, KeyError) as e:
            self.flash(f"Spielstand konnte nicht geladen werden: {e}", 8)
            return
        self.wechsle(game, ziel, text or f"Weiter mit: {name}")

    def _key_roguelike(self, key: int) -> None:
        g = self.game
        r = g.rogue
        if key in (ord("w"), ord("W")) or (r is None and self._enter(key)):
            self._wechsel()
            return
        if r is None:
            return
        i = (key - ord("1")) % 10 if ord("0") <= key <= ord("9") else None   # Karten, nicht Optionen
        if i is not None and r.hand:
            name = KARTE[r.hand[i]].name if i < len(r.hand) else ""
            if g.rogue_waehle(i):
                self.flash(f"Genommen: {name}" + (" – noch eine wählen" if r.hand else ""))
        elif key in (ord("v"), ord("V")):
            if g.rogue_verwerfen():
                self.flash("Malus-Hand verworfen")
            else:
                self.flash("Verwerfen geht nur mit „Zweite Chance“ und offener Malus-Hand")
        elif key in (ord("n"), ord("N")):
            if self._confirmed("neuer_lauf", "Neuen Roguelike-Lauf beginnen? Der jetzige ist dann weg. Nochmal [n]."):
                self.wechsle(Game.neuer_rogue(g), self.save_path, "Neuer Roguelike-Lauf!")
                self.save()
        elif key in (ord("+"), ord("-")):
            step = 1 if key == ord("+") else -1
            sel = self.sel["roguelike"]
            if sel == 0:
                keys = [k for k, _ in ZIELE]
                r.ziel = keys[(keys.index(r.ziel) + step) % len(keys)]
            elif sel == 1:
                idx = INTERVALLE.index(r.intervall) if r.intervall in INTERVALLE else 0
                r.intervall = INTERVALLE[max(0, min(len(INTERVALLE) - 1, idx + step))]
            else:
                r.auto_wahl = not r.auto_wahl

    def _karten_farbe(self, key: str) -> int:
        k = KARTE[key]
        if k.art == MALUS:
            return self.color("red") | (curses.A_BOLD if k.stufe >= 2 else 0)
        if k.art != BONUS:
            return self.color("orange") | curses.A_BOLD
        return [0, self.color("cyan"), self.color("purple") | curses.A_BOLD,
                self.color("nova") | curses.A_BOLD][k.stufe]

    @staticmethod
    def _dauer(key: str) -> str:
        m = KARTE[key].minuten
        return "dauerhaft" if m is None else "sofort" if m == 0 else f"{m:g} min"

    def draw_roguelike(self, y: int, bottom: int) -> None:
        g = self.game
        r = g.rogue
        dim, bold = curses.A_DIM, curses.A_BOLD
        if r is None:
            lines = [
                ("Roguelike-Lauf", bold),
                ("Ein eigener Spielstand, der bei null beginnt; dein normales Spiel bleibt, wie es ist, und läuft offline weiter.", 0),
                ("Von Zeit zu Zeit liegen 4 Karten offen – mal Boni, mal Mali –, du nimmst eine. Manche sind völlig übertrieben.", 0),
                ("Jeder genommene Malus bringt Glück: Die nächste Bonus-Hand hat dann eher seltene Karten.", 0),
                ("Ziel (einstellbar): erste Unendlichkeit, Grenzbruch oder erster Urknall – so schnell wie möglich.", 0),
                ("", 0),
                ("[w] oder [Enter]: zum Roguelike-Lauf (ein neuer beginnt, falls es noch keinen gibt)", self.color("ok") | bold),
            ]
            for i, (text, attr) in enumerate(lines):
                self.put(y + i, 2, text, attr)
            return
        # Hand
        if r.hand:
            if r.hand_art == MALUS:
                rest = max(0, int(MALUS_FRIST - (g.total_time - r.hand_seit)))
                kopf = f"Malus-Hand: wähle das kleinste Übel [1-{len(r.hand)}] – sonst zieht der Zufall in {rest:>2} s"
                if r.zweite_chance:
                    kopf += f"   [v] verwerfen ({r.zweite_chance}×)"
                self.put(y, 1, kopf, self.color("red") | bold)
            else:
                mehr = "2 Karten" if r.hand_waehlen > 1 else "eine Karte"
                self.put(y, 1, f"Bonus-Hand: nimm {mehr} [1-{len(r.hand)}]", self.color("ok") | bold)
            breite = min(29, (self.width() - 2) // len(r.hand))
            for i, key in enumerate(r.hand):
                k = KARTE[key]
                x = 1 + i * breite
                self.put(y + 1, x, f"[{i + 1}] {k.name}"[: breite - 1], self._karten_farbe(key))
                stufe = "Pakt" if k.art not in (BONUS, MALUS) else STUFEN[k.art][k.stufe]
                self.put(y + 2, x, f"    {stufe} · {self._dauer(key)}"[: breite - 1], dim)
                for j, zeile in enumerate(textwrap.wrap(k.text, breite - 5)[:2]):
                    self.put(y + 3 + j, x + 4, zeile)
        else:
            self.put(y, 1, f"Keine Karten offen – nächste Ziehung {g.rogue_naechste()}", dim)
        y += 6
        # Aktive Karten mit Restzeit (feste Spalten)
        self.put(y, 1, f"Aktiv ({len(r.aktiv)}):", bold)
        spalte, x0 = 29, 14
        pro_zeile = max(1, (self.width() - x0) // spalte)
        for i, a in enumerate(r.aktiv[: pro_zeile * 2]):
            x = x0 + (i % pro_zeile) * spalte
            yy = y + i // pro_zeile
            name = KARTE[a.key].name + (" ×2" if a.stapel > 1 else "")
            rest = fmt_time(max(0.0, a.bis - g.total_time)) if a.bis is not None else f"{'dauerhaft':>{NUM_WIDTH}}"
            self.put(yy, x, f"{name[:15]:<15} {rest}", self._karten_farbe(a.key))
        if len(r.aktiv) > pro_zeile * 2:
            self.put(y + 2, x0, f"… und {len(r.aktiv) - pro_zeile * 2} weitere", dim)
        y += 3
        # Optionen und Stand
        ziel_name = dict(ZIELE)[r.ziel]
        optionen = [
            f"Ziel: {ziel_name}",
            f"Ziehung alle {r.intervall:>2} Unendlichkeiten (mind. 5 min Abstand)",
            f"Auto-Wahl für Bonus-Hände: {'AN ' if r.auto_wahl else 'AUS'}",
        ]
        for i, text in enumerate(optionen):
            if y + i >= bottom:
                break
            x = self.cursor(y + i, i == self.sel["roguelike"])
            self.put(y + i, x, f"{text:<58}[+/-]", 0 if i == self.sel["roguelike"] else dim)
        # Stand und Bestenliste rechts daneben
        x = 72
        if r.geschafft is not None:
            stand = f"Ziel geschafft nach {plain_time(r.geschafft)}"
        else:
            stand = f"Lauf seit {plain_time(g.total_time)}"
        self.put(y, x, stand, self.color("ok") | bold if r.geschafft is not None else 0)
        self.put(y + 1, x, f"Glück {r.glueck:>2}   Karten genommen {len(r.genommen):>3}", dim)
        beste = [e for e in r.bestenliste if e["ziel"] == r.ziel][:1]
        if beste:
            self.put(y + 2, x, f"Bestzeit: {plain_time(beste[0]['zeit'])} ({beste[0]['karten']} Karten)", dim)

    def bar(self, r, speed: float, width: int) -> str:
        return balken(r.progress, speed, width, self.fps, time.monotonic(), r.index,
                      r.runden, fuell_dauer(self.game.ascensions))

def run(game: Game, save_path: str, fps: float, message: str = "", pool: Pool | None = None) -> None:
    apps = []

    def _main(stdscr):
        apps.append(App(stdscr, game, save_path, fps, message, pool))
        apps[0].run()

    if pool:
        pool.start()
    try:
        curses.wrapper(_main)
    except KeyboardInterrupt:
        if apps:
            apps[0].save()
        else:
            game.save(save_path)
    finally:
        if pool:
            print("Verbund: letzter Abgleich …", flush=True)
            last = apps[0].game if apps else game
            if last.rogue is None:   # der Roguelike-Lauf zählt nicht im Verbund
                pool.publish(entry_for(last))
            pool.stop()
