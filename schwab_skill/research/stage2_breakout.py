"""Sam's Stage 2 breakout entry for the clean replay. Research only, no orders.

Signals are precomputed per symbol and handed to ``run_clean_replay`` through
``entry_signals``; the engine keeps fills, sizing, heat, PIT membership and the
conviction v2 exit. Every rule here only reads bars on or before the signal day.

Definitions (locked before the holdout was scored):

* Stage 2: close above the 150-day SMA, and that SMA above its value 20 sessions earlier.
* Base: the ``base_days`` sessions before the signal day (63 by default, about 3 months).
  Depth (max high - min low) / max high under 35%. Clean: no close-to-close move larger
  than 12% inside the base, and the base low holds above the 150-day SMA as of the first
  base day. The base high must be at least 10 sessions old, so a stock printing a new high
  every day is a trend, not a base.
* Breakout: close above the base high on volume at least ``volume_multiple`` x the average
  of the prior 50 sessions (signal day excluded). Fill at the next open (engine).
* Volume profile: each day's volume spread evenly across its high-low range into price bins.
  The breakout close must be above the base's point of control, and under 20% of the prior
  252 sessions' volume may sit above the breakout close (thin overhead supply).
* Filters: close at most 15% above the 50-day SMA; same liquidity floor as conviction v3
  (prior-50-session dollar volume >= $10M, price >= $3, 252 bars); filed-date fundamentals:
  revenue not shrinking year over year (and latest quarter not shrinking), share growth at
  most 10%. No usable fundamental state means the candidate is dropped and counted.
* Stop: the tighter of 10% under the signal close and 0.5% under the base low, never wider
  than 10%.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Mapping

import numpy as np

from research.conviction_entry import ConvictionEntrySpec, FundamentalBook, entry_fundamental_status

STATS_KEYS = (
    "breakouts",
    "failed_liquidity",
    "failed_extension",
    "failed_poc",
    "failed_overhead",
    "poc_only_removed",
    "overhead_only_removed",
    "missing_fundamentals",
    "failed_fundamentals",
    "passed",
)


@dataclass(frozen=True)
class Stage2Spec:
    name: str = "stage2"
    sma_long: int = 150
    slope_lag: int = 20
    base_days: int = 63
    max_depth: float = 0.35
    max_daily_move: float = 0.12
    min_high_age: int = 10
    volume_multiple: float = 1.5
    volume_days: int = 50
    use_volume_profile: bool = True
    profile_bins: int = 50
    overhead_days: int = 252
    max_overhead_share: float = 0.20
    max_extension: float = 0.15
    use_fundamentals: bool = True
    revenue_min: float = 0.0
    dilution_max: float = 0.10
    max_stop_pct: float = 0.10
    base_low_buffer: float = 0.005
    min_dollar_volume: float = 10_000_000.0
    min_price: float = 3.0
    min_bars: int = 252


def _rolling_mean(values: np.ndarray, window: int) -> np.ndarray:
    out = np.full(values.size, np.nan)
    if values.size >= window:
        csum = np.cumsum(np.insert(values.astype(float), 0, 0.0))
        out[window - 1 :] = (csum[window:] - csum[:-window]) / window
    return out


def volume_profile(high: np.ndarray, low: np.ndarray, volume: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Volume per price bin, each bar's volume spread evenly over its high-low range."""
    hist = np.zeros(edges.size - 1)
    for h, lo, v in zip(high, low, volume):
        if not (math.isfinite(h) and math.isfinite(lo) and math.isfinite(v)) or v <= 0:
            continue
        if h <= lo:
            k = int(np.clip(np.searchsorted(edges, h, side="right") - 1, 0, hist.size - 1))
            hist[k] += v
            continue
        overlap = np.clip(np.minimum(edges[1:], h) - np.maximum(edges[:-1], lo), 0.0, None)
        total = overlap.sum()
        if total > 0:
            hist += v * overlap / (h - lo)
    return hist


def point_of_control(high: np.ndarray, low: np.ndarray, volume: np.ndarray, bins: int) -> float:
    top, bottom = float(np.nanmax(high)), float(np.nanmin(low))
    if not top > bottom:
        return top
    edges = np.linspace(bottom, top, bins + 1)
    hist = volume_profile(high, low, volume, edges)
    k = int(np.argmax(hist))
    return float((edges[k] + edges[k + 1]) / 2.0)


def share_above(high: np.ndarray, low: np.ndarray, volume: np.ndarray, price: float) -> float:
    """Share of the window's volume traded above ``price`` (uniform within each bar)."""
    v = np.where(np.isfinite(volume) & (volume > 0), volume, 0.0)
    total = float(v.sum())
    if total <= 0:
        return 1.0
    span = high - low
    frac = np.where(span > 0, np.clip((high - price) / np.where(span > 0, span, 1.0), 0.0, 1.0), (high > price).astype(float))
    return float((v * frac).sum() / total)


def stage2_signals(
    feat: Mapping[str, np.ndarray],
    spec: Stage2Spec,
    *,
    symbol: str,
    fundamentals: FundamentalBook | None,
    allows: Callable[[str, date], bool],
    window: tuple[date, date | None],
    stats: dict[str, int],
) -> dict[date, float]:
    """Signal date -> initial stop for one symbol. ``feat`` is the engine's ``_features`` output."""
    close, high, low, volume = feat["close"], feat["high"], feat["low"], feat["volume"]
    dates = feat["dates"]
    n = int(close.size)
    sma_long = _rolling_mean(close, spec.sma_long)
    sma50 = feat["sma50"]
    adv = feat["adv_excl"]
    bars = feat["bars"]
    vol_avg = np.full(n, np.nan)
    if n > spec.volume_days:
        rolled = _rolling_mean(volume, spec.volume_days)
        vol_avg[spec.volume_days :] = rolled[spec.volume_days - 1 : n - 1]
    fspec = ConvictionEntrySpec("stage2_fund", revenue_min=spec.revenue_min, dilution_max=spec.dilution_max)
    start, end = window
    out: dict[date, float] = {}
    roll_high = np.full(n, np.nan)
    if n > spec.base_days:
        from numpy.lib.stride_tricks import sliding_window_view

        roll_high[spec.base_days :] = sliding_window_view(high, spec.base_days).max(axis=1)[: n - spec.base_days]
    with np.errstate(invalid="ignore"):
        cheap = (close > sma_long) & (sma_long > np.roll(sma_long, spec.slope_lag)) & (close > roll_high)
    first = max(spec.base_days + spec.slope_lag + spec.sma_long, 1)
    for t in np.flatnonzero(cheap):
        t = int(t)
        if t < first:
            continue
        day = date.fromisoformat(str(dates[t])[:10])
        if day < start or (end is not None and day > end):
            continue
        c = float(close[t])
        s_now, s_then = float(sma_long[t]), float(sma_long[t - spec.slope_lag])
        if not (math.isfinite(s_now) and math.isfinite(s_then) and c > s_now and s_now > s_then):
            continue
        b0, b1 = t - spec.base_days, t  # base = [b0, t-1]
        bh = high[b0:b1]
        bl = low[b0:b1]
        base_high = float(np.nanmax(bh))
        if not c > base_high:
            continue
        base_low = float(np.nanmin(bl))
        if not (base_high > 0 and (base_high - base_low) / base_high < spec.max_depth):
            continue
        if (b1 - 1) - (b0 + int(np.nanargmax(bh))) < spec.min_high_age:
            continue
        bc = close[b0 - 1 : b1]
        moves = np.abs(bc[1:] / bc[:-1] - 1.0)
        if not np.all(np.isfinite(moves)) or float(moves.max()) > spec.max_daily_move:
            continue
        s_start = float(sma_long[b0])
        if not (math.isfinite(s_start) and base_low > s_start):
            continue
        va = float(vol_avg[t])
        if not (math.isfinite(va) and va > 0 and float(volume[t]) >= spec.volume_multiple * va):
            continue
        if not allows(symbol, day):
            continue
        stats["breakouts"] += 1
        a = float(adv[t]) if math.isfinite(adv[t]) else 0.0
        if int(bars[t]) < spec.min_bars or c < spec.min_price or a < spec.min_dollar_volume:
            stats["failed_liquidity"] += 1
            continue
        s50 = float(sma50[t])
        if not (math.isfinite(s50) and s50 > 0 and c / s50 - 1.0 <= spec.max_extension + 1e-12):
            stats["failed_extension"] += 1
            continue
        poc_ok, over_ok = True, True
        poc = point_of_control(bh, bl, volume[b0:b1], spec.profile_bins)
        poc_ok = c > poc
        o0 = max(0, t - spec.overhead_days)
        over_ok = share_above(high[o0:t], low[o0:t], volume[o0:t], c) < spec.max_overhead_share
        if poc_ok and not over_ok:
            stats["overhead_only_removed"] += 1
        if over_ok and not poc_ok:
            stats["poc_only_removed"] += 1
        if spec.use_volume_profile:
            if not poc_ok:
                stats["failed_poc"] += 1
                continue
            if not over_ok:
                stats["failed_overhead"] += 1
                continue
        if spec.use_fundamentals:
            status = entry_fundamental_status(fundamentals.as_of(symbol, day) if fundamentals else None, fspec)
            if status == "missing":
                stats["missing_fundamentals"] += 1
                continue
            if status != "pass":
                stats["failed_fundamentals"] += 1
                continue
        stop = max(c * (1.0 - spec.max_stop_pct), base_low * (1.0 - spec.base_low_buffer))
        if not stop < c:
            continue
        stats["passed"] += 1
        out[day] = float(stop)
    return out


def new_stats() -> dict[str, Any]:
    return {key: 0 for key in STATS_KEYS}
