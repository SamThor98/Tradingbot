"""Vendored A03 price features for forward shadow scoring. No labels, no future bars."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

STAGE2_SMA_UPWARD_DAYS = 20
VCP_DAYS = 4
MIN_HISTORY = 252


def rolling_lin_slope(values: np.ndarray, n: int) -> np.ndarray:
    out = np.full(values.shape[0], np.nan, dtype=float)
    if n < 2 or values.shape[0] < n:
        return out
    x = np.arange(n, dtype=float)
    x_mean = (n - 1) / 2.0
    denom = float(np.sum((x - x_mean) ** 2))
    if denom <= 0:
        return out
    for i in range(n - 1, values.shape[0]):
        window = values[i - n + 1 : i + 1]
        if not np.isfinite(window).all():
            continue
        y_mean = float(window.mean())
        out[i] = float(np.sum((x - x_mean) * (window - y_mean)) / denom)
    return out


def load_spy_frame(path: str) -> pd.DataFrame:
    spy = pd.read_parquet(path)
    if not isinstance(spy.index, pd.DatetimeIndex):
        if "Date" in spy.columns:
            spy = spy.set_index("Date")
        elif "date" in spy.columns:
            spy = spy.set_index("date")
    spy.index = pd.to_datetime(spy.index).tz_localize(None).normalize()
    spy = spy.sort_index()
    spy = spy[~spy.index.duplicated(keep="last")]
    close_col = "adjusted_close" if "adjusted_close" in spy.columns else "close"
    spy["spy_close"] = pd.to_numeric(spy[close_col], errors="coerce")
    spy["spy_ret"] = spy["spy_close"].pct_change()
    spy["spy_mom_12_1"] = spy["spy_close"].shift(21) / spy["spy_close"].shift(252) - 1.0
    spy["spy_mom_6_1"] = spy["spy_close"].shift(21) / spy["spy_close"].shift(126) - 1.0
    return spy


def normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).lower() for c in out.columns]
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"]).dt.tz_localize(None).dt.normalize()
        out = out.set_index("date")
    else:
        out.index = pd.to_datetime(out.index).tz_localize(None).normalize()
    out = out.sort_index()
    out = out[~out.index.duplicated(keep="last")]
    for col in ("open", "high", "low", "close", "volume"):
        if col not in out.columns:
            raise ValueError(f"missing {col}")
        out[col] = pd.to_numeric(out[col], errors="coerce")
    ohlc_min = out[["open", "high", "low", "close"]].min(axis=1)
    valid = (
        np.isfinite(ohlc_min)
        & (ohlc_min > 0.05)
        & np.isfinite(out["volume"])
        & (out["volume"] > 0)
    )
    out = out.loc[valid].copy()
    if "adjusted_close" in out.columns:
        out["adjusted_close"] = pd.to_numeric(out["adjusted_close"], errors="coerce")
    else:
        out["adjusted_close"] = out["close"]
    hl = out["high"] / out["low"].replace(0.0, np.nan)
    oc = out["open"] / out["close"].replace(0.0, np.nan)
    range_ok = (
        np.isfinite(hl)
        & np.isfinite(oc)
        & (out["high"] >= out["low"])
        & (hl <= 5.0)
        & (oc >= 0.20)
        & (oc <= 5.0)
    )
    out = out.loc[range_ok].copy()
    adj = out["adjusted_close"].where(out["adjusted_close"] > 0, out["close"]).to_numpy(dtype=float)
    n = len(out)
    keep = np.ones(n, dtype=bool)
    if n >= 3:
        last = 0
        i = 1
        while i < n - 1:
            prev = adj[last]
            cur = adj[i]
            nxt = adj[i + 1]
            drop = False
            if not (np.isfinite(prev) and np.isfinite(cur) and prev > 0.0 and cur > 0.0):
                drop = True
            elif np.isfinite(nxt) and nxt > 0.0:
                r_in = cur / prev - 1.0
                r_out = nxt / cur - 1.0
                if abs(r_in) > 0.80 and abs(r_out) > 0.80 and np.sign(r_in) != np.sign(r_out):
                    drop = True
            if drop:
                keep[i] = False
                i += 1
                continue
            last = i
            i += 1
    out = out.loc[keep].copy()
    if not out.empty:
        adj_s = out["adjusted_close"].where(out["adjusted_close"] > 0, out["close"]).to_numpy(dtype=float)
        vol_s = out["volume"].to_numpy(dtype=float)
        keep2 = np.ones(len(out), dtype=bool)
        kept_px: list[float] = []
        kept_vol: list[float] = []
        for i in range(len(out)):
            px = adj_s[i]
            vol = vol_s[i]
            if not (np.isfinite(px) and px > 0.0):
                keep2[i] = False
                continue
            if len(kept_px) >= 5:
                med = float(np.median(kept_px[-20:]))
                vol_med = float(np.median(kept_vol[-20:])) if kept_vol else math.nan
                ratio = px / med if med > 0 else math.nan
                upside = np.isfinite(ratio) and ratio > 5.0
                crash_floor = np.isfinite(ratio) and ratio < 0.10
                low_vol_down = (
                    np.isfinite(ratio)
                    and ratio < 0.20
                    and np.isfinite(vol_med)
                    and vol_med > 0
                    and vol < 0.25 * vol_med
                )
                if upside or crash_floor or low_vol_down:
                    keep2[i] = False
                    continue
            kept_px.append(float(px))
            kept_vol.append(float(vol) if np.isfinite(vol) else 0.0)
        out = out.loc[keep2].copy()
    return out


def adjust_ohlc(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    close = out["close"].astype(float)
    adj = out["adjusted_close"].astype(float)
    factor = np.where((close > 0) & np.isfinite(close) & np.isfinite(adj) & (adj > 0), adj / close, np.nan)
    out["adj_open"] = out["open"] * factor
    out["adj_high"] = out["high"] * factor
    out["adj_low"] = out["low"] * factor
    out["adj_close"] = adj
    out["adj_factor"] = factor
    return out


def _rolling_beta(stock_ret: pd.Series, spy_ret: pd.Series, end_lag: int, window: int) -> pd.Series:
    s = stock_ret.shift(end_lag)
    m = spy_ret.shift(end_lag)
    cov = s.rolling(window, min_periods=window).cov(m)
    var = m.rolling(window, min_periods=window).var()
    return cov / var.replace(0.0, np.nan)


def compute_live_features(df: pd.DataFrame, spy: pd.DataFrame) -> pd.DataFrame:
    """A03 technical features using only bars through each row. No forward labels."""
    work = adjust_ohlc(normalize_ohlcv(df))
    work = work.join(spy[["spy_ret", "spy_mom_12_1", "spy_mom_6_1", "spy_close"]], how="left")
    close = work["adj_close"]
    high = work["adj_high"]
    low = work["adj_low"]
    raw_close = work["close"]
    volume = work["volume"]

    work["sma_50"] = close.rolling(50, min_periods=50).mean()
    work["sma_150"] = close.rolling(150, min_periods=150).mean()
    work["sma_200"] = close.rolling(200, min_periods=200).mean()
    work["avg_vol_50"] = volume.rolling(50, min_periods=50).mean()
    work["high_52w"] = high.rolling(252, min_periods=252).max()
    work["pct_52w"] = close / work["high_52w"]
    work["mom_12_1"] = close.shift(21) / close.shift(252) - 1.0
    work["mom_6_1"] = close.shift(21) / close.shift(126) - 1.0
    work["prior_high_20"] = high.shift(1).rolling(20, min_periods=20).max()
    work["prior_high_55"] = high.shift(1).rolling(55, min_periods=55).max()
    work["breakout_20d"] = close > work["prior_high_20"]
    work["breakout_55d"] = close > work["prior_high_55"]
    work["adv20"] = (raw_close * volume).rolling(20, min_periods=20).mean()

    n_slope = STAGE2_SMA_UPWARD_DAYS + 1
    sma200 = work["sma_200"].to_numpy(dtype=float)
    work["sma200_slope"] = rolling_lin_slope(sma200, n_slope)
    work["stage2_ma_slope"] = (
        (close > work["sma_50"])
        & (work["sma_50"] > work["sma_150"])
        & (work["sma_150"] > work["sma_200"])
        & (work["sma200_slope"] > 0)
    )

    rng10 = high.rolling(10, min_periods=10).max() - low.rolling(10, min_periods=10).min()
    rng50 = high.rolling(50, min_periods=50).max() - low.rolling(50, min_periods=50).min()
    work["vcp_contraction"] = (rng50 > 0) & ((rng10 / rng50) <= 0.50)
    dry = volume < work["avg_vol_50"]
    work["volume_dryup"] = dry.rolling(VCP_DAYS, min_periods=VCP_DAYS).sum() >= VCP_DAYS
    prior_avg_vol = work["avg_vol_50"].shift(1)
    work["vol_expansion_ratio"] = volume / prior_avg_vol.replace(0.0, np.nan)
    work["breakout_vol_expansion"] = work["breakout_20d"] & (work["vol_expansion_ratio"] >= 1.5)

    stock_ret = close.pct_change()
    beta_12 = _rolling_beta(stock_ret, work["spy_ret"], end_lag=21, window=231)
    beta_6 = _rolling_beta(stock_ret, work["spy_ret"], end_lag=21, window=105)
    work["resid_mom_12_1"] = work["mom_12_1"] - beta_12 * work["spy_mom_12_1"]
    work["resid_mom_6_1"] = work["mom_6_1"] - beta_6 * work["spy_mom_6_1"]
    work["above_sma200"] = close > work["sma_200"]
    work["tsmom_beats_spy"] = work["mom_12_1"] > work["spy_mom_12_1"]
    work["history_ok"] = np.arange(len(work)) >= (MIN_HISTORY - 1)
    work["raw_close"] = raw_close
    return work


def _as_naive_index(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "date" in [str(c).lower() for c in out.columns] and not isinstance(out.index, pd.DatetimeIndex):
        cols = {str(c).lower(): c for c in out.columns}
        date_col = cols.get("date")
        out[date_col] = pd.to_datetime(out[date_col]).dt.tz_localize(None)
        out = out.set_index(date_col)
    elif "Date" in out.columns and not isinstance(out.index, pd.DatetimeIndex):
        out["Date"] = pd.to_datetime(out["Date"]).dt.tz_localize(None)
        out = out.set_index("Date")
    out.index = pd.to_datetime(out.index).tz_localize(None).normalize()
    return out.sort_index()


def trim_asof(df: pd.DataFrame, asof: pd.Timestamp) -> pd.DataFrame:
    work = _as_naive_index(df)
    cutoff = pd.Timestamp(asof)
    if cutoff.tzinfo is not None:
        cutoff = cutoff.tz_convert("UTC").tz_localize(None)
    cutoff = cutoff.normalize()
    return work.loc[work.index <= cutoff].copy()


def last_feature_row(df: pd.DataFrame, spy: pd.DataFrame, asof: pd.Timestamp) -> dict[str, Any] | None:
    # Trim before normalize/clean: the spike filter looks at the next bar.
    stock = trim_asof(df, asof)
    spy_cut = trim_asof(spy, asof)
    if "spy_close" not in spy_cut.columns:
        close_col = "adjusted_close" if "adjusted_close" in spy_cut.columns else "close"
        spy_cut = spy_cut.copy()
        spy_cut["spy_close"] = pd.to_numeric(spy_cut[close_col], errors="coerce")
        spy_cut["spy_ret"] = spy_cut["spy_close"].pct_change()
        spy_cut["spy_mom_12_1"] = spy_cut["spy_close"].shift(21) / spy_cut["spy_close"].shift(252) - 1.0
        spy_cut["spy_mom_6_1"] = spy_cut["spy_close"].shift(21) / spy_cut["spy_close"].shift(126) - 1.0
    feat = compute_live_features(stock, spy_cut)
    feat = feat.loc[feat.index <= pd.Timestamp(asof).normalize()]
    if feat.empty:
        return None
    row = feat.iloc[-1]
    if pd.Timestamp(feat.index[-1]).normalize() != pd.Timestamp(asof).normalize():
        return None
    return {
        "signal_date": pd.Timestamp(feat.index[-1]).normalize(),
        "raw_close": float(row["raw_close"]) if np.isfinite(row["raw_close"]) else None,
        "close": float(row["close"]) if np.isfinite(row["close"]) else None,
        "adj_close": float(row["adj_close"]) if np.isfinite(row["adj_close"]) else None,
        "adv20": float(row["adv20"]) if np.isfinite(row["adv20"]) else None,
        "pct_52w": float(row["pct_52w"]) if np.isfinite(row["pct_52w"]) else None,
        "mom_12_1": float(row["mom_12_1"]) if np.isfinite(row["mom_12_1"]) else None,
        "mom_6_1": float(row["mom_6_1"]) if np.isfinite(row["mom_6_1"]) else None,
        "resid_mom_12_1": float(row["resid_mom_12_1"]) if np.isfinite(row["resid_mom_12_1"]) else None,
        "resid_mom_6_1": float(row["resid_mom_6_1"]) if np.isfinite(row["resid_mom_6_1"]) else None,
        "stage2_ma_slope": bool(row["stage2_ma_slope"]) if pd.notna(row["stage2_ma_slope"]) else False,
        "vcp_contraction": bool(row["vcp_contraction"]) if pd.notna(row["vcp_contraction"]) else False,
        "breakout_vol_expansion": bool(row["breakout_vol_expansion"]) if pd.notna(row["breakout_vol_expansion"]) else False,
        "breakout_20d": float(bool(row["breakout_20d"])),
        "breakout_55d": float(bool(row["breakout_55d"])),
        "volume_dryup": float(bool(row["volume_dryup"])) if pd.notna(row["volume_dryup"]) else 0.0,
        "above_sma200": float(bool(row["above_sma200"])) if pd.notna(row["above_sma200"]) else 0.0,
        "tsmom_beats_spy": float(bool(row["tsmom_beats_spy"])) if pd.notna(row["tsmom_beats_spy"]) else 0.0,
        "history_ok": bool(row["history_ok"]),
        "sma_150": float(row["sma_150"]) if np.isfinite(row["sma_150"]) else None,
        "sma_200": float(row["sma_200"]) if np.isfinite(row["sma_200"]) else None,
        "sma200_lag20": float(feat["sma_200"].shift(20).iloc[-1]) if len(feat) > 20 and np.isfinite(feat["sma_200"].shift(20).iloc[-1]) else None,
        "n200": int(feat["sma_200"].notna().sum()) if "sma_200" in feat.columns else 0,
        "prior_breakout_20d": bool(feat["breakout_20d"].iloc[-2]) if len(feat) >= 2 else False,
        "rs_126d": float(row["adj_close"] / feat["adj_close"].shift(126).iloc[-1] - 1.0)
        if len(feat) > 126 and np.isfinite(feat["adj_close"].shift(126).iloc[-1]) and feat["adj_close"].shift(126).iloc[-1] != 0
        else None,
    }
