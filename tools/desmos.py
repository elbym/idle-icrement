"""Formeln und Simulationsdaten für den Grafikrechner Desmos (desmos.com/calculator).

Zwei Befehle:

    python3 tools/desmos.py formeln [Teil]      # Ausdrücke zum Einfügen, Zahlen aus dem Spiel
    python3 tools/desmos.py daten [Optionen]    # Bot spielen lassen, Tabelle zum Einfügen

``formeln`` gibt Zeilen aus, die man in Desmos einfügt (eine Zeile = ein Ausdruck;
Zeilen mit " am Anfang werden Notizen). Desmos liest eingefügten Text als LaTeX,
deshalb ist die Ausgabe Desmos-LaTeX (geprüft durch Einfügen in desmos.com). Teile: kurven, urknall, prestige, formel,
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
# Desmos liest eingefügten Text als LaTeX: Exponenten in {…}, \le statt <=,
# Einschränkungen als \left\{…\right\}, Funktionsnamen mit Backslash.

def _latex(zeilen: list[str], werte: dict) -> list[str]:
    """Platzhalter %(name)s füllen; Zeilen mit " am Anfang sind Notizen und bleiben Text."""
    return [z if z.startswith('"') else z % werte for z in zeilen]


def _text(zeilen: list[str]) -> list[str]:
    """Zum Einfügen: Markierung ~ (Hilfsausdruck, im Graphen ausgeblendet) entfernen."""
    return [z[1:] if z.startswith("~") else z for z in zeilen]


def formeln_kurven() -> list[str]:
    """Ring-Kurven der Grund-Ringe: alle zehn auf einmal (Liste r), Fläche geschlossen gerechnet."""
    return _latex([
        '"Ring-Kurven der Grund-Ringe (j = 1 Rot … 10 Weiß), x = Level / Obergrenze. Regler: k Steilheit, w Formstärke',
        r"k=%(k)s",
        r"w=%(w)s",
        r"~j=\left[1,...,%(n)s\right]",
        r"~a_{1}=\frac{j-0.5}{%(n)s}",
        r"~s\left(z\right)=\frac{1}{1+e^{-z}}",
        r"~L\left(z\right)=\ln\left(1+e^{z}\right)",
        r"~u=s\left(-k\cdot a_{1}\right)",
        r"~v=s\left(k\cdot\left(1-a_{1}\right)\right)",
        '"f: S-Kurve von 0 bis 1; m: ihr Mittelwert (Fläche); g: Tempo-Faktor statt x',
        r"~f\left(x\right)=\frac{s\left(k\cdot\left(x-a_{1}\right)\right)-u}{v-u}\left\{0\le x\le1\right\}",
        r"~m=\frac{\frac{L\left(k\cdot\left(1-a_{1}\right)\right)-L\left(-k\cdot a_{1}\right)}{k}-u}{v-u}",
        r"~g\left(x\right)=w\cdot0.5\cdot\frac{f\left(x\right)}{m}+\left(1-w\right)x\left\{0\le x\le1\right\}",
        '"g(x)[n]: Kurve von Ring n in seiner Farbe (Rot unten links steil, Weiß spät und hoch)',
        *[r"y=g\left(x\right)\left[%d\right]" % n for n in range(1, kurven.GRUND_RINGE + 1)],
        '"q: Tempo gegenüber gleichmäßigem Anstieg (g / x)',
        r"~q\left(x\right)=\frac{g\left(x\right)}{x}\left\{0<x\le1\right\}",
    ], {"k": _zahl(kurven.S_STEIL), "w": _zahl(kurven.FORM_STAERKE), "n": kurven.GRUND_RINGE})


def _kern_punkte() -> str:
    pts = [(j / (PUNKTE_KERN - 1), kurven.kern(j / (PUNKTE_KERN - 1))) for j in range(PUNKTE_KERN)]
    return r"\left[" + ",".join(rf"\left({x:.4f},{y:.4f}\right)" for x, y in pts) + r"\right]"


def _mittel(f) -> float:
    n = 4000
    return sum(f((j + 0.5) / n) for j in range(n)) / n


def formeln_urknall() -> list[str]:
    """Urknall-Ringe: Tempo-Faktor über die Stunden seit dem Urknall, im Mittel der ersten Stunde 1."""
    breite = kurven.KOMET_BREITE
    # Komet in Desmos ohne erf: logistische Näherung der Gauß-Stufe, eigene Fläche
    kz = 1.702 / breite

    def komet_naeh(x: float) -> float:
        def sg(z: float) -> float:
            return 1 / (1 + math.exp(-z))
        lo, hi = sg(kz * (0 - 0.5)), sg(kz * (1 - 0.5))
        return (sg(kz * (x - 0.5)) - lo) / (hi - lo)

    m = {
        "N": _mittel(kurven.gompertz), "K": _mittel(komet_naeh), "V": _mittel(kurven.nova),
        "W": _mittel(kurven.pulsar), "Q": _mittel(kurven.quasar), "C": _mittel(kurven.kern),
    }
    w = {f"m{k}": _zahl(v) for k, v in m.items()}
    w.update({f"e{k}": _zahl(1 / v) for k, v in m.items()})
    w.update({
        "T": _zahl(kurven.URKNALL_DAUER / 3600), "b": _zahl(kurven.GOMPERTZ_B), "c": _zahl(kurven.GOMPERTZ_C),
        "kz": _zahl(kz), "kz2": _zahl(kz / 2), "n2": _zahl(2 * kurven.PULSAR_TAKT),
        "pol": _zahl(kurven.QUASAR_POL), "pol1": _zahl(1 - kurven.QUASAR_POL), "kern": _kern_punkte(),
    })
    return _latex([
        '"Urknall-Ringe: Tempo-Faktor über x = Stunden seit dem Urknall (Mittel der ersten Stunde = 1)',
        r"T=%(T)s",
        r"~p\left(x\right)=\left\{x<T:\frac{x}{T},1\right\}\left\{x\ge0\right\}",
        r"~o\left(z\right)=\frac{1}{1+e^{-z}}",
        '"Nebel (Gompertz, schwarz), danach ×' + w["eN"],
        r"N\left(x\right)=\frac{e^{-%(b)s e^{-%(c)s p\left(x\right)}}-e^{-%(b)s}}{\left(e^{-%(b)s e^{-%(c)s}}-e^{-%(b)s}\right)\cdot%(mN)s}",
        '"Komet (Stufe, Näherung ohne erf, rot), danach ×' + w["eK"],
        r"K\left(x\right)=\frac{o\left(%(kz)s\left(p\left(x\right)-0.5\right)\right)-o\left(-%(kz2)s\right)}{\left(o\left(%(kz2)s\right)-o\left(-%(kz2)s\right)\right)\cdot%(mK)s}",
        '"Nova (Smootherstep, blau), danach ×' + w["eV"],
        r"V\left(x\right)=\frac{p\left(x\right)^{3}\left(p\left(x\right)\left(6p\left(x\right)-15\right)+10\right)}{%(mV)s}",
        '"Pulsar (Welle, grün), danach ×' + w["eW"],
        r"W\left(x\right)=\frac{p\left(x\right)+\frac{\sin\left(%(n2)s\pi p\left(x\right)\right)}{%(n2)s\pi}}{%(mW)s}",
        '"Quasar (Hyperbel, lila), danach ×' + w["eQ"],
        r"Q\left(x\right)=\frac{p\left(x\right)\cdot%(pol1)s}{\left(1-%(pol)s p\left(x\right)\right)\cdot%(mQ)s}",
        '"Kern (Teufelstreppe, orange) als Punkte über die erste Stunde (Linien einschalten), danach ×' + w["eC"],
        r"~C=%(kern)s",
        r"\left(C.x\cdot T,\frac{C.y}{%(mC)s}\right)",
        r"y=%(eC)s\left\{x\ge T\right\}",
    ], w)


def formeln_prestige() -> list[str]:
    """Prestige: was ein Prestige aus den Stellen der Punkte macht, mit Dämpfung über der Grenze."""
    return _latex([
        '"Prestige: x = Stellen der Punkte (log10). d: Dämpfung über der Grenze (0,5; Ausdauer 0,6; 1 = ungebremst)',
        r"G=%(G)s",
        r"d=0.5",
        r"~P\left(x\right)=\left\{x\le G:x,G+\left(x-G\right)^{d}\right\}-9\left\{x\ge10\right\}",
        '"M: Stellen des Prestige-Mult (schwarz). X: Prestige-Exponent (1 … 4, im Maßstab nur ein Strich; ausgeblendet)',
        r"M\left(x\right)=%(B)s P\left(x\right)",
        r"~X\left(x\right)=1+\frac{P\left(x\right)}{%(D)s}",
        '"U: Mult-Stellen ohne Dämpfung (blau, zum Vergleich wie d = 1)',
        r"U\left(x\right)=%(B)s\left(x-9\right)\left\{x\ge10\right\}",
    ], {"G": _zahl(float(game.LOG_INF_LIMIT)), "B": _zahl(math.log10(float(game.PRESTIGE_BASE))),
        "D": _zahl(float(game.PRESTIGE_EXP_DIV))})


def formeln_formel() -> list[str]:
    """Die Formel der Punkte/s in Stellen, mit Schiebereglern und gestapeltem Balken."""
    def balken(unten: str, oben: str) -> str:
        return (r"\operatorname{polygon}\left(\left(0,%s\right),\left(1,%s\right),\left(1,%s\right),"
                r"\left(0,%s\right)\right)" % (unten, unten, oben, oben))
    return [
        '"Punkte/s = (Ringe·Prestige·Zeit)^Exp · Runden/s; in Stellen: E·(R+H+Z) + S',
        "R=200",
        "H=100",
        "Z=10",
        "S=20",
        "E=1.2",
        '"Teile in Stellen: Ringe, Prestige, Zeit, Exp-Anteil, Runden/s, Summe',
        "~A_{1}=R",
        "~A_{2}=H",
        "~A_{3}=Z",
        r"~A_{4}=\left(E-1\right)\left(R+H+Z\right)",
        "~A_{5}=S",
        "~A_{6}=A_{1}+A_{2}+A_{3}+A_{4}+A_{5}",
        '"gestapelter Balken bei x = 0 … 1, von unten: Ringe (rot), Prestige (blau), Zeit (grün), Exponent (lila), Runden/s (schwarz)',
        balken("0", "A_{1}"),
        balken("A_{1}", "A_{1}+A_{2}"),
        balken("A_{1}+A_{2}", "A_{1}+A_{2}+A_{3}"),
        balken("A_{1}+A_{2}+A_{3}", "A_{6}-A_{5}"),
        balken("A_{6}-A_{5}", "A_{6}"),
    ]


def formeln_daten() -> list[str]:
    """Ausdrücke für die mit ``daten`` eingefügte Tabelle (Spalten x_1, y_1 … y_9)."""
    anteil = [r"\left(x_{1},\frac{y_{%d}}{y_{7}}\right)" % i for i in (1, 2, 3, 4, 5, 6)]
    return [
        '"Nach dem Einfügen der Daten: x_1 = Stunden, y_1 Ringe, y_2 Energie, y_3 Prestige, y_4 Zeit, '
        'y_5 Exp, y_6 Runden/s, y_7 Summe, y_8 Punkte, y_9 Urknalls',
        '"Anteil jedes Teils an der Summe (0 … 1); Linien einschalten',
        *anteil,
        '"Tempo: Stellen pro Stunde (wie schnell die Summe wächst)',
        r"\left(x_{1}\left[2...\right],\frac{y_{7}\left[2...\right]-y_{7}}{x_{1}\left[2...\right]-x_{1}}\right)",
    ]


FORMELN = {
    "kurven": formeln_kurven,
    "urknall": formeln_urknall,
    "prestige": formeln_prestige,
    "formel": formeln_formel,
    "daten": formeln_daten,
}


# --- Fertige Graphen (für Desmos' Calc.setExpressions) ------------------------

FENSTER = {   # links, rechts, unten, oben
    "kurven": (0, 1, 0, 3.4),
    "urknall": (0, 1.6, 0, 9.5),
    "prestige": (0, 1500, 0, 160),
    "formel": (-1, 3, 0, 700),
}
RINGFARBEN = ["#d62728", "#ff7f0e", "#d4b000", "#2ca02c", "#17becf", "#00a0c8", "#1f4fd6", "#7b2fbe",
              "#e377c2", "#888888"]   # Rot … Weiß (Weiß als Grau, sonst unsichtbar)
REGLER = {"G": ("100", "1000", "1"), "k": ("1", "30", "0.5"), "w": ("0", "1", "0.05"), "T": ("0.25", "4", "0.25"), "d": ("0.3", "1", "0.05"),
          "R": ("0", "1000", "10"), "H": ("0", "1000", "10"), "Z": ("0", "100", "1"), "S": ("0", "100", "1"),
          "E": ("1", "3", "0.01")}
FARBEN = ["#c74440", "#fa7e19", "#2d70b3", "#388c46", "#6042a6", "#000000"]   # je Teil der Formel
SPALTEN = ["h", "y_{ringe}", "y_{energie}", "y_{prestige}", "y_{zeit}", "y_{exp}", "y_{runden}",
           "y_{summe}", "y_{punkte}", "y_{urknall}"]


FUNKTIONSFARBEN = {"N": "#000000", "K": "#c74440", "V": "#2d70b3", "W": "#388c46", "Q": "#6042a6",
                   "M": "#000000", "U": "#2d70b3"}
KERNFARBE = "#fa7e19"
BALKENFARBEN = ["#c74440", "#2d70b3", "#388c46", "#6042a6", "#000000"]


def _ausdruck(i: int, z: str) -> dict:
    if z.startswith('"'):
        return {"id": f"a{i}", "type": "text", "text": z[1:]}
    a = {"id": f"a{i}", "type": "expression", "latex": z.lstrip("~"), "hidden": z.startswith("~")}
    name = a["latex"].split("=")[0]
    if name in REGLER:
        lo, hi, st = REGLER[name]
        a["sliderBounds"] = {"min": lo, "max": hi, "step": st}
    kopf = a["latex"].split(r"\left(")[0]
    if kopf in FUNKTIONSFARBEN and "=" in a["latex"]:
        a["color"] = FUNKTIONSFARBEN[kopf]
    if a["latex"].startswith(r"\left(C.x") or a["latex"].startswith("y=") and r"x\ge T" in a["latex"]:
        a["color"] = KERNFARBE
    if a["latex"].startswith(r"y=g\left(x\right)\left["):
        a["color"] = RINGFARBEN[int(a["latex"].split(r"\left[")[1].split(r"\right")[0]) - 1]
    if z.startswith(r"\left(C.x") or z.startswith(r"\operatorname{polygon}"):
        a.update({"lines": True, "points": False})
    return a


def graph(teil: str, datei: str | None = None, anteile: bool = False) -> dict:
    """Desmos-Zustand: Ausdrücke mit ausgeblendeten Hilfszeilen und passendem Fenster."""
    if teil != "daten":
        aus = [_ausdruck(i, z) for i, z in enumerate(FORMELN[teil]())]
        balken = [a for a in aus if a.get("latex", "").startswith(r"\operatorname{polygon}")]
        for a, farbe in zip(balken, BALKENFARBEN):
            a["color"] = farbe
        return {"fenster": FENSTER[teil], "ausdruecke": aus}
    zeilen = [list(map(float, z.split("\t"))) for z in open(datei, encoding="utf-8") if z.strip()]
    spalten = list(zip(*zeilen))
    namen = ["Ringe", "Energie (Generatoren)", "Prestige", "Zeit", "Exponent", "Runden/s"]
    tabelle = {"id": "daten", "type": "table", "columns": [{"latex": "h", "values": [f"{v:.4f}" for v in spalten[0]]}]}
    for j, name in enumerate(SPALTEN[1:], start=1):
        spalte = {"latex": name, "values": [f"{v:.4f}" for v in spalten[j]], "lines": True, "points": False,
                  "hidden": anteile or j > 7}
        if j <= 6:
            spalte["color"] = FARBEN[j - 1]
        elif j == 7:
            spalte["color"] = "#999999"
        tabelle["columns"].append(spalte)
    legende = "Farben: " + ", ".join(f"{n} ({f})" for n, f in zip(namen, ["rot", "orange", "blau", "grün", "lila", "schwarz"]))
    aus = [{"id": "titel", "type": "text", "text": (
        "Simulation (Referenz-Bot): Anteil jedes Teils an log10(Punkte/s), x = Stunden" if anteile else
        "Simulation (Referenz-Bot): Stellen jedes Teils an den Punkten/s, x = Stunden. Grau: Summe = "
        "log10(Punkte/s). Punkte und Urknalls sind in der Tabelle ausgeblendet.")},
        {"id": "legende", "type": "text", "text": legende}, tabelle]
    if anteile:
        for j, name in enumerate(SPALTEN[1:7]):
            aus.append({"id": f"an{j}", "type": "expression", "latex": r"\left(h,\frac{%s}{y_{summe}}\right)" % name,
                        "lines": True, "points": False, "color": FARBEN[j]})
    hoch = max(spalten[7]) * 1.05
    return {"fenster": (0, max(spalten[0]), 0, 1.05 if anteile else hoch), "ausdruecke": aus}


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
    gr = sub.add_parser("graph", help="Desmos-Zustand als JSON (für Calc.setExpressions)")
    gr.add_argument("teil", choices=[*FENSTER, "daten"])
    gr.add_argument("--datei", help="mit `daten` erzeugte Tabelle (für Teil daten)")
    gr.add_argument("--anteile", action="store_true", help="Teil daten: Anteile statt Stellen")
    d = sub.add_parser("daten", help="Bot spielen lassen, Tabelle für Desmos ausgeben")
    d.add_argument("--stunden", type=float, default=18)
    d.add_argument("--takt", type=float, default=5, help="Minuten zwischen zwei Zeilen")
    d.add_argument("--gestapelt", action="store_true")
    d.add_argument("--setze", action="append", default=[], metavar="NAME=WERT")
    d.add_argument("--kurve", nargs=2, type=float, metavar=("K", "W"))
    a = ap.parse_args()
    if a.befehl == "graph":
        import json
        print(json.dumps(graph(a.teil, a.datei, a.anteile), ensure_ascii=False))
        return
    if a.befehl == "formeln":
        for teil in [a.teil] if a.teil else list(FORMELN):
            print("\n".join(_text(FORMELN[teil]())))
            print()
        return
    for nw in a.setze:
        setze(nw)
    if a.kurve:
        kurven.neu_einstellen(k=a.kurve[0], w=a.kurve[1])
    daten(a.stunden, a.takt, a.gestapelt)


if __name__ == "__main__":
    main()
