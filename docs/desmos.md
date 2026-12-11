# Wachstum in Desmos ansehen

Mit [Desmos](https://www.desmos.com/calculator) lassen sich die Formeln des Spiels mit
Schiebereglern ausprobieren und Simulationsdaten als Kurven ansehen. Alles kommt aus
`tools/desmos.py`; die Zahlen darin stammen aus den Spielkonstanten, sie bleiben also
aktuell, wenn sich die Balance ändert.

Große Zahlen rechnet Desmos nicht (Grenze etwa 1e308). Deshalb steht überall die
**Anzahl der Stellen** (log10): 1e300 Punkte sind 300, ein Faktor ×1000 sind 3.

## 1. Formeln mit Schiebereglern

```bash
python3 tools/desmos.py formeln            # alle Teile
python3 tools/desmos.py formeln kurven     # nur einen Teil
```

Die Ausgabe in die Ausdrucksliste von Desmos einfügen. Jede Zeile ist ein Ausdruck;
Zeilen, die mit `"` beginnen, werden Notizen. Falls Desmos mehrere Zeilen nicht auf
einmal annimmt, die Zeilen einzeln einfügen. Zahlen wie `k=10` werden zu
Schiebereglern.

| Teil | Was man sieht | Achsen |
|---|---|---|
| `kurven` | die zehn S-Kurven der Grund-Ringe auf einmal (`g`), ihr Tempo gegenüber gleichmäßig (`q`); Regler `k` (Steilheit) und `w` (Formstärke) | x = Level / Obergrenze |
| `urknall` | Tempo-Faktor der sechs Urknall-Ringe über die Zeit seit dem Urknall (Funktionen von x, damit Desmos sie zeichnet) | x = Stunden |
| `prestige` | Stellen des Prestige-Mult (`M`) und Exponent (`X`) aus den Stellen der Punkte, mit Dämpfung `d` über der Grenze | x = Stellen der Punkte |
| `formel` | die Formel der Punkte/s als gestapelter Balken; Regler für Ringe, Prestige, Zeit, Runden/s und Exponent | – |
| `daten` | Ausdrücke für die eingefügte Simulationstabelle (Anteile, Tempo) | x = Stunden |

Hinweise:

- **Ring-Kurven:** Die Fläche ist geschlossen gerechnet. Deshalb stimmt die Normierung auch,
  wenn man `k` verschiebt. Nachgerechnet: Abweichung zum Spiel unter 1e-6.
- **Komet:** Desmos hat keine dokumentierte `erf`-Funktion. Die Stufe ist deshalb logistisch
  angenähert, die Abweichung zum Spiel beträgt höchstens 0,02.
- **Kern:** Die Teufelstreppe ist als Punktliste eingefügt; in Desmos beim Ausdruck „Linien“
  einschalten.
- Die Teile verwenden verschiedene Namen und können zusammen in einem Graphen stehen.

## 2. Simulationsdaten

```bash
python3 tools/desmos.py daten > daten.tsv                         # 18 h, alle 5 min eine Zeile
python3 tools/desmos.py daten --stunden 30 --takt 10 > lang.tsv
python3 tools/desmos.py daten --setze PRESTIGE_EXP_DIV=100 > neu.tsv   # Konstante ändern
python3 tools/desmos.py daten --kurve 6 0.5 > kurve.tsv               # Ring-Kurven: k, w
```

Der Referenz-Bot spielt; jede Zeile mittelt `Game.wirkung()` über den Takt. Spalten,
durch Tabulator getrennt und ohne Kopfzeile:

| Spalte in Desmos | Inhalt |
|---|---|
| x₁ | Spielzeit in Stunden |
| y₁ | Stellen durch die Ringe (Mult-Produkt) |
| y₂ | Stellen durch Energie (Generatoren) |
| y₃ | Stellen durch Prestige |
| y₄ | Stellen durch den Zeit-Bonus des Prestige |
| y₅ | Stellen durch den Exponenten (was er über ^1 hinaus bringt) |
| y₆ | Stellen durch Runden/s |
| y₇ | Summe = log10(Punkte/s) |
| y₈ | Stellen der Punkte |
| y₉ | Urknalls bisher |

Ablauf in Desmos:

1. Neuen Graphen öffnen, die Datei in einem Editor öffnen, alles kopieren und in eine
   leere Ausdruckszeile einfügen. Desmos legt eine Tabelle an und benennt die Spalten
   selbst (x₁, y₁, y₂, …), sofern es die erste Tabelle im Graphen ist.
2. In der Tabelle bei jeder Spalte über das Farbsymbol „Linien“ einschalten; Spalten,
   die gerade nicht interessieren, ausblenden.
3. `python3 tools/desmos.py formeln daten` einfügen: Anteile der Teile an der Summe und
   das Tempo (Stellen pro Stunde) als Kurven.
4. **Gestapelt:** Mit `--gestapelt` sind y₁ … y₆ aufsummiert; dann liegen die Teile als
   Flächen übereinander (y₆ = Summe). Die Anteils-Ausdrücke aus Schritt 3 passen dann nicht.
5. **Alt gegen neu:** Zwei Läufe erzeugen (z. B. ohne und mit `--setze`) und beide
   einfügen. Die zweite Tabelle heißt dann x₂, y₁₀ …; Desmos zeigt die Namen im Kopf
   der Tabelle.

Desmos nimmt höchstens 10 000 Zeilen auf einmal; 18 h im 5-min-Takt sind 217 Zeilen.

## Grenzen

Desmos zeigt, wie eine einzelne Formel wirkt und wo im Spielverlauf welcher Teil
trägt. Ob eine Änderung die Balance trifft, zeigt erst die Simulation mit dem Bot,
weil die Automatik jede Konstante in alle Ebenen weiterträgt (siehe CLAUDE.md,
„Balance ändern“).
