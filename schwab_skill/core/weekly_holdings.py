"""Read-only 10-week SMA monitor for current holdings.

A weekly close under the 10-week average is flagged. Next to that flag are
the two parts of the low-volume exception: break-week volume under its
10-week average, and a negative slope of weekly volume from the swing high.
This module never sells or places an order.
"""

from __future__ import annotations

import logging
import re
from typing import Any

import pandas as pd

from core.portfolio_analytics import is_option_symbol
from core.weekly_bars import WEEKLY_SMA_WEEKS, with_sma

LOG = logging.getLogger(__name__)

MAX_SYMBOLS = 25
_SYMBOL_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
SWING_LOOKBACK_WEEKS = 52


def _slope(values: list[float]) -> float:
    count = len(values)
    if count < 2:
        return 0.0
    x_mean = (count - 1) / 2.0
    y_mean = sum(values) / count
    denom = sum((index - x_mean) ** 2 for index in range(count))
    if denom <= 0:
        return 0.0
    numer = sum((index - x_mean) * (values[index] - y_mean) for index in range(count))
    return numer / denom


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in {float("inf"), float("-inf")}:
        return None
    return number


def parse_symbol_query(raw: str | None) -> list[str] | None:
    """Comma-separated symbols for the manual book. None means use the account."""
    if raw is None or not str(raw).strip():
        return None
    found: list[str] = []
    for part in str(raw).split(","):
        symbol = part.strip().upper()
        if not symbol or not _SYMBOL_RE.match(symbol) or is_option_symbol(symbol):
            continue
        if symbol not in found:
            found.append(symbol)
        if len(found) >= MAX_SYMBOLS:
            break
    return found


def equity_symbols_from_summary(summary: dict[str, Any] | None) -> list[str]:
    """Equity tickers from the same position rows the portfolio table uses."""
    positions = summary.get("positions") if isinstance(summary, dict) else None
    found: list[str] = []
    for row in positions or []:
        if not isinstance(row, dict):
            continue
        if str(row.get("asset_type") or "").upper() == "OPTION":
            continue
        symbol = str(row.get("symbol") or "").strip().upper()
        if not symbol or symbol == "?" or is_option_symbol(symbol):
            continue
        if symbol not in found:
            found.append(symbol)
        if len(found) >= MAX_SYMBOLS:
            break
    return found


def _volume_below_average(weekly: pd.DataFrame) -> bool | None:
    """Break-week volume compared with the ten weekly volumes before it."""
    if len(weekly) < WEEKLY_SMA_WEEKS + 1 or "volume" not in weekly.columns:
        return None
    latest = _finite(weekly["volume"].iloc[-1])
    prior: list[float] = []
    for value in weekly["volume"].iloc[-(WEEKLY_SMA_WEEKS + 1) : -1]:
        number = _finite(value)
        if number is None:
            return None
        prior.append(number)
    if latest is None:
        return None
    average = sum(prior) / float(len(prior))
    if average <= 0:
        return None
    return latest < average


def _volume_slope_negative(weekly: pd.DataFrame) -> bool | None:
    """Negative slope of weekly volume from the swing high through this week."""
    if len(weekly) < 3 or "high" not in weekly.columns or "volume" not in weekly.columns:
        return None
    prior = weekly.iloc[:-1].tail(SWING_LOOKBACK_WEEKS)
    highs = [_finite(value) for value in prior["high"]]
    if not highs or any(value is None for value in highs):
        return None
    peak_offset = max(range(len(highs)), key=lambda index: (highs[index], index))
    peak_index = len(weekly) - 1 - len(highs) + peak_offset
    pullback = weekly.iloc[peak_index:]
    volumes = [_finite(value) for value in pullback["volume"]]
    if len(volumes) < 2 or any(value is None for value in volumes):
        return None
    return _slope([float(value) for value in volumes if value is not None]) < 0


def reading_from_weekly(symbol: str, weekly: pd.DataFrame | None) -> dict[str, Any]:
    """One holding's last weekly close versus its 10-week SMA."""
    base: dict[str, Any] = {
        "symbol": str(symbol or "").upper(),
        "weekly_close": None,
        "sma_10w": None,
        "below_sma": False,
        "flag": None,
        "break_week_volume_below_average": None,
        "volume_slope_negative": None,
        "status": "insufficient",
    }
    if weekly is None or weekly.empty or "close" not in weekly.columns:
        return base
    if "sma_10w" not in weekly.columns or len(weekly) < WEEKLY_SMA_WEEKS:
        return base
    close = _finite(weekly["close"].iloc[-1])
    average = _finite(weekly["sma_10w"].iloc[-1])
    if close is None or average is None:
        return base
    below = close < average
    base.update(
        {
            "weekly_close": round(close, 4),
            "sma_10w": round(average, 4),
            "below_sma": below,
            "flag": "Weekly close below the 10-week SMA" if below else None,
            "break_week_volume_below_average": _volume_below_average(weekly),
            "volume_slope_negative": _volume_slope_negative(weekly),
            "status": "below" if below else "above",
        }
    )
    return base


def reading_from_daily(symbol: str, daily: pd.DataFrame | None) -> dict[str, Any]:
    if daily is None or not isinstance(daily, pd.DataFrame) or daily.empty:
        return reading_from_weekly(symbol, None)
    try:
        weekly = with_sma(daily)
    except Exception as exc:
        LOG.warning("Weekly holdings resample failed for %s: %s", symbol, exc)
        return reading_from_weekly(symbol, None)
    return reading_from_weekly(symbol, weekly)


def build_weekly_holdings_monitor(
    symbols: list[str],
    history_for,
) -> dict[str, Any]:
    """One daily fetch per symbol, resampled locally. Display only."""
    rows: list[dict[str, Any]] = []
    for symbol in symbols[:MAX_SYMBOLS]:
        try:
            frame = history_for(symbol)
        except Exception as exc:
            LOG.warning("Weekly holdings history failed for %s: %s", symbol, exc)
            frame = None
        rows.append(reading_from_daily(symbol, frame))
    return {"read_only": True, "sma_weeks": WEEKLY_SMA_WEEKS, "holdings": rows}
