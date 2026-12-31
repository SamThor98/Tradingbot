"""Proved chart-floor detection from completed weekly bars."""

from __future__ import annotations

from typing import Any

import pandas as pd

from config import get_filing_intel_min_shelf_weeks, get_filing_intel_shelf_band


def weekly_bars(daily: pd.DataFrame) -> pd.DataFrame:
    if daily is None or daily.empty:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    frame = daily.copy()
    if not isinstance(frame.index, pd.DatetimeIndex):
        frame.index = pd.to_datetime(frame.index)
    weekly = (
        frame.resample("W-FRI")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        .dropna(how="any")
    )
    if weekly.empty:
        return weekly
    last_daily = frame.index.max()
    last_week_end = weekly.index.max()
    # Drop the current week unless its last session is on or after Friday,
    # or the holiday-shortened week already printed its last session and a later week has started.
    if last_daily < last_week_end and last_daily.weekday() < 4:
        weekly = weekly.iloc[:-1]
    elif last_daily.normalize() < last_week_end.normalize() and last_daily.weekday() < 4:
        weekly = weekly.iloc[:-1]
    return weekly


def evaluate_chart_floor(daily: pd.DataFrame, *, skill_dir=None) -> dict[str, Any]:
    weekly = weekly_bars(daily)
    empty: dict[str, Any] = {
        "chart_floor_low": None,
        "chart_floor_high": None,
        "chart_floor_weeks": 0,
        "chart_floor_proved": False,
        "reason": "insufficient_bars",
        "broken": False,
        "lower_lows": False,
        "extended": False,
        "weekly_lows": [],
    }
    if weekly is None or len(weekly) < 6:
        return empty
    band = get_filing_intel_shelf_band(skill_dir)
    min_weeks = get_filing_intel_min_shelf_weeks(skill_dir)
    lows = [float(x) for x in weekly["low"].tolist()]
    closes = [float(x) for x in weekly["close"].tolist()]
    latest_low = lows[-1]
    run = [latest_low]
    shelf_low = latest_low
    for low in reversed(lows[:-1]):
        if len(run) >= 10:
            break
        new_min = min(shelf_low, low)
        if low >= new_min * 0.99 and max(run + [low]) <= new_min * (1.0 + band):
            run.append(low)
            shelf_low = new_min
        else:
            break
    run = list(reversed(run))
    weeks = len(run)
    high = max(run) if run else None
    prior_51 = lows[-52:-1] if len(lows) >= 52 else lows[:-1]
    fresh_low = bool(prior_51) and latest_low < min(prior_51)
    daily_252_low = float(daily["low"].iloc[-252:].min()) if len(daily) else None
    recent_week_lows = lows[-2:]
    fresh_recent = bool(daily_252_low) and any(
        abs(low - daily_252_low) <= 0.02 for low in recent_week_lows if daily_252_low is not None
    )
    prior_5 = lows[-6:-1]
    broken_shelf = bool(prior_5) and latest_low < min(prior_5) * 0.98
    # A shelf break can miss the 2% test by a few cents; still flag a strictly
    # lower low than the prior five completed weeks when those weeks held a shelf.
    shelf_break = bool(prior_5) and latest_low < min(prior_5)
    broken = fresh_low or broken_shelf or fresh_recent or shelf_break
    slide = False
    lower_lows = False
    if len(lows) >= 4:
        last4 = lows[-4:]
        slide = all(last4[i] > last4[i + 1] for i in range(3))
        daily_low_60 = float(daily["low"].iloc[-60:].min()) if len(daily) >= 1 else None
        last_close = float(daily["close"].iloc[-1])
        lower_lows = (
            slide and bool(daily_low_60) and daily_low_60 is not None and last_close <= daily_low_60 * 1.10
        )
    extended = bool(high) and high is not None and closes[-1] > high * 1.15
    proved = weeks >= min_weeks and not broken and not lower_lows and not extended
    reason = "proved"
    if slide:
        reason = "lower lows slide"
    elif fresh_low or fresh_recent:
        reason = "fresh low / broken shelf"
    elif broken_shelf or shelf_break:
        reason = "broken shelf"
    elif extended:
        reason = "extended"
    elif weeks < min_weeks:
        reason = "shelf shorter than minimum weeks"
    return {
        "chart_floor_low": shelf_low,
        "chart_floor_high": high,
        "chart_floor_weeks": weeks,
        "chart_floor_proved": proved,
        "reason": reason,
        "broken": broken,
        "lower_lows": lower_lows,
        "extended": extended,
        "weekly_lows": lows[-10:],
        "shelf_high_price": float(weekly["high"].iloc[-weeks:].max()) if weeks else None,
    }
