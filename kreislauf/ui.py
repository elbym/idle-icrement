"""Terminal-Oberfläche mit curses.

Sparsam mit der CPU: Das Programm blockiert in ``getch()`` mit Zeitlimit
(standardmäßig 4 Aktualisierungen pro Sekunde). Dazwischen schläft der
Prozess. curses überträgt beim Neuzeichnen nur geänderte Zeichen.
"""

from __future__ import annotations

import curses
import time

from .game import PRESTIGE_MIN, UNLOCK_LEVEL, Game
from .numbers import fmt, fmt_time, log10

AUTOSAVE_SECONDS = 30
CONFIRM_SECONDS = 3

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
}

HELP = (
    "[1-0] Ring kaufen  [↑↓] wählen  [Enter] kaufen  [m] max  [b] alles kaufen",
    "[a] Ascension  [A] alle Ascensions  [p] Prestige  [s] speichern  [q] beenden",
)


class App:
    def __init__(self, stdscr, game: Game, save_path: str, fps: float, message: str = ""):
        self.scr = stdscr
        self.game = game
        self.save_path = save_path
        self.fps = max(0.5, min(fps, 30.0))
        self.selected = 0
        self.message = message
        self.message_until = time.monotonic() + 8 if message else 0.0
        self.confirm_prestige_until = 0.0
        self.pairs: dict[str, int] = {}
        self._init_curses()

    # --- Setup ------------------------------------------------------------
    def _init_curses(self) -> None:
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        self.scr.keypad(True)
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
            self.pairs["ok"] = curses.color_pair(base)
            self.pairs["warn"] = curses.color_pair(base + 1)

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
            self.game.tick(now - last)
            last = now
            if now - last_save >= AUTOSAVE_SECONDS:
                self.save()
                last_save = now
            self.draw()
            key = self.scr.getch()  # blockiert bis Taste oder Zeitlimit
            if key == -1:
                continue
            if not self.handle(key):
                break
        self.save()

    def save(self) -> None:
        try:
            self.game.save(self.save_path)
        except OSError as e:
            self.flash(f"Speichern fehlgeschlagen: {e}", 8)

    # --- Eingabe ----------------------------------------------------------
    def handle(self, key: int) -> bool:
        g = self.game
        visible = len(g.unlocked_rings())
        if key in (ord("q"), ord("Q")):
            return False
        if key in (curses.KEY_UP, ord("k")):
            self.selected = (self.selected - 1) % visible
        elif key in (curses.KEY_DOWN, ord("j")):
            self.selected = (self.selected + 1) % visible
        elif ord("0") <= key <= ord("9"):
            i = (key - ord("1")) % 10  # 1..9 -> 0..8, 0 -> 9
            if i < visible:
                self.selected = i
                self._buy_one(i)
        elif key in (10, 13, curses.KEY_ENTER, ord(" ")):
            self._buy_one(self.selected)
        elif key == ord("m"):
            n = g.buy_max(self.selected)
            self.flash(f"{n} Level gekauft" if n else "Nicht genug Punkte")
        elif key == ord("b"):
            n = g.buy_all()
            self.flash(f"{n} Level gekauft" if n else "Nicht genug Punkte")
        elif key == ord("a"):
            r = g.rings[self.selected]
            if g.ascend(self.selected):
                self.flash(f"{r.name} aufgestiegen! Ascension {r.asc}")
            else:
                self.flash(f"{r.name} braucht Level {r.cap} für die Ascension")
        elif key == ord("A"):
            n = g.ascend_all()
            self.flash(f"{n} Ring(e) aufgestiegen" if n else "Kein Ring bereit")
        elif key in (ord("p"), ord("P")):
            self._prestige()
        elif key in (ord("s"), ord("S")):
            self.save()
            self.flash("Gespeichert")
        self.selected = min(self.selected, len(g.unlocked_rings()) - 1)
        return True

    def _buy_one(self, i: int) -> None:
        g = self.game
        r = g.rings[i]
        if g.buy(i):
            return
        if r.at_cap:
            self.flash(f"{r.name} ist am Limit – [a] für Ascension")
        else:
            self.flash(f"Nicht genug Punkte ({fmt(r.cost)} benötigt)")

    def _prestige(self) -> None:
        g = self.game
        if not g.can_prestige():
            if g.score < PRESTIGE_MIN:
                self.flash(f"Prestige erst ab {fmt(PRESTIGE_MIN)} Punkten")
            else:
                self.flash("Prestige würde dir gerade nichts bringen")
            return
        now = time.monotonic()
        if now > self.confirm_prestige_until:
            self.confirm_prestige_until = now + CONFIRM_SECONDS
            self.flash("Nochmal [p] drücken, um Prestige auszulösen (setzt Ringe zurück)", CONFIRM_SECONDS)
            return
        self.confirm_prestige_until = 0.0
        g.prestige()
        self.selected = 0
        self.save()
        self.flash(f"Prestige! Jetzt ×{fmt(g.p_mult)} ^{g.p_exp:.4f}")

    # --- Zeichnen -----------------------------------------------------------
    def put(self, y: int, x: int, text: str, attr: int = 0) -> int:
        """Schreibt abgeschnitten; gibt die neue x-Position zurück."""
        h, w = self.scr.getmaxyx()
        if y >= h or x >= w - 1:
            return x
        text = text[: w - 1 - x]
        try:
            self.scr.addstr(y, x, text, attr)
        except curses.error:
            pass
        return x + len(text)

    def draw(self) -> None:
        g = self.game
        scr = self.scr
        scr.erase()
        h, w = scr.getmaxyx()
        bold = curses.A_BOLD
        dim = curses.A_DIM

        # Kopfzeile
        self.put(0, 1, "KREISLAUF IDLE", bold)
        score = f"Punkte: {fmt(g.score)}  (+{fmt(g.income_per_second())}/s)"
        self.put(0, max(18, w - len(score) - 2), score, bold)

        # Prestige-Zeile
        x = self.put(1, 1, f"Prestige: ×{fmt(g.p_mult)}  ^{g.p_exp:.4f}   ")
        if g.score >= PRESTIGE_MIN:
            m, e = g.prestige_gain()
            attr = self.color("ok") | bold if g.can_prestige() else dim
            self.put(1, x, f"[p] Prestige → ×{fmt(m)} ^{e:.4f}", attr)
        else:
            pct = 0.0
            if g.score > 1:
                pct = max(0.0, float(log10(g.score)) / float(log10(PRESTIGE_MIN))) * 100
            self.put(1, x, f"Prestige ab {fmt(PRESTIGE_MIN)} ({pct:.0f}%)", dim)
        stats = f"Prestiges: {g.prestiges}  Durchlauf: {fmt_time(g.run_time)}"
        self.put(2, 1, stats, dim)
        self.put(3, 0, "─" * (w - 1), dim)

        # Ringe
        y = 4
        bar_w = max(6, min(24, w - 82))
        for r in g.rings:
            if not g.is_unlocked(r.index):
                prev = g.rings[r.index - 1]
                self.put(y, 2, f"   ? {r.name}: gesperrt – {prev.name} auf Level {UNLOCK_LEVEL} bringen", dim)
                y += 1
                break
            sel = r.index == self.selected
            col = self.color(r.color)
            key = str((r.index + 1) % 10)
            x = self.put(y, 1, "▶" if sel else " ", bold)
            x = self.put(y, x + 1, f"{key} {r.name:<8}", col | bold if sel else col)
            x = self.put(y, x, f" Lv {r.level:>3}/{r.cap:<3} A{r.asc:<2} ")
            x = self.put(y, x, self.bar(r.progress, r.speed, bar_w), col)
            x = self.put(y, x, f" {r.speed:>7.2f}/s  ×{fmt(r.mult):<9} +{fmt(r.mult_gain):<8} ")
            if r.at_cap:
                self.put(y, x, "[a] ASCENSION", self.color("warn") | bold)
            else:
                afford = g.score >= r.cost
                self.put(y, x, f"Kosten {fmt(r.cost)}", self.color("ok") if afford else dim)
            y += 1

        # Fußzeile
        self.put(h - 4, 0, "─" * (w - 1), dim)
        if self.message and time.monotonic() < self.message_until:
            self.put(h - 3, 1, self.message, self.color("warn"))
        self.put(h - 2, 1, HELP[0], dim)
        self.put(h - 1, 1, HELP[1], dim)
        scr.refresh()

    def bar(self, progress: float, speed: float, width: int) -> str:
        # Bei mehr als einer Runde pro Bild ist der Fortschritt nicht sichtbar
        if speed * (1.0 / self.fps) >= 1.0:
            return "[" + "≡" * width + "]"
        filled = int(progress * width)
        return "[" + "█" * filled + "░" * (width - filled) + "]"


def run(game: Game, save_path: str, fps: float, message: str = "") -> None:
    def _main(stdscr):
        App(stdscr, game, save_path, fps, message).run()

    try:
        curses.wrapper(_main)
    except KeyboardInterrupt:
        game.save(save_path)
