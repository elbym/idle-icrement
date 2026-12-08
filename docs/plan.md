# Ausbauplan

Stand der Stufen:

| Stufe | Inhalt | Status |
|---|---|---|
| 1 | Ringe, Ascension, Prestige | ✅ |
| 2 | Meilensteine, Beförderung | ✅ |
| 3 | Unendlichkeit: Upgrades, Automatik, Generatoren, Herausforderungen | ✅ |
| 4a | Grenzbruch: Punkte über 1,8e308, wiederholbare Upgrades | ✅ |
| – | Chronik und Schatten: eigener Verlauf als Kurve, Vergleich mit einer Referenz-Strategie | ✅ |
| 4b | Urknall: Funken, Meilensteine, Funken-Baum, Konstellationen, Urknall-Herausforderungen | ✅ |
| V | Verbund: mehrere Rechner teilen ihren Fortschritt über ein Git-Repository | ✅ |

Die Inhalte selbst (alle Werte, Knoten, Konstellationen) stehen in der README und
in `kreislauf/urknall.py`. Hier steht, warum es so gebaut ist.

## Stufe 4b: Urknall – Entscheidungen

Eine dritte Reset-Ebene über der Unendlichkeit. Sie soll sich anfühlen wie
der Schritt von Prestige zur Unendlichkeit: Man verliert viel, wird aber
spürbar schneller und bekommt neue Werkzeuge.

### Abweichungen vom ursprünglichen Plan (nach Simulation)

- **Schwelle 1e3000 statt 1e1000.** 1e1000 war schon eine Stunde nach dem
  Grenzbruch erreicht. Mit 1e3000 liegt der erste Urknall bei etwa 8,5 h
  Spielzeit (Grenzbruch bei 6,5 h), kurz bevor das Wachstum nach dem
  Grenzbruch abflacht.
- **Funken = 3 × (Stellen / 3000)⁴** statt `10^(Stellen/1000 − 1)`. So gibt
  schon der erste Urknall 3 Funken, genug für zwei Knoten.
- **Beförderungs-Boni wirken auf Level, nicht auf Erfahrung.** Level L braucht
  2^L Erfahrung, also bringt ×10 Erfahrung nur etwa +3 Level. „Lehrer“ gibt
  deshalb +10 Level je Bonus, „Gedächtnislos“ +5 Level. Erhalten bleibt ein
  Anteil der Level: die Hälfte ab dem ersten Urknall, drei Viertel mit dem
  Knoten „Erinnerung“, 90 % ab 12 Urknalls.
- **Einsamkeit: 6 statt 3 Ringe.** Mit 3 Ringen wäre 1e3000 vermutlich
  unerreichbar.
- **Gedächtnislos** sperrt nur die Beförderungs-Boni (kein zusätzliches
  Prestige-Limit), damit die Regel einfach bleibt.
- **Urknall-Herausforderungen und Konstellationen** sind nur bis zur ersten
  Unendlichkeit nach einem Urknall änderbar bzw. startbar. Die Konstellationen
  bleiben dadurch eine echte Entscheidung, und eine Herausforderung läuft immer
  über fast einen ganzen Urknall-Durchlauf.

### Simulation (Referenz-Strategie, `tools/referenz.py`)

| Durchlauf | Dauer | Funken insgesamt danach |
|---|---|---|
| bis 1. Urknall | 8 h 28 | 3 |
| 2 | ~4 h 45 | 6 |
| 3 | ~2 h 35 | 12 |
| 4 | ~2 h 15 | – |

Der Bot löst den Urknall aus, sobald sich die Funken verdoppeln würden
(Auto-Urknall-Schwelle ×1), kauft Knoten in Baum-Reihenfolge und belegt
Konstellationen in fester Reihenfolge (Lehrer, Läufer, Sammler, Schatz, …).
Urknall-Herausforderungen versucht er nicht.

## Stufe V: Verbund – Plan

> **Umgesetzt.** Was nach der Simulation anders ist als unten geplant, steht
> im Abschnitt „Stufe V: Ergebnis“ weiter unten.

Mehrere Rechner spielen jeweils ihr eigenes Spiel, melden ihren Fortschritt
aber in ein gemeinsames Git-Repository. Wer Partner hat, bekommt Boni. Die
Rechner verbinden sich nicht direkt miteinander, das Repository ist der
einzige Treffpunkt.

### Grundsätze

- **Freiwillig und abschaltbar.** Ohne `--pool` ändert sich nichts. Das
  Spiel speichert keine Zugangsdaten, es ruft nur `git` in einem Ordner auf,
  den der Spieler selbst geklont hat.
- **Das Netz darf nie stören.** Ohne Netz, ohne Anmeldung oder ohne `git`
  rechnet das Spiel mit dem letzten bekannten Stand weiter. Kein Hängen, kein
  Absturz, kein Passwort-Dialog (`GIT_TERMINAL_PROMPT=0`, Zeitlimit je Befehl).
- **Kein Fortschritt geht verloren** (Regel 5). Der Verbund gibt nur
  Faktoren, er setzt nie etwas zurück. Fallen Partner weg, wird man nur
  langsamer.
- **Keine Rückkopplung, die explodiert.** Der starke Teil des Bonus wirkt nur
  als **Sog**: Er zieht Rechner nach, die hinter dem besten Partner liegen,
  und verschwindet, sobald sie aufgeholt haben. Das ist eine negative
  Rückkopplung und damit von sich aus stabil. Der Vorderste bekommt nur den
  kleinen Partner-Bonus.

### Ablage im Repository

Jeder Rechner schreibt **nur seine eigene Datei**. Dadurch gibt es beim
Zusammenführen nie Konflikte.

```
pool/
  a3f9c2e1.json
  77c1b0d4.json
```

```json
{"v": 1, "id": "a3f9c2e1", "name": "Laptop", "fortschritt": 1234.567,
 "urknalls": 3, "spielzeit": 98765.0, "zeit": 1765190000}
```

- `id`: 8 Hex-Zeichen, beim ersten Start mit `--pool` zufällig erzeugt und im
  Spielstand gespeichert.
- `name`: Anzeigename, Standard `Rechner-<id>`, änderbar mit `--name`. Er steht
  für alle Partner lesbar im Repository, deshalb nicht automatisch der
  Hostname.
- `fortschritt`: `Game.progress()` – derselbe Wert wie in Chronik und
  Schatten. Er steigt nur, ist logarithmisch und auf allen Rechnern
  vergleichbar.
- `zeit`: Unix-Zeit des Eintrags. Ein Partner gilt als **aktiv**, wenn sein
  Eintrag höchstens 24 h alt ist.

### Abgleich (`kreislauf/pool.py`, neu)

Ein Hintergrund-Thread, alle `POOL_INTERVAL` = 300 s:

1. `git pull --rebase -q`
2. eigene Datei atomar schreiben (`os.replace`)
3. `git add`, `git commit -q` (nur wenn sich etwas geändert hat)
4. `git push -q`. Wird der Push abgelehnt, weil ein anderer Rechner schneller
   war: zurück zu 1, höchstens dreimal.
5. alle Dateien in `pool/` lesen und daraus einen **Schnappschuss** bauen.

Der Schnappschuss ist eine kleine Liste `(id, name, fortschritt, urknalls,
zeit)`. Er liegt hinter einem Lock, das Spiel liest nur ihn. Pro Bild läuft
also nichts Teures (Regel 1). Beim Beenden gibt es einen letzten Abgleich mit
kurzem Zeitlimit.

Robustheit:
- Jeder `git`-Aufruf mit `timeout=60` und `GIT_TERMINAL_PROMPT=0`.
- Kaputte oder fremde Dateien werden übersprungen, nicht gemeldet.
- Den letzten Fehler („kein Netz“, „Push abgelehnt“, …) und die Zeit des
  letzten erfolgreichen Abgleichs zeigt die Verbund-Ansicht an.
- `game.py` importiert weder `subprocess` noch `pool.py`. Die Oberfläche
  reicht den Schnappschuss an `Game.partners` weiter. So bleibt die
  Spiellogik ohne Git testbar.

### Formeln (Startwerte, werden per Simulation eingestellt)

Mit `n` = Anzahl aktiver Partner (ohne sich selbst), `F` = eigener Fortschritt
und `F*` = höchster Fortschritt eines aktiven Partners:

| Bonus | Wirkung | Startwert |
|---|---|---|
| Partner-Bonus | Runden/s × (1 + `VB_PARTNER` · min(n, `VB_MAX_N`)) | `VB_PARTNER` = 0,5, `VB_MAX_N` = 4 → höchstens ×3 |
| Sog | Ertrag × 10^(`VB_SOG` · min(Δ, `VB_SOG_MAX`)), Δ = max(0, F* − F) | `VB_SOG` = 0,05, `VB_SOG_MAX` = 400 |

- Beide Boni laufen durch `Game.modifiers()`: der Partner-Bonus auf `speed`,
  der Sog auf `gain` (als `Decimal`, Exponent vorher begrenzt, Regel 3).
- Δ ist gedeckelt. Ein gefälschter Eintrag mit absurd hohem Fortschritt gibt
  deshalb höchstens den vollen Sog, nicht mehr.
- Offline (`catch_up`) gilt der zuletzt bekannte Schnappschuss. Weil der Sog
  bei jedem Schritt mit dem eigenen, wachsenden `F` neu berechnet wird, hört
  er auch offline von selbst auf, sobald man aufgeholt hat.

### Spielstand

`SAVE_VERSION` 7:
- `pool_id` (Standard `""`; wird beim ersten Start mit `--pool` vergeben)
- `partners`: letzter Schnappschuss (Standard `[]`), damit `--status` und der
  Offline-Fortschritt ohne Netz denselben Bonus rechnen

Dazu Roundtrip- und Migrations-Test.

### Oberfläche und Befehle

- `python3 -m kreislauf --pool ~/kreislauf-pool [--name Laptop]`
- Neue Ansicht **Verbund** (Kurzname „Verb.“), nur sichtbar mit `--pool`:
  Tabelle der Partner (Name, Fortschritt, Urknalls, zuletzt gesehen), eigener
  Partner-Bonus und Sog, Zeit des letzten Abgleichs, letzter Fehler. Taste
  `[s]` gleicht sofort ab. Alle Zahlen über `fmt()`/`fmt_time()` (Regel 2).
- Chronik/Schatten: Die Referenz bleibt eine Einzelspieler-Kurve. Ist der
  Verbund aktiv, steht ein Hinweis „Verbund aktiv“ neben dem Vorsprung, damit
  der Vergleich nicht täuscht.
- README: Abschnitt „Verbund“ mit Einrichtung (privates Repository anlegen,
  auf jedem Rechner klonen, Schreibzugriff per SSH-Schlüssel oder Token,
  Start mit `--pool`) und den Formeln.

### Tests

- `tests/test_game.py`: Formeln (n = 0 ändert nichts, Deckel für n und Δ, Sog
  nur bei Rückstand), Speichern/Laden, Migration von Version 6.
- `tests/test_pool.py`: Lesen und Prüfen der Dateien, Aussortieren alter und
  kaputter Einträge. Ein Integrationstest mit einem lokalen `git init --bare`
  und zwei Klonen prüft gleichzeitiges Schreiben ohne Konflikt. Er dauert
  länger als die übrigen Tests und wird übersprungen, wenn `git` fehlt.

### Simulation

Ein Skript im Scratchpad lässt 2–4 Bots (`tools/referenz.py`, `step`) im
Gleichschritt laufen. Alle 300 s Spielzeit tauschen sie Schnappschüsse aus,
so wie es das Repository täte. Konstanten werden per Argument überschrieben,
Zwischenstände per `pickle` gespeichert. Ein Bot für 12 h braucht etwa
25–30 min Rechenzeit, drei Bots also gut 1,5 h; die Läufe laufen deshalb im
Hintergrund.

Fälle:
1. Zwei Rechner starten gleichzeitig.
2. Ein Neuling stößt zu einem Partner, der schon einen Urknall hinter sich hat.
3. Vier Rechner, versetzt, einer spielt nur 8 h am Tag.
4. Dauerlauf über 48 h: Wächst irgendetwas ohne Grenze?

Zielwerte (Vorschlag, vor dem Bau abzustimmen):

| Fall | ohne Verbund | Ziel mit Verbund |
|---|---|---|
| Neuling → erste Unendlichkeit | ~3 h 10 | ~1 h |
| Neuling → erster Urknall | ~8 h 30 | ~3–4 h |
| Vorderster mit 2 Partnern → erster Urknall | ~8 h 30 | ~6 h 30 (−25 %) |
| Neuling überholt den Partner | – | nie allein durch den Sog |

### Bauschritte

1. `pool.py` mit Tests (ohne Spiel-Anbindung)
2. `Game.partners`, Boni in `modifiers()`, Spielstand Version 7
3. Ansicht „Verbund“, `--pool`/`--name`, Hinweis in der Chronik
4. Simulation, Konstanten einstellen
5. README und dieser Plan; die Referenzkurve bleibt unverändert (ohne Verbund)
6. Messung: CPU mit `--pool` (Ziel weiterhin unter 1 %), Breite 120 Spalten

### Offene Entscheidungen

- **Mehrere Instanzen auf einem Rechner.** Nichts hindert jemanden daran, vier
  Spielstände auf demselben Rechner mit `--pool` zu starten und so den vollen
  Partner-Bonus zu bekommen. Verhindern lässt sich das kaum. Vorschlag:
  hinnehmen; es ist ein Spiel unter Freunden.
- **Wie stark?** Der Plan legt das Gewicht bewusst auf den Sog (Aufholen)
  statt auf einen großen Dauer-Bonus für alle. Soll der Vorderste mehr
  bekommen, wäre ein Ausbau denkbar: Verbund-Meilensteine nach der Summe der
  Urknalls aller Partner, mit dauerhaften kleinen Boni.
- **Gemeinsame Herausforderungen** (z. B. „alle Partner schaffen Einsamkeit“)
  als spätere Erweiterung.

## Stufe V: Ergebnis

### Abweichungen vom Plan (nach Simulation)

- **Sog als Anteil statt pro Punkt.** s = min(Rückstand, 400) / 400.
  Mult-Zuwachs × 10^s (höchstens ×10 statt ×10^20) und **zusätzlich
  UP × (1 + 2·s)**. Nach dem Grenzbruch springt der Fortschrittswert auf über
  3000, ein Neuling liegt also fast die ganze Zeit mehr als 400 zurück, und der
  Sog wirkt voll. Ein Sog nur auf den Ertrag brachte die erste Unendlichkeit
  schnell, den Urknall aber kaum: Der Engpass ist die Zeit zwischen erster
  Unendlichkeit und Grenzbruch (1000 UP bei etwa 10 UP je Unendlichkeit).
  Deshalb wirkt der Sog auch auf die UP.
- **Partner-Bonus 0,75 statt 0,5.** Mehr Tempo bringt spät im Spiel wenig;
  selbst ×3 mit zwei Partnern bleibt bei −21 %. Die geplanten −25 % für zwei
  Partner sind erst mit vier Partnern erreicht (−24 %).
- **Überholen.** Ein Neuling kann den Partner knapp überholen (Fortschritt
  kommt in Sprüngen, z. B. beim Urknall). Danach zieht der Sog den anderen
  nach. Die beiden wechseln sich an der Spitze ab, ohne sich aufzuschaukeln.
- Die Simulation ist viel schneller als in CLAUDE.md geschätzt: 9 h Spielzeit
  in etwa 30 s, 48 h mit zwei gekoppelten Bots in knapp 8 min.

### Simulation (Referenz-Strategie, Partner alle 300 s abgeglichen)

Neuling, Partner folgt der Referenzkurve um eine feste Zeit voraus
(Sog-Stellen / UP-Faktor):

| Sog | Partner voraus | erste Unendlichkeit | Grenzbruch | erster Urknall |
|---|---|---|---|---|
| ohne Verbund | – | 3 h 10 | 6 h 32 | 8 h 28 |
| ×10 nur Ertrag | 9 h | 0 h 51 | 3 h 48 | 5 h 30 |
| ×100 nur Ertrag | 9 h | 0 h 27 | 3 h 09 | 5 h 08 |
| ×10⁴ nur Ertrag | 9 h | 0 h 16 | 2 h 53 | 4 h 29 |
| **×10, UP ×3** | 9 h | **0 h 51** | **1 h 59** | **3 h 42** |
| ×10, UP ×6 | 9 h | 0 h 51 | 1 h 26 | 3 h 17 |
| ×10, UP ×11 | 9 h | 0 h 51 | 1 h 10 | 3 h 00 |
| **×10, UP ×3** | 3 h | 1 h 11 | 3 h 52 | 5 h 23 |

Gleichzeitiger Start, alle gleichauf (nur Partner-Bonus), erster Urknall:

| Bonus je Partner | 1 Partner | 2 Partner | 4 Partner |
|---|---|---|---|
| 0,5 | – | 7 h 08 (−16 %) | – |
| **0,75** | 6 h 56 (−18 %) | 6 h 47 (−20 %) | 6 h 28 (−24 %) |
| 1,0 | – | 6 h 41 (−21 %) | – |

Dauerlauf 48 h, zwei echte Bots, der zweite startet 3 h später:

| Spielzeit | allein | Rechner A | Rechner B (ab 3 h) |
|---|---|---|---|
| 9 h | 3564 (1 Urknall) | 3543 (1) | 3604 (1) |
| 24 h | 5087 (4) | 5142 (4) | 5176 (4) |
| 48 h | 5210 (4) | 5294 (4) | 5467 (5) |

Kein Wert wächst ohne Grenze. Rechner A erreicht den ersten Urknall nach
7 h 49 (allein 8 h 28), Rechner B nach 5 h 30 eigener Spielzeit.

CPU mit `--pool`: 0,6 % (ohne 0,45 %; gemessen, während nebenher Simulationen
liefen). Der Abgleich läuft nur alle 5 Minuten.

Die Referenzkurve bleibt unverändert: Sie beschreibt das Spiel ohne Verbund.

## Offene Ideen

- Urknall-Herausforderungen per Simulation prüfen (vor allem „Einsamkeit“).
- Der Fortschrittswert der Chronik ist innerhalb eines Urknall-Durchlaufs fast
  flach, weil Rekord und Funken erst am Ende wachsen. Eine Idee: Fortschritt des
  laufenden Durchlaufs (Stellen im Durchlauf / 3000) als Bruchteil eines
  Funkens mitzählen.
- Eine fünfte Ebene, falls gewünscht; die Reiter-Leiste hat Kurznamen und
  verträgt noch eine Ansicht (Verbund belegt jetzt einen Platz).
- Verbund: Meilensteine nach der Summe aller Urknalls im Pool, gemeinsame
  Herausforderungen.
