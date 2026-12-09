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
| 5 | Abzeichen: 20 Stück über dem unteren Trennstrich, Liste in der Hilfe | ✅ |
| 6 | Verbund: mehrere Rechner teilen ihren Fortschritt über ein Git-Repository | ✅ |
| 7 | Ring-Kurven: jeder Ring dreht nach einer eigenen Kurve über Level / Obergrenze | ✅ |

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
- **Auto-Unendlichkeit wartet auf freie Sterne** (2026-12-08): Sie löste nach dem
  Urknall in Sekundenbruchteilen aus, das Fenster für die Konstellationen war
  praktisch zu (ein echter Stand hatte 1 von 3 Plätzen belegt). Jetzt wartet sie bis
  zu `STAR_GRACE` (120 s), solange Plätze frei sind; Kopfzeile 3 zeigt „☆ Sterne frei“.
  Ein Zeitlimit statt „warten, bis belegt“, damit offline nichts stillsteht.
- **Urknall-Ringe** (2026-12-08): 6 Ringe nach dem ersten Urknall (Nebel 1e40/1,58/×3 …
  Kern 1e190/1,78/×1000 auf den Mult-Zuwachs). Simulation (Referenz-Bot, 18 h):

  | Urknall | ohne | ×3 … ×1000 | ×10 … ×1e6 |
  |---|---|---|---|
  | 2 | 13:06 | 12:02 | 11:58 |
  | 3 | 15:35 | 13:39 | 13:27 |
  | 4 | 17:40 | 14:52 | 14:35 |
  | 5–7 | – | 15:51 / 16:44 / 17:40 | 15:31 / 16:25 / 17:19 |

  Die Faktoren ändern wenig; die Wirkung kommt von den 6 weiteren Faktoren im
  Produkt der Ring-Mults (hoch Exponent). Durchläufe pendeln sich bei ~55 min ein.
  Hebel für langsamer: höhere Grundkosten, nicht kleinere Faktoren.
- **Urknall-Ringe über Meilensteine** (2026-12-08): Feste Punkte-Kosten bremsten die
  Ringe spät kaum (ein Prestige-Lauf dauert dann Sekunden). Jetzt gibt es Nebel ab 1,
  Komet ab 2, Nova ab 3, Pulsar ab 5, Quasar ab 8 und Kern ab 12 Urknalls (Grundkosten
  1e300 … 1e2500, Kostenfaktor 2 … 20). Referenz und Simulation stehen noch aus.
- **Warten an der Grenze** (2026-12-08): Vor dem Grenzbruch wächst der UP-Gewinn, solange
  der Durchlauf an der Grenze steht: × (1 + t / (`GRENZ_WARTEN` + t)), `GRENZ_WARTEN` = 4 h,
  höchstens ×2. Damit sieht man, dass etwas passiert. Warten lohnt sich nur, wenn eine
  Unendlichkeit länger als 4 h dauern würde (Faktor − 1 < t / 4 h); die erste dauert ~3 h 10,
  danach viel weniger. Gezählt wird erst ab dem Bild nach dem Erreichen der Grenze, daher
  ändert sich für Auto-Unendlichkeit und den Referenz-Bot nichts. Spielstand Version 12.
- **Urknall-Herausforderungen jederzeit** (2026-12-08): Bis zur ersten Unendlichkeit nach
  einem Urknall setzt der Start wie bisher Ringe und Prestige zurück, danach den ganzen
  Urknall-Durchlauf (`_reset_urknall`, ohne Funken, Urknall-Zähler bleibt). So bleibt es
  ein ganzer Durchlauf mit Erschwernis. Ist der Urknall schon möglich, warnt die Bestätigung.
- **Geduld wächst mit** (2026-12-08): Der Teil „Zeit“ war √(1 + Minuten) und spät
  bedeutungslos (0,01 von ~3800 Stellen, Prestige alle paar Sekunden). Jetzt
  max(√(1 + m), Prestige-Mult^(0,05 · log2(1 + m))). Simulation ab einem Stand nach dem
  6. Urknall, 2 h, Auto-Prestige ×1e9, Auto-∞ ×100, Auto-Urknall ×1: Funken 315 → 1171
  statt → 1025 (+14 %). Referenz-Bot (Prestige bei ×20) fast unverändert: Urknall 1–5 bei
  8:27 / 12:54 / 14:57 / 16:31 / 17:56 statt 8:28 / 12:56 / 15:06 / 16:39 / 17:57.
- **Automatik-Schwellen** (Simulation, gleicher Stand, 2 h): Auto-Urknall ×100 löst nie
  aus, der Durchlauf steht bei ~1e7000 (Funken +0). ×2: ein Urknall, dann Stillstand
  (+112). ×1: alle ~10 min ~60 Funken (+710). „Bei bester Funken-Rate“ löst sofort mit
  6 Funken aus (+84). Auto-∞ ×1 statt ×100: +237 statt +710; Prestige ×1e3: +487,
  ×1e30: +230. Funken wachsen linear, nicht exponentiell.
- **Sternenschmiede** (2026-12-08, Spielstand Version 13): Funken → Schmieden → Asche;
  Asche für Veredeln (Ring-Mult^(1 + 0,1·Stufe)) und zweite Stufen von Upgrades. Asche/s
  hängt am Rekord des laufenden Urknall-Durchlaufs, nicht am Allzeit-Rekord (der stünde
  bei Stillstand fest und belohnte Warten). Simulation ab dem Stand nach dem 6. Urknall,
  Auto-Urknall ×1, Funken insgesamt:

  | Variante | 2 h | 4 h | 6 h | 9,5 h |
  |---|---|---|---|---|
  | ohne Schmiede | 1171 | 3538 | 7549 | ~15 600 |
  | Rate 0,01, Veredeln 0,1 | 1209 | 4325 | 9143 | – |
  | Rate 0,01, Veredeln 0,2 | 1179 | 4870 | 11 230 | – |
  | **Rate 0,1, Veredeln 0,1** | 1427 | 5281 | 12 940 | 45 660 |
  | Rate 0,1, Veredeln 0,2 | 1393 | 8367 | 29 630 | – |

  Gewählt: Rate 0,1, Veredeln 0,1. Ohne Schmiede bleibt der Gewinn pro Urknall bei ~376
  stehen, mit ihr wächst er weiter (1,5k → 1,8k in 30 min bei 9 h), ohne zu explodieren.
  Der Referenz-Bot erreicht die Schmiede in 18 h nicht (24 Funken, Knoten kosten 126).
- **CPU** (2026-12-08): Direkt nach einem Urknall (Prestige fast jede Sekunde) lag das Spiel
  bei ~11 %. buy_all kaufte ~2400 Level einzeln pro Bild; jetzt nach 64 Einzelkäufen der Rest
  bis zu einer Preisschwelle (über float-Logarithmen gesucht). Prestige-Gewinn, Energie,
  Geduld und Sammler rechnen über float-Logarithmen. Jetzt ~3 %.
- **Sterne vormerken** (2026-12-08, Spielstand Version 14): Ist die Auswahl festgelegt,
  merkt [Enter] Konstellationen für den nächsten Durchlauf vor (`stars_next`); `_reset_urknall`
  übernimmt sie (Anzeige-Reihenfolge, so viele wie Plätze). Grund: Das Zeitfenster bis zur
  ersten Unendlichkeit ist spät nur Sekunden lang.
- **Auto-Upgrade** (2026-12-08): UP-Upgrade nach dem Grenzbruch (5000 UP), bleibt beim
  Urknall. Kauft wie der Referenz-Bot: Upgrades in Listen-Reihenfolge, dann wiederholbare
  (günstigstes zuerst). Der Bot kaufte das ohnehin selbst, die Balance bleibt.
- **Auto-Generatoren** (2026-12-09): UP-Upgrade nach „Generatoren“ (10 UP), bleibt beim
  Urknall. Kauft nach den Upgrades mit den übrigen UP Generatoren (günstigster zuerst), wie
  der Bot. Referenz neu: Meilensteine unverändert.
- **Ringe flackern nicht** (2026-12-08): Spät löst Prestige alle 1–5 s aus und setzt die
  Ringe zurück. Statt „Ewiger Kreise“ (Spielregel) nur die Anzeige: bis `RING_HALT` (10 s)
  nach dem Zurücksetzen zeigt jede Zeile den weiteren Stand aus „vorher“ und „jetzt“
  (Ascensions, dann Level), Ringe von vorher bleiben in der Liste.
- **Referenz neu** (2026-12-08, nach Urknall-Ringen über Meilensteine, Geduld, Auto-Upgrade,
  Schmiede): Prestige 0:04, Beförderung 0:12, Unendlichkeit 3:09, alle Herausforderungen
  3:54, Grenzbruch 6:31, Urknall 8:23; Urknall 2/3/4/5 bis 13:00/15:00/16:30/18:00. Die
  Urknall-Ringe über Meilensteine machen Durchlauf 2–4 langsamer als vorher (3 h 34 /
  1 h 36 / 1 h 13). Ein erster Lauf nach der CPU-Optimierung war langsamer (∞ 3:25): float
  im Prestige-Gewinn und der Schwellen-Kauf über Freischaltungen hinweg verschoben
  Entscheidungen; beides behoben, bis zur ersten Unendlichkeit wieder identisch.
- **Schmiede-Stufen mehrfach** (2026-12-08, Spielstand Version 15): Stufe n+1 kostet
  Grundpreis · 10^n · 2^(n(n−1)/2) Asche. Simulation ab dem Stand nach dem 6. Urknall, 12 h:
  Funken 96 500 statt 84 200 (einmalige Stufen), Gewinn pro Urknall flacht bei ~2600 ab,
  kein Davonlaufen. Der Referenz-Bot erreicht die Schmiede in 18 h nicht (Kurve unverändert).
- **[b] je Ansicht** (2026-12-08): Upgrades → `upgrade_auto()`, Schmiede →
  `schmiede_auto(bauen=True)` (baut Schmieden auch vor allen Knoten), Beförderung → den
  schwächsten Bonus befördern, der ein Level gewinnt (zweimal drücken, setzt zurück).
- **Runden-Balken in drei Phasen** (2026-12-08, Spielstand Version 11): Ring 1
  startet mit 1,25 Runden/s, nach 1–2 min liegen die Ringe bei 10–60/s; der
  Füllbalken (eine Runde) war daher nach Sekunden weg. Jetzt: (1) Füllbalken über
  Pakete aus 2^k Runden für die ersten 100 Ascensions insgesamt (`Game.ascensions`,
  nie zurückgesetzt; laut Bot 10 nach 8 min, 50 nach 18, 100 nach 28 min), Füllung
  8 s → 2 s. Die Ascensions je Ring taugen nicht: Sie fallen bei jedem Prestige auf 0
  und bleiben bis zum Grenzbruch ≤ 4. (2) Zwölf ASCII-Stufen aus `._:#*` je halbe
  Zehnerpotenz bis 1e6 Runden/s (Muster, Komet, zwei Wellen). (3) Schattierungen
  ab 1e6 (Bot: ~7 h 20, nach dem Grenzbruch). Pendel-Dauer 150–270 s.
- **Anteile der Formel im Verlauf** (2026-12-08, Spielstand Version 9):
  `Game.wirkung()` misst, wie viele Stellen jeder Teil zu den Punkten/s beiträgt
  (Kopfzeile färbt danach, Verlauf zeichnet die Anteile mit `f`). Aufgezeichnet wird
  der Mittelwert je Minute aus einer Stichprobe pro Sekunde: Momentaufnahmen sprangen
  im Prestige-Zyklus zwischen 8 % und 100 %, gemittelt bleiben sie in ±5 %.
- **Auto-Urknall misst am letzten Urknall** (2026-12-08, Spielstand Version 8):
  Vorher „Funken-Gewinn ≥ Faktor × Funken insgesamt“. Die Summe wächst mit jedem
  Urknall, der Gewinn aber nur mit der 4. Potenz der Stellen: Ein echter Stand mit
  7 Funken insgesamt hätte etwa 1e3700 Punkte gebraucht, die Simulation kam in 3 h
  nur auf 1e3300. Jetzt zählt der Gewinn des letzten Urknalls (`last_funken`,
  außerhalb von Herausforderungen); in einer Urknall-Herausforderung reicht 1 Funke.

### Simulation (Referenz-Strategie, `tools/referenz.py`)

| Durchlauf | Dauer | Funken insgesamt danach |
|---|---|---|
| bis 1. Urknall | 8 h 28 | 3 |
| 2 | 3 h 34 | 6 |
| 3 | 1 h 36 | 12 |
| 4 | 1 h 13 | 18 |
| 5–7 | je ~55 min | 24 / 30 / 36 |

Der Bot löst den Urknall aus, sobald er mindestens so viele Funken bringt wie
der letzte (Auto-Urknall-Schwelle ×1, seit Version 8; Durchläufe 2 und 3 sind
damit gleich geblieben, der vierte endet 9 min früher), kauft Knoten in Baum-Reihenfolge und belegt
Konstellationen in fester Reihenfolge (Lehrer, Läufer, Sammler, Schatz, …).
Urknall-Herausforderungen versucht er nicht.

## Abzeichen – Entscheidungen

- Drei Gruppen: Ebenen (einmalig, Farbe der Ebene), Stufen (ein Platz, Farbe
  Bronze → Silber → Gold, damit die Leiste ruhig bleibt), Besondere (geheim).
- Dauerhaft: gespeichert wird je Abzeichen die höchste Stufe; keine Ebene setzt
  sie zurück. Alte Spielstände (bis Version 6) bekommen bei der ersten Prüfung
  alles, was ihr Stand schon erfüllt.
- Keine festen Zeitziele („Unendlichkeit unter 1 h“): Die hängen zu sehr an der
  Balance. Für Tempo gibt es „Schattenläufer“ und „Blitz“.
- Nur einspaltige Symbole (Test prüft `east_asian_width`), keine Emoji.
- „Ausgeschlafen“ (8 h offline) lässt sich nicht aus dem Stand ableiten und wird
  in `catch_up` vergeben.

## Performance (2026-12-08)

Gemessen an einer Kopie eines echten Stands (Urknall 11, 15 Ringe, volle Automatik):
CPU im Terminal 4,5 % → ~2,9 %, ein Tick in der Schleife 2,3 → 0,75 ms, `draw()`
2,3 → ~1,8 ms (Attrappen-Bildschirm). Der 12-h-Bot ist byte-identisch zu vorher
(Referenz bleibt gültig), ein Test vergleicht `buy_all` mit Einzelkäufen.

- `_bis_schwelle`: Bisektion endet, sobald `anzahl(lo) == anzahl(hi)` (Treppenfunktion);
  Werte je Ring einmal statt in jeder Runde; `unlocked_rings()` einmal.
- `_alles_bis_cap`: Reicht das Geld für alle offenen Ringe bis zur Obergrenze (spät
  fast jedes Bild nach der Auto-Ascension) und kann kein Ring mehr frei werden,
  wird alles auf einmal gekauft.
- `draw()`: `modifiers()` einmal pro Bild, `put()` mit einem `getmaxyx`,
  `fmt()` und `chronik.digits()` zwischengespeichert (`lru_cache`), Wellen-Balken
  rechnet nur die Felder im Radius.
- Offline-Nachrechnen meldet sich vorher („… wird nachgerechnet“); 24 h dauern
  spät im Spiel ~4 s.

Noch offen für < 1 %: `draw()` ist jetzt der größte Teil (Kopfzeile mit mehreren
`Decimal`-Potenzen je ~100 µs: Punkte/s, UP-Vorschau, Beförderung möglich; dazu 15
Ring-Zeilen).

**Bildraten-Abhängigkeit (gefunden 2026-12-08):** `automate()` macht je Aufruf
eine Ascension pro Ring, und spät sind die Ringe nach jedem Aufruf wieder voll.
Damit hängt der Fortschritt an der Zahl der Ticks: 60 Spielminuten ab demselben
Stand ergeben bei 4 Ticks/s (Spiel mit 4 Bildern/s) Rekord 1e32801, bei 1 Tick/s
(Bot) 1e15516, bei 5-s-Schritten (offline) 1e7648. Schnellere Bildrate = schnelleres
Spiel; der Schatten (Bot, 1 s) war dadurch spät zu langsam.

Entscheidung (Weg A): Die Automatik läuft im festen Takt von 1 s Spielzeit
(`AUTO_TAKT`). Danach bei 4 / 2 / 1 Ticks/s: Ascensions 46.743 / 46.688 / 45.986,
Rekord 1e17079 / 1e16836 / 1e15516 (der Rest kommt von der feineren Rechnung der
Runden). Der Bot und damit die Referenz bleiben byte-identisch. Spät spielt sich das
Spiel live dadurch langsamer als vorher (etwa wie der Schatten). Offline (große
Schritte) bleibt langsamer; Weg B (Ascensions an die Zeit koppeln) wäre eine
Balance-Änderung mit neuer Referenz.

## Diagramm „Wer zündet zuerst?“ (2026-12-08)

Wunsch: sehen, welche zurücksetzende Automatik zuerst greift (z. B. „Funken kommen nie,
weil Prestige und Unendlichkeit vorher zünden“). Umsetzung: `Game.auto_fuellstand()`
gibt je eingeschalteter Automatik (Prestige, Beförderung, Unendlichkeit, Urknall) den
Anteil der Stellen bis zur Schwelle (≥ 1 genau dann, wenn sie auslöst; mehrere
Bedingungen: Minimum). `tick` misst im 1-s-Takt vor `automate()` und merkt, welche
gezündet hat. Nur solange die Ansicht offen ist (Wunsch des Nutzers), nicht gespeichert.
Anlass war ein Stand, bei dem Auto-Urknall auf ×100 stand und deshalb nie auslöste.

## Funken aus dem Durchlauf-Rekord (2026-12-08)

Vorher zählten die *aktuellen* Punkte: Jedes Prestige ließ den möglichen Funken-Gewinn
fallen, Auto-Urknall (×1 gegen den letzten Gewinn) kam bei häufigem Auto-Prestige nie
an. Jetzt zählt `urknall_basis()` = max(Punkte, `urknall_rekord`), auch für
`can_urknall()` und die Füllstands-Kurve. Simulation (Referenz-Bot, 18 h): erster
Urknall 30208 s statt 30209 s, Urknall 2–5 unverändert im Halbstunden-Raster, Endwert
4136,87 statt 4136,85. Der Bot zündet sofort ab der Schwelle, für ihn ändert sich
fast nichts; die Änderung hilft Spielern mit Auto-Prestige.

## Stufe 6: Verbund – Plan

> **Umgesetzt.** Was nach der Simulation anders ist als unten geplant, steht
> im Abschnitt „Stufe 6: Ergebnis“ weiter unten.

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

`SAVE_VERSION` 16 (geplant war 7; `main` war inzwischen bei 15):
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

## Stufe 6: Ergebnis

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
  selbst ×3 mit zwei Partnern blieb bei −21 %. Die geplanten −25 % für zwei
  Partner sind auch mit vier Partnern nicht ganz erreicht (−24 %).
- **Überholen.** Ein Neuling kann den Partner knapp überholen (Fortschritt
  kommt in Sprüngen, z. B. beim Urknall). Danach zieht der Sog den anderen
  nach. Die beiden wechseln sich an der Spitze ab, ohne sich aufzuschaukeln.
- **Roguelike-Lauf** (kam parallel in `main` dazu) nimmt nicht am Verbund teil:
  Er meldet nichts und bekommt keine Boni.
- `SAVE_VERSION` 16 statt 7, weil `main` inzwischen bei 15 war.

### Simulation (Referenz-Strategie, Partner alle 300 s abgeglichen)

Die Konstanten wurden auf dem Stand vor dem Zusammenführen mit `main`
eingestellt (Tabelle „Einstellen“). Die übrigen Tabellen sind nach dem
Zusammenführen neu gerechnet (Balance von `main`, u. a. Funken aus dem
Durchlauf-Rekord).

Einstellen: Neuling, Partner folgt der Referenzkurve 9 h voraus (alter Stand):

| Sog | erste Unendlichkeit | Grenzbruch | erster Urknall |
|---|---|---|---|
| ohne Verbund | 3 h 10 | 6 h 32 | 8 h 28 |
| ×10 nur Ertrag | 0 h 51 | 3 h 48 | 5 h 30 |
| ×100 nur Ertrag | 0 h 27 | 3 h 09 | 5 h 08 |
| ×10⁴ nur Ertrag | 0 h 16 | 2 h 53 | 4 h 29 |
| **×10, UP ×3** | **0 h 51** | **1 h 59** | **3 h 42** |
| ×10, UP ×6 | 0 h 51 | 1 h 26 | 3 h 17 |
| ×10, UP ×11 | 0 h 51 | 1 h 10 | 3 h 00 |

Neuling mit den gewählten Werten (nach dem Zusammenführen):

| Partner voraus | erste Unendlichkeit | Grenzbruch | erster Urknall |
|---|---|---|---|
| ohne Verbund | 3 h 10 | 6 h 32 | 8 h 23 |
| 9 h (hat schon einen Urknall) | 0 h 47 | 1 h 54 | 3 h 28 |
| 3 h | 1 h 11 | 3 h 52 | 5 h 24 |

Gleichzeitiger Start, alle gleichauf (nur Partner-Bonus), erster Urknall:

| Bonus je Partner | 1 Partner | 2 Partner | 4 Partner |
|---|---|---|---|
| 0,5 (alter Stand) | – | 7 h 08 | – |
| 1,0 (alter Stand) | – | 6 h 41 | – |
| **0,75** | 7 h 21 (−12 %) | 6 h 46 (−19 %) | 6 h 22 (−24 %) |

Dauerlauf 48 h, zwei echte Bots, der zweite startet 3 h später
(Fortschritt, in Klammern Urknalls):

| Spielzeit | allein | Rechner A | Rechner B (ab 3 h) |
|---|---|---|---|
| 9 h | 3564 (1) | 3570 (1) | 3580 (1) |
| 24 h | 4339 (10) | 4309 (10) | 4315 (10) |
| 48 h | 5143 (44) | 5108 (46) | 5213 (45) |

Kein Wert wächst ohne Grenze. Rechner A erreicht den ersten Urknall nach
8 h 14 (allein 8 h 23), Rechner B nach 5 h 11 eigener Spielzeit.

CPU mit `--pool`: 0,6 % (ohne 0,45 %, früher Spielstand; gemessen vor dem
Zusammenführen, während nebenher Simulationen liefen). Der Abgleich läuft nur
alle 5 Minuten.

Die Referenzkurve bleibt unverändert: Sie beschreibt das Spiel ohne Verbund.

## Stufe 7: Ring-Kurven – Plan

Heute dreht jeder Ring proportional zu seinem Level (Runden/s = Grundtempo ·
Level · 1,5^Meilensteine · Boni). Künftig bekommt jeder der zehn Ringe eine
eigene **S-Kurve** über x = Level / Obergrenze: Rot steigt früh steil an und
flacht dann ab, Weiß bleibt lange flach und steigt am Ende stark, die Ringe
dazwischen haben ihre Hochphase nacheinander („Staffellauf“). Die Kurve formt
**nur die Runden/s**, nicht den Mult-Zuwachs.

### Formel

Logistische Funktion σ(z) = 1 / (1 + e^(−z)), Ring i = 1 … 10:

- Wendepunkt x₀ = (i − 0,5) / 10 (Rot 0,05, Gelb 0,25, Weiß 0,95)
- auf 0 bis 1 gestreckt: f(x) = (σ(k·(x − x₀)) − σ(−k·x₀)) / (σ(k·(1 − x₀)) − σ(−k·x₀))
- **gleiche Fläche wie heute:** g(x) = ½ · f(x) / Mittelwert von f über 0 … 1
- Runden/s = Grundtempo · Obergrenze · (w · g(x) + (1 − w) · x) · 1,5^Meilensteine · Boni

`k` (Steilheit, Start 10) und `w` (Formstärke, Start 1) werden per Simulation
eingestellt. Mit w = 0 ist alles wie heute.

**Warum gleiche Fläche statt „am Ende gleich“:** Mit f(1) = 1 wären alle Ringe
außer Rot fast überall langsamer als heute (Weiß im Mittel bei 16 % statt 50 %
seiner Endgeschwindigkeit), das ganze Spiel würde deutlich langsamer. Mit
gleicher Fläche ist jeder Ring über einen ganzen Level-Bereich im Mittel so
schnell wie heute; nur die Verteilung ändert sich. Rot ist am Ende etwa 0,6-mal
so schnell wie heute, Weiß etwa 3,2-mal: genau „flacht ab“ bzw. „steigt am Ende
stark“.

Faktor gegenüber heute (Spalte x = heute) mit k = 10, w = 1:

| Ring | x = 0,05 | 0,25 | 0,5 | 0,75 | 1,0 | Mittel von f |
|---|---|---|---|---|---|---|
| heute (linear) | 0,05 | 0,25 | 0,50 | 0,75 | 1,00 | 0,50 |
| 1 Rot | 0,12 | 0,48 | 0,58 | 0,59 | 0,59 | 0,84 |
| 2 Orange | 0,07 | 0,42 | 0,61 | 0,63 | 0,63 | 0,79 |
| 3 Gelb | 0,03 | 0,32 | 0,64 | 0,69 | 0,69 | 0,72 |
| 4 Grün | 0,01 | 0,19 | 0,64 | 0,77 | 0,78 | 0,64 |
| 5 Türkis | 0,01 | 0,10 | 0,57 | 0,87 | 0,91 | 0,55 |
| 6 Cyan | 0,00 | 0,05 | 0,42 | 0,98 | 1,10 | 0,45 |
| 7 Blau | 0,00 | 0,02 | 0,26 | 1,04 | 1,38 | 0,36 |
| 8 Violett | 0,00 | 0,01 | 0,15 | 0,97 | 1,79 | 0,28 |
| 9 Pink | 0,00 | 0,01 | 0,09 | 0,79 | 2,40 | 0,21 |
| 10 Weiß | 0,00 | 0,00 | 0,06 | 0,61 | 3,19 | 0,16 |

### Was zu beachten ist

- **Nach einer Ascension** fällt ein Ring auf Level 5, also x ≈ 0,05. Hohe Ringe
  stehen dann fast still, bis sie wieder Level haben. Das ist gewollt (sie
  „starten langsam“), kann aber die Ascension-Automatik ungünstig machen. Wenn die
  Simulation das zeigt, hilft w < 1 (ein Rest linearer Anteil als Boden).
- **Obergrenze** ist je Ring verschieden (100 + 10 je Ascension, in der
  Herausforderung „kurz“ 50 + 5, Karten ändern sie). x bezieht sich immer auf die
  aktuelle Obergrenze des Rings, daher passt die Kurve überall.
- **Urknall-Ringe** bekommen je eine eigene, nie fallende Form (gleiche Normierung):
  Nebel Gompertz-Kurve, Komet glatte Stufe in der Mitte (aufsummierte Gauß-Glocke),
  Nova Smootherstep, Pulsar gewellte Gerade x + sin(2πnx)/(2πn), Quasar Hyperbel
  x/(1 − a·x) mit a < 1, Kern Teufelstreppe (Cantor-Funktion). Vorher messen, welches x
  diese teuren Ringe überhaupt erreichen.
- **Meilensteine** zählen gekaufte Level wie bisher; die Kurve ändert nur das Tempo.
- **CPU:** g(x) ist eine float-Rechnung mit zwei `exp`; Mittelwert und
  Normierung je Ring werden einmal beim Import berechnet. `ring_speed` wird pro
  Tick je Ring aufgerufen, das kostet nichts Messbares.
- **Spielstand:** kein neues Feld, keine neue `SAVE_VERSION`.

### Oberfläche

- Ringe-Ansicht: Runden/s zeigt wie bisher den echten Wert (aus `fmt()`).
  Zusätzlich, falls in 120 Spalten Platz ist, eine kleine Form-Anzeige je Ring
  (8 Zeichen aus `▁▂▃▄▅▆▇█`) mit Markierung der aktuellen Stelle x. Sonst nur in
  der Hilfe.
- Hilfe (`hilfe.py`) und README („Ringe, Meilensteine, Ascension“): Formel und
  Tabelle.

### Simulation

Mit dem Referenz-Bot, Läufe bis zum dritten Urknall (je etwa 1–2 min):

1. k ∈ {6, 10, 16} × w ∈ {0,5, 0,75, 1} gegen die Zielwerte (erstes Prestige
   ~5 min, erste Unendlichkeit ~3 h 10, erster Urknall ~8 h 23).
2. Anteil jedes Rings an den Runden pro Lauf, um zu sehen, ob jeder Ring
   wirklich „seinen Moment“ hat.
3. Prüfen, ob die Ascension-Automatik und der Bot nach Ascensions hängen.

Ziel: Meilensteine höchstens ±15 % gegenüber heute; liegt die Kurve weit
daneben, wird über k und w nachgeregelt, nicht über andere Konstanten.

### Bauschritte

1. `RING_FORM` (k, w) und Kurvenfunktion in `game.py`, `ring_speed` anpassen
2. Tests: g(0) = 0, Mittelwert = ½, Rot konkav, Weiß konvex, w = 0 ergibt heute
3. Simulation, k und w einstellen
4. Oberfläche (Form-Anzeige), Hilfe, README
5. Referenzkurve neu erzeugen (`python3 tools/referenz.py 18`), Zielwerte in
   CLAUDE.md, README und hier nachtragen
6. Messung: CPU, 120 Spalten

## Stufe 7: Ergebnis

Umgesetzt in `kreislauf/kurven.py`; `ring_speed()` nutzt Obergrenze ·
`tempo_faktor(i, Level / Obergrenze)`. Gewählt: **k = 10, w = 1**, gleiche Fläche.
Kein neues Feld im Spielstand.

### Simulation (Referenz-Bot, bis zum 3. Urknall)

| k | w | erstes Prestige | erste Unendlichkeit | Grenzbruch | Urknall 1 / 2 / 3 | Anteil Weiß an den Runden |
|---|---|---|---|---|---|---|
| – | 0 (linear) | 4:39 | 3:10 | 6:32 | 8:23 / 12:41 / 14:42 | 1,2 % |
| 6 | 0,5 | 4:22 | 3:24 | 6:44 | 8:32 / 12:56 / 14:58 | 1,8 % |
| 10 | 0,5 | 4:16 | 3:14 | 6:33 | 8:21 / 12:29 / 14:28 | 2,4 % |
| 16 | 0,5 | 4:13 | 3:13 | 6:34 | 8:27 / 12:37 / 14:39 | 3,3 % |
| 6 | 0,75 | 4:10 | 3:20 | 6:41 | 8:29 / 12:45 / 14:48 | 2,3 % |
| 10 | 0,75 | 4:08 | 3:21 | 6:43 | 8:36 / 13:12 / 15:14 | 3,1 % |
| 16 | 0,75 | 4:09 | 3:17 | 6:40 | 8:33 / 12:52 / 14:49 | 4,2 % |
| 6 | 1 | 4:09 | 3:18 | 6:40 | 8:28 / 12:44 / 14:44 | 2,6 % |
| **10** | **1** | **4:08** | **3:16** | **6:44** | **8:38 / 12:59 / 14:59** | **3,9 %** |
| 16 | 1 | 4:18 | 3:27 | 7:00 | 8:54 / 12:53 / 14:55 | 5,0 % |

Alle Varianten liegen innerhalb ±15 %. k = 10, w = 1 ist die stärkste Ausprägung mit
höchstens +3 % beim Urknall; Rot trägt 54 % statt 59 % der Runden, Weiß 3,9 % statt 1,2 %.
Langer Lauf bis zum 12. Urknall: 26:38 statt 26:01 (+2 %), jeder Urknall 15–37 min später.

### Erkenntnisse

- **Ringe stehen meist nahe der Obergrenze.** Mittleres x über die Zeit: Rot 0,63,
  die übrigen Grund-Ringe 0,8–0,9. Spät im Spiel werden die Ringe nach einer Ascension
  in derselben Sekunde wieder bis zur Obergrenze gekauft. Dann wirkt die Kurve vor
  allem als fester Faktor an der Obergrenze (Rot ×0,59 … Weiß ×3,2); die Form selbst
  sieht man in der frühen Phase und nach jeder Ascension.
- **Urknall-Ringe** stehen praktisch immer an der Obergrenze (mittleres x 0,94–1,0)
  und liefern kaum Runden (zusammen unter 1 %); ihr Wert liegt im Mult-Zuwachs. Ihre
  Formen sind daher fast nur zu sehen, ändern die Balance aber nicht messbar (auch
  nicht Quasar ×4,4 an der Obergrenze). Deshalb laufen sie jetzt über die Zeit (siehe
  „Nachtrag: Urknall-Ringe über die Zeit“).
- CPU: früher Stand 0,30 → 0,35 %, Spielstand nach 8 Urknalls 0,60 → 0,65 % (im Rauschen).

Referenzkurve neu erzeugt: erstes Prestige 4:08, erste Beförderung 12:56, erste
Unendlichkeit 3:16, Grenzbruch 6:44, erster Urknall 8:38.

### Nachtrag: Urknall-Ringe über die Zeit (2026-12-09)

Wunsch des Nutzers: die Kurven der Urknall-Ringe über die Zeit laufen lassen. Ein
Prestige-Lauf dauert spät nur 1–2 s, eine Unendlichkeit etwa 15 s, ein Urknall-
Durchlauf anfangs 4 h, später etwa 1,2 h. Gewählt: **x = Zeit seit dem letzten Urknall
/ 1 h** (`kurven.URKNALL_DAUER`), danach x = 1. Das Tempo der Urknall-Ringe ist im Level
wieder linear, mal h(x) = f(x) / Mittelwert(f): über die erste Stunde im Mittel 1,
danach h(1) (Nebel ×1,62, Quasar ×8,8, sonst ×2). Die Zeit steht schon im Spielstand
(`urknall_time`); kein neues Feld.

Simulation (Referenz-Bot, k = 10, w = 1, bis zum 12. Urknall):

| | Urknall 1 | 2 | 3 | 4 | 5 | 8 | 12 |
|---|---|---|---|---|---|---|---|
| Kurve über Level | 8:38 | 12:59 | 14:59 | 16:36 | 18:00 | 21:52 | 26:38 |
| Kurve über Zeit | 8:38 | 12:35 | 14:32 | 16:06 | 17:25 | 21:03 | 25:52 |

Bis zum ersten Urknall gleich, danach jeder Urknall 24–49 min früher (−3 %). Die
Urknall-Ringe tragen 1,0 % statt 0,7 % der Runden. Die Referenz ist neu erzeugt (bis
Ereignisse bis zum ersten Urknall unverändert; Urknall 5 jetzt vor 17:30 statt vor 18:00).

## Offene Ideen

- **Prestige-Exponent schaukelt sich auf** (gefunden am 2026-12-08 an einem echten
  Spielstand): Der Bot, der nach der ersten Beförderung nicht mehr befördert,
  erreicht die erste Unendlichkeit nach 26 min statt nach 3 h 10 (Referenz).
  Ab etwa 1e60 Punkten treiben sich Exponent und Punkte gegenseitig hoch;
  Beförderungen setzen das zurück und sind damit eine Falle. Vorschlag: Exponent
  dämpfen, Bot anpassen, beide Spielweisen simulieren, Referenz neu erzeugen.
  Danach die Schwellen der Abzeichen „Karriere“ und „Schattenläufer“ prüfen.

- Urknall-Herausforderungen per Simulation prüfen (vor allem „Einsamkeit“).
- Der Fortschrittswert der Chronik ist innerhalb eines Urknall-Durchlaufs fast
  flach, weil Rekord und Funken erst am Ende wachsen. Eine Idee: Fortschritt des
  laufenden Durchlaufs (Stellen im Durchlauf / 3000) als Bruchteil eines
  Funkens mitzählen.
- Eine weitere Stufe, falls gewünscht; die Reiter-Leiste hat Kurznamen (Verbund
  belegt jetzt einen Platz).
- Verbund: Meilensteine nach der Summe aller Urknalls im Pool, gemeinsame
  Herausforderungen.

