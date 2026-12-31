"""Weinstein + Minervini + O'Neil breakout system for the clean replay (research only).

Rules were written down and locked before any development or holdout score was seen
(docs/THREE_MINDS.md). Every check reads bars, ranks and filings on or before the
signal day. Fills, stops, costs, sizing and exits belong to the clean replay engine.

Each rule family is a switch so the single-author books run on the same code:

* Weinstein: market (SPY above a rising 30-week / 150-day average), stock Stage 2
  (close above a rising 150-day average), group tailwind (sector ETF or SIC industry
  group in Stage 2), breakout over resistance on volume.
* Minervini: the eight-point trend template (with RS rank), a volatility contraction
  (tight right side, volume dry-up) and a pivot at the high of the tight area.
* O'Neil: C and A earnings growth, N (new high out of a base, no more than 5% past
  the pivot), S (breakout volume), L (RS rank), M (the market filter).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Mapping

import numpy as np
import pandas as pd

from research.sec_eps_book import EpsBook, oneil_c_a_status

STATS_KEYS = (
    "evaluated",
    "failed_liquidity",
    "failed_market",
    "failed_stage2",
    "failed_template",
    "failed_rs",
    "failed_base",
    "failed_contraction",
    "failed_dryup",
    "failed_pivot_position",
    "no_breakout",
    "failed_volume",
    "failed_close_range",
    "extended_past_pivot",
    "not_member",
    "no_tailwind_data",
    "failed_tailwind",
    "missing_fundamentals",
    "failed_fundamentals",
    "passed",
)

Tailwind = Callable[[str, date], tuple[bool | None, bool | None]]


@dataclass(frozen=True)
class ThreeMindsSpec:
    name: str = "three_minds"
    market_filter: bool = True
    weinstein_stage2: bool = True
    trend_template: bool = True
    rs_min: float = 80.0  # 0 = no RS rule
    tailwind: bool = True
    vcp: bool = True
    fundamentals: bool = True
    c_min: float = 0.25
    base_days: int = 50
    max_base_depth: float = 0.35
    tight_days: int = 15
    max_tight_depth: float = 0.12
    tight_ratio: float = 0.5
    dryup_days: int = 10
    pivot_near_high: float = 0.95
    max_past_pivot: float = 0.05
    volume_multiple: float = 1.5
    volume_days: int = 50
    close_range_min: float = 0.5
    max_stop_pct: float = 0.08
    stop_buffer: float = 0.005
    min_price: float = 10.0
    min_dollar_volume: float = 10_000_000.0
    min_bars: int = 252


def new_stats() -> dict[str, int]:
    return {key: 0 for key in STATS_KEYS}


def _sma(values: np.ndarray, window: int) -> np.ndarray:
    return pd.Series(values).rolling(window, min_periods=window).mean().to_numpy()


def _prior_mean(values: np.ndarray, window: int) -> np.ndarray:
    """Mean of the ``window`` sessions before each day (the day itself excluded)."""
    return pd.Series(values).rolling(window, min_periods=window).mean().shift(1).to_numpy()


def symbol_arrays(frame: pd.DataFrame) -> dict[str, np.ndarray]:
    close = frame["close"].to_numpy(dtype=np.float64)
    high = frame["high"].to_numpy(dtype=np.float64)
    low = frame["low"].to_numpy(dtype=np.float64)
    volume = frame["volume"].to_numpy(dtype=np.float64)
    out = {
        "dates": frame.index.to_numpy(dtype="datetime64[D]"),
        "open": frame["open"].to_numpy(dtype=np.float64),
        "close": close,
        "high": high,
        "low": low,
        "volume": volume,
        "sma50": _sma(close, 50),
        "sma150": _sma(close, 150),
        "sma200": _sma(close, 200),
        "high252": pd.Series(high).rolling(252, min_periods=252).max().to_numpy(),
        "low252": pd.Series(low).rolling(252, min_periods=252).min().to_numpy(),
        "vol_avg": _prior_mean(volume, 50),
        "adv": _prior_mean(close * volume, 50),
    }
    return out


def rs_composite(close: pd.Series) -> pd.Series:
    """O'Neil-style weighted 12-month strength: 40% on the latest quarter, 20% on each earlier one."""
    r = lambda n: close / close.shift(n) - 1.0  # noqa: E731
    return 0.4 * r(63) + 0.2 * r(126) + 0.2 * r(189) + 0.2 * r(252)


def rs_rank_table(closes: pd.DataFrame, members: pd.DataFrame) -> pd.DataFrame:
    """Percentile (0-100) of each member's RS composite among members that day."""
    comp = closes.apply(rs_composite).where(members.astype(bool))
    return comp.rank(axis=1, pct=True) * 100.0


def market_ok_series(spy_close: pd.Series) -> pd.Series:
    sma = spy_close.rolling(150, min_periods=150).mean()
    return (spy_close > sma) & (sma > sma.shift(20))


def _day(value: Any) -> date:
    return pd.Timestamp(value).date()


def three_minds_signals(
    arr: Mapping[str, np.ndarray],
    spec: ThreeMindsSpec,
    *,
    symbol: str,
    window: tuple[date, date | None],
    allows: Callable[[str, date], bool],
    rs_rank: Mapping[date, float],
    market_ok: Mapping[date, bool],
    tailwind: Tailwind | None,
    eps: EpsBook | None,
    stats: dict[str, int],
    details: list[dict[str, Any]] | None = None,
) -> dict[date, Any]:
    """Signal date -> {"stop", "priority"} for one symbol."""
    close, high, low, volume = arr["close"], arr["high"], arr["low"], arr["volume"]
    sma50, sma150, sma200 = arr["sma50"], arr["sma150"], arr["sma200"]
    dates = arr["dates"]
    n = int(close.size)
    start, end = window
    out: dict[date, Any] = {}
    first = max(spec.min_bars, spec.base_days + 1, 221)
    with np.errstate(invalid="ignore"):
        base_high_all = pd.Series(high).rolling(spec.base_days, min_periods=spec.base_days).max().shift(1).to_numpy()
        cheap = close > base_high_all * min(spec.pivot_near_high, 1.0)
    for raw_t in np.flatnonzero(cheap):
        t = int(raw_t)
        if t < first or t >= n:
            continue
        day = _day(dates[t])
        if day < start or (end is not None and day > end):
            continue
        stats["evaluated"] += 1
        if not allows(symbol, day):
            stats["not_member"] += 1
            continue
        c = float(close[t])
        adv = float(arr["adv"][t])
        if not (
            c >= spec.min_price and math.isfinite(adv) and adv >= spec.min_dollar_volume and t + 1 >= spec.min_bars
        ):
            stats["failed_liquidity"] += 1
            continue
        if spec.market_filter and not market_ok.get(day, False):
            stats["failed_market"] += 1
            continue
        s50, s150, s200 = float(sma50[t]), float(sma150[t]), float(sma200[t])
        if spec.weinstein_stage2:
            s150_then = float(sma150[t - 20])
            if not (math.isfinite(s150) and math.isfinite(s150_then) and c > s150 > s150_then):
                stats["failed_stage2"] += 1
                continue
        if spec.trend_template:
            s200_then = float(sma200[t - 21])
            h252, l252 = float(arr["high252"][t]), float(arr["low252"][t])
            ok = (
                all(math.isfinite(x) for x in (s50, s150, s200, s200_then, h252, l252))
                and c > s150
                and c > s200
                and s150 > s200
                and s200 > s200_then
                and s50 > s150
                and s50 > s200
                and c > s50
                and c >= 1.30 * l252
                and c >= 0.75 * h252
            )
            if not ok:
                stats["failed_template"] += 1
                continue
        rs = rs_rank.get(day)
        if spec.rs_min > 0 and not (rs is not None and math.isfinite(rs) and rs >= spec.rs_min):
            stats["failed_rs"] += 1
            continue
        b0 = t - spec.base_days
        base_high = float(np.nanmax(high[b0:t]))
        base_low = float(np.nanmin(low[b0:t]))
        depth = (base_high - base_low) / base_high if base_high > 0 else float("inf")
        if not depth <= spec.max_base_depth + 1e-12:
            stats["failed_base"] += 1
            continue
        stop_floor = base_low
        if spec.vcp:
            k0 = t - spec.tight_days
            tight_high = float(np.nanmax(high[k0:t]))
            tight_low = float(np.nanmin(low[k0:t]))
            tight = (tight_high - tight_low) / tight_high if tight_high > 0 else float("inf")
            if not (tight <= spec.max_tight_depth + 1e-12 and tight <= spec.tight_ratio * depth + 1e-12):
                stats["failed_contraction"] += 1
                continue
            va = float(arr["vol_avg"][t])
            recent = float(np.nanmean(volume[t - spec.dryup_days : t]))
            if not (math.isfinite(va) and va > 0 and recent < va):
                stats["failed_dryup"] += 1
                continue
            pivot = tight_high
            if pivot < spec.pivot_near_high * base_high - 1e-12:
                stats["failed_pivot_position"] += 1
                continue
            stop_floor = tight_low
        else:
            pivot = base_high
        if not c > pivot:
            stats["no_breakout"] += 1
            continue
        va = float(arr["vol_avg"][t])
        if not (math.isfinite(va) and va > 0 and float(volume[t]) >= spec.volume_multiple * va):
            stats["failed_volume"] += 1
            continue
        h, lo = float(high[t]), float(low[t])
        if h > lo and (c - lo) / (h - lo) < spec.close_range_min - 1e-12:
            stats["failed_close_range"] += 1
            continue
        if c > pivot * (1.0 + spec.max_past_pivot) + 1e-12:
            stats["extended_past_pivot"] += 1
            continue
        if spec.tailwind:
            sector_ok, group_ok = tailwind(symbol, day) if tailwind else (None, None)
            if sector_ok is None and group_ok is None:
                stats["no_tailwind_data"] += 1
                continue
            if not (bool(sector_ok) or bool(group_ok)):
                stats["failed_tailwind"] += 1
                continue
        if spec.fundamentals:
            status = oneil_c_a_status(eps.as_of(symbol, day) if eps else None, c_min=spec.c_min)
            if status == "missing":
                stats["missing_fundamentals"] += 1
                continue
            if status != "pass":
                stats["failed_fundamentals"] += 1
                continue
        stop = max(c * (1.0 - spec.max_stop_pct), stop_floor * (1.0 - spec.stop_buffer))
        if not stop < c:
            continue
        stats["passed"] += 1
        out[day] = {"stop": float(stop), "priority": float(rs) if rs is not None and math.isfinite(rs) else 0.0}
        if details is not None:
            details.append(
                {
                    "symbol": symbol,
                    "signal_date": day.isoformat(),
                    "close": c,
                    "pivot": pivot,
                    "base_depth": round(depth, 4),
                    "stop": float(stop),
                    "rs_rank": rs,
                }
            )
    return out
