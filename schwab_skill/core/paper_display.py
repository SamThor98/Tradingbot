"""Share count printed on a paper entry alert. Display only.

Nothing here places, sizes, or sends an order. Callers pass the alert's own
stop: the swing book's 7–10% stop, or the conviction name's max-pain stop
from the first paper buy.
"""

from __future__ import annotations

import math

DEFAULT_RISK_DOLLARS = 1000.0


def paper_display_shares(entry: float, stop: float, risk_dollars: float) -> int | None:
    """floor(risk_dollars / (entry - stop)). None when that risk is not a long stop."""
    try:
        gap = float(entry) - float(stop)
        budget = float(risk_dollars)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(gap) or not math.isfinite(budget):
        return None
    if gap <= 0 or budget <= 0:
        return None
    return int(math.floor(budget / gap))


def _money(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return f"${value:,.0f}"
    return f"${value:,.2f}"


def paper_share_line(entry: float, stop: float, risk_dollars: float) -> str:
    """One alert line. The count is paper display only."""
    shares = paper_display_shares(entry, stop, risk_dollars)
    if shares is None:
        return (
            "Paper display only: share count omitted because the stop is not below the entry. "
            "Not an order. Not a size sent anywhere."
        )
    return (
        f"Paper display only: {shares} shares risk {_money(float(risk_dollars))} "
        f"from {float(entry):.2f} to the stop {float(stop):.2f}. "
        "Not an order. Not a size sent anywhere."
    )
