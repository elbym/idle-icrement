"""Inhalt des Hilfe-Dialogs (ohne curses, damit er testbar bleibt).

Zahlen kommen aus den Konstanten des Spiels, damit die Hilfe nach einer
Balance-Änderung nicht veraltet. Spätere Ebenen erscheinen erst, wenn sie
freigeschaltet sind.
"""

from __future__ import annotations

import re
import textwrap

from . import urknall as ur
from .abzeichen import ABZEICHEN, STUFEN, bekannt, erreicht
from .chronik import EVENTS
from .diagramm import BLOCK_AB, FRUEH_STUFEN, FUELL_ASC, FUELL_S_ENDE, FUELL_S_START, FUELL_SCHRITT, LAUF_STUFEN
from .game import (
    ASC_POWER,
    AUTO_TAKT,
    BASE_CAP,
    CAP_PER_ASC,
    MILESTONE_EVERY,
    MILESTONE_FIRST,
    MILESTONE_SPEED,
    OFFLINE_MAX_SECONDS,
    PRESTIGE_BASE,
    PRESTIGE_MIN,
    PROMOTION_MIN,
    PROMOTIONS,
    START_LEVEL,
    UNLOCK_LEVEL,
    Game,
)
from .infinity import CHALLENGES, INF_LIMIT, UPGRADE_BY_KEY
from .numbers import plain_simple, plain_time
from .urknall import MILESTONES, URKNALL_MIN

SEITEN = ["Regeln", "Tasten", "Meilensteine", "Abzeichen"]
DIALOG_TASTEN = "[Tab]/[←→] Seite  [1-4] Seite wählen  [↑↓] blättern  [Esc]/[q]/[?] schließen"

def formel(g: Game) -> list[tuple[str, float | None]]:
    """Formel der Punkte/s für die Kopfzeile, nur mit den Teilen, die schon wirken.

    Stücke (Text, Anteil): Anteil 0–1 aus ``Game.wirkung_anteile``, None für die
    Zeichen dazwischen.
    """
    a = g.wirkung_anteile()
    basis = [k for k in ("Ringe", "Prestige", "Zeit") if k in a]
    hoch = "Exp" in a
    klammer = hoch and len(basis) > 1
    stuecke: list[tuple[str, float | None]] = [("Punkte/s = ", None)]
    if klammer:
        stuecke.append(("(", None))
    for i, name in enumerate(basis):
        if i:
            stuecke.append(("·", None))
        stuecke.append((name, a[name]))
        if name == "Ringe" and "Energie" in a:
            stuecke += [("(", None), ("Energie", a["Energie"]), (")", None)]
    if hoch:
        stuecke += [(")^" if klammer else "^", None), ("Exp", a["Exp"])]
    stuecke += [("·", None), ("Runden/s", a["Runden/s"])]
    return stuecke


Zeile = tuple[str, str]   # (Stil, Text); Stil: "h" Überschrift, "ok" erreicht, "dim" gedämpft, "" normal


def _regeln(g: Game) -> list[Zeile]:
    erste = ", ".join(str(m) for m in MILESTONE_FIRST)
    lauf = ", ".join(plain_simple(st[0]) for st in reversed(LAUF_STUFEN) if st[0] > BLOCK_AB)
    frueh = len(FRUEH_STUFEN)
    k = bekannt(g)
    z: list[Zeile] = [
        ("h", "Ringe"),
        ("", "• Jeder Ring dreht Runden. Jede Runde bringt Punkte = (Produkt aller Ring-Mults "
             "× Prestige-Mult) ^ Exponent und erhöht den Mult des Rings um seinen Zuwachs."),
        ("", f"• Gekaufte Level machen einen Ring schneller. Ab Level {UNLOCK_LEVEL} wird der nächste Ring frei."),
        ("", f"• ★ Meilensteine: bei {erste} und dann alle {MILESTONE_EVERY} gekauften Level "
             f"dreht der Ring ×{plain_simple(MILESTONE_SPEED)} schneller (bis zum nächsten Prestige)."),
        ("", f"• Ascension [a]: An der Level-Obergrenze ({BASE_CAP}, +{CAP_PER_ASC} je Ascension) fällt "
             f"der Ring auf Level {START_LEVEL} zurück. Sein Mult wächst danach {plain_simple(ASC_POWER)}-mal "
             "schneller, Level werden teurer."),
        ("", f"• Der Balken zeigt die laufende Runde. In den ersten {FUELL_ASC} Ascensions bleibt er ein "
             "Füllbalken: Ist eine Runde zu kurz, um zuzusehen, füllt er sich einmal je Paket aus vielen Runden, "
             f"anfangs in etwa {FUELL_S_START:g} s, alle {FUELL_SCHRITT} Ascensions etwas schneller "
             f"(zuletzt etwa {FUELL_S_ENDE:g} s). Danach ist er bei zu kurzen Runden voll "
             "und eine Welle pendelt langsam darin hin und her. Bis " + plain_simple(BLOCK_AB) + " Runden/s "
             f"wechselt das Bild in {frueh} Stufen aus . _ : # * (Muster, Komet, zwei Wellen), danach █ mit ▓-Welle; "
             "ab " + lauf + " Runden/s wird der Balken "
             "heller und ruhiger, bis er nur noch aus ░ besteht. Jeder Ring pendelt etwas anders, so laufen die Wellen auseinander und "
             "treffen sich ab und zu."),
        ("h", "Prestige"),
        ("", f"• Ab {plain_simple(PRESTIGE_MIN)} Punkten [p]: Punkte und Ringe fangen von vorn an. Dafür steigen "
             f"Prestige-Mult (×{plain_simple(PRESTIGE_BASE)} je Zehnerpotenz mehr Punkte) und Exponent dauerhaft."),
    ]
    if k["promotion"]:
        boni = ", ".join(f"{name} ({desc})" for _, name, desc in PROMOTIONS)
        z += [
            ("h", "Beförderung"),
            ("", f"• Ab Prestige-Mult ×{plain_simple(PROMOTION_MIN)}. Setzt Ringe, Punkte und Prestige zurück und gibt "
                 f"Erfahrung für einen von vier dauerhaften Boni: {boni}."),
            ("", "• Level L braucht insgesamt 2^L − 1 Erfahrung: Mehr Erfahrung hilft nur langsam."),
        ]
    if k["infinity"]:
        z += [
            ("h", "Unendlichkeit"),
            ("", f"• Bei {plain_simple(INF_LIMIT)} Punkten ist ein Durchlauf am Ende. [u] setzt Ringe und Prestige "
                 "zurück und gibt Unendlichkeits-Punkte (UP). Beförderungs-Erfahrung, Generatoren und "
                 "Energie bleiben."),
            ("", "• Wer an der Grenze wartet, bekommt langsam mehr UP (+50 % nach 4 Stunden, höchstens ×2). "
                 "Öfter [u] zu drücken bringt fast immer mehr."),
            ("", "• Mit UP kauft man Upgrades (vor allem Automatik) und Generatoren. Generator 1 erzeugt "
                 "Energie, jeder weitere den vorigen. Energie verstärkt den Mult-Zuwachs aller Ringe."),
        ]
        if k["challenges"]:
            z.append(("", "• Herausforderungen: ein Durchlauf bis zur Grenze mit Erschwernis. Jede "
                          "geschaffte gibt eine dauerhafte Belohnung und +1 UP pro Unendlichkeit."))
    if k["grenzbruch"]:
        z += [
            ("h", "Grenzbruch"),
            ("", "• Punkte wachsen über die Grenze hinaus; [u] geht ab der Grenze jederzeit und gibt "
                 "mehr UP, je mehr Stellen die Punkte haben."),
            ("", "• Wiederholbare Upgrades (↻) lassen sich beliebig oft kaufen, jeder Kauf macht den "
                 "nächsten deutlich teurer. Für Prestige zählen Punkte über der Grenze nur gedämpft."),
        ]
    if k["urknall"]:
        z += [
            ("h", "Urknall"),
            ("", "• Mit den Urknalls (ab 1, 2, 3, 5, 8, 12) kommen 6 weitere Ringe (Nebel bis Kern): teurer, aber "
                 "mit ×3 bis ×1000 auf ihren Mult-Zuwachs. Wählen mit [↑↓], kaufen mit [Enter]."),
            ("", f"• Ab {plain_simple(URKNALL_MIN)} Punkten nach dem Grenzbruch [k]. Setzt fast alles zurück "
                 "(auch UP, Upgrades, Generatoren, Herausforderungen, Beförderungen) und gibt Funken "
                 "für den Funken-Baum."),
            ("", "• Konstellationen (Ansicht Sterne) lassen sich nur bis zur ersten Unendlichkeit nach "
                 "einem Urknall wählen. Sind Plätze frei, wartet die Auto-Unendlichkeit bis zu 2 Minuten. "
                 "Danach merkt [Enter] sie für den nächsten Durchlauf vor (→✦), sie gelten ab dem nächsten Urknall."),
            ("", "• Urknall-Herausforderungen starten jederzeit. Nach der ersten Unendlichkeit setzt der "
                 "Start den ganzen Urknall-Durchlauf zurück (ohne Funken)."),
            ("h", "Sternenschmiede"),
            ("", f"• Schmieden (Ansicht Schmiede) kosten Funken, die erste {plain_simple(ur.SCHMIEDE_KOSTEN)}, jede "
                 f"weitere etwa ×{plain_simple(ur.SCHMIEDE_FAKTOR)}. Sie bleiben über den Urknall."),
            ("", f"• Jede Schmiede macht Asche: {str(ur.ASCHE_RATE).replace(".", ",")} × (Stellen des besten Punktestands im "
                 f"laufenden Urknall-Durchlauf / 1000)^{ur.ASCHE_POWER:g} pro Sekunde."),
            ("", f"• Mit Asche veredelst du Ringe (Ring-Mult hoch 1 + {str(ur.VEREDEL_STUFE).replace(".", ",")} je Stufe) und kaufst "
                 "weitere Stufen von Upgrades (beliebig oft, schnell teurer). Beides bleibt für immer."),
            ("", "• Funken-Knoten Blasebalg: Auto-Schmiede. Sie baut erst, wenn alle Funken-Knoten gekauft sind."),
        ]
    if k["infinity"]:
        z += [
            ("h", "Automatik"),
            ("", f"• Die Automatik entscheidet im Takt von {plain_simple(AUTO_TAKT)} s Spielzeit, unabhängig von "
                 "der Bildrate. Reihenfolge: Urknall, Schmiede, Upgrades, Unendlichkeit, Beförderung, Prestige, "
                 "Ascension, Kauf. Was zurücksetzt, beendet die Runde: Von Urknall, Unendlichkeit, Beförderung "
                 "und Prestige zündet höchstens eine pro Sekunde, und zwar die erste in dieser Reihenfolge."),
            ("", "• Mit [+]/[-] stellst du ein, wann Prestige, Beförderung, Unendlichkeit (nach dem Grenzbruch) "
                 "und Urknall auslösen. Je höher, desto später – und desto seltener setzen sie die anderen zurück."),
            ("", "• Diagramm „Wer zündet zuerst?“ unter der Liste (bei genug Fensterhöhe): wie nah jede an ihrer "
                 "Schwelle ist, 100 % = löst aus; P/B/∞/U markieren, wo eine gezündet hat. Bricht eine Kurve "
                 "immer bei P oder B ein, kommt sie nie bis 100 %: Prestige bzw. Beförderung setzen die Punkte "
                 "vorher zurück. Gemessen wird nur, solange die Ansicht offen ist."),
        ]
        if k["urknall"]:
            z += [
                ("", "• Auto-Urknall vergleicht mit dem Gewinn des letzten Urknalls (×1 = mindestens gleich viele "
                     "Funken). Die Funken richten sich nach dem besten Punktestand im laufenden Urknall-Durchlauf: "
                     "Prestige, Beförderung und Unendlichkeit lassen sie nicht mehr fallen."),
                ("", "• Löst Auto-Urknall nie aus, war der letzte Urknall zu groß (z. B. nach langer Zeit oder mit "
                     "anderen Einstellungen). Dann einmal auf ×0,1 (oder ×0,01) senken: Der nächste Urknall wird "
                     "die neue Messlatte, danach wieder ×1. Die Zeile unter Auto-Urknall zeigt „jetzt“ und "
                     "„nötig“. Auto-Prestige höher stellen hilft auch: Die Punkte steigen länger."),
            ]
    z += [
        ("h", "Allgemein"),
        ("", "• Aktionen, die zurücksetzen, brauchen Bestätigung: Taste zweimal drücken."),
        ("", f"• Gespeichert wird automatisch. Beim Start wird die Zeit seit dem letzten Speichern "
             f"nachgerechnet, höchstens {OFFLINE_MAX_SECONDS // 3600} Stunden."),
        ("", "• Zahlen: 1,234e  56 bedeutet 1,234 · 10^56. Das Komma steht immer an derselben Stelle."),
    ]
    return z


def _tasten(global_help: str, views: list[tuple[str, str]]) -> list[Zeile]:
    """Tasten aus den Hilfezeilen der Oberfläche, damit nichts doppelt gepflegt wird."""
    def eintraege(text: str) -> list[Zeile]:
        paare = re.findall(r"((?:\[[^\]]+\]/?)+)\s+([^\[]+)", text)
        return [("", f"  {k:<14} {t.strip()}") for k, t in paare]

    z: list[Zeile] = [("h", "Überall")]
    z += eintraege("[?]/[h] Hilfe öffnen/schließen  [Shift+Tab] vorige Ansicht  " + global_help)
    for titel, hilfe in views:
        z.append(("h", titel))
        z += eintraege(hilfe)
    return z


def _meilensteine(g: Game) -> list[Zeile]:
    bedingung = {
        "prestige": f"ab {plain_simple(PRESTIGE_MIN)} Punkten [p]",
        "promotion": f"Prestige-Mult ×{plain_simple(PROMOTION_MIN)}, dann befördern",
        "infinity": f"{plain_simple(INF_LIMIT)} Punkte, dann [u]",
        "challenges": "alle Herausforderungen schaffen",
        "grenzbruch": f"Upgrade „Grenzbruch“ für {plain_simple(UPGRADE_BY_KEY['grenzbruch'].cost)} UP",
        "urknall": f"{plain_simple(URKNALL_MIN)} Punkte nach dem Grenzbruch, dann [k]",
    }
    ziel = erreicht(g)
    k = bekannt(g)
    sichtbar = {"prestige": True, "promotion": True, "infinity": k["promotion"],
                "challenges": k["challenges"], "grenzbruch": k["infinity"], "urknall": k["grenzbruch"]}
    z: list[Zeile] = [("h", "Ziele")]
    naechstes = True
    for key, name in EVENTS:
        if key in g.events or ziel[key]:
            zeit = f"nach {plain_time(g.events[key])}" if key in g.events else ""
            z.append(("ok", f"  ✓ {name:<24} {zeit}".rstrip()))
        elif sichtbar[key] or naechstes:
            z.append(("", f"  → {name:<24} {bedingung[key]}"))
            naechstes = False
        else:
            z.append(("dim", "  · ???"))
    erste = ", ".join(str(m) for m in MILESTONE_FIRST)
    z += [
        ("h", "Ring-Meilensteine ★"),
        ("", f"  Bei {erste} und dann alle {MILESTONE_EVERY} gekauften Level eines Rings: "
             f"Runden/s ×{plain_simple(MILESTONE_SPEED)}. Ascension behält sie, Prestige setzt sie zurück. "
             "Spalte ★ zeigt die erreichten, „nächst.“ den nächsten."),
        ("h", "Ring-Kurven"),
        ("", "  Wie schnell ein Ring dreht, hängt nicht gleichmäßig vom Level ab, sondern von seiner Kurve "
             "über Level / Obergrenze. Rot legt früh los und flacht ab, Weiß bleibt lange langsam und zieht "
             "am Ende stark an; die Ringe dazwischen haben ihre Hochphase nacheinander. Über den ganzen "
             "Bereich gemittelt ist jeder Ring so schnell wie mit gleichmäßigem Anstieg. Die unterste Zeile "
             "der Ringe-Ansicht zeigt die Kurve des gewählten Rings und wo er gerade steht."),
    ]
    if k["urknall"]:
        z.append(("", "  Urknall-Ringe haben eigene Formen: Nebel Gompertz-Kurve, Komet Stufe, Nova Smootherstep, "
                      "Pulsar Welle, Quasar Hyperbel, Kern Teufelstreppe. Ihre Kurve läuft nicht über das Level, "
                      "sondern über die Zeit seit dem letzten Urknall: Direkt danach stehen sie still, nach einer "
                      "Stunde sind sie oben und bleiben dort. Über diese erste Stunde gemittelt sind sie so schnell "
                      "wie ohne Kurve."))
    if k["urknall"]:
        z.append(("h", f"Urknall-Meilensteine (Urknalls bisher: {g.urknalls})"))
        for m in MILESTONES:
            done = g.urknalls >= m.urknalls
            z.append(("ok" if done else "", f"  {'✓' if done else '·'} {m.urknalls:>3}  {m.text}"))
    return z


def _abzeichen(g: Game) -> list[Zeile]:
    k = bekannt(g)
    n = sum(1 for a in ABZEICHEN if g.abzeichen.get(a.key))
    z: list[Zeile] = [("", f"Erreicht: {n} von {len(ABZEICHEN)}. Sie bleiben für immer, auch nach jedem Zurücksetzen.")]
    gruppen = (("Ebenen", lambda a: a.stufen == 1 and not a.geheim),
               ("Stufen: Bronze / Silber / Gold", lambda a: a.stufen > 1),
               ("Besondere (geheim, bis du sie hast)", lambda a: a.geheim))
    for titel_, passt in gruppen:
        z.append(("h", titel_))
        for a in filter(passt, ABZEICHEN):
            stufe = g.abzeichen.get(a.key, 0)
            if stufe == 0 and (a.geheim or (a.ebene and not k[a.ebene])):
                z.append(("dim", "  · ???"))
                continue
            marke = ("✓ " + STUFEN[stufe - 1] if a.stufen > 1 else "✓") if stufe else ""
            z.append(("ok" if stufe else "", f"  {a.symbol} {a.name:<15} {a.bedingung:<52} {marke}".rstrip()))
    return z


def zeilen(seite: int, g: Game, width: int, global_help: str, views: list[tuple[str, str]]) -> list[Zeile]:
    """Fertig umbrochene Zeilen einer Seite, jede höchstens ``width`` Zeichen."""
    if seite == 0:
        roh = _regeln(g)
    elif seite == 1:
        roh = _tasten(global_help, views)
    elif seite == 2:
        roh = _meilensteine(g)
    else:
        roh = _abzeichen(g)
    out: list[Zeile] = []
    for stil, text in roh:
        if stil == "h" and out:
            out.append(("", ""))
        # Folgezeilen unter den Text nach Aufzählungszeichen bzw. Tastenspalte einrücken
        einzug = " " * re.match(r"\s*(?:[•✓→·]\s+(?:\d+\s+)?|\[\S*\s+)?", text).end()
        out +=[(stil, t) for t in textwrap.wrap(text, width, subsequent_indent=einzug) or [""]]
    return out
