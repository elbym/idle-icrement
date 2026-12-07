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

## Offene Ideen

- Urknall-Herausforderungen per Simulation prüfen (vor allem „Einsamkeit“).
- Der Fortschrittswert der Chronik ist innerhalb eines Urknall-Durchlaufs fast
  flach, weil Rekord und Funken erst am Ende wachsen. Eine Idee: Fortschritt des
  laufenden Durchlaufs (Stellen im Durchlauf / 3000) als Bruchteil eines
  Funkens mitzählen.
- Eine fünfte Stufe, falls gewünscht; die Reiter-Leiste hat Kurznamen und
  verträgt noch ein bis zwei Ansichten.
