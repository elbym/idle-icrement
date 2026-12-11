"""Formeln und Simulationsdaten für den Grafikrechner Desmos (desmos.com/calculator).

Zwei Befehle:

    python3 tools/desmos.py formeln [Teil]      # Ausdrücke zum Einfügen, Zahlen aus dem Spiel
    python3 tools/desmos.py daten [Optionen]    # Bot spielen lassen, Tabelle zum Einfügen

``formeln`` gibt Zeilen aus, die man in Desmos einfügt (eine Zeile = ein Ausdruck;
Zeilen mit " am Anfang werden Notizen). Teile: kurven, urknall, prestige, formel,
daten (Ausdrücke für die eingefügte Tabelle); ohne Teil alle.

``daten`` lässt den Referenz-Bot spielen und gibt je Takt eine Zeile aus, Spalten
durch Tabulator getrennt, ohne Kopfzeile (Desmos verwirft Kopfzeilen beim Einfügen):

    t [h] | Ringe | Energie | Prestige | Zeit | Exp | Runden/s | Summe | Punkte | Urknalls

Die Teile sind Stellen (log10) an den Punkten/s aus ``Game.wirkung()``, gemittelt über
den Takt (alle 10 s gemessen); Summe =
log10(Punkte/s), Punkte = log10(Punkte). Optionen:

    --stunden 18          Spielzeit
    --takt 5              Minuten zwischen zwei Zeilen
    --gestapelt           Teile aufsummiert (Fläche übereinander)
    --setze NAME=WERT     Konstante ändern (in jedem Modul, das sie kennt), mehrfach möglich
    --kurve K W           Ring-Kurven: Steilheit K, Formstärke W

Abgeleitete Konstanten (z. B. URKNALL_MIN aus URKNALL_LOG) ändern sich nicht von
selbst; die gegebenenfalls mit setzen.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from kreislauf import game, infinity, kurven, urknall  # noqa: E402
from kreislauf.numbers import log10  # noqa: E402

MODULE = [game, infinity, urknall, kurven]
TEILE = ["Ringe", "Energie", "Prestige", "Zeit", "Exp", "Runden/s"]
PUNKTE_KERN = 243   # Stützstellen der Teufelstreppe (3^5)


def _zahl(x: float) -> str:
    return f"{x:.6g}"


# --- Formeln ------------------------------------------------------------------

def formeln_kurven() -> list[str]:
    """Ring-Kurven der Grund-Ringe: alle zehn auf einmal (Liste r), Fläche geschlossen gerechnet."""
    return [
        '"Ring-Kurven der Grund-Ringe (r = 1 Rot … 10 Weiß), x = Level / Obergrenze',
        f"k={_zahl(kurven.S_STEIL)}",
        f"w={_zahl(kurven.FORM_STAERKE)}",
        f"r=[1...{kurven.GRUND_RINGE}]",
        f"a_1=(r-0.5)/{kurven.GRUND_RINGE}",
        "s(z)=1/(1+e^(-z))",
        "L(z)=ln(1+e^(z))",
        "u=s(-k*a_1)",
        "v=s(k*(1-a_1))",
        '"f: S-Kurve von 0 bis 1; m: ihr Mittelwert (Fläche); g: Tempo-Faktor statt x',
        "f(x)=(s(k*(x-a_1))-u)/(v-u) {0<=x<=1}",
        "m=((L(k*(1-a_1))-L(-k*a_1))/k-u)/(v-u)",
        "g(x)=w*0.5*f(x)/m+(1-w)*x {0<=x<=1}",
        '"q: Tempo gegenüber gleichmäßigem Anstieg (g / x)',
        "q(x)=g(x)/x {0<x<=1}",
    ]


def _kern_punkte() -> str:
    pts = [(j / (PUNKTE_KERN - 1), kurven.kern(j / (PUNKTE_KERN - 1))) for j in range(PUNKTE_KERN)]
    return "[" + ",".join(f"({x:.4f},{y:.4f})" for x, y in pts) + "]"


def _mittel(f) -> float:
    n = 4000
    return sum(f((j + 0.5) / n) for j in range(n)) / n


def formeln_urknall() -> list[str]:
    """Urknall-Ringe: Tempo-Faktor über die Stunden seit dem Urknall, im Mittel der ersten Stunde 1."""
    b, c = kurven.GOMPERTZ_B, kurven.GOMPERTZ_C
    breite = kurven.KOMET_BREITE
    takt = kurven.PULSAR_TAKT
    pol = kurven.QUASAR_POL
    # Komet in Desmos ohne erf: logistische Näherung der Gauß-Stufe, eigene Fläche
    kz = 1.702 / breite

    def komet_naeh(x: float) -> float:
        def sg(z: float) -> float:
            return 1 / (1 + math.exp(-z))
        lo, hi = sg(kz * (0 - 0.5)), sg(kz * (1 - 0.5))
        return (sg(kz * (x - 0.5)) - lo) / (hi - lo)

    mittel = {
        "N": _mittel(kurven.gompertz), "K": _mittel(komet_naeh), "V": _mittel(kurven.nova),
        "W": _mittel(kurven.pulsar), "Q": _mittel(kurven.quasar), "C": _mittel(kurven.kern),
    }
    stunde = kurven.URKNALL_DAUER / 3600
    return [
        '"Urknall-Ringe: Tempo-Faktor über t = Stunden seit dem Urknall (Mittel der ersten Stunde = 1)',
        f"T={_zahl(stunde)}",
        "p(t)={t<T:t/T,1} {t>=0}",
        "o(z)=1/(1+e^(-z))",
        f'"Nebel (Gompertz), danach ×{_zahl(1 / mittel["N"])}',
        f"N(t)=(e^(-{_zahl(b)}*e^(-{_zahl(c)}*p(t)))-e^(-{_zahl(b)}))"
        f"/(e^(-{_zahl(b)}*e^(-{_zahl(c)}))-e^(-{_zahl(b)}))/{_zahl(mittel['N'])}",
        f'"Komet (Stufe, Näherung ohne erf), danach ×{_zahl(1 / mittel["K"])}',
        f"K(t)=(o({_zahl(kz)}*(p(t)-0.5))-o(-{_zahl(kz / 2)}))/(o({_zahl(kz / 2)})-o(-{_zahl(kz / 2)}))"
        f"/{_zahl(mittel['K'])}",
        f'"Nova (Smootherstep), danach ×{_zahl(1 / mittel["V"])}',
        f"V(t)=p(t)^3*(p(t)*(6*p(t)-15)+10)/{_zahl(mittel['V'])}",
        f'"Pulsar (Welle), danach ×{_zahl(1 / mittel["W"])}',
        f"W(t)=(p(t)+sin({_zahl(2 * takt)}*pi*p(t))/({_zahl(2 * takt)}*pi))/{_zahl(mittel['W'])}",
        f'"Quasar (Hyperbel), danach ×{_zahl(1 / mittel["Q"])}',
        f"Q(t)=p(t)/(1-{_zahl(pol)}*p(t))*{_zahl(1 - pol)}/{_zahl(mittel['Q'])}",
        f'"Kern (Teufelstreppe) als Punkte über die erste Stunde; in Desmos Linien einschalten, danach ×{_zahl(1 / mittel["C"])}',
        f"C={_kern_punkte()}",
        f"(C.x*T,C.y/{_zahl(mittel['C'])})",
        f"y={_zahl(1 / mittel['C'])} {{x>=T}}",
    ]


def formeln_prestige() -> list[str]:
    """Prestige: was ein Prestige aus den Stellen der Punkte macht, mit Dämpfung über der Grenze."""
    grenze = float(game.LOG_INF_LIMIT)
    basis = math.log10(float(game.PRESTIGE_BASE))
    teiler = float(game.PRESTIGE_EXP_DIV)
    return [
        '"Prestige: x = Stellen der Punkte (log10). d: Dämpfung über der Grenze (0,5; Ausdauer 0,6; 1 = ungebremst)',
        f"G={_zahl(grenze)}",
        "d=0.5",
        "P(x)={x<=G:x,G+(x-G)^d}-9 {x>=10}",
        '"M: Stellen des Prestige-Mult; X: Prestige-Exponent',
        f"M(x)={_zahl(basis)}*P(x)",
        f"X(x)=1+P(x)/{_zahl(teiler)}",
    ]


def formeln_formel() -> list[str]:
    """Die Formel der Punkte/s in Stellen, mit Schiebereglern und gestapeltem Balken."""
    return [
        '"Punkte/s = (Ringe·Prestige·Zeit)^Exp · Runden/s; in Stellen: E·(R+H+Z) + S',
        "R=200",
        "H=100",
        "Z=10",
        "S=20",
        "E=1.2",
        '"Teile in Stellen: Ringe, Prestige, Zeit, Exp-Anteil, Runden/s, Summe',
        "A_1=R",
        "A_2=H",
        "A_3=Z",
        "A_4=(E-1)*(R+H+Z)",
        "A_5=S",
        "A_6=A_1+A_2+A_3+A_4+A_5",
        '"gestapelter Balken bei x = 0 … 1',
        "polygon((0,0),(1,0),(1,A_1),(0,A_1))",
        "polygon((0,A_1),(1,A_1),(1,A_1+A_2),(0,A_1+A_2))",
        "polygon((0,A_1+A_2),(1,A_1+A_2),(1,A_1+A_2+A_3),(0,A_1+A_2+A_3))",
        "polygon((0,A_1+A_2+A_3),(1,A_1+A_2+A_3),(1,A_6-A_5),(0,A_6-A_5))",
        "polygon((0,A_6-A_5),(1,A_6-A_5),(1,A_6),(0,A_6))",
    ]


def formeln_daten() -> list[str]:
    """Ausdrücke für die mit ``daten`` eingefügte Tabelle (Spalten x_1, y_1 … y_9)."""
    return [
        '"Nach dem Einfügen der Daten: x_1 = Stunden, y_1 Ringe, y_2 Energie, y_3 Prestige, y_4 Zeit, '
        'y_5 Exp, y_6 Runden/s, y_7 Summe, y_8 Punkte, y_9 Urknalls',
        '"Anteil jedes Teils an der Summe (0 … 1); Linien einschalten',
        "(x_1,y_1/y_7)",
        "(x_1,y_2/y_7)",
        "(x_1,y_3/y_7)",
        "(x_1,y_4/y_7)",
        "(x_1,y_5/y_7)",
        "(x_1,y_6/y_7)",
        '"Tempo: Stellen pro Stunde (wie schnell die Summe wächst)',
        "(x_1[2...],(y_7[2...]-y_7)/(x_1[2...]-x_1))",
    ]


FORMELN = {
    "kurven": formeln_kurven,
    "urknall": formeln_urknall,
    "prestige": formeln_prestige,
    "formel": formeln_formel,
    "daten": formeln_daten,
}


# --- Daten --------------------------------------------------------------------

def setze(name_wert: str) -> None:
    """NAME=WERT in jedem Modul setzen, das NAME kennt (auch in Importen von game.py)."""
    name, _, wert = name_wert.partition("=")
    treffer = [m for m in MODULE if hasattr(m, name)]
    if not treffer:
        raise SystemExit(f"Unbekannte Konstante: {name}")
    alt = getattr(treffer[0], name)
    if isinstance(alt, Decimal):
        neu = Decimal(wert)
    elif isinstance(alt, bool):
        neu = wert.lower() in ("1", "true", "ja")
    elif isinstance(alt, int):
        neu = int(wert)
    else:
        neu = float(wert)
    for m in treffer:
        setattr(m, name, neu)
    if name in ("S_STEIL", "FORM_STAERKE"):
        kurven.neu_einstellen()
    print(f"{name}: {alt} → {neu}", file=sys.stderr)


def daten(stunden: float, takt_min: float, gestapelt: bool) -> None:
    from referenz import step

    g = game.Game()
    state = {"challenge_start": 0.0}
    takt = max(10, int(takt_min * 60))
    print("Spalten: t[h] Ringe Energie Prestige Zeit Exp Runden/s Summe Punkte Urknalls", file=sys.stderr)
    summen, n = [0.0] * len(TEILE), 0
    for t in range(int(stunden * 3600) + 1):
        if t % 10 == 0:   # Mittel über den Takt, sonst springt jede Zeile mit dem Prestige-Lauf
            w = g.wirkung()
            summen = [a + w.get(k, 0.0) for a, k in zip(summen, TEILE)]
            n += 1
        if t % takt == 0:
            teile = [a / n for a in summen]
            summen, n = [0.0] * len(TEILE), 0
            summe = sum(teile)
            if gestapelt:
                teile = [sum(teile[: i + 1]) for i in range(len(teile))]
            punkte = float(log10(g.score)) if g.score > 0 else 0.0
            zeile = [t / 3600, *teile, summe, punkte, g.urknalls]
            print("\t".join(f"{v:.4f}" if isinstance(v, float) else str(v) for v in zeile), flush=True)
        if t % 3600 == 0 and t:
            print(f"… {t // 3600} h", file=sys.stderr)
        step(g, t, state)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="befehl", required=True)
    f = sub.add_parser("formeln", help="Desmos-Ausdrücke ausgeben")
    f.add_argument("teil", nargs="?", choices=list(FORMELN))
    d = sub.add_parser("daten", help="Bot spielen lassen, Tabelle für Desmos ausgeben")
    d.add_argument("--stunden", type=float, default=18)
    d.add_argument("--takt", type=float, default=5, help="Minuten zwischen zwei Zeilen")
    d.add_argument("--gestapelt", action="store_true")
    d.add_argument("--setze", action="append", default=[], metavar="NAME=WERT")
    d.add_argument("--kurve", nargs=2, type=float, metavar=("K", "W"))
    a = ap.parse_args()
    if a.befehl == "formeln":
        for teil in [a.teil] if a.teil else list(FORMELN):
            print("\n".join(FORMELN[teil]()))
            print()
        return
    for nw in a.setze:
        setze(nw)
    if a.kurve:
        kurven.neu_einstellen(k=a.kurve[0], w=a.kurve[1])
    daten(a.stunden, a.takt, a.gestapelt)


if __name__ == "__main__":
    main()
