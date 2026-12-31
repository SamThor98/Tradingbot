"""Research-only Signal Lab: honest event studies from local bars.

Signals emit point-in-time ``(symbol, event_date)`` pairs. Forward returns
start at the next session open after the event close. Nothing here places
orders, fetches paid data, or labels a result as edge.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

LOG = logging.getLogger(__name__)

HORIZONS: tuple[int, ...] = (5, 20, 60)
BENCHMARKS: tuple[str, ...] = ("SPY", "IWM", "RSP")
DEV_START = date(2012, 1, 1)
DEV_END = date(2019, 12, 31)
HOLDOUT_START = date(2020, 1, 1)
MIN_SAMPLE = 30
DEFAULT_N_BOOT = 800
DEFAULT_SEED = 42
VOLUME_LOOKBACK = 20
HIGH_LOOKBACK = 252
IWM_SMA = 200
ACCUM_RATIO = 1.35
BREAKOUT_VOL = 1.5
GAP_PCT = 0.05
GAP_VOL = 2.0
CACHE_SCHEMA = "signal_lab_v1"
NO_DATA = "no data yet"

SignalFn = Callable[["SignalContext"], list[tuple[str, str]]]


@dataclass(frozen=True)
class SignalSpec:
    signal_id: str
    label: str
    description: str
    kind: str
    available: bool
    reason: str
    adapter: bool = False
    feature_flag: str | None = None


@dataclass
class SignalContext:
    symbol: str
    bars: pd.DataFrame
    start: date
    end: date
    universe: tuple[str, ...]
    benchmarks: dict[str, pd.DataFrame]
    extras: dict[str, Any]


def _skill_dir(skill_dir: Path | None = None) -> Path:
    return Path(skill_dir) if skill_dir is not None else Path(__file__).resolve().parents[1]


def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def resolve_lab_cache_dir(skill_dir: Path | None = None, override: str | Path | None = None) -> Path | None:
    """Local bar cache only. Never fetches. Missing cache is a miss."""
    if override:
        path = Path(override)
        return path if path.is_dir() else None
    root = _skill_dir(skill_dir)
    try:
        from backtest import resolve_price_cache_dir
        from config import get_backtest_price_cache_dir

        raw = get_backtest_price_cache_dir(root)
        resolved = resolve_price_cache_dir(raw, root) if raw else None
        if resolved is not None and resolved.is_dir():
            return resolved
    except Exception as exc:
        LOG.warning("Signal Lab cache getter failed: %s", exc)
    repo = root.parent
    for candidate in (repo / "price_cache", root / "price_cache", repo / "data" / "eodhd" / "compact"):
        if candidate.is_dir():
            return candidate
    return None


def list_cached_tickers(cache_dir: Path | None) -> list[str]:
    if cache_dir is None or not cache_dir.is_dir():
        return []
    names: set[str] = set()
    for path in cache_dir.iterdir():
        if not path.is_file():
            continue
        if path.suffix.lower() not in {".parquet", ".csv"}:
            continue
        stem = path.stem.strip().upper()
        if not stem or stem.startswith("_"):
            continue
        names.add(stem)
    return sorted(names)


def cache_has_delisted_names(cache_dir: Path | None) -> bool:
    if cache_dir is None or not cache_dir.is_dir():
        return False
    markers = (
        cache_dir / "_delisted.txt",
        cache_dir / "delisted.txt",
        cache_dir / "_universe_includes_delisted",
    )
    return any(path.exists() for path in markers)


def _candidate_paths(cache_dir: Path, ticker: str) -> list[Path]:
    try:
        from backtest import price_cache_candidate_paths

        return price_cache_candidate_paths(cache_dir, ticker)
    except Exception:
        symbol = str(ticker or "").strip().upper()
        safe = "".join(ch if ch.isalnum() else "_" for ch in symbol)
        return [cache_dir / f"{safe}.parquet", cache_dir / f"{safe}.csv", cache_dir / f"{symbol}.parquet"]


def load_lab_bars(cache_dir: Path, ticker: str) -> pd.DataFrame | None:
    """Load OHLCV and optional adj_close/dividend. Unreadable files are a miss."""
    for path in _candidate_paths(cache_dir, ticker):
        if not path.is_file():
            continue
        try:
            if path.suffix.lower() == ".parquet":
                raw = pd.read_parquet(path)
            elif path.suffix.lower() == ".csv":
                raw = pd.read_csv(path)
            else:
                continue
        except Exception as exc:
            LOG.warning("Signal Lab bars unreadable for %s (%s): %s", ticker, path, exc)
            continue
        frame = _normalize_lab_frame(raw)
        if frame is not None and not frame.empty:
            return frame
    return None


def _normalize_lab_frame(frame: pd.DataFrame) -> pd.DataFrame | None:
    if frame is None or frame.empty:
        return None
    work = frame.copy()
    work.columns = [str(col).strip().lower().replace(" ", "_") for col in work.columns]
    if "date" in work.columns:
        work = work.set_index("date")
    elif "datetime" in work.columns:
        work = work.set_index("datetime")
    needed = ["open", "high", "low", "close", "volume"]
    if any(col not in work.columns for col in needed):
        return None
    keep = needed[:]
    for extra in ("adj_close", "adjclose", "dividend", "dividends"):
        if extra in work.columns:
            keep.append(extra)
    out = work[keep].apply(pd.to_numeric, errors="coerce")
    if "adjclose" in out.columns and "adj_close" not in out.columns:
        out = out.rename(columns={"adjclose": "adj_close"})
    if "dividends" in out.columns and "dividend" not in out.columns:
        out = out.rename(columns={"dividends": "dividend"})
    try:
        idx = pd.to_datetime(out.index)
    except Exception:
        return None
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    out.index = pd.DatetimeIndex(idx).normalize()
    out.index.name = "date"
    out = out.sort_index()
    out = out[~out.index.duplicated(keep="last")]
    out = out.dropna(subset=["close"])
    return out if not out.empty else None


def _price_series(bars: pd.DataFrame) -> tuple[pd.Series, str]:
    if "adj_close" in bars.columns and bars["adj_close"].notna().sum() >= max(5, int(0.8 * len(bars))):
        return bars["adj_close"].astype(float), "total_return"
    return bars["close"].astype(float), "price_only"


def _in_window(ts: pd.Timestamp, start: date, end: date) -> bool:
    day = ts.date()
    return start <= day <= end


def _onset(mask: pd.Series) -> pd.Series:
    prev = mask.shift(1)
    filled = prev.where(prev.notna(), False).astype(bool)
    return mask.fillna(False) & ~filled


def _avg_volume_prior(volume: pd.Series, lookback: int = VOLUME_LOOKBACK) -> pd.Series:
    return volume.shift(1).rolling(lookback, min_periods=lookback).mean()


def condition_volume_breakout(bars: pd.DataFrame) -> pd.Series:
    prior_high = bars["high"].shift(1).rolling(VOLUME_LOOKBACK, min_periods=VOLUME_LOOKBACK).max()
    avg_vol = _avg_volume_prior(bars["volume"])
    return (bars["close"] > prior_high) & (bars["volume"] >= BREAKOUT_VOL * avg_vol)


def condition_accumulation(bars: pd.DataFrame) -> pd.Series:
    change = bars["close"].diff()
    up = bars["volume"].where(change > 0, 0.0)
    down = bars["volume"].where(change < 0, 0.0)
    up_sum = up.rolling(VOLUME_LOOKBACK, min_periods=VOLUME_LOOKBACK).sum()
    down_sum = down.rolling(VOLUME_LOOKBACK, min_periods=VOLUME_LOOKBACK).sum()
    ratio = up_sum / down_sum.replace(0.0, np.nan)
    return ratio >= ACCUM_RATIO


def condition_gap_up(bars: pd.DataFrame) -> pd.Series:
    prev_close = bars["close"].shift(1)
    gap = bars["open"] / prev_close - 1.0
    avg_vol = _avg_volume_prior(bars["volume"])
    return (gap >= GAP_PCT) & (bars["volume"] >= GAP_VOL * avg_vol)


def condition_high_52w(bars: pd.DataFrame) -> pd.Series:
    prior_max = bars["close"].shift(1).rolling(HIGH_LOOKBACK, min_periods=HIGH_LOOKBACK).max()
    return bars["close"] >= prior_max


def condition_iwm_open(iwm: pd.DataFrame) -> pd.Series:
    sma = iwm["close"].rolling(IWM_SMA, min_periods=IWM_SMA).mean()
    return iwm["close"] >= sma


def _dates_from_mask(symbol: str, mask: pd.Series, start: date, end: date, *, onset: bool) -> list[tuple[str, str]]:
    use = _onset(mask) if onset else mask.fillna(False)
    out: list[tuple[str, str]] = []
    for ts, flag in use.items():
        if not bool(flag):
            continue
        stamp = pd.Timestamp(ts)
        if _in_window(stamp, start, end):
            out.append((symbol, stamp.date().isoformat()))
    return out


def emit_volume_breakout(ctx: SignalContext) -> list[tuple[str, str]]:
    return _dates_from_mask(ctx.symbol, condition_volume_breakout(ctx.bars), ctx.start, ctx.end, onset=True)


def emit_accumulation(ctx: SignalContext) -> list[tuple[str, str]]:
    return _dates_from_mask(ctx.symbol, condition_accumulation(ctx.bars), ctx.start, ctx.end, onset=True)


def emit_gap_up(ctx: SignalContext) -> list[tuple[str, str]]:
    return _dates_from_mask(ctx.symbol, condition_gap_up(ctx.bars), ctx.start, ctx.end, onset=True)


def emit_high_52w(ctx: SignalContext) -> list[tuple[str, str]]:
    return _dates_from_mask(ctx.symbol, condition_high_52w(ctx.bars), ctx.start, ctx.end, onset=True)


def emit_iwm_regime(ctx: SignalContext) -> list[tuple[str, str]]:
    iwm = ctx.benchmarks.get("IWM")
    if iwm is None or iwm.empty:
        return []
    mask = condition_iwm_open(iwm)
    aligned = mask.reindex(ctx.bars.index).fillna(False)
    return _dates_from_mask(ctx.symbol, aligned, ctx.start, ctx.end, onset=True)


def _adapter_events(ctx: SignalContext, key: str) -> list[tuple[str, str]]:
    rows = ctx.extras.get(key) or []
    out: list[tuple[str, str]] = []
    for row in rows:
        if isinstance(row, (tuple, list)) and len(row) >= 2:
            symbol, event_date = str(row[0]).upper(), str(row[1])[:10]
        elif isinstance(row, Mapping):
            symbol = str(row.get("symbol") or row.get("ticker") or "").upper()
            event_date = str(row.get("event_date") or row.get("date") or "")[:10]
        else:
            continue
        day = _as_date(event_date)
        if not symbol or day is None:
            continue
        if ctx.symbol and symbol != ctx.symbol:
            continue
        if ctx.start <= day <= ctx.end:
            out.append((symbol, day.isoformat()))
    return out


def emit_insider_cluster(ctx: SignalContext) -> list[tuple[str, str]]:
    return _adapter_events(ctx, "insider_cluster_buy")


def emit_short_interest_decline(ctx: SignalContext) -> list[tuple[str, str]]:
    return _adapter_events(ctx, "short_interest_decline")


def emit_catalyst_tier12(ctx: SignalContext) -> list[tuple[str, str]]:
    return _adapter_events(ctx, "catalyst_tier12")


def emit_xbrl_revenue_accel(ctx: SignalContext) -> list[tuple[str, str]]:
    return _adapter_events(ctx, "xbrl_revenue_accel")


def emit_filing_intel(ctx: SignalContext) -> list[tuple[str, str]]:
    return _adapter_events(ctx, "filing_intel_event")


CONDITION_FNS: dict[str, Callable[[pd.DataFrame], pd.Series]] = {
    "volume_breakout": condition_volume_breakout,
    "accumulation": condition_accumulation,
    "gap_up": condition_gap_up,
    "high_52w": condition_high_52w,
}

EMITTERS: dict[str, SignalFn] = {
    "volume_breakout": emit_volume_breakout,
    "accumulation": emit_accumulation,
    "gap_up": emit_gap_up,
    "high_52w": emit_high_52w,
    "iwm_regime": emit_iwm_regime,
    "insider_cluster_buy": emit_insider_cluster,
    "short_interest_decline": emit_short_interest_decline,
    "catalyst_tier12": emit_catalyst_tier12,
    "xbrl_revenue_accel": emit_xbrl_revenue_accel,
    "filing_intel_event": emit_filing_intel,
}

ADAPTER_IDS = (
    "insider_cluster_buy",
    "short_interest_decline",
    "catalyst_tier12",
    "xbrl_revenue_accel",
    "filing_intel_event",
)


def _flag_on(name: str, skill_dir: Path | None) -> bool:
    try:
        from config import _get_bool

        return bool(_get_bool(name, False, skill_dir))
    except Exception:
        raw = str(os.environ.get(name, "")).strip().lower()
        return raw in {"1", "true", "yes", "on"}


def adapter_availability(
    skill_dir: Path | None = None, extras: Mapping[str, Any] | None = None
) -> dict[str, dict[str, Any]]:
    extras = extras or {}
    flags = {
        "insider_cluster_buy": "SIGNAL_LAB_INSIDER_CLUSTER_ENABLED",
        "short_interest_decline": "SIGNAL_LAB_SHORT_INTEREST_ENABLED",
        "catalyst_tier12": "SIGNAL_LAB_CATALYST_TIER12_ENABLED",
        "xbrl_revenue_accel": "SIGNAL_LAB_XBRL_REVENUE_ENABLED",
        "filing_intel_event": "SIGNAL_LAB_FILING_INTEL_ENABLED",
    }
    out: dict[str, dict[str, Any]] = {}
    for signal_id, flag in flags.items():
        enabled = _flag_on(flag, skill_dir)
        rows = extras.get(signal_id) or []
        ready = enabled and bool(rows)
        if not enabled:
            reason = f"{NO_DATA}: adapter is feature-flagged off ({flag})"
        elif not rows:
            reason = f"{NO_DATA}: adapter source is empty"
        else:
            reason = "ready"
        out[signal_id] = {"available": ready, "reason": reason, "feature_flag": flag, "n_events": len(rows)}
    return out


def list_signals(skill_dir: Path | None = None, extras: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    adapters = adapter_availability(skill_dir, extras)
    rows = [
        SignalSpec(
            "volume_breakout",
            "Breakout on 1.5x volume",
            "Onset of a close above the prior 20-session high with volume at least 1.5x the prior 20-session average.",
            "price_volume",
            True,
            "ready",
        ),
        SignalSpec(
            "accumulation",
            "Accumulation 1.35",
            "Onset of 20-session up/down volume of 1.35 or more.",
            "price_volume",
            True,
            "ready",
        ),
        SignalSpec(
            "gap_up",
            "Gap up 5% on 2x volume",
            "Onset of an open at least 5% above the prior close with volume at least 2x the prior 20-session average.",
            "price_volume",
            True,
            "ready",
        ),
        SignalSpec(
            "high_52w",
            "52-week high",
            "Onset of a close at a new 252-session closing high.",
            "price_volume",
            True,
            "ready",
        ),
        SignalSpec(
            "iwm_regime",
            "IWM regime open",
            "Onset of IWM close at or above its 200-session average. Combination AND keeps events on open-regime days.",
            "regime",
            True,
            "ready",
        ),
        SignalSpec(
            "insider_cluster_buy",
            "Insider cluster buys",
            "Two or more distinct insiders with open-market buys within 30 days. Empty until the insider stream is available.",
            "adapter",
            adapters["insider_cluster_buy"]["available"],
            adapters["insider_cluster_buy"]["reason"],
            True,
            adapters["insider_cluster_buy"]["feature_flag"],
        ),
        SignalSpec(
            "short_interest_decline",
            "Short-interest declines",
            "Point-in-time short-interest decline events. Empty until the short-interest stream is available.",
            "adapter",
            adapters["short_interest_decline"]["available"],
            adapters["short_interest_decline"]["reason"],
            True,
            adapters["short_interest_decline"]["feature_flag"],
        ),
        SignalSpec(
            "catalyst_tier12",
            "Tier 1/2 catalysts",
            "Binary or major catalysts. Empty until a labeled catalyst journal is available.",
            "adapter",
            adapters["catalyst_tier12"]["available"],
            adapters["catalyst_tier12"]["reason"],
            True,
            adapters["catalyst_tier12"]["feature_flag"],
        ),
        SignalSpec(
            "xbrl_revenue_accel",
            "XBRL revenue acceleration",
            "Quarterly revenue growth accelerating versus the prior comparable quarter. Empty until XBRL facts are available.",
            "adapter",
            adapters["xbrl_revenue_accel"]["available"],
            adapters["xbrl_revenue_accel"]["reason"],
            True,
            adapters["xbrl_revenue_accel"]["feature_flag"],
        ),
        SignalSpec(
            "filing_intel_event",
            "Filing Intel events",
            "Filing Intel change types already stored locally. Empty until Filing Intel events exist.",
            "adapter",
            adapters["filing_intel_event"]["available"],
            adapters["filing_intel_event"]["reason"],
            True,
            adapters["filing_intel_event"]["feature_flag"],
        ),
    ]
    return [
        {
            "id": spec.signal_id,
            "label": spec.label,
            "description": spec.description,
            "kind": spec.kind,
            "available": spec.available,
            "reason": spec.reason,
            "adapter": spec.adapter,
            "feature_flag": spec.feature_flag,
        }
        for spec in rows
    ]


def _condition_for_symbol(signal_id: str, ctx: SignalContext) -> pd.Series:
    if signal_id in CONDITION_FNS:
        return CONDITION_FNS[signal_id](ctx.bars).reindex(ctx.bars.index).fillna(False)
    if signal_id == "iwm_regime":
        iwm = ctx.benchmarks.get("IWM")
        if iwm is None or iwm.empty:
            return pd.Series(False, index=ctx.bars.index)
        return condition_iwm_open(iwm).reindex(ctx.bars.index).fillna(False)
    events = EMITTERS[signal_id](ctx)
    mask = pd.Series(False, index=ctx.bars.index)
    wanted = {day for symbol, day in events if symbol == ctx.symbol}
    for ts in ctx.bars.index:
        if pd.Timestamp(ts).date().isoformat() in wanted:
            mask.loc[ts] = True
    return mask


def events_for_symbol(signal_ids: Sequence[str], ctx: SignalContext) -> list[tuple[str, str]]:
    ids = [str(item).strip() for item in signal_ids if str(item).strip()]
    if not ids:
        return []
    unknown = [item for item in ids if item not in EMITTERS]
    if unknown:
        raise ValueError(f"unknown signal: {unknown[0]}")
    if len(ids) == 1:
        return EMITTERS[ids[0]](ctx)
    mask = pd.Series(True, index=ctx.bars.index)
    for signal_id in ids:
        mask = mask & _condition_for_symbol(signal_id, ctx)
    return _dates_from_mask(ctx.symbol, mask, ctx.start, ctx.end, onset=True)


def forward_window_return(
    bars: pd.DataFrame,
    event_date: str,
    horizon: int,
    *,
    price: pd.Series | None = None,
) -> float | None:
    """Next-open entry after event_date, exit at the close of session event+horizon.

    ``horizon`` counts sessions after the event date. Session 1 is the next bar.
    """
    if bars is None or bars.empty or horizon <= 0:
        return None
    stamp = pd.Timestamp(event_date)
    if stamp not in bars.index:
        later = bars.index[bars.index > stamp]
        if len(later) == 0:
            return None
        # Event must land on a real bar. Do not invent a session.
        return None
    loc = int(bars.index.get_loc(stamp))
    entry_i = loc + 1
    exit_i = loc + horizon
    if exit_i >= len(bars) or entry_i >= len(bars):
        return None
    series = price if price is not None else bars["close"]
    entry = _finite(bars["open"].iloc[entry_i])
    if price is not None and "adj_close" in bars.columns:
        # Scale next open by the adj/close ratio on the entry bar when total return is used.
        raw_close = _finite(bars["close"].iloc[entry_i])
        adj = _finite(series.iloc[entry_i])
        if entry is None or raw_close in (None, 0.0) or adj is None:
            return None
        entry = entry * (adj / raw_close)
        exit_px = _finite(series.iloc[exit_i])
    else:
        exit_px = _finite(bars["close"].iloc[exit_i])
    if entry in (None, 0.0) or exit_px is None:
        return None
    return exit_px / entry - 1.0


def aligned_benchmark_return(
    bench: pd.DataFrame | None,
    event_date: str,
    horizon: int,
) -> tuple[float | None, str]:
    if bench is None or bench.empty:
        return None, "price_only"
    price, basis = _price_series(bench)
    return forward_window_return(bench, event_date, horizon, price=price if basis == "total_return" else None), basis


def bootstrap_mean_ci(
    values: Sequence[float], *, n_boot: int = DEFAULT_N_BOOT, seed: int = DEFAULT_SEED
) -> dict[str, float | None]:
    arr = np.asarray([float(v) for v in values if _finite(v) is not None], dtype=np.float64)
    if arr.size < 10:
        return {"lo": None, "hi": None, "n_boot": int(n_boot)}
    rng = np.random.default_rng(seed)
    means: np.ndarray = np.empty(n_boot, dtype=np.float64)
    for i in range(n_boot):
        sample = rng.choice(arr, size=arr.size, replace=True)
        means[i] = float(sample.mean())
    return {
        "lo": float(np.quantile(means, 0.025)),
        "hi": float(np.quantile(means, 0.975)),
        "n_boot": int(n_boot),
    }


def summarize_returns(
    values: Sequence[float], *, n_boot: int = DEFAULT_N_BOOT, seed: int = DEFAULT_SEED
) -> dict[str, Any]:
    clean = [float(v) for v in values if _finite(v) is not None]
    n = len(clean)
    if n == 0:
        return {
            "n": 0,
            "mean": None,
            "median": None,
            "hit_rate": None,
            "ci95": {"lo": None, "hi": None, "n_boot": int(n_boot)},
            "small_sample": True,
        }
    arr = np.asarray(clean, dtype=np.float64)
    return {
        "n": n,
        "mean": float(arr.mean()),
        "median": float(np.median(arr)),
        "hit_rate": float((arr > 0).mean()),
        "ci95": bootstrap_mean_ci(clean, n_boot=n_boot, seed=seed),
        "small_sample": n < MIN_SAMPLE,
    }


def _ci_positive_excess(summary: Mapping[str, Any] | None) -> bool:
    """Candidate status requires a strictly positive excess interval."""
    if not summary:
        return False
    ci = summary.get("ci95") or {}
    lo = _finite(ci.get("lo"))
    return lo is not None and lo > 0


def honesty_block(
    *,
    start: date,
    end: date,
    sample_n: int,
    session_tests: int,
    universe_has_delisted: bool,
    universe_name: str,
    dev_summary: Mapping[str, Any] | None,
    holdout_summary: Mapping[str, Any] | None,
) -> dict[str, Any]:
    mixed = start < HOLDOUT_START <= end or (start <= DEV_END and end >= HOLDOUT_START)
    if end <= DEV_END and start >= DEV_START:
        window_label = "dev"
    elif start >= HOLDOUT_START:
        window_label = "holdout"
    elif mixed:
        window_label = "mixed"
    else:
        window_label = "custom"
    tests = max(1, int(session_tests))
    bonferroni_alpha = 0.05 / tests
    candidate = False
    if (
        window_label != "mixed"
        and (dev_summary or {}).get("n", 0) >= MIN_SAMPLE
        and (holdout_summary or {}).get("n", 0) >= MIN_SAMPLE
        and _ci_positive_excess(dev_summary)
        and _ci_positive_excess(holdout_summary)
    ):
        candidate = True
    verdict = "candidate" if candidate else "inconclusive"
    warnings: list[str] = []
    if sample_n < MIN_SAMPLE:
        warnings.append(f"Sample size n={sample_n} is below 30. Treat the interval as unstable.")
    if not universe_has_delisted:
        warnings.append(
            f"Survivorship: universe '{universe_name}' has no delisted-name marker. Results can overstate persistence."
        )
    if tests > 1:
        warnings.append(
            f"Multiple testing: {tests} signals tested in this session. "
            f"Bonferroni 5% threshold is p<{bonferroni_alpha:.4f}. "
            "Benjamini-Hochberg would be less conservative; neither test is a promotion."
        )
    else:
        warnings.append(
            "Multiple testing: this is test 1 in the session. Later tests raise the Bonferroni bar. "
            "A single interval that excludes 0 is not a discovery."
        )
    if window_label == "holdout":
        warnings.append("Holdout window: 2020+ is labeled holdout. Do not retune on this sample.")
    elif window_label == "dev":
        warnings.append("Dev window: 2012-2019 is the default development sample.")
    elif window_label == "mixed":
        warnings.append(
            "Mixed window: 2012-2019 is dev and 2020+ is holdout. Split the sample before reading a candidate."
        )
    warnings.append("Events are onset-only so a persistent condition does not inflate n with overlapping windows.")
    warnings.append("Research only. This screen does not place orders. Nothing is labeled edge.")
    return {
        "window_label": window_label,
        "dev_window": {"start": DEV_START.isoformat(), "end": DEV_END.isoformat()},
        "holdout_window": {"start": HOLDOUT_START.isoformat(), "end": None},
        "session_tests": tests,
        "bonferroni_alpha": bonferroni_alpha,
        "bh_note": "Benjamini-Hochberg controls false discovery rate and is less conservative than Bonferroni.",
        "small_sample": sample_n < MIN_SAMPLE,
        "survivorship_flag": not universe_has_delisted,
        "verdict": verdict,
        "candidate": candidate,
        "edge_label_forbidden": True,
        "warnings": warnings,
    }


def year_breakdown(rows: Sequence[Mapping[str, Any]], key: str) -> list[dict[str, Any]]:
    buckets: dict[str, list[float]] = {}
    for row in rows:
        value = _finite(row.get(key))
        day = str(row.get("event_date") or "")[:4]
        if value is None or len(day) != 4:
            continue
        buckets.setdefault(day, []).append(value)
    out = []
    for year in sorted(buckets):
        stats = summarize_returns(buckets[year], n_boot=200, seed=DEFAULT_SEED)
        out.append({"year": year, **stats})
    return out


def _event_returns_for_symbol(
    symbol: str,
    bars: pd.DataFrame,
    events: Sequence[tuple[str, str]],
    benchmarks: Mapping[str, pd.DataFrame],
) -> list[dict[str, Any]]:
    price, basis = _price_series(bars)
    use_price = price if basis == "total_return" else None
    rows: list[dict[str, Any]] = []
    for _, event_date in events:
        row: dict[str, Any] = {
            "symbol": symbol,
            "event_date": event_date,
            "return_basis": basis,
        }
        complete = True
        for horizon in HORIZONS:
            raw = forward_window_return(bars, event_date, horizon, price=use_price)
            row[f"raw_{horizon}"] = raw
            if raw is None:
                complete = False
            for bench_name in BENCHMARKS:
                bench_ret, bench_basis = aligned_benchmark_return(benchmarks.get(bench_name), event_date, horizon)
                row[f"bench_{bench_name.lower()}_{horizon}"] = bench_ret
                excess = None if raw is None or bench_ret is None else raw - bench_ret
                row[f"excess_{bench_name.lower()}_{horizon}"] = excess
                if bench_basis != "total_return" and basis == "total_return":
                    row["return_basis"] = "mixed"
        row["complete_60"] = complete and row.get("raw_60") is not None
        rows.append(row)
    return rows


def _scan_one_symbol(payload: dict[str, Any]) -> dict[str, Any]:
    """Picklable worker for universe scans."""
    cache_dir = Path(payload["cache_dir"])
    symbol = str(payload["symbol"])
    bars = load_lab_bars(cache_dir, symbol)
    if bars is None or bars.empty:
        return {"symbol": symbol, "missing": True, "events": [], "rows": []}
    start = date.fromisoformat(payload["start"])
    end = date.fromisoformat(payload["end"])
    benchmarks = {}
    for name in BENCHMARKS:
        frame = load_lab_bars(cache_dir, name)
        if frame is not None:
            benchmarks[name] = frame
    ctx = SignalContext(
        symbol=symbol,
        bars=bars,
        start=start,
        end=end,
        universe=tuple(payload.get("universe") or ()),
        benchmarks=benchmarks,
        extras=payload.get("extras") or {},
    )
    events = events_for_symbol(payload["signal_ids"], ctx)
    rows = _event_returns_for_symbol(symbol, bars, events, benchmarks)
    last_bar = bars.index[-1].date().isoformat() if len(bars) else None
    return {"symbol": symbol, "missing": False, "events": events, "rows": rows, "last_bar": last_bar}


def _horizon_block(rows: Sequence[Mapping[str, Any]], horizon: int, *, n_boot: int, seed: int) -> dict[str, Any]:
    raw = [float(v) for row in rows if (v := _finite(row.get(f"raw_{horizon}"))) is not None]
    block: dict[str, Any] = {"raw": summarize_returns(raw, n_boot=n_boot, seed=seed)}
    for bench in BENCHMARKS:
        key = f"excess_{bench.lower()}_{horizon}"
        excess = [float(v) for row in rows if (v := _finite(row.get(key))) is not None]
        block[f"excess_{bench.lower()}"] = summarize_returns(
            excess,
            n_boot=n_boot,
            seed=seed,
        )
    block["year_by_year_raw"] = year_breakdown(rows, f"raw_{horizon}")
    block["year_by_year_excess_spy"] = year_breakdown(rows, f"excess_spy_{horizon}")
    return block


def _split_rows(rows: Sequence[Mapping[str, Any]], start: date, end: date) -> list[Mapping[str, Any]]:
    out = []
    for row in rows:
        day = _as_date(row.get("event_date"))
        if day is None:
            continue
        if start <= day <= end:
            out.append(row)
    return out


def result_cache_dir(skill_dir: Path | None = None) -> Path:
    return _skill_dir(skill_dir) / ".runtime" / "signal_lab"


def cache_key_for(request: Mapping[str, Any], cache_stamp: str) -> str:
    blob = json.dumps({"schema": CACHE_SCHEMA, "stamp": cache_stamp, "request": request}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def cache_stamp_for(cache_dir: Path | None, tickers: Sequence[str]) -> str:
    if cache_dir is None:
        return "missing"
    parts = [str(cache_dir)]
    for ticker in tickers:
        stamped = False
        for path in _candidate_paths(cache_dir, ticker):
            if path.is_file():
                stat = path.stat()
                mtime_ns = int(getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1e9)))
                parts.append(f"{path.name}:{mtime_ns}:{stat.st_size}")
                stamped = True
                break
        if not stamped:
            parts.append(f"{str(ticker).strip().upper()}:missing")
    parts.append(str(len(list(tickers))))
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]


def load_cached_result(skill_dir: Path | None, key: str) -> dict[str, Any] | None:
    path = result_cache_dir(skill_dir) / f"{key}.json"
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def store_cached_result(skill_dir: Path | None, key: str, payload: Mapping[str, Any]) -> None:
    folder = result_cache_dir(skill_dir)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{key}.json"
    path.write_text(json.dumps(payload, default=str), encoding="utf-8")


def _empty_payload(reason: str, **extra: Any) -> dict[str, Any]:
    body = {
        "status": NO_DATA,
        "reason": reason,
        "research_only": True,
        "orders": False,
        "horizons": {},
        "events": [],
        "n_events": 0,
        "honesty": honesty_block(
            start=DEV_START,
            end=DEV_END,
            sample_n=0,
            session_tests=int(extra.get("session_tests") or 1),
            universe_has_delisted=False,
            universe_name=str(extra.get("universe") or ""),
            dev_summary=None,
            holdout_summary=None,
        ),
        "provenance": {
            "source": extra.get("source") or "local_bar_cache",
            "as_of": extra.get("as_of"),
            "cache_dir": extra.get("cache_dir"),
            "return_basis": "price_only",
        },
    }
    body.update({k: v for k, v in extra.items() if k not in body})
    return body


def run_event_study(
    *,
    signal_ids: Sequence[str],
    tickers: Sequence[str],
    cache_dir: Path | None,
    start: date | None = None,
    end: date | None = None,
    universe: str = "cached",
    extras: Mapping[str, Any] | None = None,
    skill_dir: Path | None = None,
    session_tests: int = 1,
    timeout_sec: float = 45.0,
    workers: int | None = None,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
    use_result_cache: bool = True,
) -> dict[str, Any]:
    start = start or DEV_START
    end = end or DEV_END
    extras = dict(extras or {})
    ids = [str(item).strip() for item in signal_ids if str(item).strip()]
    as_of = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    if not ids:
        return _empty_payload("no signal selected", universe=universe, session_tests=session_tests, as_of=as_of)
    unknown = [item for item in ids if item not in EMITTERS]
    if unknown:
        return _empty_payload(
            f"unknown signal: {unknown[0]}", universe=universe, session_tests=session_tests, as_of=as_of
        )
    registry = {row["id"]: row for row in list_signals(skill_dir, extras)}
    blocked = [item for item in ids if not registry.get(item, {}).get("available")]
    if blocked:
        reason = registry.get(blocked[0], {}).get("reason") or NO_DATA
        return _empty_payload(reason, universe=universe, session_tests=session_tests, as_of=as_of, blocked=blocked)
    if cache_dir is None or not Path(cache_dir).is_dir():
        return _empty_payload(
            f"{NO_DATA}: local bar cache is missing",
            universe=universe,
            session_tests=session_tests,
            as_of=as_of,
        )
    names = [str(t).strip().upper() for t in tickers if str(t).strip()]
    names = [t for t in names if t not in BENCHMARKS]
    if not names:
        return _empty_payload(
            f"{NO_DATA}: universe '{universe}' has no symbols",
            universe=universe,
            session_tests=session_tests,
            as_of=as_of,
            cache_dir=str(cache_dir),
        )
    missing_bench = [name for name in BENCHMARKS if load_lab_bars(Path(cache_dir), name) is None]
    extras_digest = hashlib.sha256(json.dumps(extras, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]
    request = {
        "signal_ids": ids,
        "universe": universe,
        "tickers": names,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "n_boot": n_boot,
        "seed": seed,
        "extras_digest": extras_digest,
    }
    stamp = cache_stamp_for(Path(cache_dir), [*names, *BENCHMARKS])
    key = cache_key_for(request, stamp)
    if use_result_cache:
        cached = load_cached_result(skill_dir, key)
        if cached is not None:
            cached["cached"] = True
            honesty = cached.get("honesty") or {}
            honesty["session_tests"] = max(1, int(session_tests))
            cached_n = int((((cached.get("horizons") or {}).get("20") or {}).get("raw") or {}).get("n") or 0)
            cached["honesty"] = honesty_block(
                start=start,
                end=end,
                sample_n=cached_n,
                session_tests=session_tests,
                universe_has_delisted=cache_has_delisted_names(Path(cache_dir)),
                universe_name=universe,
                dev_summary=((cached.get("splits") or {}).get("dev") or {}).get("excess_spy_20"),
                holdout_summary=((cached.get("splits") or {}).get("holdout") or {}).get("excess_spy_20"),
            )
            return cached

    worker_n = workers
    if worker_n is None:
        try:
            from config import get_signal_lab_workers

            worker_n = get_signal_lab_workers(skill_dir)
        except Exception:
            worker_n = 1
    worker_n = max(1, int(worker_n or 1))
    # Scan both labeled splits so candidate status can be judged without a second pass.
    scan_start = min(start, DEV_START)
    scan_end = max(end, date.today())
    payloads = [
        {
            "cache_dir": str(cache_dir),
            "symbol": symbol,
            "signal_ids": ids,
            "start": scan_start.isoformat(),
            "end": scan_end.isoformat(),
            "universe": names,
            "extras": extras,
        }
        for symbol in names
    ]

    deadline = time.monotonic() + max(1.0, float(timeout_sec))
    scanned: list[dict[str, Any]] = []
    timed_out = False
    if worker_n == 1 or len(payloads) == 1:
        for item in payloads:
            if time.monotonic() > deadline:
                timed_out = True
                break
            scanned.append(_scan_one_symbol(item))
    else:
        # Windows spawn from the dashboard process re-imports the parent
        # entrypoint and paid ~9s for two tiny scans. Threads stay bounded.
        executor_cls = ThreadPoolExecutor if os.name == "nt" else ProcessPoolExecutor
        pool = executor_cls(max_workers=worker_n)
        try:
            futures = [pool.submit(_scan_one_symbol, item) for item in payloads]
            for fut in futures:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    timed_out = True
                    break
                try:
                    scanned.append(fut.result(timeout=remaining))
                except FuturesTimeout:
                    timed_out = True
                    break
        except Exception as exc:
            LOG.warning("Signal Lab worker pool failed, falling back to serial: %s", exc)
            scanned = []
            for item in payloads:
                if time.monotonic() > deadline:
                    timed_out = True
                    break
                scanned.append(_scan_one_symbol(item))
        finally:
            pool.shutdown(wait=not timed_out, cancel_futures=True)
    if timed_out:
        return {
            "status": "timeout",
            "reason": f"Signal Lab stopped after {timeout_sec:.0f}s. Narrow the universe or window.",
            "research_only": True,
            "orders": False,
            "n_events": 0,
            "events": [],
            "honesty": honesty_block(
                start=start,
                end=end,
                sample_n=0,
                session_tests=session_tests,
                universe_has_delisted=cache_has_delisted_names(Path(cache_dir)),
                universe_name=universe,
                dev_summary=None,
                holdout_summary=None,
            ),
            "provenance": {
                "source": "local_bar_cache",
                "as_of": as_of,
                "cache_dir": str(cache_dir),
                "return_basis": "price_only",
            },
        }

    rows: list[dict[str, Any]] = []
    missing_symbols: list[str] = []
    last_bars: list[str] = []
    for item in scanned:
        if item.get("missing"):
            missing_symbols.append(str(item.get("symbol") or ""))
            continue
        row_block = item.get("rows") or []
        if isinstance(row_block, list):
            rows.extend(row for row in row_block if isinstance(row, dict))
        last_bar = item.get("last_bar")
        if last_bar:
            last_bars.append(str(last_bar))
    selected = _split_rows(rows, start, end)
    if not selected and not rows:
        return _empty_payload(
            f"{NO_DATA}: no events in the selected window",
            universe=universe,
            session_tests=session_tests,
            as_of=as_of,
            cache_dir=str(cache_dir),
            missing_symbols=missing_symbols,
        )

    bases = {str(row.get("return_basis") or "price_only") for row in selected} or {"price_only"}
    if bases == {"total_return"}:
        return_basis = "total_return"
        basis_note = "Total return uses adj_close when the local cache stores it."
    elif "total_return" in bases or "mixed" in bases:
        return_basis = "mixed"
        basis_note = "Some series have adj_close and some do not. Mixed results are labeled, not blended into a fake total return."
    else:
        return_basis = "price_only"
        basis_note = "Price-only: dividend / adj_close data is not in the local bar cache."

    horizons = {str(h): _horizon_block(selected, h, n_boot=n_boot, seed=seed) for h in HORIZONS}
    dev_rows = _split_rows(rows, DEV_START, DEV_END)
    holdout_end = max((_as_date(row.get("event_date")) or HOLDOUT_START) for row in rows) if rows else HOLDOUT_START
    holdout_rows = _split_rows(rows, HOLDOUT_START, max(holdout_end, HOLDOUT_START))
    splits = {
        "dev": {
            "n": len(dev_rows),
            "excess_spy_20": summarize_returns(
                [float(v) for row in dev_rows if (v := _finite(row.get("excess_spy_20"))) is not None],
                n_boot=n_boot,
                seed=seed,
            ),
        },
        "holdout": {
            "n": len(holdout_rows),
            "excess_spy_20": summarize_returns(
                [float(v) for row in holdout_rows if (v := _finite(row.get("excess_spy_20"))) is not None],
                n_boot=n_boot,
                seed=seed,
            ),
        },
    }
    sample_n = int((horizons.get("20") or {}).get("raw", {}).get("n") or 0)
    dev_summary = splits["dev"]["excess_spy_20"]
    holdout_summary = splits["holdout"]["excess_spy_20"]
    honesty = honesty_block(
        start=start,
        end=end,
        sample_n=sample_n,
        session_tests=session_tests,
        universe_has_delisted=cache_has_delisted_names(Path(cache_dir)),
        universe_name=universe,
        dev_summary=dev_summary if isinstance(dev_summary, Mapping) else None,
        holdout_summary=holdout_summary if isinstance(holdout_summary, Mapping) else None,
    )
    if missing_bench:
        honesty["warnings"] = [
            f"Missing benchmark bars: {', '.join(missing_bench)}. Excess vs those indexes is omitted.",
            *list(honesty.get("warnings") or []),
        ]
    payload = {
        "status": "ok",
        "reason": None,
        "research_only": True,
        "orders": False,
        "cached": False,
        "signal_ids": ids,
        "combine": "and" if len(ids) > 1 else "single",
        "universe": universe,
        "window": {"start": start.isoformat(), "end": end.isoformat()},
        "n_symbols": len(names),
        "n_symbols_missing_bars": len(missing_symbols),
        "missing_symbols": missing_symbols[:40],
        "n_events": len(selected),
        "horizons": horizons,
        "splits": splits,
        "honesty": honesty,
        "missing_benchmarks": missing_bench,
        "missing_benchmark_warning": (
            f"Missing benchmark bars: {', '.join(missing_bench)}. Excess vs those indexes is omitted."
            if missing_bench
            else None
        ),
        "return_basis": return_basis,
        "return_basis_note": basis_note,
        "entry_rule": "next_open_after_event_close",
        "events_preview": selected[:25],
        "provenance": {
            "source": "local_bar_cache",
            "as_of": max(last_bars) if last_bars else as_of,
            "computed_at": as_of,
            "cache_dir": str(cache_dir),
            "cache_stamp": stamp,
            "return_basis": return_basis,
            "confidence": "research",
        },
    }
    if use_result_cache:
        try:
            store_cached_result(skill_dir, key, payload)
        except Exception as exc:
            LOG.warning("Signal Lab result cache write failed: %s", exc)
    return payload


def load_adapter_extras(
    skill_dir: Path | None = None,
    *,
    filing_events: Iterable[Mapping[str, Any]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Best-effort local adapter rows. Missing sources stay empty."""
    root = _skill_dir(skill_dir)
    extras: dict[str, list[dict[str, Any]]] = {key: [] for key in ADAPTER_IDS}
    extras["filing_intel_event"] = [
        {
            "symbol": str(row.get("ticker") or row.get("symbol") or "").upper(),
            "event_date": str(row.get("event_date") or "")[:10],
            "change_type": row.get("change_type"),
        }
        for row in (filing_events or [])
        if (row.get("ticker") or row.get("symbol")) and row.get("event_date")
    ]
    search_roots = [
        root / ".runtime" / "secdata",
        root / ".runtime" / "mktdata",
        root.parent / "data" / "secdata",
        root.parent / "data" / "mktdata",
    ]
    file_map = {
        "insider_cluster_buy": ("insider_cluster_buys.json", "cluster_buys.json"),
        "short_interest_decline": ("short_interest_declines.json",),
        "catalyst_tier12": ("catalyst_tier12.json",),
        "xbrl_revenue_accel": ("xbrl_revenue_accel.json",),
    }
    for key, names in file_map.items():
        for folder in search_roots:
            for name in names:
                path = folder / name
                if not path.is_file():
                    continue
                try:
                    raw = json.loads(path.read_text(encoding="utf-8"))
                except Exception:
                    continue
                rows = None
                if isinstance(raw, dict):
                    rows = raw.get("events") or raw.get("items")
                elif isinstance(raw, list):
                    rows = raw
                if isinstance(rows, list):
                    extras[key] = _normalize_adapter_rows([row for row in rows if isinstance(row, dict)])
                    break
            if extras[key]:
                break
    if not extras["insider_cluster_buy"]:
        extras["insider_cluster_buy"] = _cluster_buys_from_secdata(skill_dir)
    if not extras["xbrl_revenue_accel"]:
        extras["xbrl_revenue_accel"] = _xbrl_accel_from_secdata(skill_dir)
    if not extras["short_interest_decline"]:
        extras["short_interest_decline"] = _short_interest_declines_from_mktdata(skill_dir)
    try:
        from core.catalyst_scorecard import candidate_paths, load_scorecard

        card = load_scorecard()
        calls = card.get("calls") if isinstance(card, dict) else None
        if isinstance(calls, list):
            tier_rows = []
            for call in calls:
                if not isinstance(call, dict):
                    continue
                tier = call.get("tier") or call.get("catalyst_tier")
                if tier is None:
                    continue
                try:
                    tier_n = int(tier)
                except (TypeError, ValueError):
                    continue
                if tier_n in {1, 2}:
                    tier_rows.append(
                        {
                            "symbol": str(call.get("ticker") or "").upper(),
                            "event_date": str(call.get("event_date") or "")[:10],
                            "tier": tier_n,
                        }
                    )
            if tier_rows:
                extras["catalyst_tier12"] = tier_rows
        _ = candidate_paths
    except Exception as exc:
        LOG.warning("Signal Lab catalyst adapter skipped: %s", exc)
    return extras


def _adapter_event_row(symbol: Any, event_date: Any) -> dict[str, Any] | None:
    ticker = str(symbol or "").strip().upper()
    day = _as_date(event_date)
    if not ticker or day is None:
        return None
    return {"symbol": ticker, "event_date": day.isoformat()}


def _normalize_adapter_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in rows:
        row = _adapter_event_row(
            item.get("symbol") or item.get("ticker"),
            item.get("event_date")
            or item.get("date")
            or item.get("accepted_at")
            or item.get("as_of")
            or item.get("window_end")
            or item.get("settlement_date")
            or item.get("period_end"),
        )
        if not row:
            continue
        merged = dict(item)
        merged.update(row)
        out.append(merged)
    return out


def _read_adapter_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _secdata_cache_root(skill_dir: Path | None = None) -> Path:
    raw = ""
    try:
        from config import get_secdata_cache_dir

        raw = get_secdata_cache_dir(skill_dir)
    except Exception:
        raw = str(os.environ.get("SECDATA_CACHE_DIR") or "")
    if str(raw).strip():
        return Path(str(raw)).expanduser()
    return Path.home() / ".tradingbot" / "secdata"


def _platform_cache_root(skill_dir: Path | None = None) -> Path:
    try:
        from config import get_platform_data_dir

        return Path(get_platform_data_dir(skill_dir)).expanduser()
    except Exception:
        raw = str(os.environ.get("TRADINGBOT_PLATFORM_DATA_DIR") or "").strip()
        if raw:
            return Path(raw).expanduser()
        return Path.home() / ".tradingbot" / "platform_data"


def _cluster_buys_from_secdata(skill_dir: Path | None = None) -> list[dict[str, Any]]:
    """Read cached Form 4 cluster buys. Never fetches EDGAR."""
    try:
        payload = _read_adapter_json(_secdata_cache_root(skill_dir) / "cluster_buys.json")
    except Exception as exc:
        LOG.warning("Signal Lab insider adapter skipped: %s", exc)
        return []
    items: list[Any]
    if isinstance(payload, dict):
        items = list(payload.get("items") or payload.get("events") or [])
    elif isinstance(payload, list):
        items = payload
    else:
        return []
    rows: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        row = _adapter_event_row(
            item.get("symbol") or item.get("ticker"),
            item.get("accepted_at") or item.get("as_of") or item.get("window_end") or item.get("event_date"),
        )
        if row:
            rows.append(row)
    return rows


def _xbrl_accel_from_secdata(skill_dir: Path | None = None) -> list[dict[str, Any]]:
    """Read cached XBRL envelopes whose latest quarter shows revenue acceleration."""
    folder = _secdata_cache_root(skill_dir) / "fundamentals"
    if not folder.is_dir():
        return []
    rows: list[dict[str, Any]] = []
    try:
        paths = sorted(folder.glob("*.json"))
    except Exception as exc:
        LOG.warning("Signal Lab XBRL adapter skipped: %s", exc)
        return []
    for path in paths:
        payload = _read_adapter_json(path)
        if not isinstance(payload, dict):
            continue
        if str(payload.get("status") or "ok") not in {"ok", ""}:
            continue
        inflection = payload.get("inflection") if isinstance(payload.get("inflection"), dict) else {}
        if not inflection.get("revenue_growth_accelerating"):
            continue
        latest = payload.get("latest") if isinstance(payload.get("latest"), dict) else {}
        row = _adapter_event_row(
            payload.get("symbol") or path.stem,
            payload.get("accepted_at") or payload.get("as_of") or latest.get("accepted_at") or latest.get("period_end"),
        )
        if row:
            rows.append(row)
    return rows


def _short_interest_declines_from_mktdata(skill_dir: Path | None = None) -> list[dict[str, Any]]:
    """Read cached FINRA short-interest declines. Never fetches FINRA."""
    folder = _platform_cache_root(skill_dir) / "short_interest"
    if not folder.is_dir():
        return []
    latest: dict[str, Any] | None = None
    latest_day = ""
    try:
        paths = list(folder.glob("shrt*.json"))
    except Exception as exc:
        LOG.warning("Signal Lab short-interest adapter skipped: %s", exc)
        return []
    for path in paths:
        payload = _read_adapter_json(path)
        if not isinstance(payload, dict):
            continue
        settlement = str(payload.get("settlement_date") or "")[:10]
        if settlement >= latest_day:
            latest = payload
            latest_day = settlement
    if not latest:
        return []
    settlement = str(latest.get("settlement_date") or latest_day)[:10]
    rows: list[dict[str, Any]] = []
    for item in latest.get("rows") or []:
        if not isinstance(item, dict):
            continue
        change = item.get("change_shares")
        try:
            declined = change is not None and float(change) < 0
        except (TypeError, ValueError):
            declined = False
        if not declined:
            continue
        row = _adapter_event_row(item.get("symbol") or item.get("ticker"), item.get("settlement_date") or settlement)
        if row:
            rows.append(row)
    return rows
