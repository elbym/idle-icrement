"""Inhalt des Hilfe-Dialogs (ohne curses, damit er testbar bleibt).

Zahlen kommen aus den Konstanten des Spiels, damit die Hilfe nach einer
Balance-Änderung nicht veraltet. Spätere Ebenen erscheinen erst, wenn sie
freigeschaltet sind.
"""

from __future__ import annotations

import re
import textwrap

from .chronik import EVENTS
from .diagramm import LAUF_STUFEN
from .game import (
    ASC_POWER,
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

SEITEN = ["Regeln", "Tasten", "Meilensteine"]
DIALOG_TASTEN = "[Tab]/[←→] Seite  [1-3] Seite wählen  [↑↓] blättern  [Esc]/[q]/[?] schließen"

Zeile = tuple[str, str]   # (Stil, Text); Stil: "h" Überschrift, "ok" erreicht, "dim" gedämpft, "" normal


def _bekannt(g: Game) -> dict[str, bool]:
    """Ebenen, die der Spieler schon erreicht hat (auch wenn ein Urknall sie zurückgesetzt hat)."""
    alt = g.urknalls > 0  # wer einen Urknall hatte, kennt alles darunter
    return {
        "promotion": alt or g.promotion_unlocked() or "promotion" in g.events,
        "infinity": alt or g.infinity_unlocked() or "infinity" in g.events,
        "challenges": alt or g.has("challenges") or bool(g.challenges_done),
        "grenzbruch": alt or g.broken() or "grenzbruch" in g.events,
        "urknall": g.urknall_unlocked(),
    }


def _regeln(g: Game) -> list[Zeile]:
    erste = ", ".join(str(m) for m in MILESTONE_FIRST)
    lauf = ", ".join(plain_simple(st[0]) for st in reversed(LAUF_STUFEN) if st[0])
    k = _bekannt(g)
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
        ("", "• Der Balken zeigt die laufende Runde. Ist eine Runde zu kurz, um zuzusehen, ist er voll "
             "und eine weiche Welle pendelt darin hin und her; ab " + lauf + " Runden/s wird der Balken "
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
            ("", f"• Ab {plain_simple(URKNALL_MIN)} Punkten nach dem Grenzbruch [k]. Setzt fast alles zurück "
                 "(auch UP, Upgrades, Generatoren, Herausforderungen, Beförderungen) und gibt Funken "
                 "für den Funken-Baum."),
            ("", "• Konstellationen (Ansicht Sterne) und Urknall-Herausforderungen lassen sich nur bis "
                 "zur ersten Unendlichkeit nach einem Urknall wählen."),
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
    # Erreicht laut Spielstand (für alte Stände ohne Zeitstempel in der Chronik)
    erreicht = {
        "prestige": g.prestiges > 0,
        "promotion": g.promotions > 0,
        "infinity": g.infinities > 0,
        "challenges": len(set(g.challenges_done)) >= len(CHALLENGES),
        "grenzbruch": g.broken(),
        "urknall": g.urknalls > 0,
    }
    k = _bekannt(g)
    sichtbar = {"prestige": True, "promotion": True, "infinity": k["promotion"],
                "challenges": k["challenges"], "grenzbruch": k["infinity"], "urknall": k["grenzbruch"]}
    z: list[Zeile] = [("h", "Ziele")]
    naechstes = True
    for key, name in EVENTS:
        if key in g.events or erreicht[key]:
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
    ]
    if k["urknall"]:
        z.append(("h", f"Urknall-Meilensteine (Urknalls bisher: {g.urknalls})"))
        for m in MILESTONES:
            done = g.urknalls >= m.urknalls
            z.append(("ok" if done else "", f"  {'✓' if done else '·'} {m.urknalls:>3}  {m.text}"))
    return z


def zeilen(seite: int, g: Game, width: int, global_help: str, views: list[tuple[str, str]]) -> list[Zeile]:
    """Fertig umbrochene Zeilen einer Seite, jede höchstens ``width`` Zeichen."""
    if seite == 0:
        roh = _regeln(g)
    elif seite == 1:
        roh = _tasten(global_help, views)
    else:
        roh = _meilensteine(g)
    out: list[Zeile] = []
    for stil, text in roh:
        if stil == "h" and out:
            out.append(("", ""))
        # Folgezeilen unter den Text nach Aufzählungszeichen bzw. Tastenspalte einrücken
        einzug = " " * re.match(r"\s*(?:[•✓→·]\s+(?:\d+\s+)?|\[\S*\s+)?", text).end()
        out +=[(stil, t) for t in textwrap.wrap(text, width, subsequent_indent=einzug) or [""]]
    return out
