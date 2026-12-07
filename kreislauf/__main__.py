"""Startpunkt: ``python -m kreislauf``."""

from __future__ import annotations

import argparse
import locale
import os
import sys
import time

from .game import Game, default_save_path
from .numbers import fmt_exp, plain, plain_time


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kreislauf", description="Kreislauf Idle – ein Idle-Spiel für das Terminal")
    parser.add_argument("--save", default=default_save_path(), help="Pfad zum Spielstand (Standard: %(default)s)")
    parser.add_argument("--fps", type=float, default=4.0, help="Bildschirm-Updates pro Sekunde (Standard: 4)")
    parser.add_argument("--reset", action="store_true", help="Spielstand löschen und neu beginnen")
    parser.add_argument("--status", action="store_true", help="Nur Offline-Fortschritt verrechnen, Stand ausgeben und beenden")
    args = parser.parse_args(argv)

    locale.setlocale(locale.LC_ALL, "")

    message = ""
    if args.reset and os.path.exists(args.save):
        os.remove(args.save)
    if os.path.exists(args.save):
        try:
            game = Game.load(args.save)
        except (OSError, ValueError, KeyError) as e:
            print(f"Spielstand konnte nicht geladen werden: {e}", file=sys.stderr)
            return 1
        away = time.time() - game.last_saved
        if away > 10:
            infs, up = game.infinities, game.up
            gained = game.catch_up(away)
            message = f"Willkommen zurück! {plain_time(away)} offline"
            if game.infinities > infs:
                message += f" → {game.infinities - infs}× Unendlichkeit, +{plain(game.up - up)} UP"
            else:
                message += f" → +{plain(gained)} Punkte"
    else:
        game = Game()
        message = "Willkommen! Kaufe Level für Rot mit [1] oder [Enter]."

    if args.status:
        game.save(args.save)
        print(message)
        print(f"Punkte: {plain(game.score)}  (+{plain(game.income_per_second())}/s)")
        print(f"Prestige: ×{plain(game.p_mult)} ^{fmt_exp(game.p_exp)}  ({game.prestiges}×)")
        if game.infinity_unlocked():
            print(f"Unendlichkeiten: {game.infinities}  UP: {plain(game.up)}")
        return 0

    from .ui import run  # curses erst importieren, wenn wirklich gebraucht

    run(game, args.save, args.fps, message)
    print(f"Gespeichert in {args.save}. Punkte: {plain(game.score)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
