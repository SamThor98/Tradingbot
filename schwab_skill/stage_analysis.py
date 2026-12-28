"""
Stage 2 logic engine for breakout setup identification.

Uses pandas (and TA-Lib if available) for SMAs.
Configurable via STAGE2_52W_PCT, STAGE2_SMA_UPWARD_DAYS, VCP_DAYS in .env.
"""

from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

TRADING_DAYS_52W = 252
SMA_50 = "sma_50"
SMA_150 = "sma_150"
SMA_200 = "sma_200"
AVG_VOL_50 = "avg_vol_50"
SKILL_DIR = Path(__file__).resolve().parent

try:
    import talib

    _HAS_TALIB = True
except ImportError:
    _HAS_TALIB = False


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add 50/150/200 SMAs and 50-day avg volume."""
    df = df.copy()
    close = df["close"].astype(float)
    vol = df["volume"].astype(float)

    if _HAS_TALIB:
        df[SMA_50] = talib.SMA(close, 50)
        df[SMA_150] = talib.SMA(close, 150)
        df[SMA_200] = talib.SMA(close, 200)
    else:
        df[SMA_50] = close.rolling(50, min_periods=1).mean()
        df[SMA_150] = close.rolling(150, min_periods=1).mean()
        df[SMA_200] = close.rolling(200, min_periods=1).mean()

    df[AVG_VOL_50] = vol.rolling(50, min_periods=1).mean()
    # ATR-14 for volatility-based sizing
    if _HAS_TALIB:
        df["atr_14"] = talib.ATR(df["high"].astype(float), df["low"].astype(float), close, 14)
    else:
        hi, lo, cl = df["high"].astype(float), df["low"].astype(float), df["close"].astype(float)
        tr = pd.concat([hi - lo, (hi - cl.shift(1)).abs(), (lo - cl.shift(1)).abs()], axis=1).max(axis=1)
        df["atr_14"] = tr.rolling(14, min_periods=1).mean()
    return df


def _slope_per_step(values: pd.Series) -> float:
    """Return linear-regression slope per step for a numeric series."""
    n = len(values)
    if n < 2:
        return 0.0
    x_mean = (n - 1) / 2.0
    y_vals = [float(v) for v in values]
    y_mean = sum(y_vals) / n
    denom = sum((i - x_mean) ** 2 for i in range(n))
    if denom <= 0:
        return 0.0
    numer = sum((i - x_mean) * (y_vals[i] - y_mean) for i in range(n))
    return numer / denom


def _indicators_match_frame(df: pd.DataFrame) -> bool:
    """True when SMA and volume columns were computed on this frame from bar 0.

    Rolling averages only look backward, so a prefix of a series indicated from
    its first bar matches ``add_indicators`` on that prefix. A tail slice does
    not: its first average still contains bars that are no longer in the frame.
    """
    needed = (SMA_50, SMA_150, SMA_200, AVG_VOL_50, "atr_14", "close", "high", "low", "volume")
    if df is None or len(df) < 1 or any(col not in df.columns for col in needed):
        return False
    try:
        close0 = float(df["close"].iloc[0])
        vol0 = float(df["volume"].iloc[0])
        sma50 = float(df[SMA_50].iloc[0])
        sma150 = float(df[SMA_150].iloc[0])
        sma200 = float(df[SMA_200].iloc[0])
        avg0 = float(df[AVG_VOL_50].iloc[0])
        atr0 = float(df["atr_14"].iloc[0])
        span = float(df["high"].iloc[0]) - float(df["low"].iloc[0])
    except (TypeError, ValueError):
        return False
    if _HAS_TALIB:
        if math.isfinite(sma200):
            return False
        if len(df) >= 200:
            try:
                expected = float(df["close"].iloc[:200].mean())
                got = float(df[SMA_200].iloc[199])
            except (TypeError, ValueError):
                return False
            scale = max(1.0, abs(expected))
            if not math.isfinite(got) or abs(got - expected) > 1e-6 * scale:
                return False
        return True
    values = (close0, vol0, sma50, sma150, sma200, avg0, atr0, span)
    if not all(math.isfinite(value) for value in values):
        return False
    price_tol = 1e-6 * max(1.0, abs(close0))
    if abs(sma50 - close0) > price_tol or abs(sma150 - close0) > price_tol or abs(sma200 - close0) > price_tol:
        return False
    if abs(avg0 - vol0) > 1e-6 * max(1.0, abs(vol0)):
        return False
    if abs(atr0 - span) > 1e-4 * max(1.0, abs(span), 1.0):
        return False
    return True


def _stage2_settings(
    skill_dir: Path | None,
    pct_min_override: float | None,
    sma_upward_days_override: int | None,
) -> tuple[float, int]:
    from config import get_stage2_52w_pct, get_stage2_sma_upward_days

    upward_days = (
        int(sma_upward_days_override) if sma_upward_days_override is not None else get_stage2_sma_upward_days(skill_dir)
    )
    pct_min = float(pct_min_override) if pct_min_override is not None else get_stage2_52w_pct(skill_dir)
    return pct_min, upward_days


def _with_indicators(df: pd.DataFrame) -> pd.DataFrame:
    if _indicators_match_frame(df):
        return df
    return add_indicators(df)


def _stage2_last(df: pd.DataFrame, pct_min: float, upward_days: int) -> bool:
    """Stage 2 decision for the last bar. ``df`` must already carry indicators."""
    latest = df.iloc[-1]
    if pd.isna(latest[SMA_200]):
        return False
    price = latest["close"]
    if price <= latest[SMA_50] or latest[SMA_50] <= latest[SMA_150] or latest[SMA_150] <= latest[SMA_200]:
        return False
    n_days = upward_days + 1
    sma_200 = df[SMA_200].dropna()
    if len(sma_200) < n_days:
        return False
    if _slope_per_step(sma_200.iloc[-n_days:]) <= 0:
        return False
    lookback = min(TRADING_DAYS_52W, len(df))
    high_52w = df["high"].iloc[-lookback:].max()
    if price < pct_min * high_52w:
        return False
    return True


def stage2_mask(
    df: pd.DataFrame,
    skill_dir: Path | None = None,
    *,
    pct_min_override: float | None = None,
    sma_upward_days_override: int | None = None,
) -> np.ndarray:
    """Stage 2 flag for every bar.

    ``mask[i]`` is ``is_stage_2(df.iloc[: i + 1])``. Indicators are computed
    once. The per-bar slope still uses ``_slope_per_step``, so a bar that
    passes here is the same bar the one-row check passes.
    """
    if df is None or len(df) < 1:
        return np.zeros(0, dtype=bool)
    indicated = _with_indicators(df)
    pct_min, upward_days = _stage2_settings(skill_dir, pct_min_override, sma_upward_days_override)
    n_days = upward_days + 1
    close = np.asarray(pd.to_numeric(indicated["close"], errors="coerce"), dtype=float)
    high = np.asarray(pd.to_numeric(indicated["high"], errors="coerce"), dtype=float)
    sma50 = np.asarray(pd.to_numeric(indicated[SMA_50], errors="coerce"), dtype=float)
    sma150 = np.asarray(pd.to_numeric(indicated[SMA_150], errors="coerce"), dtype=float)
    sma200 = np.asarray(pd.to_numeric(indicated[SMA_200], errors="coerce"), dtype=float)
    roll_max = pd.Series(high).rolling(TRADING_DAYS_52W, min_periods=1).max().to_numpy()
    finite = np.isfinite(sma200)
    out = np.zeros(len(indicated), dtype=bool)
    for i in range(len(indicated)):
        if not finite[i]:
            continue
        price = close[i]
        if price <= sma50[i] or sma50[i] <= sma150[i] or sma150[i] <= sma200[i]:
            continue
        start = i - n_days + 1
        if start >= 0 and bool(finite[start : i + 1].all()):
            window = sma200[start : i + 1]
        else:
            prefix = sma200[: i + 1]
            valid = prefix[np.isfinite(prefix)]
            if len(valid) < n_days:
                continue
            window = valid[-n_days:]
        if _slope_per_step(window) <= 0:
            continue
        if price < pct_min * roll_max[i]:
            continue
        out[i] = True
    return out


def is_stage_2(
    df: pd.DataFrame,
    skill_dir: Path | None = None,
    *,
    pct_min_override: float | None = None,
    sma_upward_days_override: int | None = None,
) -> bool:
    """
    True only if ALL conditions hold on most recent trading day:
    1. Price > 50 SMA > 150 SMA > 200 SMA
    2. 200 SMA strictly upward for last N days (STAGE2_SMA_UPWARD_DAYS)
    3. Price within (1 - STAGE2_52W_PCT) of 52-week high

    Optional overrides support shadow-tighten counterfactuals without changing live gates.
    """
    if df is None or len(df) < 1:
        return False
    pct_min, upward_days = _stage2_settings(skill_dir, pct_min_override, sma_upward_days_override)
    return _stage2_last(_with_indicators(df), pct_min, upward_days)


def expansion_volume_ratio(df: pd.DataFrame) -> float | None:
    """Entry-bar volume divided by the 50-day average of the bars before it.

    ``avg_vol_50`` on the entry bar includes that bar. Dividing by it cannot
    show expansion while the VCP window also includes the entry bar. The prior
    bar's rolling average is the 50 sessions strictly before the entry. This
    value is recorded. It is not a gate.
    """
    if df is None or len(df) < 51 or "volume" not in df.columns or AVG_VOL_50 not in df.columns:
        return None
    try:
        latest = float(df["volume"].iloc[-1])
        prior = float(df[AVG_VOL_50].iloc[-2])
    except (TypeError, ValueError):
        return None
    if not math.isfinite(latest) or not math.isfinite(prior) or latest < 0 or prior <= 0:
        return None
    return round(latest / prior, 4)


def _volume_ratio_ending_at(df: pd.DataFrame, end_offset: int) -> float | None:
    """Volume of the bar ``end_offset`` from the end, over the prior 50-day average.

    ``end_offset`` 1 is the last bar. This is a display reading. It does not
    feed ``pts_volume`` or any gate.
    """
    if df is None or "volume" not in getattr(df, "columns", []):
        return None
    if AVG_VOL_50 not in df.columns or len(df) < end_offset + 1:
        return None
    try:
        latest = float(df["volume"].iloc[-end_offset])
        prior = float(df[AVG_VOL_50].iloc[-(end_offset + 1)])
    except (TypeError, ValueError, IndexError):
        return None
    if not math.isfinite(latest) or not math.isfinite(prior) or latest < 0 or prior <= 0:
        return None
    return round(latest / prior, 4)


def completed_session_volume(df: pd.DataFrame, now: datetime | None = None) -> dict[str, Any]:
    """Flag an intraday daily bar and quote the previous session's volume ratio.

    The live score still uses whatever bar the scan saw. This dict is for the
    operator desk so a partial session cannot be read as a full-day dry-up.
    """
    from zoneinfo import ZoneInfo

    out: dict[str, Any] = {
        "volume_bar": "complete",
        "expansion_volume_ratio_completed": _volume_ratio_ending_at(df, 1),
    }
    if df is None or len(df) < 2:
        return out
    try:
        last_day = pd.Timestamp(df.index[-1]).date()
    except (TypeError, ValueError, IndexError):
        return out
    clock = now or datetime.now(ZoneInfo("America/New_York"))
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=ZoneInfo("America/New_York"))
    else:
        clock = clock.astimezone(ZoneInfo("America/New_York"))
    before_close = clock.weekday() < 5 and (clock.hour, clock.minute) < (16, 0)
    if before_close and last_day == clock.date():
        out["volume_bar"] = "partial"
        out["expansion_volume_ratio_completed"] = _volume_ratio_ending_at(df, 2)
    return out


def expansion_volume_ratio_by_date(df: pd.DataFrame) -> pd.Series:
    """Entry-bar volume over the prior 50-session average, indexed by session date.

    The first 50 sessions are missing: the prior window is not 50 days yet.
    This is the same ratio as ``expansion_volume_ratio`` on a frame that ends
    that session. It is not a gate.
    """
    empty = pd.Series(dtype="float64", name="expansion_volume_ratio")
    if df is None or getattr(df, "empty", True) or "volume" not in getattr(df, "columns", []):
        return empty
    work = df
    if not isinstance(work.index, pd.DatetimeIndex):
        if "date" not in work.columns:
            return empty
        work = work.set_index("date")
    work = work.copy()
    idx = pd.to_datetime(work.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_convert("UTC").tz_localize(None)
    work.index = idx.normalize()
    work = work.sort_index()
    work = work[~work.index.duplicated(keep="last")]
    for col in ("open", "high", "low", "close"):
        if col not in work.columns:
            work[col] = work["close"] if "close" in work.columns else 1.0
    indicated = add_indicators(work)
    prior = pd.to_numeric(indicated[AVG_VOL_50], errors="coerce").shift(1)
    latest = pd.to_numeric(indicated["volume"], errors="coerce")
    ratio = latest / prior
    valid = prior.notna() & (prior > 0) & latest.notna() & (latest >= 0)
    if len(valid) > 50:
        valid.iloc[:50] = False
    else:
        valid[:] = False
    out = ratio.where(valid).round(4)
    out.name = "expansion_volume_ratio"
    return out


def check_vcp_volume(
    df: pd.DataFrame,
    skill_dir: Path | None = None,
    exclude_last_bars: int | None = None,
) -> bool:
    """True if last N days each have volume below 50-day avg (VCP_DAYS).

    ``exclude_last_bars`` drops that many most-recent bars (the breakout /
    confirmation bars) before measuring dry-up, so contraction is evaluated
    strictly before the breakout instead of including it. ``None`` reads
    VCP_EXCLUDE_BREAKOUT_BARS from config (default 0 = legacy behavior).
    """
    from config import get_vcp_days, get_vcp_exclude_breakout_bars

    vcp_days = get_vcp_days(skill_dir)
    if exclude_last_bars is None:
        exclude_last_bars = get_vcp_exclude_breakout_bars(skill_dir)
    exclude = max(0, int(exclude_last_bars))
    if exclude:
        df = df.iloc[:-exclude]
    if df.empty or len(df) < 50 or len(df) < vcp_days:
        return False
    # A prefix of an already-indicated series has the same causal volume average
    # as recomputing it. Replays pass that prefix once per bar.
    tail_ready = AVG_VOL_50 in df.columns and not df[AVG_VOL_50].iloc[-vcp_days:].isna().any()
    if not tail_ready:
        df = add_indicators(df)
    last_n = df.iloc[-vcp_days:]
    for _, row in last_n.iterrows():
        if row["volume"] >= row[AVG_VOL_50]:
            return False
    return True


def compute_signal_score(
    df: pd.DataFrame,
    mirofish_conviction: int | float | None = None,
    mirofish_result: dict | None = None,
    skill_dir: Path | None = None,
) -> float:
    """
    Score 0-100 for ranking signals. Higher = stronger setup.
    Components: 52w proximity, SMA strength, volume dry-up, MiroFish.
    """
    return float(
        compute_signal_components(
            df,
            mirofish_conviction=mirofish_conviction,
            mirofish_result=mirofish_result,
            skill_dir=skill_dir,
        )["score"]
        or 0.0
    )


def compute_signal_components(
    df: pd.DataFrame,
    mirofish_conviction: int | float | None = None,
    mirofish_result: dict | None = None,
    skill_dir: Path | None = None,
) -> dict[str, float | int | None]:
    """
    Structured signal score breakdown for diagnostics and quality gates.
    Returns component points plus supporting context fields.
    """
    if df.empty or len(df) < 200:
        return {
            "score": 0.0,
            "pts_52w": 0.0,
            "pts_sma": 0.0,
            "pts_volume": 0.0,
            "pts_mirofish": 0.0,
            "pct_from_52w_high": None,
            "avg_vcp_volume_ratio": None,
            "bull_trap_probability": None,
            "continuation_probability": None,
        }
    df = add_indicators(df)
    latest = df.iloc[-1]
    price = float(latest["close"])
    score = 0.0
    pts_52w = 0.0
    pts_sma = 0.0
    pts_volume = 0.0
    pts_mirofish = 0.0
    pct_from_high: float | None = None
    avg_ratio: float | None = None
    bull_prob: float | None = None
    continuation_prob: float | None = None

    # 52w proximity (0-40): closer to high = higher
    from config import get_stage2_52w_pct

    stage2_floor = float(get_stage2_52w_pct(skill_dir))
    stage2_floor = max(0.5, min(0.99, stage2_floor))
    floor_span = max(0.01, 1.0 - stage2_floor)
    lookback = min(TRADING_DAYS_52W, len(df))
    high_52w = float(df["high"].iloc[-lookback:].max())
    if high_52w > 0:
        pct_from_high = price / high_52w
        pts_52w = max(0, (pct_from_high - stage2_floor) / floor_span) * 40
        score += pts_52w

    # SMA alignment strength (0-25): how far price above each SMA
    from config import get_score_pts_sma_cap, get_score_pts_sma_multiplier

    sma_cap = float(get_score_pts_sma_cap(skill_dir))
    sma_mult = max(0.0, float(get_score_pts_sma_multiplier(skill_dir)))
    sma200 = float(latest.get(SMA_200, 0) or 0)
    if sma200 > 0 and price > sma200:
        pts_sma = min(sma_cap, (price - sma200) / sma200 * 100) * sma_mult
        score += pts_sma

    # Volume dry-up (0-20): avg of last VCP_DAYS days vs 50d avg
    from config import get_vcp_days

    vcp_days = get_vcp_days()
    last_n = df.iloc[-vcp_days:]
    vol_ratios = []
    for _, row in last_n.iterrows():
        avg_v = row.get(AVG_VOL_50)
        if avg_v and avg_v > 0:
            vol_ratios.append(float(row["volume"]) / float(avg_v))
    if vol_ratios:
        avg_ratio = sum(vol_ratios) / len(vol_ratios)
        pts_volume = max(0, 20 - avg_ratio * 20)  # lower ratio = higher score
        score += pts_volume

    # MiroFish conviction (0-15): -100..100 maps to 0..15
    if mirofish_conviction is not None:
        try:
            cv = float(mirofish_conviction)
            # Negative conviction is a fade/avoid vote. Mapping -100..100 onto
            # 0..15 previously awarded positive points to bearish reads.
            miropoints = 0.0 if cv < 0.0 else max(0.0, (cv + 100) / 200 * 15)
            if mirofish_result:
                bt = mirofish_result.get("bull_trap_probability", None)
                cp = mirofish_result.get("continuation_probability", None)
                try:
                    bull_prob = max(0.0, min(1.0, float(bt))) if bt is not None else None
                except (TypeError, ValueError):
                    bull_prob = None
                try:
                    continuation_prob = max(0.0, min(1.0, float(cp))) if cp is not None else None
                except (TypeError, ValueError):
                    continuation_prob = None
                if bull_prob is not None:
                    # High bull-trap probability -> near-zero contribution.
                    miropoints *= max(0.0, 1.0 - bull_prob)
            pts_mirofish = miropoints
            score += pts_mirofish
        except (TypeError, ValueError):
            pass

    return {
        "score": min(100.0, round(score, 2)),
        "pts_52w": round(float(pts_52w), 2),
        "pts_sma": round(float(pts_sma), 2),
        "pts_volume": round(float(pts_volume), 2),
        "pts_mirofish": round(float(pts_mirofish), 2),
        "pct_from_52w_high": round(float(pct_from_high), 4) if pct_from_high is not None else None,
        "avg_vcp_volume_ratio": round(float(avg_ratio), 4) if avg_ratio is not None else None,
        "bull_trap_probability": round(float(bull_prob), 4) if bull_prob is not None else None,
        "continuation_probability": round(float(continuation_prob), 4) if continuation_prob is not None else None,
    }


def compute_entry_timing_metrics(
    df: pd.DataFrame,
    skill_dir: Path | None = None,
) -> dict[str, float | None]:
    """Entry-time observables for entry-timing shadow gates."""
    if df.empty or len(df) < 2:
        return {
            "pct_above_sma50": None,
            "breakout_buffer_pct": None,
            "pct_from_52w_high": None,
        }
    df = add_indicators(df)
    latest = df.iloc[-1]
    price = float(latest["close"])
    sma50 = float(latest.get(SMA_50, 0) or 0)
    pct_above_sma50 = ((price - sma50) / sma50) if sma50 > 0 else None
    prior_high = float(df["high"].iloc[-2]) if len(df) >= 2 else float(df["high"].iloc[-1])
    breakout_buffer_pct = ((price - prior_high) / prior_high) if prior_high > 0 else None
    lookback = min(TRADING_DAYS_52W, len(df))
    high_52w = float(df["high"].iloc[-lookback:].max())
    pct_from_52w_high = (price / high_52w) if high_52w > 0 else None
    return {
        "pct_above_sma50": round(float(pct_above_sma50), 4) if pct_above_sma50 is not None else None,
        "breakout_buffer_pct": round(float(breakout_buffer_pct), 4) if breakout_buffer_pct is not None else None,
        "pct_from_52w_high": round(float(pct_from_52w_high), 4) if pct_from_52w_high is not None else None,
    }


def evaluate_entry_timing_shadow(
    df: pd.DataFrame,
    skill_dir: Path | None = None,
) -> dict[str, Any]:
    """Shadow-only entry timing evaluation. Never blocks — returns would-filter reasons."""
    from config import (
        get_entry_shadow_disable_sma50_filters,
        get_entry_shadow_max_pct_above_sma50,
        get_entry_shadow_min_breakout_buffer_pct,
        get_entry_shadow_min_pct_above_sma50,
        get_entry_timing_shadow_mode,
    )

    mode = get_entry_timing_shadow_mode(skill_dir)
    metrics = compute_entry_timing_metrics(df, skill_dir)
    out: dict[str, Any] = {
        "mode": mode,
        "would_filter": False,
        "would_filter_reasons": [],
        "sma50_filters_disabled": get_entry_shadow_disable_sma50_filters(skill_dir),
        **metrics,
    }
    if mode == "off":
        return out

    reasons: list[str] = []
    if not get_entry_shadow_disable_sma50_filters(skill_dir):
        pct_above = metrics.get("pct_above_sma50")
        if pct_above is not None and float(pct_above) < float(get_entry_shadow_min_pct_above_sma50(skill_dir)):
            reasons.append("sma50_cushion_low")
        if pct_above is not None and float(pct_above) > float(get_entry_shadow_max_pct_above_sma50(skill_dir)):
            reasons.append("sma50_extension_high")
    buffer_pct = metrics.get("breakout_buffer_pct")
    if buffer_pct is not None and float(buffer_pct) < float(get_entry_shadow_min_breakout_buffer_pct(skill_dir)):
        reasons.append("breakout_buffer_low")
    out["would_filter_reasons"] = reasons
    out["would_filter"] = bool(reasons)
    return out


def entry_timing_blocks_stage_a(entry_shadow: dict[str, Any] | None, skill_dir: Path | None = None) -> bool:
    """True when entry-timing live mode should reject a Stage A candidate."""
    from config import get_entry_timing_shadow_mode

    if not isinstance(entry_shadow, dict):
        return False
    return get_entry_timing_shadow_mode(skill_dir) == "live" and bool(entry_shadow.get("would_filter"))


def is_weekly_swing_hit(hits: Any) -> bool:
    """True when a horizon admit list contains the weekly_swing plugin."""
    if isinstance(hits, str):
        return hits.strip().lower() == "weekly_swing"
    if not isinstance(hits, list):
        return False
    for hit in hits:
        if isinstance(hit, str) and hit.strip().lower() == "weekly_swing":
            return True
        if isinstance(hit, dict) and str(hit.get("name") or "").strip().lower() == "weekly_swing":
            return True
    return False


def evaluate_weekly_swing_entry_buffer(
    *,
    horizon_hits: Any,
    entry_shadow: dict[str, Any] | None = None,
    df: pd.DataFrame | None = None,
    skill_dir: Path | None = None,
) -> dict[str, Any]:
    """1% breakout buffer on weekly_swing admits. Shadow never blocks.

    Uses the same threshold as the daily entry-timing rule
    (``ENTRY_SHADOW_MIN_BREAKOUT_BUFFER_PCT``). Names that are not weekly_swing
    admits get ``applies=False``. A missing buffer fails open.
    """
    from config import get_entry_shadow_min_breakout_buffer_pct, get_weekly_swing_entry_buffer_mode

    mode = get_weekly_swing_entry_buffer_mode(skill_dir)
    out: dict[str, Any] = {
        "applies": False,
        "mode": mode,
        "would_cut": False,
        "breakout_buffer_pct": None,
        "min_breakout_buffer_pct": None,
        "reason": None,
    }
    if mode == "off" or not is_weekly_swing_hit(horizon_hits):
        return out
    out["applies"] = True
    min_buffer = float(get_entry_shadow_min_breakout_buffer_pct(skill_dir))
    out["min_breakout_buffer_pct"] = min_buffer
    buffer = None
    if isinstance(entry_shadow, dict) and entry_shadow.get("breakout_buffer_pct") is not None:
        buffer = entry_shadow.get("breakout_buffer_pct")
    elif df is not None:
        buffer = compute_entry_timing_metrics(df, skill_dir).get("breakout_buffer_pct")
    try:
        buffer_f = float(buffer) if buffer is not None else None
    except (TypeError, ValueError):
        buffer_f = None
    out["breakout_buffer_pct"] = None if buffer_f is None else round(buffer_f, 4)
    if buffer_f is not None and buffer_f < min_buffer:
        out["would_cut"] = True
        out["reason"] = "breakout_buffer_low"
    return out


def weekly_swing_entry_buffer_blocks(block: dict[str, Any] | None) -> bool:
    """True only when the weekly_swing buffer mode is live and the name would be cut."""
    if not isinstance(block, dict):
        return False
    return str(block.get("mode") or "") == "live" and bool(block.get("applies")) and bool(block.get("would_cut"))


def evaluate_pts_52w_cap(
    pts_52w: float | None,
    skill_dir: Path | None = None,
) -> dict[str, Any]:
    """Evaluate deepest 52w-high chase cap. Shadow never blocks — use ``pts_52w_cap_blocks_stage_a``."""
    from config import get_pts_52w_cap_max, get_pts_52w_cap_mode

    mode = get_pts_52w_cap_mode(skill_dir)
    cap = float(get_pts_52w_cap_max(skill_dir))
    out: dict[str, Any] = {
        "mode": mode,
        "cap_max": cap,
        "pts_52w": None,
        "would_filter": False,
        "would_filter_reasons": [],
    }
    if mode == "off":
        return out
    if pts_52w is None:
        return out
    try:
        pts = float(pts_52w)
    except (TypeError, ValueError):
        return out
    out["pts_52w"] = round(pts, 2)
    if pts > cap:
        out["would_filter_reasons"] = ["pts_52w_cap_high"]
        out["would_filter"] = True
    return out


def pts_52w_cap_blocks_stage_a(
    pts_cap: dict[str, Any] | None,
    skill_dir: Path | None = None,
) -> bool:
    """True when pts_52w cap live mode should reject a Stage A / backtest entry."""
    from config import get_pts_52w_cap_mode

    if not isinstance(pts_cap, dict):
        return False
    return get_pts_52w_cap_mode(skill_dir) == "live" and bool(pts_cap.get("would_filter"))


def is_pullback_entry(df: pd.DataFrame, skill_dir: Path | None = None) -> bool:
    """Peer generator: uptrend pullback into SMA50 zone (Track B1).

    Mirrors ``strategy_plugins.evaluate_pullback_strategy`` trigger logic so
    backtest ``BACKTEST_ENTRY_FAMILY=pullback`` can select entries without
    requiring Stage 2.
    """
    del skill_dir  # reserved for future tunables
    if df is None or getattr(df, "empty", True) or len(df) < 200:
        return False
    work = add_indicators(df)
    latest = work.iloc[-1]
    try:
        price = float(latest["close"])
        sma50 = float(latest[SMA_50])
        sma200 = float(latest[SMA_200])
    except (TypeError, ValueError, KeyError):
        return False
    if price <= 0 or sma50 <= 0 or sma200 <= 0:
        return False
    if pd.isna(sma50) or pd.isna(sma200):
        return False
    dist_to_sma50 = (price - sma50) / sma50
    trend_ok = sma50 > sma200 and price > sma200
    pullback_zone = -0.05 <= dist_to_sma50 <= 0.02
    return bool(trend_ok and pullback_zone)


# Liquidity floor for pead_primary entry family (matches backtest.py).
PEAD_PRIMARY_MIN_PRICE = 5.0
PEAD_PRIMARY_MIN_AVG_VOL = 200_000.0


def evaluate_pead_primary_entry(
    ticker: str,
    df: pd.DataFrame,
    *,
    skill_dir: Path | None = None,
    as_of: Any | None = None,
    lookback_days: int | None = None,
) -> dict[str, Any]:
    """Liquidity floor + earnings beat; mirrors backtest ``pead_primary`` family.

    When ``as_of`` is None, uses :func:`earnings_signal.check_recent_earnings`
    (live scan). Otherwise uses :func:`earnings_signal.check_earnings_at_date`.
    """
    from config import get_pead_primary_lookback_days

    sd = Path(skill_dir) if skill_dir is not None else None
    lb = int(lookback_days) if lookback_days is not None else int(get_pead_primary_lookback_days(sd))
    out: dict[str, Any] = {
        "admitted": False,
        "liquidity_ok": False,
        "beat_ok": False,
        "price": None,
        "avg_vol_50": None,
        "pead_beat": None,
        "pead_surprise_pct": None,
        "fail_reason": None,
    }
    if df is None or getattr(df, "empty", True):
        out["fail_reason"] = "df_empty"
        return out
    try:
        price = float(df["close"].iloc[-1])
    except Exception:
        price = 0.0
    try:
        avg_vol = float(df[AVG_VOL_50].iloc[-1]) if AVG_VOL_50 in df.columns else 0.0
    except Exception:
        avg_vol = 0.0
    out["price"] = price
    out["avg_vol_50"] = avg_vol
    if price < PEAD_PRIMARY_MIN_PRICE or avg_vol < PEAD_PRIMARY_MIN_AVG_VOL:
        out["fail_reason"] = "liquidity_floor"
        return out
    out["liquidity_ok"] = True

    pead_info: dict[str, Any] | None = None
    try:
        from earnings_signal import check_earnings_at_date, check_recent_earnings

        if as_of is None:
            pead_info = check_recent_earnings(ticker, lookback_days=lb, skill_dir=sd)
        else:
            pead_info = check_earnings_at_date(
                ticker,
                as_of,
                df=df,
                lookback_days=lb,
                skill_dir=sd,
            )
    except Exception:
        pead_info = None

    beat = bool((pead_info or {}).get("beat"))
    surprise = (pead_info or {}).get("surprise_pct")
    try:
        surprise_f = float(surprise) if surprise is not None else None
    except (TypeError, ValueError):
        surprise_f = None
    out["pead_beat"] = beat if pead_info is not None else None
    out["pead_surprise_pct"] = surprise_f
    if not beat or surprise_f is None or surprise_f <= 0.0:
        out["fail_reason"] = "pead_beat_fail"
        return out
    out["beat_ok"] = True
    out["admitted"] = True
    return out


def tag_entry_family(*, stage2_ok: bool, pead_ok: bool, horizon_ok: bool = False) -> str | None:
    """Return ``stage2`` | ``pead_primary`` | ``both`` | ``horizon``, or None if none admit."""
    if stage2_ok and pead_ok:
        return "both"
    if stage2_ok:
        return "stage2"
    if pead_ok:
        return "pead_primary"
    if horizon_ok:
        return "horizon"
    return None


def evaluate_early_stop_gate(
    *,
    pts_52w: float | None,
    breakout_buffer_pct: float | None,
    skill_dir: Path | None = None,
) -> dict[str, Any]:
    """Track A3: pre-entry early-stop risk gate (shadow/live via config).

    Default rule (from offline CF sweeps): reject deep 52w chase combined with
    weak breakout buffer — ``pts_52w > cap`` OR ``breakout_buffer < min``.
    Missing features fail open (do not filter).
    """
    from config import (
        get_early_stop_gate_breakout_buffer_min,
        get_early_stop_gate_mode,
        get_early_stop_gate_pts_52w_max,
    )

    mode = get_early_stop_gate_mode(skill_dir)
    pts_max = float(get_early_stop_gate_pts_52w_max(skill_dir))
    buf_min = float(get_early_stop_gate_breakout_buffer_min(skill_dir))
    out: dict[str, Any] = {
        "mode": mode,
        "pts_52w_max": pts_max,
        "breakout_buffer_min": buf_min,
        "pts_52w": None,
        "breakout_buffer_pct": None,
        "would_filter": False,
        "would_filter_reasons": [],
    }
    if mode == "off":
        return out
    reasons: list[str] = []
    if pts_52w is not None:
        try:
            pts = float(pts_52w)
            out["pts_52w"] = round(pts, 2)
            if pts > pts_max:
                reasons.append("early_stop_pts_52w_high")
        except (TypeError, ValueError):
            pass
    if breakout_buffer_pct is not None:
        try:
            buf = float(breakout_buffer_pct)
            out["breakout_buffer_pct"] = round(buf, 4)
            if buf < buf_min:
                reasons.append("early_stop_breakout_buffer_low")
        except (TypeError, ValueError):
            pass
    out["would_filter_reasons"] = reasons
    out["would_filter"] = bool(reasons)
    return out


def early_stop_gate_blocks_stage_a(
    gate: dict[str, Any] | None,
    skill_dir: Path | None = None,
) -> bool:
    """True when early-stop gate live mode should reject the candidate."""
    from config import get_early_stop_gate_mode

    if not isinstance(gate, dict):
        return False
    return get_early_stop_gate_mode(skill_dir) == "live" and bool(gate.get("would_filter"))
