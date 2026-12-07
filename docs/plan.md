# Ausbauplan

Stand der Stufen:

| Stufe | Inhalt | Status |
|---|---|---|
| 1 | Ringe, Ascension, Prestige | ✅ |
| 2 | Meilensteine, Beförderung | ✅ |
| 3 | Unendlichkeit: Upgrades, Automatik, Generatoren, Herausforderungen | ✅ |
| 4a | Grenzbruch: Punkte über 1,8e308, wiederholbare Upgrades | ✅ |
| – | Chronik und Schatten: eigener Verlauf als Kurve, Vergleich mit einer Referenz-Strategie | ✅ |
| 4b | Urknall: Funken, Konstellationen, Urknall-Herausforderungen | geplant |

## Stufe 4b: Urknall

Eine dritte Reset-Ebene über der Unendlichkeit. Sie soll sich anfühlen wie
der Schritt von Prestige zur Unendlichkeit: Man verliert viel, wird aber
spürbar schneller und bekommt neue Werkzeuge.

### Freischaltung und Reset

- Möglich ab einem Rekord von **1e1000 Punkten im aktuellen Durchlauf** nach dem
  Grenzbruch. Wir koppeln den Urknall an Punkte und nicht an UP, weil die
  Preise der wiederholbaren Upgrades sonst die Freischaltung bestimmen würden.
- Taste `k` (zweimal drücken zum Bestätigen).
- **Setzt zurück:** Punkte, Ringe, Prestige, Beförderungen (komplett), UP,
  Unendlichkeits-Upgrades außer Automatik, wiederholbare Upgrades,
  Generatoren, Energie, Herausforderungen.
- **Bleibt:** Automatik-Upgrades (ab Meilenstein, siehe unten), Chronik und
  Schatten, Statistik, Verlauf.

### Währung: Funken

- Gewinn: `Funken = floor(10 ^ ((log10(Punkte) / 1000) − 1))`, also 1 Funke bei
  1e1000 und 10 bei 1e2000 (Feinschliff per Simulation).
- Funken werden für den Funken-Baum ausgegeben. Konstellationen kosten keine
  Funken, sie werden mit Urknall-Meilensteinen freigeschaltet.

### Urknall-Meilensteine (nach Anzahl Urknalls)

| Urknalls | Belohnung |
|---|---|
| 1 | Automatik-Upgrades bleiben erhalten |
| 2 | Start mit 100 UP nach jedem Urknall |
| 3 | 3. Konstellations-Platz |
| 5 | Herausforderungen bleiben geschafft |
| 8 | 4. Konstellations-Platz |
| 12 | 10 % der Beförderungs-Erfahrung bleiben erhalten |
| 20 | Grenzbruch bleibt gekauft |

### Konstellationen

Acht dauerhafte Boni, von denen nur so viele aktiv sein können, wie es Plätze
gibt: 2 zu Beginn, mehr über Meilensteine und den Funken-Baum. Die Belegung
ist nur direkt nach einem Urknall änderbar, damit sie eine echte
Entscheidung bleibt.

| Konstellation | Wirkung |
|---|---|
| Schmied | Ring-Kosten-Faktor −0,03 |
| Läufer | Runden/s × (1 + Urknalls) |
| Sammler | Mult-Zuwachs × Funken^0,5 |
| Lehrer | Beförderungs-Erfahrung ×10 |
| Wächter | Herausforderungen zählen doppelt für UP |
| Dynamo | Generatoren ×1e3 |
| Ausdauer | Prestige-Dämpfung über der Grenze schwächer (Wurzel → ^0,6) |
| Schatz | UP ×(1 + log10(Funken + 1)) |

### Funken-Baum (etwa 10 Knoten)

Ein kleiner Baum wie bei den Unendlichkeits-Upgrades, zum Beispiel:

- Funkenflug: Funken ×2
- Frühstart: Start jedes Urknalls mit Rot und Orange auf Level 50
- Sternenstaub: +1 Konstellations-Platz
- Grenzgänger: Grenzbruch-Bonus ^3 → ^3,5
- Uhrwerk: Auto-Urknall mit Schwelle (Funken-Gewinn ≥ Faktor × Funken)
- weitere Knoten nach Simulation

### Urknall-Herausforderungen (4)

Durchläufe bis 1e1000 mit Erschwernis, jede mit dauerhafter Belohnung:

1. **Stillstand:** keine Generatoren
2. **Einsamkeit:** nur 3 Ringe
3. **Gegenwind:** Exponent ×0,8
4. **Gedächtnislos:** keine Beförderungs-Boni und kein Prestige-Mult über ×1e100

### Oberfläche

- Neue Ansichten „Urknall“ (Meilensteine, Funken-Baum) und „Sterne“
  (Konstellationen).
- Die Reiter-Leiste wird dafür zu breit. Sie bekommt Kurznamen
  (z. B. „Ringe Bef. Upgr. Gen. Hrsf. Auto Verl. Urkn. Sterne“), sobald sie
  nicht mehr in die Zeile passt.
- Kopfzeile: Funken neben UP.

### Schatten nach 4b

Die Referenzkurve wird nach dem Einbau mit `python3 tools/referenz.py` neu
erzeugt, damit der Schatten auch den Urknall kennt. Der Fortschrittswert
bekommt dafür einen Funken-Anteil.

### Offene Punkte

- Funken-Formel und Meilenstein-Schwellen per Simulation einstellen
  (Ziel: erster Urknall etwa 4 h nach dem Grenzbruch, zweiter deutlich schneller).
- Speicherformat: Version 6 mit Migration.
