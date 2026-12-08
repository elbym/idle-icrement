"""Große Zahlen und deren Formatierung.

Normale Gleitkommazahlen enden bei ~1.79e308. Wir nutzen deshalb
``decimal.Decimal`` (in C implementiert, schnell genug) mit riesigem
Exponentenbereich.
"""

import functools
import math
import re
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal, getcontext

_ctx = getcontext()
_ctx.prec = 30
_ctx.Emax = 10**15
_ctx.Emin = -(10**15)

D = Decimal
ZERO = D(0)
ONE = D(1)


def floor(x: Decimal) -> Decimal:
    return x.to_integral_value(rounding=ROUND_FLOOR)


def log10(x: Decimal) -> Decimal:
    return x.log10()


def fpow10(x: float) -> Decimal:
    """10^x als Decimal, schnell über float (Genauigkeit wie float, Größe beliebig)."""
    e = math.floor(x)
    return Decimal(repr(10 ** (x - e))).scaleb(e)


def flog10(x: Decimal) -> float:
    """log10 als float, schnell (über den Exponenten); x > 0."""
    e = x.adjusted()
    return e + math.log10(float(x.scaleb(-e)))


# --- Formatierung mit fester Breite -------------------------------------------
#
# Jede Zahl belegt immer NUM_WIDTH Zeichen, jede Stelle steht in derselben
# Spalte, damit beim Hochzählen nichts springt:
#
#     "  1,000     "      "  0,100     "      " 17,800     "
#     "999,999     "      "  1,000e   3"      "  9,575e  47"
#
# Aufbau: 3 Stellen vor dem Komma (rechtsbündig), Komma, 3 Nachkommastellen,
# dann ein 5 Zeichen breites Exponentenfeld ("e" + 4 Stellen, rechtsbündig,
# bei Zahlen unter 1000 leer). Exponenten ab 10000 nehmen Nachkommastellen weg
# ("  1,23e12345"), das Komma bleibt stehen; erst ab e10000000 wird es breiter.

INT_DIGITS = 3
FRAC_DIGITS = 3
EXP_WIDTH = 5
NUM_WIDTH = INT_DIGITS + 1 + FRAC_DIGITS + EXP_WIDTH


def _dec(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    if isinstance(x, float):
        return Decimal(repr(x))
    return Decimal(x)


def _mantissa(x: Decimal, nach: int = FRAC_DIGITS) -> tuple[str, str]:
    """Ganzzahl- und Nachkommateil, auf nach Stellen gerundet."""
    text = f"{x.quantize(Decimal(1).scaleb(-nach), rounding=ROUND_HALF_UP):.{nach}f}"
    whole, _, frac = text.partition(".")
    return whole, frac


VERDECKT = False   # Malus „Blindflug“: fmt() und fmt_int() zeigen nur „???“ (die Oberfläche schaltet)


def fmt(x) -> str:
    """Zahl mit fester Breite (NUM_WIDTH Zeichen), Komma als Dezimaltrennzeichen."""
    if VERDECKT:
        return f"{'???':>{INT_DIGITS}}{'':<{NUM_WIDTH - INT_DIGITS}}"
    return _fmt(x)


@functools.lru_cache(maxsize=1024)
def _fmt(x) -> str:
    """fmt() ohne „Blindflug“; zwischengespeichert, weil viele Zahlen von Bild zu Bild gleich bleiben
    (Runden/s, Zuwachs, Kosten). Das Ergebnis hängt nur vom Wert ab."""
    x = _dec(x)
    if x.is_nan() or x.is_infinite():
        return f"{'?':>{NUM_WIDTH}}"
    sign = "-" if x < 0 else ""
    x = abs(x)
    if x < 1000:
        whole, frac = _mantissa(x)
        if len(whole) <= INT_DIGITS:  # 999,9996 wird sonst zu 1000,000
            return f"{sign + whole:>{INT_DIGITS}},{frac}" + " " * EXP_WIDTH
    exp = x.adjusted()
    nach = max(0, FRAC_DIGITS - max(0, len(str(exp)) - (EXP_WIDTH - 1)))
    whole, frac = _mantissa(x.scaleb(-exp), nach)
    if whole == "10":  # 9,9996 → 10,000 → 1,000 mit Exponent + 1
        exp += 1
        nach = max(0, FRAC_DIGITS - max(0, len(str(exp)) - (EXP_WIDTH - 1)))
        whole, frac = _mantissa(x.scaleb(-exp), nach)
    return f"{sign + whole:>{INT_DIGITS}},{frac}e{exp:>{EXP_WIDTH - 1}}"


def fmt_int(n) -> str:
    """Ganze Zahl mit fester Breite; die letzte Ziffer steht, wo bei fmt() das Komma steht."""
    if VERDECKT:
        return fmt(0)
    n = int(n)
    if abs(n) < 10 ** (INT_DIGITS + 1 + FRAC_DIGITS):
        return f"{n:>{INT_DIGITS + 1 + FRAC_DIGITS}}" + " " * EXP_WIDTH
    return fmt(Decimal(n))


def fmt_exp(x) -> str:
    """Exponent wie ^1,1600 (feste Breite bis 9,9999)."""
    return f"{_dec(x):.4f}".replace(".", ",")


def fmt_time(seconds: float) -> str:
    """Dauer mit fester Breite: Stunden:Minuten:Sekunden, z. B. '    1:05:09'."""
    s = int(seconds)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h:>{NUM_WIDTH - 6}}:{m:02}:{s:02}"


def plain(x) -> str:
    """Zahl für Fließtext (Meldungen): ohne Auffüllung, z. B. '9,575e47' oder '37'."""
    x = _dec(x)
    if abs(x) < 1000 and x == x.to_integral_value():
        return str(int(x))
    return re.sub(r"e\s+", "e", fmt(x).strip())


def plain_simple(x) -> str:
    """Für Fließtext: kleine Zahlen schlicht ('1000', '1,5'), große wie plain() ('1,000e10')."""
    if x < 1_000_000:  # nicht vorher in float wandeln: 2^1024 passt nicht hinein
        return f"{float(x):g}".replace(".", ",")
    return plain(x)


def plain_int(n) -> str:
    return re.sub(r"e\s+", "e", fmt_int(n).strip())


def plain_time(seconds: float) -> str:
    s = int(seconds)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    if h:
        return f"{h} h {m:02} min"
    if m:
        return f"{m} min {s:02} s"
    return f"{s} s"
