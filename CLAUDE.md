# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Kreislauf Idle: ein Idle-/Incremental-Spiel für das Terminal (Python, curses).
Es ist ein eigenes Spiel mit eigenen Namen und Zahlen, inspiriert von Spielen
wie „Revolution Idle“, aber **keine Nachbildung**. Übernimm keine Namen, Werte
oder Texte aus bestehenden Spielen.

Sprache: Oberfläche, Kommentare, Docstrings, Commit-Nachrichten und Doku sind
**Deutsch**. Der Nutzer schreibt Deutsch.

## Befehle

```bash
python3 -m kreislauf                       # spielen (Standard: 4 Bilder/s)
python3 -m kreislauf --fps 2 --save x.json # eigener Spielstand, weniger CPU
python3 -m kreislauf --status              # Offline-Fortschritt verrechnen, Stand ausgeben
python3 -m kreislauf --pool ~/pool-klon    # Verbund: Fortschritt über ein Git-Repository teilen
python3 -m unittest discover -s tests      # alle Tests (~1 s; der Git-Test in test_pool.py braucht am längsten)
python3 -m unittest tests.test_game.PrestigeTests.test_prestige_resets_and_rewards  # ein Test
python3 -m kreislauf --reset               # Spielstand löschen, neu beginnen
python3 tools/referenz.py 18               # Referenzkurve neu erzeugen (~2 min)
python3 tools/desmos.py formeln            # Desmos-Ausdrücke; `daten` = Bot-Lauf als Tabelle (docs/desmos.md)
```

Standard-Spielstand: `$XDG_DATA_HOME/kreislauf-idle/save.json` (sonst
`~/.local/share/…`). Beim Testen immer `--save <kopie>` nutzen, nie den echten
Stand des Nutzers.

Keine Abhängigkeiten außer der Standardbibliothek (Python ≥ 3.10; unter
Windows zusätzlich `windows-curses`). Füge keine Pakete hinzu.

## Aufbau

| Datei | Inhalt |
|---|---|
| `kreislauf/game.py` | gesamte Spiellogik ohne Oberfläche: `Game`-Dataclass, Ringe, Prestige, Beförderung, Unendlichkeit, Grenzbruch, Urknall, Automatik, Speichern/Laden |
| `kreislauf/infinity.py` | Daten der Unendlichkeits-Ebene: Upgrades, Generatoren, Herausforderungen, wiederholbare Upgrades |
| `kreislauf/urknall.py` | Daten der Urknall-Ebene: Meilensteine, Funken-Baum, Konstellationen, Urknall-Herausforderungen, Sternenschmiede (Asche, Veredeln, zweite Stufen), Konstanten |
| `kreislauf/numbers.py` | `Decimal`-Kontext (prec 30, Emax 1e15) und **alle** Zahlenformate |
| `kreislauf/chronik.py` | Fortschrittswert, Verlauf (`History`), Referenz (`Reference`), Vorsprung zum Schatten |
| `kreislauf/diagramm.py` | Braille-Liniendiagramm und logarithmische Achse, ohne curses (testbar) |
| `kreislauf/abzeichen.py` | Abzeichen (Daten und Prüfungen, ohne Import von `game`) und die gemeinsamen Abfragen `erreicht()`/`bekannt()` für Ebenen |
| `kreislauf/hilfe.py` | Texte des Hilfe-Dialogs (`?`/`h`), Zahlen aus den Spielkonstanten, spätere Ebenen erst nach Freischaltung |
| `kreislauf/ui.py` | curses-Oberfläche: Klasse `App`, Ansichten, Tasten |
| `kreislauf/kurven.py` | Ring-Kurven: Grund-Ringe S-Kurven über Level / Obergrenze, Urknall-Ringe exotische Formen über die Zeit seit dem Urknall (1 h); auf gleiche Fläche normiert |
| `kreislauf/pool.py` | Verbund: Einträge `pool/<id>.json`, Git-Abgleich im Hintergrund-Thread (`Pool`) |
| `kreislauf/referenz.json` | mitgelieferte Referenzkurve (vom Bot erzeugt, nicht von Hand ändern) |
| `tools/referenz.py` | Referenz-Bot: `step()` ist die Strategie, auch für Balance-Simulationen |
| `tools/desmos.py` | Formeln (Zahlen aus den Spielkonstanten) und Bot-Daten aus `wirkung()` zum Einfügen in Desmos; Anleitung `docs/desmos.md` |
| `tests/test_game.py` | Unit-Tests (Logik, Zahlenformat, Speichern, Chronik, Urknall, Verbund-Boni) |
| `tests/test_kurven.py` | Ring-Kurven: Enden, Fläche, steigt nur, Form |
| `tests/test_pool.py` | Verbund-Dateien und Abgleich mit einem lokalen Bare-Repository |
| `docs/plan.md` | Stufenplan, Entscheidungen, Simulationsergebnisse, offene Ideen |
| `README.md` | Spieler-Doku: Steuerung, alle Formeln und Tabellen |

Ebenen von unten nach oben: Ringe → Prestige → Beförderung → Unendlichkeit (UP)
→ Grenzbruch (Punkte über 2^1024) → Urknall (Funken). Jede Ebene setzt die
darunterliegenden zurück; was bleibt, steht in den `_reset_*`-Methoden.

Quer dazu liegt der **Verbund** (`--pool`): Partner-Bonus auf Runden/s und Sog
(Mult-Zuwachs und UP), solange man hinter dem besten Partner liegt. `game.py`
kennt Git nicht: Die Oberfläche reicht den Schnappschuss über
`Game.set_partners()` weiter; `vb_speed`, `vb_gain`, `vb_up` werden einmal pro
Tick in `update_verbund()` berechnet und nicht gespeichert. Nur das normale
Spiel nimmt teil, der Roguelike-Lauf nicht; `oeffne(…, verbund=False)` vergisst
gespeicherte Partner.

### Muster in `game.py`

- **Alle Boni laufen durch `Game.modifiers()`** (Speed, Mult-Zuwachs,
  Aufstiegskraft, Exponent, Prestige-Faktor). Neue Boni dort einbauen, nicht
  verstreut. Ausnahmen mit eigener Stelle: `up_gain`, `promotion_xp_gain`,
  `promo_effects`, `gen_factor`, `energy_power`, `break_bonus`, `prestige_gain`,
  `funken_gain`, `apply_rules` (Ring-Regeln von Herausforderungen und „Schmied“).
- `has(key)` prüft Unendlichkeits-Upgrades **und** Funken-Knoten (Schlüssel
  sind eindeutig). `star(key)` prüft aktive Konstellationen, `u_done(key)`
  geschaffte Urknall-Herausforderungen.
- `tick(dt)` rechnet analytisch (Runden = int(Fortschritt + Speed·dt)), daher ist
  das Ergebnis fast unabhängig von der Bildrate. `automate()` läuft im festen Takt
  `AUTO_TAKT` (1 s Spielzeit, wie der Bot), nicht pro Bild: Spät steigt jeder Aufruf
  alle Ringe einmal auf, pro Bild hinge das Tempo sonst an der Bildrate.
- `ring_speed()` rechnet bei Grund-Ringen mit Obergrenze · `kurven.tempo_faktor(i, Level / Obergrenze)`
  statt mit dem Level, bei Urknall-Ringen mit Level · `kurven.zeit_faktor(i, urknall_time)`
  (Kurve über die Zeit seit dem Urknall, `URKNALL_DAUER` = 1 h; Ring-Kurven, `kurven.py`). Steilheit `S_STEIL` und Formstärke `FORM_STAERKE`
  lassen sich für Simulationen mit `kurven.neu_einstellen(k, w)` ändern; w = 0 ist linear.
- `catch_up()` (Offline) läuft in höchstens 2000 Schritten über höchstens 24 h.
- `buy_all()` nutzt einen Heap (wichtig für die CPU-Last bei voller Automatik).
- `wirkung()` zerlegt log10(Punkte/s) in die Teile der Formel (Kopfzeile, Verlauf
  mit `f`). Neue Boni, die einen eigenen Teil der Formel bilden, dort ergänzen. Der
  Verlauf (`wirkung_verlauf`) speichert Minutenmittel, abgetastet in `tick` einmal
  pro Sekunde.
- Diagramm „Wer zündet zuerst?“ (Ansicht Automatik): `tick` misst im Automatik-Takt
  `auto_fuellstand()` vor `automate()`, aber nur, wenn `auto_verlauf` eine deque ist. Die
  setzt `draw()` nur, solange die Ansicht „Automatik“ offen ist (sonst None, kein Aufwand).
- Abzeichen: `tick` ruft höchstens einmal pro Sekunde `pruefe_abzeichen()`; Stufen
  steigen nur (`vergib_abzeichen`), kein `_reset_*` fasst `abzeichen` an. Neue
  Abzeichen landen in `neue_abzeichen` (nicht gespeichert), die UI meldet sie.

## Harte Regeln

1. **Wenig CPU.** Richtwert unter 1 %; im Spätspiel sind 2–4 % in Ordnung (Entscheidung
   des Nutzers 2026-12-08, nicht übertreiben). Stand 2026-12-08 bei 4 Bildern/s, 120
   Spalten: neues Spiel ~0,6 %, nach 3 h ~1,6 %, Urknall 11 mit 15 Ringen ~2,7 % (vorher
   4,5 %; jetzt ~70 % in `draw()`); eine leere curses-Schleife mit ähnlich viel Text
   kostet allein ~0,6 %. Die Hauptschleife blockiert in `getch()` mit Timeout; nichts darf
   pro Bild teuer werden (keine Schleifen über den ganzen Verlauf, keine Simulation
   im UI). Rechnungen **einmal** machen und weitergeben statt mehrfach (z. B.
   `mods` einmal pro Bild in `draw()`, Käufe in Paketen). Teuer sind vor allem
   `Decimal`-Potenzen mit Kommazahl-Exponent (~100 µs, z. B. `prestige_gain`,
   `promotion_xp_gain`, `break_bonus`); nicht über float abkürzen (verschob
   Entscheidungen, Commit 5d63bda). Nach größeren Änderungen messen (siehe unten).
2. **Zahlen springen nicht.** Jede Zahl auf dem Bildschirm kommt aus
   `fmt()`, `fmt_int()` oder `fmt_time()` und ist genau `NUM_WIDTH` (12) Zeichen
   breit: 3 Stellen, Komma, 3 Nachkommastellen, Exponentenfeld `e` + 4 Stellen,
   z. B. `"  9,575e  47"`. Das Komma steht immer an derselben Stelle. Für
   Meldungstexte gibt es `plain()`, `plain_int()`, `plain_time()`. Spalten
   um diese Breiten herum ausrichten; dazu gibt es Tests.
3. **Große Zahlen sind `Decimal`.** Nie `float` für Punkte, Mults, UP, Funken.
   Floats in Decimal immer über `D(repr(x))` umwandeln. Runden/s ist `float`
   und auf `MAX_SPEED` (1e250) gedeckelt; Exponenten wie `1.5 ** n` vorher
   begrenzen (es gab schon einen `OverflowError`).
4. **Spielstände nie kaputt machen.** Beim neuen Feld: `to_dict` +
   `from_dict` mit Standardwert für alte Stände, `SAVE_VERSION` erhöhen
   (aktuell 16), Roundtrip- und Migrations-Test ergänzen. Gespeichert wird
   atomar über `os.replace`.
5. **Automatik darf keinen Fortschritt vernichten.** Beispiel: An der Grenze
   (vor dem Grenzbruch) setzt `automate()` nichts zurück, sonst ginge die
   Unendlichkeit verloren. Vorschauen (z. B. `up_gain`) müssen genau das zeigen,
   was die Aktion dann gibt.
6. **Gefährliche Aktionen brauchen Bestätigung** (zweimal drücken, `_confirmed`).

## Balance ändern

Balance wird **simuliert, nicht geraten**. Der Bot in `tools/referenz.py`
(`step(g, t, state)`) spielt in 1-s-Schritten. Für Experimente ein Skript im
Scratchpad schreiben, das `step` in einer Schleife aufruft, alle 30 min eine
Zeile ausgibt und Konstanten per Argument überschreibt (z. B.
`setattr(kreislauf.urknall, "URKNALL_LOG", D(3000))`; abgeleitete Konstanten
wie `URKNALL_MIN` und Importe in `game.py` mit ändern). Lange Läufe im
Hintergrund starten und einen Zwischenstand per `pickle` speichern, um spätere
Phasen ohne Vorlauf zu testen. 12 h Spielzeit dauern etwa 80 s Rechenzeit.

Bisherige Zielwerte (Referenz-Bot):

| Meilenstein | Spielzeit |
|---|---|
| erstes Prestige | ~4 min |
| erste Beförderung | ~13 min |
| erste Unendlichkeit | ~3 h 16 |
| Grenzbruch | ~6 h 44 |
| erster Urknall | ~8 h 38 |
| Urknall 2 / 3 / 4 / 5 | 12:35 / 14:32 / 16:06 / 17:25 (Ring-Kurven, Urknall-Ringe über die Zeit) |

Gelernte Lektionen:
- Exponentielle Rückkopplungen explodieren (Prestige über der Grenze ist deshalb
  gedämpft: nur √ der zusätzlichen Stellen zählen).
- Wiederholbare Upgrades haben Preise mit wachsendem Aufschlag
  (`REBUY_GROWTH`), sonst laufen sie davon.
- Beförderungs-Level sind logarithmisch in der Erfahrung (Level L braucht
  2^L − 1). Erfahrungs-Multiplikatoren sind daher fast wertlos; Boni wirken
  direkt auf Level.

**Nach jeder Balance-Änderung** die Referenz neu erzeugen
(`python3 tools/referenz.py 18`), sonst stimmt der Schatten nicht mehr. Ein
Test prüft, dass die Referenz steigt und alle Ereignisse aus `chronik.EVENTS`
enthält. Ergebnisse in `docs/plan.md` und der README nachtragen.

## Oberfläche prüfen

Unit-Tests decken die Oberfläche nicht ab. Zum Prüfen das Spiel in einem
Pseudo-Terminal starten und den Bildschirm mit `pyte` auswerten (nur zum Testen,
nicht ins Projekt):

```bash
pip install --target <scratchpad>/pylib pyte
```

Ablauf: `pty.fork()`, im Kind `python3 -m kreislauf --save <kopie>`, Fenster per
`TIOCSWINSZ` auf 120×24 setzen, Ausgabe in `pyte.Screen` füttern, Tasten als
Bytes schreiben (Tab `\t`, Shift-Tab `\x1b[Z`, Pfeil runter `\x1bOB`). Mehrere
Bilder aufnehmen und prüfen, dass die Kommas jeder Zeile in derselben Spalte
bleiben. Pfeiltasten nur als `\x1bOA`/`\x1bOB` (mit `\x1b[A` kommt kein
`KEY_UP` an). Scrollt eine Liste, zeigt pyte manchmal alte Zeilen stehen (curses verschiebt
Zeilen per Steuersequenz); im Zweifel `draw_<ansicht>()` mit einem Ersatz für `put` prüfen. Für Spielstände in späten Phasen einen Stand laden, Felder setzen
(`upgrades`, `score`, `urknalls`, …) und als JSON speichern.

CPU messen: dasselbe Pseudo-Terminal, nach dem Start 20 s laufen lassen und
`utime + stime` aus `/proc/<pid>/stat` vergleichen. Vorher `last_saved` im
kopierten Stand auf jetzt setzen, sonst rechnet jeder Lauf eine andere
Offline-Zeit nach. Im Terminal ist alles 2,5–3,5× langsamer als in einer engen
Schleife (der Prozess schläft zwischen den Bildern); Vergleiche alt/neu daher im
selben Aufbau.

Breite: Alles muss in **120 Spalten** passen. Die Reiter-Leiste wechselt auf
Kurznamen (`VIEW_SHORT`), wenn sie nicht passt; Fußzeile und Kopfzeile 3 sind
schon fast voll.
Ab `MAIN_W + 1 + SIDE_MIN` (161) Spalten zeichnet `draw()` die Ansicht nur bis
Spalte 120 (`self.clip`, Ansichten fragen die Breite über `self.width()` ab) und
rechts daneben das Fortschritts-Diagramm (`draw_seitendiagramm`). Das Diagramm
wird höchstens alle 5 s Spielzeit neu geplottet (`_diagramm_cache`).

## Neue Inhalte einbauen (Checkliste)

1. Daten in `infinity.py` bzw. `urknall.py` (Dataclass-Listen, Anzeige-Reihenfolge).
2. Wirkung in `game.py` (meist `modifiers()`), Reset-Verhalten in `_reset_*`.
3. Speichern/Laden + `SAVE_VERSION` + Migration.
4. Ansicht in `ui.py`: Eintrag in `VIEWS` und `VIEW_SHORT`, `visible_views()`,
   `view_size()`, `_key_<ansicht>()`, `draw_<ansicht>()`.
5. Tests, dann Simulation, dann Referenz neu erzeugen.
6. README (Spieler-Doku mit Formeln) und `docs/plan.md` aktualisieren.

## Stand und nächste Schritte

Stufen 1–4b sind fertig (siehe `docs/plan.md`). Offene Ideen dort:
- Fortschrittswert innerhalb eines Urknall-Durchlaufs ist fast flach (Kurve
  im Verlauf); Vorschlag: Fortschritt des laufenden Durchlaufs anteilig zählen.
- Urknall-Herausforderungen sind noch nicht per Simulation geprüft (vor allem
  „Einsamkeit“).
- Eventuell eine fünfte Stufe.

Arbeitsweise mit dem Nutzer: Größere Stufen erst planen und als Empfehlung
vorschlagen, dann bauen; Balance immer mit Simulationszahlen begründen.
