"""Point-in-time trailing quality ranks for HOLD_QUAL_60D_PIT. Research only."""

from __future__ import annotations

from itertools import pairwise
from typing import Any

import numpy as np
import pandas as pd

QUALITY_COLS = [
    "f_gross_profitability",
    "f_operating_profitability",
    "f_cash_flow_quality",
    "f_accruals",
    "f_share_dilution",
]
WINDOW_SESSIONS = 252
QUALITY_MIN = 0.60


def average_rank_percentile(reference: np.ndarray, value: float) -> float:
    """Pandas average-rank percentile. Current event must already be in reference."""
    vals = np.asarray(reference, dtype=float)
    vals = vals[np.isfinite(vals)]
    n = int(vals.size)
    if n == 0 or not np.isfinite(value):
        return float("nan")
    n_less = int(np.sum(vals < value))
    n_eq = int(np.sum(vals == value))
    return float((n_less + (n_eq + 1) / 2.0) / n)


def _session_index(session_dates: pd.DatetimeIndex | list[Any]) -> dict[pd.Timestamp, int]:
    sessions = pd.DatetimeIndex(pd.to_datetime(session_dates)).tz_localize(None).normalize().unique().sort_values()
    return {pd.Timestamp(d): i for i, d in enumerate(sessions)}


def pit_quality_ranks(
    events: pd.DataFrame,
    session_dates: pd.DatetimeIndex | list[Any],
    quality_cols: list[str] | None = None,
    window_sessions: int = WINDOW_SESSIONS,
    stage2_only: bool = True,
) -> pd.DataFrame:
    """Rank each component against Stage 2 breakouts in the trailing window.

    The window ends on and includes the breakout date. Warmup uses every available
    event on or after the first session in ``session_dates``. Current events are
    included in their own reference set. Future events after a row's signal date
    cannot change that row's rank.
    """
    cols = list(quality_cols or QUALITY_COLS)
    work = events.copy()
    work["signal_date"] = pd.to_datetime(work["signal_date"]).dt.tz_localize(None).dt.normalize()
    if stage2_only and "stage2" in work.columns:
        ref = work[work["stage2"] == 1].copy()
    else:
        ref = work.copy()
    sess_ix = _session_index(session_dates)
    if not sess_ix:
        raise ValueError("session_dates is empty")
    ref = ref[ref["signal_date"].isin(sess_ix)].copy()
    ref["_sess"] = ref["signal_date"].map(sess_ix)
    ref = ref.sort_values(["_sess", "ticker"] if "ticker" in ref.columns else ["_sess"]).reset_index(drop=True)

    pct_cols = [f"pct_{c}" for c in cols]
    for col in pct_cols:
        ref[col] = np.nan

    if not ref.empty:
        idx = ref["_sess"].to_numpy(dtype=int)
        lo_all = np.searchsorted(idx, np.maximum(0, idx - window_sessions + 1), side="left")
        boundaries = np.flatnonzero(np.r_[True, idx[1:] != idx[:-1], True])
        for col, pct_col in zip(cols, pct_cols):
            values = ref[col].to_numpy(dtype=float)
            result = np.full(len(ref), np.nan)
            for left_day, right_day in pairwise(boundaries):
                window = values[lo_all[left_day]:right_day]
                window = np.sort(window[np.isfinite(window)])
                if not len(window):
                    continue
                day_values = values[left_day:right_day]
                mask = np.isfinite(day_values)
                x = day_values[mask]
                lower = np.searchsorted(window, x, side="left")
                upper = np.searchsorted(window, x, side="right")
                result[left_day + np.flatnonzero(mask)] = (lower + (upper - lower + 1) / 2.0) / len(window)
            ref[pct_col] = result
    ref["fund_quality_pct_pit"] = ref[pct_cols].mean(axis=1, skipna=True)
    keep = ["fund_quality_pct_pit", *pct_cols]
    join_cols: list[str]
    if "ev_id" in ref.columns and "ev_id" in work.columns:
        keep.insert(0, "ev_id")
        join_cols = ["ev_id"]
    elif "ticker" in ref.columns and "ticker" in work.columns:
        keep = ["ticker", "signal_date", *keep]
        join_cols = ["ticker", "signal_date"]
    else:
        keep = ["signal_date", *keep]
        join_cols = ["signal_date"]
    ranked = ref[keep].copy()
    out = work.merge(ranked, on=join_cols, how="left")
    return out


def monthly_quality_ranks(events: pd.DataFrame, quality_cols: list[str] | None = None) -> pd.DataFrame:
    """Original combined-lab monthly ranks. Uses every event in the calendar month."""
    cols = list(quality_cols or QUALITY_COLS)
    work = events.copy()
    work["signal_date"] = pd.to_datetime(work["signal_date"])
    work["ym"] = work["signal_date"].dt.to_period("M")
    for col in cols:
        work[f"pct_{col}"] = work.groupby("ym")[col].rank(pct=True)
    work["fund_quality_pct"] = work[[f"pct_{c}" for c in cols]].mean(axis=1)
    return work
