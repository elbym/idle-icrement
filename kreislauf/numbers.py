"""Große Zahlen und deren Formatierung.

Normale Gleitkommazahlen enden bei ~1.79e308. Wir nutzen deshalb
``decimal.Decimal`` (in C implementiert, schnell genug) mit riesigem
Exponentenbereich.
"""

from decimal import Decimal, getcontext, ROUND_FLOOR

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


def fmt(x: Decimal, digits: int = 2) -> str:
    """Kompakte Darstellung: 1.234 / 12.345 / 1.23e12."""
    if x.is_nan():
        return "NaN"
    if x == 0:
        return "0"
    if x < 0:
        return "-" + fmt(-x, digits)
    if x < D("1e6"):
        if x >= 1000 or x == x.to_integral_value():
            return str(int(x))
        return f"{float(x):.{digits}f}"
    exp = x.adjusted()
    mant = x.scaleb(-exp)
    m = round(float(mant), digits)
    if m >= 10:  # Rundung auf 10.00
        m /= 10
        exp += 1
    return f"{m:.{digits}f}e{exp}"


def fmt_int(x: int | Decimal) -> str:
    """Ganze Zahlen ohne Nachkommastellen, große in e-Schreibweise."""
    if x < 1_000_000:
        return str(int(x))
    return fmt(D(x))


def fmt_time(seconds: float) -> str:
    s = int(seconds)
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    if d:
        return f"{d}d {h}h {m}m"
    if h:
        return f"{h}h {m}m"
    if m:
        return f"{m}m {s}s"
    return f"{s}s"
