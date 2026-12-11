# Kreislauf Idle

**Farbige Ringe drehen Runden. Jede Runde bringt Punkte. Die Punkte machen die Ringe schneller.**
Ein Idle-Spiel für das Terminal, in dem die Zahlen weit über 1e308 hinauswachsen – und das
dabei kaum Rechenzeit braucht.

```
 ▶ 1 Rot        180/180    8  [▒▒▒▒▒▒▒▒░▒▒▒▒▒▒▒▒▒▒▒]   2,163e  77   1,436e 412   3,081e 405
   2 Orange     175/180    8  [▒▒▒▒▒▒▒▒▒▒▒▒▒▒░▒▒▒▒▒]   1,970e  77   9,822e 409   1,540e 404
   3 Gelb       160/170    7  [████▓▒▓█████████████]   4,551e  12   2,004e 398   7,700e 390
```

---

## Schnellstart

Du brauchst nur **Python 3.10** oder neuer, keine weiteren Pakete
(unter Windows zusätzlich `pip install windows-curses`).

```bash
python3 -m kreislauf
```

| Option | Wozu |
|---|---|
| `--fps N` | Bilder pro Sekunde (Standard 4; weniger = noch sparsamer) |
| `--save PFAD` | eigener Spielstand (Standard `~/.local/share/kreislauf-idle/save.json`) |
| `--status` | Offline-Zeit nachrechnen, Stand ausgeben, ohne Oberfläche beenden |
| `--reset` | Spielstand löschen und neu beginnen |
| `--pool ORDNER` | Verbund: mit anderen Rechnern über ein Git-Repository spielen (siehe unten) |
| `--name NAME` | Verbund: Anzeigename dieses Rechners (wird gespeichert) |

Das Spiel speichert alle 30 Sekunden und beim Beenden. Startest du es später wieder,
rechnet es die verpasste Zeit nach (bis zu 24 Stunden).

---

## Die ersten Minuten

1. **Kauf Level für Rot** mit `1` oder `Enter`. Jedes Level lässt den Ring schneller drehen.
2. **Bei Level 10** wird der nächste Ring frei. `b` kauft immer das günstigste Level von allen.
3. **An der Obergrenze** (Level 100) steigt ein Ring mit `a` auf: Er fällt auf Level 5 zurück,
   sein Mult wächst danach aber zehnmal schneller.
4. **Ab 1e10 Punkten** lohnt sich das erste **Prestige** (`p`, zweimal drücken):
   Alles fängt von vorn an, aber mit einem dauerhaften Bonus.

Ab hier öffnet sich das Spiel Stück für Stück. Neue Ansichten erscheinen oben in der
Reiter-Leiste, sobald sie freigeschaltet sind. `?` zeigt jederzeit die Hilfe mit allen
Regeln, die du schon kennst.

---

## Der Weg nach oben

Jede Ebene setzt die darunterliegenden zurück und gibt dafür etwas Dauerhaftes.

| | Ebene | Ab wann | Was du bekommst |
|---|---|---|---|
| ◆ | **Prestige** | 1e10 Punkte | dauerhaften Mult und Exponenten |
| ▲ | **Beförderung** | Prestige-Mult ×1e8 | Erfahrung für einen von vier Dauer-Boni |
| ∞ | **Unendlichkeit** | 1.79e308 Punkte (2^1024) | UP für Upgrades, Automatik, Generatoren, Herausforderungen |
| ✦ | **Grenzbruch** | Upgrade für 1000 UP | Punkte wachsen über die Grenze, wiederholbare Upgrades |
| ☼ | **Urknall** | 1e3000 Punkte nach dem Grenzbruch | Funken, Funken-Baum, Sterne, Schmiede |

Laut Simulation dauert der Weg zum ersten Urknall etwa 8½ Stunden. Jeder weitere geht
deutlich schneller. Die genauen Regeln jeder Ebene stehen unten unter
[Nachschlagen](#nachschlagen).

---

## Steuerung

**Überall**

| Taste | Aktion |
|---|---|
| `Tab` / `Shift+Tab` | nächste / vorige Ansicht |
| `↑` `↓` | Eintrag wählen |
| `b` | alles kaufen (je nach Ansicht: Level, Upgrades, Schmiede …) |
| `A` | alle bereiten Ringe aufsteigen lassen |
| `p` · `u` · `k` | Prestige · Unendlichkeit · Urknall (je zweimal drücken) |
| `f` | Diagramm: Fortschritt oder Anteile der Formel |
| `s` · `q` | speichern · speichern und beenden |
| `?` / `h` | Hilfe (das Spiel läuft weiter) |

**In den Ansichten**

| Ansicht | Tasten |
|---|---|
| Ringe | `1`–`0` Ring wählen und kaufen · `Enter` kaufen · `m` maximal · `a` Ascension |
| Beförderung | `1`–`4` Bonus wählen · `Enter` befördern · `b` den schwächsten befördern |
| Upgrades | `Enter` kaufen · `m` wiederholbares Upgrade maximal kaufen |
| Generatoren | `1`–`4` wählen · `Enter` kaufen · `m` maximal · `b` alle (günstigster zuerst) |
| Herausforderungen | `1`–`4` wählen · `Enter` starten · `x` abbrechen |
| Automatik | `1`–`8` wählen · `Enter` an/aus (oder kaufen) · `+`/`-` Schwelle ändern |
| Verlauf | `z` Zeitraum (alles, 4 h, 1 h) |
| Urknall | `Enter` Knoten kaufen oder Herausforderung starten · `x` abbrechen |
| Schmiede | `Enter` Schmiede bauen, Ring veredeln, Stufe kaufen |
| Sterne | `1`–`8` wählen · `Enter` an/aus bzw. für den nächsten Durchlauf vormerken |
| Roguelike | `1`–`5` Karte nehmen · `v` Malus verwerfen · `n` neuer Lauf · `w` Spielstand wechseln |

Was zurücksetzt, braucht immer eine Bestätigung: Taste zweimal drücken.

---

## Tipps

- **Nicht an der Grenze warten.** Warten bei 1.79e308 bringt höchstens ×2 UP,
  öfter `u` zu drücken fast immer mehr.
- **Automatik zuerst.** Mit den ersten UP lohnt sich vor allem Automatik: Auto-Kauf,
  Auto-Ascension, Auto-Prestige.
- **Wer zündet zuerst?** In der Ansicht „Automatik“ zeigt ein Diagramm, wie nah Prestige,
  Beförderung, Unendlichkeit und Urknall an ihrer Schwelle sind. Bricht eine Kurve immer
  wieder ein, setzt eine andere Automatik vorher zurück. Dann deren Schwelle mit `+` erhöhen.
- **Auto-Urknall kommt nie?** Er vergleicht mit dem letzten Urknall. War der sehr groß,
  stell ihn einmal auf ×0,1, danach wieder auf ×1.
- **Der Schatten** (Upgrade) zeigt, wie du gegen eine Referenz-Strategie stehst.
  Man kann ihn schlagen.
- **Zahlen lesen:** `1,234e  56` heißt 1,234 · 10^56. Jede Zahl ist gleich breit, das Komma
  steht immer an derselben Stelle – so springt beim Hochzählen nichts.

---

## Mit mehreren Rechnern spielen (Verbund)

Mehrere Rechner können ihren Fortschritt über ein gemeinsames Git-Repository teilen.
Jeder spielt sein eigenes Spiel; wer Partner hat, wird schneller, und wer hinten liegt,
wird nach vorn gezogen. Die Rechner verbinden sich nicht direkt miteinander.

1. Ein leeres, privates Repository anlegen (z. B. auf GitHub).
2. Auf jedem Rechner klonen und dafür sorgen, dass `git push` ohne Rückfrage klappt
   (SSH-Schlüssel ohne Passphrase-Abfrage oder gespeicherter Token):
   ```bash
   git clone git@github.com:NAME/kreislauf-pool.git ~/kreislauf-pool
   ```
3. Spielen mit:
   ```bash
   python3 -m kreislauf --pool ~/kreislauf-pool --name Laptop
   ```

Die Ansicht **Verbund** zeigt Partner, Boni, den letzten Abgleich und Fehler; `[a]`
gleicht sofort ab. Formeln unter „Nachschlagen“.

---

## Nachschlagen

Alle Regeln und Formeln, nach Ebene geordnet. Aufklappen, wenn du es genau wissen willst.

<details>
<summary><b>Ringe, Meilensteine, Ascension</b></summary>

- **Punkte pro Runde** = (Produkt aller Ring-Mults × Prestige-Mult) ^ Exponent.
  Jede Runde erhöht außerdem den Mult des Rings um seinen Zuwachs.
- **Freischalten:** 10 Ringe von Rot bis Weiß. Hat ein Ring Level 10, wird der nächste frei.
- **Meilensteine ★:** Bei 25 und 50 gekauften Leveln eines Rings, danach alle 100, dreht er
  ×1,5 schneller. Ascension behält sie, Prestige setzt sie zurück.
- **Ascension:** An der Obergrenze (100, +10 je Ascension) fällt der Ring auf Level 5 zurück.
  Sein Mult wächst danach 10-mal schneller, die Level werden teurer.
- **Ring-Kurven:** Runden/s wachsen nicht gleichmäßig mit dem Level, sondern nach einer
  eigenen Kurve je Ring über x = Level / Obergrenze:
  Runden/s = Grundtempo · Obergrenze · g(x) · 1,5^Meilensteine · Boni.
  Die zehn Grund-Ringe haben logistische S-Kurven, deren steilste Stelle von Ring zu Ring
  wandert: (i − 0,5) / 10, also 0,05 bei Rot und 0,95 bei Weiß (Steilheit 10). Jede Kurve ist
  auf **gleiche Fläche** normiert: Über den ganzen Bereich gemittelt dreht jeder Ring so schnell
  wie bei gleichmäßigem Anstieg. Die unterste Zeile der Ringe-Ansicht zeigt die Kurve des
  gewählten Rings, die aktuelle Stelle und den Faktor gegenüber gleichmäßig.

  | Ring | Faktor bei x = 0,25 | 0,5 | 0,75 | an der Obergrenze |
  |---|---|---|---|---|
  | Rot | ×1,9 | ×1,2 | ×0,79 | ×0,59 |
  | Gelb | ×1,3 | ×1,3 | ×0,92 | ×0,69 |
  | Türkis | ×0,40 | ×1,1 | ×1,2 | ×0,91 |
  | Blau | ×0,09 | ×0,51 | ×1,4 | ×1,4 |
  | Weiß | ×0,02 | ×0,11 | ×0,82 | ×3,2 |
- Setzt ein Prestige die Ringe zurück, zeigt die Ansicht bis zu 10 s den höheren Stand von
  vorher, damit nichts flackert. Gerechnet wird mit den echten Werten.

**Urknall-Ringe** kommen nach und nach dazu (mit `↑↓` und `Enter` kaufen):

| Ring | ab Urknall | Grundkosten | Kostenfaktor | Mult-Zuwachs |
|---|---|---|---|---|
| Nebel | 1 | 1e300 | 2 | ×3 |
| Komet | 2 | 1e500 | 3 | ×10 |
| Nova | 3 | 1e800 | 5 | ×30 |
| Pulsar | 5 | 1e1200 | 8 | ×100 |
| Quasar | 8 | 1e1800 | 12 | ×300 |
| Kern | 12 | 1e2500 | 20 | ×1000 |

Auch die Urknall-Ringe haben eigene Kurven, aber **über die Zeit**: x = Zeit seit dem
letzten Urknall / 1 h (danach bleibt x = 1). Ihr Tempo ist im Level wieder gleichmäßig:

    Runden/s = Basis · Level · f(x) / Mittelwert(f) · Meilensteine · Boni

Über die erste Stunde gemittelt ist der Faktor 1. Direkt nach einem Urknall stehen die
Urknall-Ringe still, nach einer Stunde laufen sie mit dem Faktor der letzten Spalte.

| Ring | Kurve f(x) | Form | nach 1 h |
|---|---|---|---|
| Nebel | Gompertz e^(−6·e^(−6x)) | langes Verdichten, weich auslaufender Anstieg | ×1,62 |
| Komet | glatte Stufe bei x = 0,5 (Breite 0,06) | „Periheldurchgang“ nach 30 min | ×2 |
| Nova | Smootherstep 6x⁵ − 15x⁴ + 10x³ | ruhig an den Enden, Ausbruch dazwischen | ×2 |
| Pulsar | x + sin(8πx) / (8π) | pulsiert in vier Takten (alle 15 min) | ×2 |
| Quasar | x / (1 − 0,95x) | Pol knapp hinter der Stunde | ×8,8 |
| Kern | Teufelstreppe (Cantor-Funktion) | steigt nur in fraktalen Sprüngen | ×2 |

Die Zeile unter der Ring-Liste zeigt bei Urknall-Ringen, wie weit die Stunde gelaufen ist.

Spät im Spiel werden die Grund-Ringe nach jeder Ascension sofort wieder bis zur
Obergrenze gekauft; dann zählt vor allem der Faktor an der Obergrenze.

</details>

<details>
<summary><b>Der Runden-Balken</b></summary>

Der Balken zeigt die laufende Runde in Achtel-Schritten (`█▉▊▋▌▍▎▏░`).

- **Füllbalken-Phase:** In den ersten 100 Ascensions (alle Ringe zusammen, etwa die erste
  halbe Stunde) bleibt er ein Füllbalken. Ist eine Runde zu kurz zum Zusehen, füllt er sich
  einmal je Paket aus N Runden. N ist die kleinste Zweierpotenz, mit der eine Füllung
  mindestens T Sekunden dauert. T sinkt von 8 s alle 10 Ascensions bis 2 s
  (8 · (1/4)^(⌊Ascensions/10⌋/9)).
- **Danach:** Dauert eine Runde kürzer als 2 Sekunden (oder 8 Bilder), ist der Balken voll
  und eine Welle pendelt darin (Sinus). Jeder Ring pendelt 6 % schneller als der vorige,
  so laufen die Wellen auseinander und treffen sich ab und zu.

Frühe Stufen (Pendel-Dauer hin und zurück 150 s):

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

Ab 1e6 Runden/s Schattierungen – je schneller, desto heller und ruhiger:

| Runden/s | Grund | Welle | Pendel-Dauer |
|---|---|---|---|
| ab 1e6 | `█` | `▓▒▓` | 150 s |
| ab 1e20 | `▓` | `▒` | 180 s |
| ab 1e60 | `▒` | `░` | 220 s |
| ab 1e150 | `░` | `▒` | 270 s |

</details>

<details>
<summary><b>Die Formel in der Kopfzeile</b></summary>

Oben steht die Formel der Punkte pro Sekunde mit allen Teilen, die gerade wirken, z. B.
`Punkte/s = (Ringe(Energie)·Prestige·Zeit)^Exp·Runden/s`. Je mehr Stellen ein Teil beiträgt,
desto kräftiger ist er gefärbt (Grau → Lila, der stärkste fett). Beim Exponenten zählt, was er
über ^1 hinaus bringt; bei der Energie, wie stark sie die Ring-Mults vervielfacht.
Ist die Zeile zu schmal, entfällt der Schatten-Vorsprung (er steht auch im Verlauf).

</details>

<details>
<summary><b>◆ Prestige und ▲ Beförderung</b></summary>

**Prestige** (ab 1e10 Punkten) setzt Punkte und Ringe zurück und gibt dauerhaft

- Mult: `2^(log10(Punkte) − 9)`
- Exponent: `1 + (log10(Punkte) − 9) / 130`

**Beförderung** (ab Prestige-Mult ×1e8, jetzt oder beim nächsten Prestige) setzt zusätzlich
Prestige zurück und gibt `(P.Mult / 1e8) ^ 0,3` Erfahrung für **einen** Bonus.
Level L braucht insgesamt 2^L − 1 Erfahrung.

| Bonus | Wirkung |
|---|---|
| Ertrag | Mult-Zuwachs aller Ringe × (1 + 0,5 · L · V) |
| Tempo | Runden/s aller Ringe × (1 + 0,25 · √L · V) |
| Aufstiegskraft | Faktor pro Ascension: 10 + 0,3 · L^0,8 · V |
| Verstärker | V = 1 + 0,06 · √L, verstärkt die drei anderen |

Die Ansicht zeigt je Bonus Level, Faktor, Erfahrung und was bis zum nächsten Level fehlt,
rechts daneben, was eine Beförderung jetzt bringen würde.

</details>

<details>
<summary><b>∞ Unendlichkeit</b></summary>

Bei 1.79e308 Punkten ist ein Durchlauf am Ende. `u` setzt Ringe und Prestige zurück;
Beförderungs-Erfahrung, Generatoren und Energie bleiben. Dafür gibt es
**Unendlichkeits-Punkte (UP)**: 1 UP plus 1 je geschaffter Herausforderung.

Wartest du an der Grenze, wächst der Gewinn langsam: × (1 + t / (4 h + t)), also +50 % nach
4 Stunden, höchstens ×2. Öfter `u` zu drücken bringt trotzdem fast immer mehr.

Mit UP kaufst du:

- **Upgrades** (20 Stück, teils mit Voraussetzungen): vor allem Automatik, dazu Exponent,
  Tempo, Aufstiegskraft und mehr.
- **Generatoren:** Generator 1 erzeugt Energie, Generator 2 erzeugt Generator 1 und so weiter.
  Jeder Kauf verdoppelt die Leistung. Energie multipliziert den Mult-Zuwachs aller Ringe
  mit `(1 + Energie)^0,4`.
- **Herausforderungen:** ein Durchlauf bis 1.79e308 mit Erschwernis (nur 5 Ringe, keine
  Beförderungen, Obergrenze 50, teurere Ringe). Jede geschaffte gibt eine dauerhafte
  Belohnung und +1 UP pro Unendlichkeit.

</details>

<details>
<summary><b>✦ Grenzbruch</b></summary>

Für 1000 UP wachsen die Punkte über 1.79e308 hinaus. Unendlichkeit geht ab der Grenze
jederzeit und bringt mehr, je weiter du darüber bist: × `(log10(Punkte) / 308)³`, bei 1e616
also ×8. Für Prestige zählen Punkte über der Grenze nur gedämpft (Wurzel der zusätzlichen
Stellen), sonst schaukelt sich das Wachstum endlos auf.

**Auto-Upgrade** (5000 UP) kauft Upgrades in Listen-Reihenfolge und wiederholbare Upgrades
(günstigstes zuerst); es bleibt beim Urknall erhalten.

**Wiederholbare Upgrades** (↻) lassen sich beliebig oft kaufen. Jeder Kauf macht den nächsten
teurer, und der Aufschlag wächst mit:

| Upgrade | Wirkung je Stufe | Grundpreis |
|---|---|---|
| Ertrag+ | Mult-Zuwachs ×2 | 1000 UP |
| Tempo+ | Runden/s ×1,5 | 1000 UP |
| Generator+ | alle Generatoren ×2 | 1000 UP |
| Exponent+ | Exponent +0,005 | 1e4 UP |
| UP+ | UP-Gewinn ×2 | 1e4 UP |
| Energiefluss | Energie-Hochzahl +0,02 | 1e5 UP |

</details>

<details>
<summary><b>☼ Urknall: Funken, Meilensteine, Funken-Baum</b></summary>

Ab 1e3000 Punkten nach dem Grenzbruch (`k`). Setzt fast alles zurück, auch UP, Upgrades,
wiederholbare Upgrades, Generatoren, Herausforderungen und Beförderungen. Dafür gibt es
**Funken**: `3 × (Stellen / 3000)⁴`, also 3 bei 1e3000 und 48 bei 1e6000. Gezählt wird der
*beste* Punktestand im laufenden Urknall-Durchlauf – Prestige, Beförderung und Unendlichkeit
senken den möglichen Gewinn nicht.

**Meilensteine** nach Anzahl der Urknalls:

| Urknalls | Belohnung |
|---|---|
| 1 | Automatik-Upgrades (auch Auto-Upgrade), Chronik und Schatten bleiben; die Hälfte der Beförderungs-Level bleibt |
| 2 | Start mit 100 UP nach jedem Urknall |
| 3 | 3. Konstellations-Platz |
| 5 | Herausforderungen bleiben geschafft |
| 8 | 4. Konstellations-Platz |
| 12 | 90 % der Beförderungs-Level bleiben |
| 20 | Grenzbruch bleibt gekauft |

**Funken-Baum** (Ansicht „Urknall“), Knoten mit Voraussetzungen:

| Knoten | Funken | Wirkung |
|---|---|---|
| Glut | 1 | Runden/s ×3 und Mult-Zuwachs ×3 |
| Erinnerung | 1 | beim Urknall bleiben drei Viertel der Beförderungs-Level |
| Nachglühen | 2 | UP-Gewinn ×3 |
| Funkenflug | 2 | Funken-Gewinn ×2 |
| Sternenstaub | 3 | +1 Konstellations-Platz |
| Uhrwerk | 3 | Auto-Urknall |
| Kernkraft | 5 | alle Generatoren ×100 |
| Tiefenzeit | 8 | Exponent +0,05 |
| Blasebalg | 10 | Auto-Schmiede (braucht Uhrwerk) |
| Grenzgänger | 15 | Grenzbruch-Bonus ^3 → ^3,5 |
| Urfeuer | 25 | Mult-Zuwachs × (1 + Funken insgesamt) |
| Sternenstaub II | 50 | +1 Konstellations-Platz |
| Kartenspiel | 1 | schaltet den Roguelike-Lauf frei |

</details>

<details>
<summary><b>☼ Sterne und Urknall-Herausforderungen</b></summary>

**Konstellationen** (Ansicht „Sterne“) sind dauerhafte Boni, aber nur so viele, wie es Plätze
gibt (2 am Anfang, mehr durch Meilensteine, Funken-Baum und „Einsamkeit“). Wählen kannst du
nur bis zur ersten Unendlichkeit nach einem Urknall. Solange Plätze frei sind, steht oben
„☆ Sterne frei“ und die Auto-Unendlichkeit wartet bis zu 2 Minuten. Danach merkst du
Konstellationen für den nächsten Durchlauf vor (grün `→✦`; gelb `[✦]` gilt jetzt).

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
Bis zur ersten Unendlichkeit nach einem Urknall setzt der Start nur Ringe und Prestige
zurück, danach den ganzen Durchlauf (ohne Funken). Geschafft mit dem nächsten Urknall.

| Herausforderung | Erschwernis | Belohnung |
|---|---|---|
| Stillstand | keine Generatoren | Energie-Hochzahl +0,1 |
| Einsamkeit | nur die ersten 6 Ringe | +1 Konstellations-Platz |
| Gegenwind | Exponent ×0,8 | Exponent +0,05 |
| Gedächtnislos | Beförderungs-Boni wirken nicht | +5 Level auf jeden Beförderungs-Bonus |

</details>

<details>
<summary><b>☼ Sternenschmiede und Roguelike</b></summary>

**Schmieden** (Ansicht „Schmiede“) kosten Funken (5 · 2^n · 1,1^(n(n−1)/2) für die (n+1)-te)
und bleiben über den Urknall. Jede macht **Asche**: 0,1 × (Stellen des besten Punktestands im
laufenden Urknall-Durchlauf / 1000)² pro Sekunde. Mit Asche kaufst du, dauerhaft:

- **Veredeln** je Ring: Ring-Mult hoch (1 + 0,1 × Stufe). Kosten 50 · 1,5^Ring · 3^Stufe.
- **Weitere Stufen** von Upgrades, beliebig oft (wirken, solange das Upgrade gekauft ist).
  Stufe n+1 kostet Grundpreis · 10^n · 2^(n(n−1)/2) Asche:

| Stufe | Wirkung je Stufe | Grundpreis |
|---|---|---|
| Exponent I+ | +0,02 auf den Exponenten (Upgrade: +0,01) | 200 |
| Geduld+ | +0,05 Hochzahl je Verdopplung der Laufzeit (Upgrade: 0,05) | 500 |
| Erfahrung zählt+ | +0,3 auf die Hochzahl von (1 + Unendlichkeiten) (Upgrade: 0,3) | 1000 |
| Exponent II+ | +0,04 auf den Exponenten (Upgrade: +0,02) | 2000 |
| Aufwind+ | +4 Aufstiegskraft (Upgrade: +2) | 3000 |
| Doppelte Punkte+ | UP ×5 (Upgrade: ×2) | 5000 |

Die Auto-Schmiede (Blasebalg) baut erst, wenn alle Funken-Knoten gekauft sind, und kauft mit
Asche immer das Günstigste.

**Roguelike-Lauf** (nach dem Knoten „Kartenspiel“): ein eigener Spielstand von null an
(`save-roguelike.json`), mit Bonus-, Malus- und Pakt-Karten, die von Zeit zu Zeit zur Wahl
liegen. `w` wechselt zwischen normalem Spiel und Lauf.

</details>

<details>
<summary><b>Automatik</b></summary>

Die Automatik läuft auch offline und entscheidet einmal pro Sekunde Spielzeit – unabhängig
von der Bildrate, im selben Takt wie die Referenz-Strategie.

- **Reihenfolge:** Urknall, Schmiede, Upgrades, Unendlichkeit, Beförderung, Prestige,
  Ascension, Kauf. Von den vier, die zurücksetzen, zündet höchstens eine pro Sekunde.
- **Schwellen** (`+`/`-`):

  | Automatik | löst aus, wenn … | einstellbar |
  |---|---|---|
  | Prestige | neuer Prestige-Mult ≥ Faktor × aktueller | ×1,5 bis ×1e100 |
  | Beförderung | der schwächste Bonus mindestens N Level gewinnt | 1 bis 100 Level |
  | Unendlichkeit | (nach dem Grenzbruch) UP-Gewinn ≥ Faktor × aktuelle UP | ×0 bis ×1e12 |
  | Urknall | Funken-Gewinn ≥ Faktor × Gewinn des letzten Urknalls | ×0 bis ×1e12 |

- Steht der Durchlauf vor dem Grenzbruch an der Grenze, setzt die Automatik nichts zurück,
  damit die Unendlichkeit nicht verloren geht. In einer Urknall-Herausforderung reicht
  Auto-Urknall ein Funke.
- Unter Auto-Unendlichkeit und Auto-Urknall steht der Stand: grün „bereit“, gelb „wartet“
  (jetzt / nötig), gelb und fett „kaum erreichbar“, wenn die Schwelle mehr als das Zehnfache
  des besten Gewinns der letzten Durchläufe verlangt.
- **Diagramm „Wer zündet zuerst?“** (ab etwa 30 Zeilen Fensterhöhe): die letzten 5 Minuten,
  wie nah Prestige, Beförderung, Unendlichkeit und Urknall an ihrer Schwelle sind (in Stellen,
  100 % = löst aus), mit Marken P/B/∞/U, wo eine gezündet hat. Gemessen wird nur, solange
  die Ansicht offen ist.

</details>

<details>
<summary><b>Chronik, Schatten und Fortschritt</b></summary>

Die **Chronik** (2 UP) schaltet die Ansicht „Verlauf“ frei: dein Fortschritt als Kurve über
die Spielzeit, logarithmisch, mit Marken für erstes Prestige (P), erste Beförderung (B),
erste Unendlichkeit (∞), alle Herausforderungen (H), Grenzbruch (G) und ersten Urknall (U).
Aufgezeichnet wird von Anfang an. Ab 161 Spalten Breite steht das Diagramm zusätzlich rechts
neben jeder Ansicht (letzte Stunde). `f` zeigt stattdessen die **Anteile der Formel**:
je Teil eine Linie in % des stärksten, gemittelt je Minute.

Der **Fortschritt** ist ein einziger Wert, der nur steigt:
`Stellen des Punkte-Rekords + 50 × Stellen der verdienten UP + 500 × Stellen der verdienten Funken`.

Der **Schatten** (25 UP) legt die Kurve einer Referenz-Strategie daneben: ein Bot mit festen,
guten Regeln. Die Kopfzeile zeigt deinen Vorsprung oder Rückstand, der Verlauf die
Wendepunkte im Vergleich.

</details>

<details>
<summary><b>Abzeichen</b></summary>

Abzeichen stehen als bunte Symbole über dem unteren Trennstrich (fehlende als `·`) und
bleiben für immer. Alle Bedingungen stehen in der Hilfe (`?`, Seite 4); Abzeichen späterer
Ebenen und die geheimen erscheinen dort erst, wenn du sie kennst bzw. hast.

| Gruppe | Abzeichen |
|---|---|
| Ebenen | `◆` erstes Prestige · `▲` erste Beförderung · `∞` erste Unendlichkeit · `⚑` alle Herausforderungen · `✦` Grenzbruch · `☼` erster Urknall |
| Bronze / Silber / Gold | `◇` 10/100/1000 Prestiges · `○` 10/100/1000 Unendlichkeiten · `♦` 5 Ringe / alle / alle mit Ascension · `♠` ein Ring mit 5/25/100 Ascensions · `♣` ein Beförderungs-Bonus auf Level 10/30/80 · `■` 1e100/1e1000/1e3000 Punkte · `≈` 1e6/1e20/1e100 Energie · `☆` 5/10/15 Upgrades |
| Geheim | sechs Stück, die Bedingung verrät erst das Abzeichen selbst |

</details>

<details>
<summary><b>⚭ Verbund</b></summary>

Das Spiel speichert keine Zugangsdaten und fragt nie nach einem Passwort. Es ruft nur
`git` im Ordner von `--pool` auf: alle 5 Minuten (und beim Beenden) `pull`, die eigene
Datei `pool/<Kennung>.json` schreiben, `commit`, `push`. Jeder Rechner schreibt nur seine
eigene Datei, daher gibt es keine Konflikte. Fehlt das Netz, rechnet das Spiel mit dem
letzten bekannten Stand weiter. Ohne `--pool` gibt es keine Verbund-Boni; der
Roguelike-Lauf nimmt nicht teil.

Ein Partner ist **aktiv**, wenn sein Eintrag höchstens 24 Stunden alt ist. Verglichen
wird der Fortschrittswert der Chronik.

| Bonus | Wirkung |
|---|---|
| Partner-Bonus | Runden/s × (1 + 0,75 · aktive Partner), höchstens 4 Partner (×4) |
| Sog | s = min(Rückstand zum besten Partner, 400) / 400; Mult-Zuwachs × 10^s, UP × (1 + 2·s) |

Der Sog hilft nur dem, der hinten liegt, und verschwindet, sobald er aufgeholt hat. In der
Simulation (Referenz-Strategie) erreicht ein Neuling, dessen Partner schon einen Urknall
hinter sich hat, die erste Unendlichkeit nach etwa 50 Minuten (allein 3 h 10) und den
ersten Urknall nach etwa 3 h 30 (allein 8 h 20). Zwei gleichzeitig startende Rechner
sind je etwa 20 % schneller.

Offline gilt der zuletzt bekannte Stand der Partner. Der Schatten spielt weiter allein;
ist der Verbund aktiv, steht „⚭ Verbund“ daneben.

</details>

<details>
<summary><b>Zahlendarstellung</b></summary>

Jede Zahl ist genau 12 Zeichen breit, jede Stelle steht immer in derselben Spalte:

```
  1,000
 17,800
999,999
  1,000e   3
  9,575e  47
  1,798e 308
  3,200e1512
```

3 Stellen vor dem Komma, 3 danach, ab 1000 mit festem Exponentenfeld (ab e10000 mit weniger
Nachkommastellen, z. B. `1,23e12345`). Zeiten stehen als `Std:Min:Sek`. In Meldungen sind
Zahlen kompakt (`9,575e47`).

</details>

---

## Rechenzeit

Das Spiel zeichnet 4-mal pro Sekunde und schläft dazwischen. Am Anfang braucht es unter
1 % CPU, spät im Spiel mit 15 Ringen und voller Automatik etwa 2–3 %. Mit `--fps 2` halbiert
sich das ungefähr.

---

## Für Entwickler

```bash
python3 -m unittest discover -s tests   # Tests
python3 tools/referenz.py 18            # Referenzkurve für den Schatten neu erzeugen (~2 min)
python3 tools/desmos.py formeln         # Formeln für Desmos (siehe docs/desmos.md)
python3 tools/desmos.py daten > d.tsv   # Simulationsdaten für Desmos
```

Die Referenz nach jeder Balance-Änderung neu erzeugen. Stufenplan, Entscheidungen und
Simulationsergebnisse stehen in [docs/plan.md](docs/plan.md).

**Ausbaustufen:** ✅ Ringe, Ascension, Prestige · ✅ Meilensteine, Beförderung ·
✅ Unendlichkeit · ✅ Grenzbruch · ✅ Chronik und Schatten · ✅ Urknall · ✅ Abzeichen ·
✅ Verbund
