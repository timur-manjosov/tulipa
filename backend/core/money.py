"""Money helpers. All money is ``Decimal`` – never ``float``."""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation, getcontext

getcontext().prec = 40

ZERO = Decimal(0)
ONE = Decimal(1)
HUNDRED = Decimal(100)
CENT = Decimal("0.01")


def D(value: object, default: Decimal | None = None) -> Decimal:
    """Convert API values (str/int/float/None) to Decimal safely.

    Floats are converted through ``str`` so that 0.1 stays 0.1.
    Raises ``ValueError`` for garbage unless a default is given.
    """
    if isinstance(value, Decimal):
        result = value
    elif value is None or value == "":
        if default is not None:
            return default
        raise ValueError("missing numeric value")
    else:
        try:
            result = Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            if default is not None:
                return default
            raise ValueError(f"not a number: {value!r}") from exc
    if not result.is_finite():
        if default is not None:
            return default
        raise ValueError(f"not a finite number: {value!r}")
    return result


def pct(part: Decimal, whole: Decimal) -> Decimal:
    """Percentage ``part / whole * 100``; 0 when ``whole`` is 0."""
    if whole == 0:
        return ZERO
    return part / whole * HUNDRED


def eur(value: Decimal) -> Decimal:
    """Round to cents for display (internal maths keeps full precision)."""
    return value.quantize(CENT, rounding=ROUND_HALF_EVEN)


def de_int(value: Decimal) -> str:
    """German thousands separator for plain-language texts: 8000 -> '8.000'."""
    return f"{value:,.0f}".replace(",", ".")
