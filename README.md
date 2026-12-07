# Kreislauf Idle

Ein Idle-/Incremental-Spiel für das Terminal: Farbige Ringe drehen Runden,
jede Runde bringt Punkte und erhöht den Multiplikator des Rings. Die Zahlen
wachsen weit über 1e308 hinaus.

Das Spiel ist auf geringe CPU-Last ausgelegt: Es aktualisiert den Bildschirm nur
4-mal pro Sekunde und schläft dazwischen.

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

## Steuerung

| Taste | Aktion |
|---|---|
| `1`–`9`, `0` | Ring wählen und ein Level kaufen |
| `↑` `↓` | Ring wählen |
| `Enter` / `Leertaste` | ein Level des gewählten Rings kaufen |
| `m` | so viele Level wie möglich für den gewählten Ring kaufen |
| `b` | alles kaufen (immer das günstigste Level zuerst) |
| `a` / `A` | Ascension für den gewählten Ring / alle bereiten Ringe |
| `p` | Prestige (zweimal drücken zum Bestätigen) |
| `s` | speichern (zusätzlich automatisch alle 30 s und beim Beenden) |
| `q` | speichern und beenden |

## Spielprinzip

- **Ringe:** Es gibt 10 Ringe von Rot bis Weiß. Jedes gekaufte Level macht einen
  Ring schneller. Hat ein Ring Level 10, wird der nächste freigeschaltet.
- **Punkte pro Runde** = (Produkt aller Ring-Multiplikatoren × Prestige-Mult) ^ Exponent.
  Jede Runde erhöht außerdem den Multiplikator des Rings um seinen Zuwachs (`+…`).
- **Ascension:** Bei der Level-Obergrenze (100, +10 je Ascension) fällt der Ring
  auf Level 5 zurück. Dafür wächst sein Multiplikator pro Runde 10-mal schneller,
  aber die Level werden teurer.
- **Prestige** ist ab 1e10 Punkten möglich. Es setzt Punkte und Ringe zurück und
  gibt dafür dauerhaft einen Multiplikator von `2^(log10(Punkte) − 9)` und einen
  Exponenten von `1 + (log10(Punkte) − 9) / 200`.
- **Offline-Fortschritt:** Beim Start wird die Zeit seit dem letzten Speichern
  nachgerechnet, höchstens 24 Stunden.

## Geplante Ausbaustufen

1. ✅ Ringe, Ascension, Prestige
2. Beförderungen: eine zweite Reset-Ebene mit wählbaren Dauer-Boni
3. Unendlichkeit (bei 1.79e308): Upgrade-Baum, Automatisierung, Generator-Kette
4. Weitere Ebenen

## Tests

```bash
python3 -m unittest discover -s tests
```
