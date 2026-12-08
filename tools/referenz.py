"""Erzeugt kreislauf/referenz.json: den Verlauf der Referenz-Strategie ("Schatten").

Ein Bot spielt das Spiel in 1-Sekunden-Schritten mit einer festen Strategie
und speichert seinen Fortschrittsverlauf. Nach jeder Balance-Änderung neu
erzeugen:

    python3 tools/referenz.py [Stunden]

Die Strategie ist gut, aber nicht optimal: Man kann den Schatten schlagen.
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from kreislauf.chronik import REFERENCE_PATH  # noqa: E402
from kreislauf.game import PRESTIGE_MIN, Game  # noqa: E402
from kreislauf.infinity import CHALLENGES, UPGRADES  # noqa: E402
from kreislauf.numbers import fmt_time, plain  # noqa: E402
from kreislauf.urknall import NODES  # noqa: E402

CHALLENGE_GIVE_UP = 3 * 3600   # Herausforderung abbrechen, wenn sie so lange dauert

# Konstellationen in der Reihenfolge, in der der Bot sie belegt
STAR_ORDER = ["lehrer", "laeufer", "sammler", "schatz", "dynamo", "schmied", "ausdauer", "waechter"]


def step(g: Game, t: float, state: dict) -> None:
    """Eine Sekunde spielen und danach alle Entscheidungen treffen."""
    g.tick(1.0)
    if not g.auto_on("urknall") and g.can_urknall() and g.auto_urknall_ready():
        g.urknall()
    for n in NODES:
        if n.key != "kartenspiel":   # Spielmodus, kein Bonus: Balance ohne ihn
            g.buy_node(n.key)
    if not g.auto_on("schmiede"):
        g.schmiede_auto()
    if g.stars_editable():
        for key in STAR_ORDER:
            if len(g.stars) >= g.slots():
                break
            if key not in g.stars:
                g.toggle_star(key)
    if not g.auto_on("buy"):
        g.buy_all()
    if not g.auto_on("asc"):
        g.ascend_all()
        g.buy_all()
    if not g.auto_on("prestige") and g.score >= PRESTIGE_MIN and g.prestige_gain()[0] >= g.p_mult * 20:
        g.prestige()
    if not g.auto_on("promote"):
        k = g.auto_promote_choice()
        if k:
            now, after = g.promotion_preview(k)
            if after - now >= 2 or g.promo_levels()[k] == 0:
                g.promote(k)
    if not g.auto_on("infinity") and g.can_infinity():
        g.infinity()
    for u in UPGRADES:
        g.buy_upgrade(u.key)
    if g.broken():
        while g.buy_rebuy(min(g.rebuy, key=g.rebuy_cost)):
            pass
    if g.has("gens"):
        while g.buy_generator(min(g.gens, key=lambda x: x.cost).index):
            pass
    if g.has("challenges") and not g.challenge:
        todo = [c.key for c in CHALLENGES if c.key not in g.challenges_done]
        if todo and g.inf_time < 5:
            g.start_challenge(todo[0])
            state["challenge_start"] = t
    if g.challenge and t - state["challenge_start"] > CHALLENGE_GIVE_UP:
        g.abort_challenge()


def main() -> None:
    hours = float(sys.argv[1]) if len(sys.argv) > 1 else 18
    g = Game()
    state = {"challenge_start": 0.0}
    t = 0
    while t < hours * 3600:
        step(g, t, state)
        t += 1
        if t % 1800 == 0:
            print(f"{fmt_time(t)}  Fortschritt {g.progress():8.1f}  UP {plain(g.up):>10}  Rekord {plain(g.score):>10}"
                  f"  Urknalls {g.urknalls}  Funken {plain(g.funken_total)}  Knoten {len(g.nodes)}", flush=True)
    h = g.history
    data = {
        "hours": hours,
        "step": h.step,
        "values": h.values,
        "events": g.events,
    }
    with open(REFERENCE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
        f.write("\n")
    print(f"Gespeichert: {REFERENCE_PATH} ({len(h.values)} Werte, Ereignisse: {g.events})")


if __name__ == "__main__":
    main()
