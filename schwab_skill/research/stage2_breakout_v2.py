"""Sam's Stage 2 breakout, v2: velocity health, two tranches, volume-profile levels and an
OR tailwind (sector ETF or SIC industry group). Research only, no orders.

Everything here reads bars on or before the day it decides on. Rules were locked before
the holdout was scored (see docs/STAGE2_BREAKOUT_V2_PIT_SMID.md).

Kept from stage2 (``research/stage2_breakout.py``): stock Stage 2 (close above a 150-day SMA
that is above its value 20 sessions earlier), the 63-session base (under 35% deep, no
close-to-close move over 12%, base low above the 150-day SMA at the base start, base high at
least 10 sessions old), breakout close above the base high on volume >= 1.5x the prior-50
average, the 15%-over-50-day skip, liquidity ($10M, $3, 252 bars), filed-date fundamentals,
stop = tighter of 10% under the signal close and 0.5% under the base low.

New in v2:

* Health: the breakout day closes in the top 25% of its high-low range, and its volume is
  above the prior session's (on top of the 1.5x rule).
* Volume profile: the prior 504 sessions (fewer if the name has less history, never under
  252), 100 equal price bins from the window low to the window high, each day's volume spread
  evenly over its high-low range. An HVN is a bin with more volume than its lower neighbour
  and at least as much as its upper neighbour (edge bins compare to their one neighbour) and
  at or above the 70th percentile of all bins. Support is the highest HVN centre below the
  base high and above the stop; the next level is the lowest HVN centre above the breakout
  close (reported only, not a filter).
* Tranches: A is half size at the next open. B is the other half: for the first 15 sessions
  after the breakout day, a close below the base high cancels B; otherwise the first session
  whose low comes within 2% of a level (base high, or HVN support) while the close holds above
  that level, on volume under the prior-50 average, is the B signal, filled at the next open
  by the engine. One stop for the combined position; R is on the combined position.
* Tailwind (OR): the stock's sector ETF is in Stage 2, or its SIC industry group's
  equal-weight point-in-time index is in Stage 2 (see ``group_stage2_table``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Mapping

import numpy as np
import pandas as pd

from research.conviction_entry import ConvictionEntrySpec, FundamentalBook, entry_fundamental_status
from research.stage2_breakout import _rolling_mean, volume_profile

STATS_KEYS = (
    "breakouts",
    "failed_liquidity",
    "failed_extension",
    "failed_close_range",
    "failed_volume_rising",
    "failed_catalyst",
    "health_close_only_removed",
    "health_volume_only_removed",
    "no_sector_map",
    "no_group",
    "no_sector_or_group",
    "failed_tailwind",
    "tail_sector_only",
    "tail_group_only",
    "tail_both",
    "missing_fundamentals",
    "failed_fundamentals",
    "passed",
    "b_signal",
    "b_cancelled",
    "b_no_retest",
    "b_retest_base_high",
    "b_retest_hvn",
    "has_hvn_support",
    "has_next_hvn",
)

Tailwind = Callable[[str, date], tuple[bool | None, bool | None]]


@dataclass(frozen=True)
class Stage2V2Spec:
    name: str = "stage2_v2"
    sma_long: int = 150
    slope_lag: int = 20
    base_days: int = 63
    max_depth: float = 0.35
    max_daily_move: float | None = 0.12  # None = no clean-base rule (v4)
    min_high_age: int = 10
    volume_multiple: float = 1.5
    volume_days: int = 50
    close_range_min: float = 0.75
    require_volume_rising: bool = True
    profile_days: int = 504
    profile_bins: int = 100
    hvn_percentile: float = 70.0
    retest_days: int = 15
    retest_band: float = 0.02
    tranches: str = "both"  # both | a_only | b_only
    tailwind: str = "or"  # or | sector | none
    max_extension: float | None = 0.15  # None = no cap (v3)
    catalyst_days: int = 0  # 0 = off. v3: sessions before and including the breakout day to look for a catalyst day
    catalyst_gap: float = 0.05  # open at least this far above the prior close ...
    catalyst_close: float = 0.08  # ... or close at least this far above the prior close
    catalyst_volume: float = 3.0  # ... on volume at least this multiple of the prior-50 average
    use_fundamentals: bool = True
    revenue_min: float = 0.0
    dilution_max: float = 0.10
    max_stop_pct: float = 0.10
    base_low_buffer: float = 0.005
    min_dollar_volume: float = 10_000_000.0
    min_price: float = 3.0
    min_bars: int = 252


def hvn_levels(high: np.ndarray, low: np.ndarray, volume: np.ndarray, bins: int, percentile: float) -> list[float]:
    """Bin centres of high-volume nodes: local profile peaks at or above ``percentile``."""
    top, bottom = float(np.nanmax(high)), float(np.nanmin(low))
    if not top > bottom:
        return []
    edges = np.linspace(bottom, top, bins + 1)
    hist = volume_profile(high, low, volume, edges)
    floor = float(np.percentile(hist, percentile))
    left = np.concatenate([[-np.inf], hist[:-1]])
    right = np.concatenate([hist[1:], [-np.inf]])
    peaks = (hist > left) & (hist >= right) & (hist >= floor) & (hist > 0)
    centres = (edges[:-1] + edges[1:]) / 2.0
    return [float(x) for x in centres[peaks]]


def find_retest(
    *,
    t: int,
    close: np.ndarray,
    low: np.ndarray,
    volume: np.ndarray,
    vol_avg: np.ndarray,
    base_high: float,
    support: float | None,
    days: int,
    band: float,
) -> tuple[str, int | None, str | None]:
    """('signal', u, level) | ('cancelled', u, None) | ('none', None, None)."""
    levels = [("base_high", base_high)] + ([("hvn", support)] if support is not None else [])
    for u in range(t + 1, min(t + days, close.size - 1) + 1):
        c = float(close[u])
        if not math.isfinite(c):
            continue
        if c < base_high:
            return "cancelled", u, None
        va = float(vol_avg[u])
        if not (math.isfinite(va) and float(volume[u]) < va):
            continue
        for label, level in levels:
            if float(low[u]) <= level * (1.0 + band) and c > level:
                return "signal", u, label
    return "none", None, None


def _day(value: Any) -> date:
    return date.fromisoformat(str(value)[:10])


def stage2_v2_signals(
    feat: Mapping[str, np.ndarray],
    spec: Stage2V2Spec,
    *,
    symbol: str,
    fundamentals: FundamentalBook | None,
    allows: Callable[[str, date], bool],
    window: tuple[date, date | None],
    stats: dict[str, int],
    tailwind: Tailwind | None,
    details: list[dict[str, Any]] | None = None,
) -> dict[date, Any]:
    """Signal date -> {"stop", "fraction", "addon_date"} (or a float stop) for one symbol."""
    close, high, low, volume = feat["close"], feat["high"], feat["low"], feat["volume"]
    dates = feat["dates"]
    n = int(close.size)
    sma_long = _rolling_mean(close, spec.sma_long)
    sma50, adv, bars = feat["sma50"], feat["adv_excl"], feat["bars"]
    vol_avg = np.full(n, np.nan)
    if n > spec.volume_days:
        rolled = _rolling_mean(volume, spec.volume_days)
        vol_avg[spec.volume_days :] = rolled[spec.volume_days - 1 : n - 1]
    fspec = ConvictionEntrySpec("stage2_fund", revenue_min=spec.revenue_min, dilution_max=spec.dilution_max)
    start, end = window
    out: dict[date, Any] = {}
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
        day = _day(dates[t])
        if day < start or (end is not None and day > end):
            continue
        c = float(close[t])
        s_now, s_then = float(sma_long[t]), float(sma_long[t - spec.slope_lag])
        if not (math.isfinite(s_now) and math.isfinite(s_then) and c > s_now and s_now > s_then):
            continue
        b0, b1 = t - spec.base_days, t
        bh, bl = high[b0:b1], low[b0:b1]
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
        if spec.max_daily_move is None:
            if not np.all(np.isfinite(moves)):
                continue
        elif not np.all(np.isfinite(moves)) or float(moves.max()) > spec.max_daily_move:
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
        if spec.max_extension is not None and not (
            math.isfinite(s50) and s50 > 0 and c / s50 - 1.0 <= spec.max_extension + 1e-12
        ):
            stats["failed_extension"] += 1
            continue
        h, lo = float(high[t]), float(low[t])
        range_ok = (c - lo) / (h - lo) >= spec.close_range_min - 1e-12 if h > lo else True
        rising_ok = (not spec.require_volume_rising) or float(volume[t]) > float(volume[t - 1])
        if rising_ok and not range_ok:
            stats["health_close_only_removed"] += 1
        if range_ok and not rising_ok:
            stats["health_volume_only_removed"] += 1
        if not range_ok:
            stats["failed_close_range"] += 1
            continue
        if not rising_ok:
            stats["failed_volume_rising"] += 1
            continue
        if spec.catalyst_days > 0:
            lo_i = max(1, t - spec.catalyst_days + 1)
            prev = close[lo_i - 1 : t]
            gap_up = feat["open"][lo_i : t + 1] / prev - 1.0
            day_up = close[lo_i : t + 1] / prev - 1.0
            vavg = vol_avg[lo_i : t + 1]
            with np.errstate(invalid="ignore"):
                hit = ((gap_up >= spec.catalyst_gap - 1e-12) | (day_up >= spec.catalyst_close - 1e-12)) & (
                    volume[lo_i : t + 1] >= spec.catalyst_volume * vavg
                )
            if not bool(np.any(hit)):
                stats["failed_catalyst"] += 1
                continue
        path = None
        if spec.tailwind != "none":
            sector_ok, group_ok = tailwind(symbol, day) if tailwind else (None, None)
            if sector_ok is None:
                stats["no_sector_map"] += 1
            if group_ok is None:
                stats["no_group"] += 1
            if spec.tailwind == "sector":
                if sector_ok is None:
                    stats["no_sector_or_group"] += 1
                    continue
                if not sector_ok:
                    stats["failed_tailwind"] += 1
                    continue
                path = "sector"
            else:
                if sector_ok is None and group_ok is None:
                    stats["no_sector_or_group"] += 1
                    continue
                s_ok, g_ok = bool(sector_ok), bool(group_ok)
                if not (s_ok or g_ok):
                    stats["failed_tailwind"] += 1
                    continue
                path = "both" if s_ok and g_ok else ("sector" if s_ok else "group")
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
        p0 = max(0, t - spec.profile_days)
        hvns = hvn_levels(high[p0:t], low[p0:t], volume[p0:t], spec.profile_bins, spec.hvn_percentile)
        below = [x for x in hvns if stop < x < base_high]
        support = max(below) if below else None
        above = [x for x in hvns if x > c]
        next_level = min(above) if above else None
        stats["passed"] += 1
        if spec.tailwind == "or" or spec.tailwind == "sector":
            stats[{"sector": "tail_sector_only", "group": "tail_group_only", "both": "tail_both"}[path]] += 1
        stats["has_hvn_support"] += int(support is not None)
        stats["has_next_hvn"] += int(next_level is not None)
        outcome, u, level = find_retest(
            t=t,
            close=close,
            low=low,
            volume=volume,
            vol_avg=vol_avg,
            base_high=base_high,
            support=support,
            days=spec.retest_days,
            band=spec.retest_band,
        )
        b_day = _day(dates[u]) if outcome == "signal" and u is not None else None
        if outcome == "signal":
            stats["b_signal"] += 1
            stats["b_retest_base_high" if level == "base_high" else "b_retest_hvn"] += 1
        elif outcome == "cancelled":
            stats["b_cancelled"] += 1
        else:
            stats["b_no_retest"] += 1
        if details is not None:
            details.append(
                {
                    "symbol": symbol,
                    "signal_date": day.isoformat(),
                    "close": c,
                    "base_high": base_high,
                    "base_low": base_low,
                    "stop": float(stop),
                    "hvn_support": support,
                    "next_hvn": next_level,
                    "tailwind_path": path,
                    "retest": outcome,
                    "retest_level": level,
                    "b_signal_date": b_day.isoformat() if b_day else None,
                }
            )
        if spec.tranches == "a_only":
            out[day] = float(stop)
        elif spec.tranches == "b_only":
            if b_day is not None:
                out[b_day] = float(stop)
        else:
            out[day] = {"stop": float(stop), "fraction": 0.5, "addon_date": b_day}
    return out


def new_stats() -> dict[str, int]:
    return {key: 0 for key in STATS_KEYS}


def stage2_flags(close: pd.Series, sma_long: int = 150, slope_lag: int = 20) -> pd.Series:
    """True where close > SMA(sma_long) and that SMA is above its value ``slope_lag`` rows earlier."""
    sma = close.rolling(sma_long, min_periods=sma_long).mean()
    return (close > sma) & (sma > sma.shift(slope_lag))


def group_stage2_table(
    closes: pd.DataFrame,
    members: pd.DataFrame,
    sic: Mapping[str, str],
    *,
    min_members: int = 5,
    clip: float = 0.5,
    bad_returns: Mapping[str, list[pd.Timestamp]] | None = None,
) -> tuple[dict[str, pd.Series], dict[str, pd.Series], dict[str, pd.Series], dict[str, pd.Series]]:
    """Equal-weight point-in-time industry indices.

    ``closes`` and ``members`` share a date index and ticker columns; ``members`` is True on
    days the ticker is an index member. A ticker's return on day d counts toward its group on
    d when it is a member on d and has closes on d and d-1. Returns are clipped to +-``clip``
    (data errors), and ``bad_returns`` days are dropped. Returns (stage2 by SIC3, members by
    SIC3, stage2 by SIC2, members by SIC2).
    """
    rets = closes / closes.shift(1) - 1.0
    for sym, days in (bad_returns or {}).items():
        if sym in rets.columns:
            rets.loc[rets.index.isin(days), sym] = np.nan
    rets = rets.clip(-clip, clip).where(members.astype(bool))
    out = []
    for width in (3, 2):
        groups: dict[str, list[str]] = {}
        for sym in rets.columns:
            code = str(sic.get(sym) or "").strip()
            if len(code) >= width and code[:width].isdigit():
                groups.setdefault(code[:width], []).append(sym)
        flags: dict[str, pd.Series] = {}
        counts: dict[str, pd.Series] = {}
        for key, syms in groups.items():
            block = rets[syms]
            counts[key] = block.notna().sum(axis=1)
            mean = block.mean(axis=1).fillna(0.0)
            level = (1.0 + mean).cumprod()
            flags[key] = stage2_flags(level)
        out.extend([flags, counts])
    return out[0], out[1], out[2], out[3]
