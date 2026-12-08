# Kreislauf Idle

Ein Idle-/Incremental-Spiel für das Terminal: Farbige Ringe drehen Runden,
jede Runde bringt Punkte und erhöht den Multiplikator des Rings. Die Zahlen
wachsen weit über 1e308 hinaus.

Das Spiel ist auf geringe CPU-Last ausgelegt: Es aktualisiert den Bildschirm nur
4-mal pro Sekunde und schläft dazwischen (unter 1 % CPU, auch bei voller Automatik).

## Starten

Nötig ist nur Python 3.10 oder neuer, ohne zusätzliche Pakete. Unter Windows
braucht es zusätzlich `pip install windows-curses`.

```bash
python3 -m kreislauf
```

Optionen:

| Option | Bedeutung |
|---|---|
| `--fps N` | Bildschirm-Updates pro Sekunde (Standard 4; weniger = noch sparsamer) |
| `--save PFAD` | Ort des Spielstands (Standard `~/.local/share/kreislauf-idle/save.json`) |
| `--status` | Offline-Fortschritt verrechnen, Stand ausgeben, ohne Oberfläche beenden |
| `--reset` | Spielstand löschen und neu beginnen |

## Zahlendarstellung

Damit beim Hochzählen nichts springt oder flackert, hat jede Zahl auf dem Bildschirm
eine feste Breite von 12 Zeichen, und jede Stelle steht immer in derselben Spalte:

```
  1,000
  0,100
 17,800
999,999
  1,000e   3
  9,575e  47
  1,798e 308
  3,200e1512
```

3 Stellen vor dem Komma, 3 danach, ab 1000 die e-Schreibweise mit einem fest
reservierten Exponentenfeld (ab e10000 mit weniger Nachkommastellen, z. B. `1,23e12345`). Zeiten stehen als `Std:Min:Sek` ebenfalls an festen
Plätzen. In Meldungstexten werden Zahlen kompakt geschrieben (`9,575e47`).

## Steuerung

In allen Ansichten:

| Taste | Aktion |
|---|---|
| `?` / `h` | Hilfe: Regeln, Tasten und Meilensteine (blättern mit `Tab`/`←→` und `↑↓`, schließen mit `Esc`, `q`, `?` oder `h`; das Spiel läuft weiter) |
| `Tab` / `Shift+Tab` | nächste / vorige Ansicht (neue Ansichten erscheinen, sobald sie freigeschaltet sind) |
| `↑` `↓` | Eintrag wählen |
| `b` | alles kaufen (immer das günstigste Level zuerst) |
| `A` | Ascension für alle bereiten Ringe |
| `p` | Prestige (zweimal drücken zum Bestätigen) |
| `u` | Unendlichkeit (zweimal drücken zum Bestätigen) |
| `k` | Urknall (zweimal drücken zum Bestätigen) |
| `s` | speichern (zusätzlich automatisch alle 30 s und beim Beenden) |
| `q` | speichern und beenden |

In den einzelnen Ansichten:

| Ansicht | Tasten |
|---|---|
| Ringe | `1`–`9`, `0` Ring wählen und ein Level kaufen · `Enter` ein Level kaufen · `m` maximal kaufen · `a` Ascension |
| Beförderung | `1`–`4` Bonus wählen · `Enter` befördern (zweimal drücken) · `b` den schwächsten Bonus befördern (zweimal drücken) |
| Upgrades | `Enter` Upgrade kaufen · `m` wiederholbares Upgrade maximal kaufen · `b` alles kaufen (Liste von oben, dann wiederholbare) |
| Generatoren | `1`–`4` wählen · `Enter` kaufen · `m` maximal kaufen |
| Herausforderungen | `1`–`4` wählen · `Enter` starten (zweimal drücken) · `x` abbrechen |
| Verlauf | `z` Zeitraum wechseln (alles, letzte 4 h, letzte Stunde) · `f` Fortschritt / Anteile der Formel |
| Urknall | `Enter` Funken-Knoten kaufen oder Urknall-Herausforderung starten (zweimal drücken) · `x` abbrechen |
| Schmiede | `Enter` Schmiede bauen (Funken), Ring veredeln oder Stufe kaufen (Asche) · `b` alles kaufen (Schmieden, dann immer das Günstigste) |
| Sterne | `1`–`8` wählen · `Enter` Konstellation an/aus (wenn festgelegt: für den nächsten Durchlauf vormerken) |
| Automatik | `1`–`8` wählen · `Enter` an/aus (noch nicht gekaufte Automatik: kaufen) · `+`/`-` Schwelle ändern (auch für Auto-Unendlichkeit nach dem Grenzbruch und Auto-Urknall) |

## Spielprinzip

- **Ringe:** Es gibt 10 Ringe von Rot bis Weiß. Jedes gekaufte Level macht einen
  Ring schneller. Hat ein Ring Level 10, wird der nächste freigeschaltet. Setzt ein
  Prestige die Ringe zurück, zeigt die Ansicht bis zu 10 s lang den höheren Stand von vorher
  (sonst flackert sie, wenn Prestige fast jede Sekunde auslöst); das Spiel selbst rechnet
  mit den echten Werten.
  Mit den Urknalls kommen nacheinander 6 **Urknall-Ringe** dazu (mit `↑↓` und `Enter`
  kaufen). Jeder braucht eine Mindestzahl Urknalls und den vorigen Ring auf Level 10.
  Sie sind teurer, haben aber einen eigenen Faktor auf ihren Mult-Zuwachs:

  | Ring | ab Urknall | Grundkosten | Kostenfaktor | Mult-Zuwachs |
  |---|---|---|---|---|
  | Nebel | 1 | 1e300 | 2 | ×3 |
  | Komet | 2 | 1e500 | 3 | ×10 |
  | Nova | 3 | 1e800 | 5 | ×30 |
  | Pulsar | 5 | 1e1200 | 8 | ×100 |
  | Quasar | 8 | 1e1800 | 12 | ×300 |
  | Kern | 12 | 1e2500 | 20 | ×1000 |
- **Runden-Balken:** zeigt den Fortschritt der laufenden Runde in Achtel-Schritten
  (`█▉▊▋▌▍▎▏░`).
  **Füllbalken-Phase:** In den ersten 100 Ascensions (alle Ringe zusammen, über alle
  Resets hinweg; laut Referenz-Bot etwa die erste halbe Stunde) bleibt er ein
  Füllbalken. Ist eine Runde zu kurz, um zuzusehen, füllt er sich einmal je Paket aus
  N Runden. N ist die kleinste Zweierpotenz, mit der eine Füllung mindestens T Sekunden
  dauert (also T bis 2T). T beginnt bei 8 s und sinkt alle 10 Ascensions gleichmäßig
  bis 2 s (8 · (1/4)^(⌊Ascensions/10⌋/9)).
  Danach gilt: Dauert eine Runde kürzer als 2 Sekunden (oder als 8 Bilder), wäre der
  Füllstand nur ein unruhiges Flackern: Dann ist der Balken voll, und eine Welle pendelt
  darin langsam hin und her (Sinus: an den Rändern langsam, in der Mitte schnell). Unter
  1e6 Runden/s besteht der Balken aus ASCII-Zeichen, erst danach (nach dem Grenzbruch) aus
  Schattierungen. Jeder Ring pendelt 6 % schneller als der vorige, daher laufen die Wellen
  auseinander und überlagern sich ab und zu wieder. Die frühen Stufen (je halbe
  Zehnerpotenz eine, Pendel-Dauer hin und zurück 150 s):

  | Runden/s | Grund | Welle | Beispiel |
  |---|---|---|---|
  | unter 3 | `.` | `_` | `[......._............]` |
  | ab 3 | `.` | `_:_` | `[......_:_...........]` |
  | ab 10 | `._` | `:` | `[._._._.:._._._._._._]` |
  | ab 30 | `_` | `:` | `[_______:____________]` |
  | ab 100 | `_` | `:#:` | `[______:#:___________]` |
  | ab 300 | `:.` | `#` | `[:.:.:.:#:.:.:.:.:.:.]` |
  | ab 1000 | `:` | `#*#` | `[::::::#*#:::::::::::]` |
  | ab 3000 | `#_` | `*` | `[#_#_#_#*#_#_#_#_#_#_]` |
  | ab 1e4 | `#` | Komet `_:*`, Kopf in Laufrichtung | `[#####_:*############]` |
  | ab 3e4 | `#:.` | `*` | `[#:.#:.#*.#:.#:.#:.#:]` |
  | ab 1e5 | `*.` | `#` | `[*.*.*.*#*.*.*.*.*.*.]` |
  | ab 3e5 | `*` | zwei gespiegelte Wellen `#` | `[*******#****#*******]` |

  Ab 1e6 Runden/s Schattierungen, je mehr Runden/s, desto heller und ruhiger:

  | Runden/s | Grund | Welle | Pendel-Dauer (hin und zurück) |
  |---|---|---|---|
  | ab 1e6 | `█` | `▓▒▓` | 150 s |
  | ab 1e20 | `▓` | `▒` | 180 s |
  | ab 1e60 | `▒` | `░` | 220 s |
  | ab 1e150 | `░` | `▒` | 270 s |
- **Punkte pro Runde** = (Produkt aller Ring-Multiplikatoren × Prestige-Mult) ^ Exponent.
  Die Kopfzeile zeigt die Formel der Punkte/s mit den Teilen, die gerade wirken, z. B.
  `Punkte/s = (Ringe(Energie)·Prestige·Zeit)^Exp·Runden/s`. Je mehr Stellen ein Teil zu
  den Punkten/s beiträgt, desto kräftiger ist er gefärbt (Grau → Lila, der stärkste Teil
  fett). Beim Exponenten zählen die Stellen, die er über ^1 hinaus bringt; bei der Energie
  geschätzt, wie stark sie die Ring-Mults vervielfacht. Ist die Zeile zu schmal
  für Formel und Schatten-Vorsprung, entfällt der Vorsprung (er steht auch im Verlauf).
  Jede Runde erhöht außerdem den Multiplikator des Rings um seinen Zuwachs (`+…`).
- **Meilensteine (★):** Je mehr Level eines Rings im aktuellen Prestige-Durchlauf
  gekauft wurden, desto schneller dreht er: ×1,5 bei 25 und 50 gekauften Leveln,
  danach alle 100. Meilensteine bleiben bei einer Ascension erhalten und werden erst
  beim Prestige zurückgesetzt.
- **Ascension:** Bei der Level-Obergrenze (100, +10 je Ascension) fällt der Ring
  auf Level 5 zurück. Dafür wächst sein Multiplikator pro Runde 10-mal schneller,
  aber die Level werden teurer.
- **Prestige** ist ab 1e10 Punkten möglich. Es setzt Punkte und Ringe zurück und
  gibt dafür dauerhaft einen Multiplikator von `2^(log10(Punkte) − 9)` und einen
  Exponenten von `1 + (log10(Punkte) − 9) / 130`.
- **Beförderung** wird ab einem Prestige-Mult von ×1e8 freigeschaltet (aktueller
  Mult oder der Mult, den das nächste Prestige bringen würde). Sie setzt Ringe, Punkte
  **und** Prestige zurück und gibt `(P.Mult / 1e8) ^ 0,3` Erfahrung für **einen** von vier
  dauerhaften Boni. Level L braucht insgesamt 2^L − 1 Erfahrung.
  Die Ansicht zeigt je Bonus das Level und das nächste, den Faktor jetzt und beim nächsten
  Level, die Erfahrung und was bis zum nächsten Level fehlt, und rechts, welches Level und
  welchen Faktor eine Beförderung jetzt bringen würde.

  | Bonus | Wirkung |
  |---|---|
  | Ertrag | Mult-Zuwachs aller Ringe × (1 + 0,5 · L · V) |
  | Tempo | Runden/s aller Ringe × (1 + 0,25 · √L · V) |
  | Aufstiegskraft | Faktor pro Ascension: 10 + 0,3 · L^0,8 · V |
  | Verstärker | V = 1 + 0,06 · √L, verstärkt die drei anderen |
- **Unendlichkeit:** Bei 1.79e308 Punkten (2^1024) ist ein Durchlauf am Ende, die
  Punkte wachsen nicht weiter. Mit `u` löst man die Unendlichkeit aus: Ringe und
  Prestige werden zurückgesetzt. Beförderungs-Erfahrung, Generatoren und Energie
  bleiben erhalten. Dafür gibt es **Unendlichkeits-Punkte (UP)**, 1 UP plus 1 UP je
  geschaffter Herausforderung. Wartet man an der Grenze (vor dem Grenzbruch), wächst der
  UP-Gewinn langsam: × (1 + t / (4 h + t)) für die Wartezeit t, also +50 % nach 4 Stunden
  und nie mehr als ×2. Öfter `u` zu drücken bringt trotzdem fast immer mehr. Damit kauft man:
  - **Upgrades** (20 Stück, teils mit Voraussetzungen): vor allem Automatisierung
    (Auto-Kauf, Auto-Ascension, Auto-Prestige, Auto-Beförderung, Auto-Unendlichkeit),
    dazu Exponent, Tempo, Aufstiegskraft und mehr.
  - **Generatoren:** Generator 1 erzeugt Energie, Generator 2 erzeugt Generator 1
    und so weiter. Jeder Kauf verdoppelt die Leistung. Energie multipliziert den
    Mult-Zuwachs aller Ringe mit `(1 + Energie)^0,4`.
  - **Herausforderungen:** ein Durchlauf bis 1.79e308 mit Erschwernis (nur 5 Ringe,
    keine Beförderungen, Level-Obergrenze 50, teurere Ringe). Jede geschaffte bringt
    eine dauerhafte Belohnung und +1 UP pro Unendlichkeit.
- **Grenzbruch** (1000 UP): Danach wachsen die Punkte über
  1.79e308 hinaus, Unendlichkeit bleibt ab der Grenze jederzeit möglich. Je weiter man
  darüber kommt, desto mehr UP gibt es: × `(log10(Punkte) / 308)³`, bei 1e616 also ×8.
  Danach gibt es **Auto-Upgrade** (5000 UP): kauft Upgrades in Listen-Reihenfolge und
  wiederholbare Upgrades (günstigstes zuerst); es bleibt beim Urknall erhalten.
  Dazu kommen sechs **wiederholbare Upgrades** (↻ in der Upgrade-Ansicht), die man
  beliebig oft kaufen kann; jeder Kauf macht den nächsten teurer, und der Aufschlag
  wächst selbst mit:

  | Upgrade | Wirkung je Stufe | Grundpreis |
  |---|---|---|
  | Ertrag+ | Mult-Zuwachs ×2 | 1000 UP |
  | Tempo+ | Runden/s ×1,5 | 1000 UP |
  | Generator+ | alle Generatoren ×2 | 1000 UP |
  | Exponent+ | Exponent +0,005 | 1e4 UP |
  | UP+ | UP-Gewinn ×2 | 1e4 UP |
  | Energiefluss | Energie-Hochzahl +0,02 | 1e5 UP |

  Für Prestige zählen Punkte über der Grenze nur gedämpft (die Wurzel der
  zusätzlichen Stellen), damit sich das Wachstum nicht unbegrenzt aufschaukelt.
  Auto-Unendlichkeit wartet nach dem Grenzbruch, bis der UP-Gewinn mindestens das
  eingestellte Vielfache der vorhandenen UP erreicht (Standard ×1).
- **Chronik und Schatten** (zwei Upgrades für 2 und 25 UP): Die Chronik schaltet die
  Ansicht „Verlauf“ frei. Sie zeigt deinen Fortschritt als Kurve über die Spielzeit
  (y-Achse logarithmisch, damit frühe und späte Phase gleich gut lesbar sind),
  mit Marken für erstes Prestige (P), erste Beförderung (B), erste Unendlichkeit (∞),
  alle Herausforderungen (H), Grenzbruch (G) und ersten Urknall (U). Aufgezeichnet wird von Anfang an,
  auch vor dem Kauf.
  Ist das Terminal mindestens 161 Spalten breit, steht das Diagramm in allen anderen
  Ansichten zusätzlich rechts daneben, dort immer für die letzte Stunde.
  Mit `f` (in jeder Ansicht) zeigen „Verlauf“ und das Diagramm rechts statt des
  Fortschritts die **Anteile der Formel**: je Teil (Ringe, Energie, Prestige, Zeit, Exp,
  Runden/s) eine Linie mit seinem Anteil in % des stärksten Teils, gemittelt über jede Minute (eine Stichprobe pro Sekunde). Aufgezeichnet
  wird ab Spielstand-Version 9.

  Der **Fortschritt** ist ein einziger Wert, der nur steigt:
  `Stellen des Punkte-Rekords + 50 × Stellen der verdienten UP + 500 × Stellen der verdienten Funken`.

  Der **Schatten** legt die Kurve einer Referenz-Strategie daneben: ein Bot, der das
  Spiel mit festen, guten Regeln spielt. Er ist nicht perfekt, man kann ihn schlagen.
  In der Kopfzeile steht, wie weit du vor oder hinter ihm liegst (die Zeit, die der
  Schatten für deinen jetzigen Fortschritt gebraucht hat, minus deine Spielzeit). Neben
  der Kurve stehen die Wendepunkte im Vergleich. Nach einer Balance-Änderung wird die
  Referenz mit `python3 tools/referenz.py` neu erzeugt (18 Stunden Spielzeit, dauert etwa 45 Minuten).
- **Urknall** (Taste `k`, zweimal drücken): möglich ab 1e3000 Punkten nach dem
  Grenzbruch. Setzt fast alles zurück, auch UP, Upgrades, wiederholbare Upgrades,
  Generatoren, Herausforderungen und Beförderungen. Dafür gibt es **Funken**:
  `3 × (Stellen / 3000)⁴`, also 3 bei 1e3000 und 48 bei 1e6000.

  **Meilensteine** nach Anzahl der Urknalls:

  | Urknalls | Belohnung |
  |---|---|
  | 1 | Automatik-Upgrades (auch Auto-Upgrade), Chronik und Schatten bleiben; die Hälfte der Beförderungs-Level bleibt |
  | 2 | Start mit 100 UP nach jedem Urknall |
  | 3 | 3. Konstellations-Platz |
  | 5 | Herausforderungen bleiben geschafft |
  | 8 | 4. Konstellations-Platz |
  | 12 | 90 % der Beförderungs-Level bleiben erhalten |
  | 20 | Grenzbruch bleibt gekauft |

  **Funken-Baum** (Ansicht „Urknall“), Knoten mit Voraussetzungen:

  | Knoten | Funken | Wirkung |
  |---|---|---|
  | Glut | 1 | Runden/s ×3 und Mult-Zuwachs ×3 |
  | Erinnerung | 1 | beim Urknall bleiben drei Viertel der Beförderungs-Level |
  | Nachglühen | 2 | UP-Gewinn ×3 |
  | Funkenflug | 2 | Funken-Gewinn ×2 |
  | Sternenstaub | 3 | +1 Konstellations-Platz |
  | Uhrwerk | 3 | Auto-Urknall (in der Automatik-Ansicht) |
  | Kernkraft | 5 | alle Generatoren ×100 |
  | Tiefenzeit | 8 | Exponent +0,05 |
  | Grenzgänger | 15 | Grenzbruch-Bonus ^3 → ^3,5 |
  | Urfeuer | 25 | Mult-Zuwachs × (1 + Funken insgesamt) |
  | Sternenstaub II | 50 | +1 Konstellations-Platz |
  | Blasebalg | 10 | Auto-Schmiede (braucht Uhrwerk) |
  | Kartenspiel | 1 | schaltet den Roguelike-Lauf frei |

  **Sternenschmiede** (Ansicht „Schmiede“, nach dem ersten Urknall): Schmieden kosten
  Funken (5 · 2^n · 1,1^(n(n−1)/2) für die (n+1)-te) und bleiben über den Urknall. Jede
  Schmiede macht **Asche**: 0,1 × (Stellen des besten Punktestands im laufenden
  Urknall-Durchlauf / 1000)² pro Sekunde. Mit Asche kauft man, dauerhaft:
  - **Veredeln** je Ring: Ring-Mult hoch (1 + 0,1 × Stufe). Kosten 50 · 1,5^Ring · 3^Stufe.
  - **Weitere Stufen** von Upgrades, beliebig oft; sie wirken, solange das Upgrade gekauft
    ist. Die Stufe n+1 kostet Grundpreis · 10^n · 2^(n(n−1)/2) Asche:

    | Stufe | Wirkung je Stufe | Grundpreis |
    |---|---|---|
    | Exponent I+ | +0,02 auf den Exponenten (Upgrade: +0,01) | 200 |
    | Geduld+ | +0,05 Hochzahl je Verdopplung der Laufzeit (Upgrade: 0,05) | 500 |
    | Erfahrung zählt+ | +0,3 auf die Hochzahl von (1 + Unendlichkeiten) (Upgrade: 0,3) | 1000 |
    | Exponent II+ | +0,04 auf den Exponenten (Upgrade: +0,02) | 2000 |
    | Aufwind+ | +4 Aufstiegskraft (Upgrade: +2) | 3000 |
    | Doppelte Punkte+ | UP ×5 (Upgrade: ×2) | 5000 |

  Die Auto-Schmiede (Knoten Blasebalg) baut Schmieden erst, wenn alle Funken-Knoten
  gekauft sind, und kauft mit Asche immer das Günstigste.

  **Roguelike-Lauf** (Reiter „Roguelike“, nach dem Knoten „Kartenspiel“): ein eigener
  Spielstand (`save-roguelike.json` neben dem normalen) von null an, mit Bonus-, Malus-
  und Pakt-Karten, die von Zeit zu Zeit zur Wahl liegen. `w` wechselt zwischen normalem
  Spiel und Lauf, beide werden vorher gespeichert.

  **Konstellationen** (Ansicht „Sterne“): dauerhafte Boni, aber nur so viele gleichzeitig,
  wie es Plätze gibt (2 am Anfang, mehr durch Meilensteine, Funken-Baum und
  „Einsamkeit“). Die Auswahl lässt sich nur bis zur ersten Unendlichkeit nach einem
  Urknall ändern. Solange dann noch Plätze frei sind, steht oben „☆ Sterne frei“, und
  die Auto-Unendlichkeit wartet bis zu 2 Minuten, damit du sie belegen kannst. Danach
  lassen sich Konstellationen für den nächsten Durchlauf vormerken (grün `→✦`, gelb `[✦]`
  gilt jetzt); der nächste Urknall übernimmt sie.

  | Konstellation | Wirkung |
  |---|---|
  | Schmied | Kostenfaktor aller Ringe −0,03 |
  | Läufer | Runden/s × (1 + Urknalls) |
  | Sammler | Mult-Zuwachs × (1 + Funken insgesamt)^0,5 |
  | Lehrer | +10 Level auf jeden Beförderungs-Bonus |
  | Wächter | Herausforderungen zählen doppelt für UP |
  | Dynamo | alle Generatoren ×1000 |
  | Ausdauer | Prestige über der Grenze: Stellen^0,6 statt Wurzel |
  | Schatz | UP × (1 + log10(1 + Funken insgesamt)) |

  **Urknall-Herausforderungen:** ein ganzer Urknall-Durchlauf bis 1e3000 mit Erschwernis.
  Starten lassen sie sich jederzeit: bis zur ersten Unendlichkeit nach einem Urknall
  setzt der Start nur Ringe und Prestige zurück, danach den ganzen Urknall-Durchlauf wie
  ein Urknall, aber ohne Funken. Geschafft sind sie mit dem nächsten Urknall.

  | Herausforderung | Erschwernis | Belohnung |
  |---|---|---|
  | Stillstand | keine Generatoren | Energie-Hochzahl +0,1 |
  | Einsamkeit | nur die ersten 6 Ringe | +1 Konstellations-Platz |
  | Gegenwind | Exponent ×0,8 | Exponent +0,05 |
  | Gedächtnislos | Beförderungs-Boni wirken nicht | +5 Level auf jeden Beförderungs-Bonus |

  In der Simulation (Referenz-Strategie) dauert der Weg zum ersten Urknall etwa
  8,5 Stunden, jeder weitere Durchlauf geht deutlich schneller.
- **Automatik** wird in der gleichnamigen Ansicht ein- und ausgeschaltet und läuft
  auch offline mit. Sie entscheidet einmal pro Sekunde Spielzeit, unabhängig von der
  Bildrate (`--fps`), also im selben Takt wie die Referenz-Strategie.
  Unter der Liste zeigt ein Diagramm „Wer zündet zuerst?“ für Auto-Prestige,
  -Beförderung, -Unendlichkeit und -Urknall die letzten 5 Minuten: wie nah jede an ihrer
  Schwelle ist (in Stellen, bei mehreren Bedingungen die schwächste; 100 % = löst aus),
  darunter Marken P/B/∞/U, wo eine gezündet hat. Bleibt z. B. Urknall flach, weil
  Prestige vorher zurücksetzt, sieht man es dort. Gemessen wird nur, solange die Ansicht
  offen ist (ab etwa 30 Zeilen Fensterhöhe). Auto-Prestige und Auto-Beförderung haben einstellbare Schwellen.
  Steht der Durchlauf an der Grenze, setzt die Automatik nichts zurück, damit die
  Unendlichkeit nicht verloren geht.
  Auto-Urknall löst aus, wenn der Urknall mindestens Faktor × so viele Funken bringt wie
  der letzte (Standard ×1: nicht schlechter als beim letzten Mal); in einer
  Urknall-Herausforderung reicht ein Funke.
  Unter Auto-Unendlichkeit (nach dem Grenzbruch) und Auto-Urknall steht, ob die Schwelle
  gerade erreicht ist: grün „bereit“, gelb „wartet“ mit jetzigem und nötigem Gewinn,
  gelb und fett „kaum erreichbar“, wenn die Schwelle mehr als das Zehnfache des besten
  Gewinns der letzten Durchläufe verlangt. Dann hilft `-`.
- **Offline-Fortschritt:** Beim Start wird die Zeit seit dem letzten Speichern
  nachgerechnet, höchstens 24 Stunden.
- **Abzeichen** stehen als bunte Symbole über dem unteren Trennstrich (fehlende als `·`).
  Einmal erreicht, bleiben sie für immer, auch nach jedem Zurücksetzen. Die Liste mit
  allen Bedingungen steht in der Hilfe (`?`, Seite 4). Abzeichen späterer Ebenen und die
  besonderen Abzeichen zeigt sie erst, wenn man sie kennt bzw. hat.

  | Gruppe | Abzeichen |
  |---|---|
  | Ebenen (einmalig) | `◆` erstes Prestige · `▲` erste Beförderung · `∞` erste Unendlichkeit · `⚑` alle Herausforderungen · `✦` Grenzbruch · `☼` erster Urknall |
  | Stufen (Bronze / Silber / Gold) | `◇` 10/100/1000 Prestiges · `○` 10/100/1000 Unendlichkeiten · `♦` 5 Ringe / alle Ringe / alle mit Ascension · `♠` ein Ring mit 5/25/100 Ascensions · `♣` ein Beförderungs-Bonus auf Level 10/30/80 · `■` 1e100/1e1000/1e3000 Punkte · `≈` 1e6/1e20/1e100 Energie · `☆` 5/10/15 Upgrades |
  | Besondere (geheim) | sechs Stück, Bedingungen verrät erst das Abzeichen selbst |

## Ausbaustufen

1. ✅ Ringe, Ascension, Prestige
2. ✅ Meilensteine, Beförderung mit vier wählbaren Dauer-Boni
3. ✅ Unendlichkeit: Upgrades, Automatisierung, Generator-Kette, Herausforderungen
4. Weitere Ebene
   - 4a ✅ Grenzbruch: Punkte über 1.79e308, wiederholbare Upgrades
   - Chronik und Schatten ✅
   - 4b ✅ Urknall: Funken, Meilensteine, Funken-Baum, Konstellationen, Urknall-Herausforderungen
5. ✅ Abzeichen (20 Stück, davon 8 mit Bronze/Silber/Gold)

Der Plan und die Entscheidungen dazu stehen in [docs/plan.md](docs/plan.md).

## Tests

```bash
python3 -m unittest discover -s tests
```
