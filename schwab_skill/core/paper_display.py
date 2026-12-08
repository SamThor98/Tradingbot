"""Share count printed on a paper entry alert. Display only.

Nothing here places, sizes, or sends an order. Callers pass the alert's own
stop: the swing book's 7–10% stop, or the conviction name's max-pain stop
from the first paper buy.
"""

from __future__ import annotations

import math
from decimal import ROUND_DOWN, Decimal, InvalidOperation

DEFAULT_RISK_DOLLARS = 1000.0
_CENT = Decimal("0.01")
# A printed count past this is not a usable alert line.
_MAX_SHARES = Decimal("1000000000000")


def _money_decimal(value: float) -> Decimal | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    try:
        return Decimal(str(number))
    except InvalidOperation:
        return None


def paper_display_shares(entry: float, stop: float, risk_dollars: float) -> int | None:
    """floor(risk_dollars / (entry - stop)), in cents. None when that is not a long stop.

    Entry and stop are the cents the alert prints. Binary subtraction of those
    cents (``1.0 - 0.99``) is a hair over one cent and used to floor a $1 risk
    to 99 shares. A ratio that overflows returns None instead of raising.
    """
    entry_d = _money_decimal(entry)
    stop_d = _money_decimal(stop)
    budget = _money_decimal(risk_dollars)
    if entry_d is None or stop_d is None or budget is None:
        return None
    try:
        gap = entry_d.quantize(_CENT) - stop_d.quantize(_CENT)
    except InvalidOperation:
        return None
    if gap <= 0 or budget <= 0:
        return None
    try:
        ratio = budget / gap
    except (InvalidOperation, ZeroDivisionError):
        return None
    if not ratio.is_finite() or ratio > _MAX_SHARES:
        return None
    try:
        shares = int(ratio.to_integral_value(rounding=ROUND_DOWN))
    except (InvalidOperation, OverflowError, ValueError):
        return None
    if shares < 0:
        return None
    return shares


def _money(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return f"${value:,.0f}"
    return f"${value:,.2f}"


def paper_share_line(entry: float, stop: float, risk_dollars: float) -> str:
    """One alert line. The count is paper display only."""
    shares = paper_display_shares(entry, stop, risk_dollars)
    if shares is None:
        return (
            "Paper display only: share count omitted because the stop is not below the entry "
            "or the count does not fit. Not an order. Not a size sent anywhere."
        )
    return (
        f"Paper display only: {shares} shares risk {_money(float(risk_dollars))} "
        f"from {float(entry):.2f} to the stop {float(stop):.2f}. "
        "Not an order. Not a size sent anywhere."
    )
