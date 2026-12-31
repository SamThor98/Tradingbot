"""Point-in-time universe features from local daily bars.

Every feature on date *t* uses only bars dated on or before *t*. Forward
returns are computed separately and labeled research-only. Missing history
stays null; values are never filled from a later bar.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

LOG = logging.getLogger(__name__)

SCHEMA_VERSION = "universe_features_v1"
SLOPE_LOOKBACK = 20
HEAVY_VOLUME_MULT = 1.5
PIVOT_LOOKBACK = 20
BASE_LOOKBACK = 50
ATR_WINDOW = 14
WEEK_52 = 252

FEATURE_COLUMNS = (
    "ticker",
    "date",
    "as_of",
    "source",
    "bar_source",
    "close",
    "volume",
    "ret_1",
    "ret_5",
    "ret_20",
    "ret_60",
    "ret_120",
    "sma_50",
    "sma_150",
    "sma_200",
    "sma_50_slope",
    "sma_150_slope",
    "sma_200_slope",
    "rs_spy_20",
    "rs_spy_60",
    "rs_spy_120",
    "rs_iwm_20",
    "rs_iwm_60",
    "rs_iwm_120",
    "up_down_vol_20",
    "up_down_vol_50",
    "heavy_up_day",
    "heavy_up_days_20",
    "heavy_up_days_50",
    "accumulation_day",
    "distribution_day",
    "accumulation_days_20",
    "distribution_days_20",
    "accumulation_days_50",
    "distribution_days_50",
    "pivot_high_20",
    "base_high_50",
    "level_absorption",
    "atr_pct",
    "gap_pct",
    "gap_abs_mean_20",
    "close_location",
    "dist_52w_high",
    "dist_52w_low",
    "stage2",
)

LABEL_COLUMNS = (
    "ticker",
    "date",
    "as_of",
    "source",
    "fwd_ret_5",
    "fwd_ret_20",
    "fwd_ret_60",
    "research_only",
    "label_note",
)

LABEL_NOTE = "Forward returns are research-only labels. They are not live features and not a trade signal."


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def input_hash(
    bar_path: Path,
    *,
    spy_hash: str | None,
    iwm_hash: str | None,
    schema_version: str = SCHEMA_VERSION,
) -> str:
    payload = "|".join(
        [
            schema_version,
            file_sha256(bar_path),
            spy_hash or "spy_missing",
            iwm_hash or "iwm_missing",
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def normalize_bars(frame: pd.DataFrame | None) -> pd.DataFrame:
    """Return OHLCV(+optional adjusted_close) indexed by naive session date."""
    empty = pd.DataFrame(columns=["open", "high", "low", "close", "volume", "adjusted_close"])
    if frame is None or frame.empty:
        return empty
    out = frame.copy()
    out.columns = [str(col).strip().lower() for col in out.columns]
    rename = {}
    if "adj close" in out.columns and "adjusted_close" not in out.columns:
        rename["adj close"] = "adjusted_close"
    if "adj_close" in out.columns and "adjusted_close" not in out.columns:
        rename["adj_close"] = "adjusted_close"
    if rename:
        out = out.rename(columns=rename)
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"], errors="coerce")
        out = out.dropna(subset=["date"]).set_index("date")
    if not isinstance(out.index, pd.DatetimeIndex):
        out.index = pd.to_datetime(out.index, errors="coerce")
    out = out[~out.index.isna()]
    out.index = pd.DatetimeIndex(out.index).tz_localize(None).normalize()
    out = out[~out.index.duplicated(keep="last")].sort_index()
    for col in ("open", "high", "low", "close", "volume"):
        if col not in out.columns:
            out[col] = pd.NA
        out[col] = pd.to_numeric(out[col], errors="coerce")
    if "adjusted_close" in out.columns:
        out["adjusted_close"] = pd.to_numeric(out["adjusted_close"], errors="coerce")
    else:
        out["adjusted_close"] = out["close"]
    out = out.dropna(subset=["close"])
    return out[["open", "high", "low", "close", "volume", "adjusted_close"]]


def read_bar_file(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".parquet":
        frame = pd.read_parquet(path)
    else:
        frame = pd.read_csv(path)
    return normalize_bars(frame)


def _price_series(bars: pd.DataFrame) -> pd.Series:
    adj = pd.to_numeric(bars["adjusted_close"], errors="coerce")
    close = pd.to_numeric(bars["close"], errors="coerce")
    return adj.where(adj.notna() & (adj > 0), close)


def _rolling_slope_pct(series: pd.Series, lookback: int = SLOPE_LOOKBACK) -> pd.Series:
    prior = series.shift(lookback)
    return (series / prior) - 1.0


def _true_range(bars: pd.DataFrame) -> pd.Series:
    high = bars["high"].astype(float)
    low = bars["low"].astype(float)
    close = bars["close"].astype(float)
    prev_close = close.shift(1)
    ranges = pd.concat(
        [(high - low).abs(), (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    )
    return ranges.max(axis=1)


def _align_benchmark_returns(price: pd.Series, bench: pd.DataFrame | None, window: int) -> pd.Series:
    out = pd.Series(np.nan, index=price.index, dtype=float)
    if bench is None or bench.empty:
        return out
    bench_px = _price_series(bench).reindex(price.index)
    stock_ret = price / price.shift(window) - 1.0
    bench_ret = bench_px / bench_px.shift(window) - 1.0
    return stock_ret - bench_ret


def _stage2_flags(bars: pd.DataFrame) -> np.ndarray:
    try:
        from stage_analysis import stage2_mask

        frame = bars[["open", "high", "low", "close", "volume"]].copy()
        mask = stage2_mask(frame)
        if len(mask) != len(bars):
            return np.zeros(len(bars), dtype=bool)
        return np.asarray(mask, dtype=bool)
    except Exception as exc:
        LOG.warning("Stage 2 mask failed: %s", exc)
        return np.zeros(len(bars), dtype=bool)


def compute_ticker_features(
    ticker: str,
    bars: pd.DataFrame,
    *,
    spy_bars: pd.DataFrame | None = None,
    iwm_bars: pd.DataFrame | None = None,
    bar_source: str = "local_daily_bars",
    as_of: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute PIT features and research-only forward-return labels for one ticker."""
    symbol = str(ticker).strip().upper()
    clean = normalize_bars(bars)
    if clean.empty:
        empty_features = pd.DataFrame(columns=list(FEATURE_COLUMNS))
        empty_labels = pd.DataFrame(columns=list(LABEL_COLUMNS))
        return empty_features, empty_labels

    if as_of:
        cutoff = pd.Timestamp(as_of).normalize()
        clean = clean[clean.index <= cutoff]
        if spy_bars is not None and not spy_bars.empty:
            spy_bars = normalize_bars(spy_bars)
            spy_bars = spy_bars[spy_bars.index <= cutoff]
        if iwm_bars is not None and not iwm_bars.empty:
            iwm_bars = normalize_bars(iwm_bars)
            iwm_bars = iwm_bars[iwm_bars.index <= cutoff]
    if clean.empty:
        empty_features = pd.DataFrame(columns=list(FEATURE_COLUMNS))
        empty_labels = pd.DataFrame(columns=list(LABEL_COLUMNS))
        return empty_features, empty_labels

    close = clean["close"].astype(float)
    high = clean["high"].astype(float)
    low = clean["low"].astype(float)
    open_ = clean["open"].astype(float)
    volume = clean["volume"].astype(float)
    price = _price_series(clean)
    prev_close = close.shift(1)
    prev_volume = volume.shift(1)
    session_as_of = clean.index.max().date().isoformat()

    ret_1 = price / price.shift(1) - 1.0
    sma_50 = close.rolling(50, min_periods=50).mean()
    sma_150 = close.rolling(150, min_periods=150).mean()
    sma_200 = close.rolling(200, min_periods=200).mean()
    avg_vol_50 = volume.rolling(50, min_periods=50).mean()

    up = close > prev_close
    down = close < prev_close
    up_vol = volume.where(up, 0.0)
    down_vol = volume.where(down, 0.0)
    up_down_20 = up_vol.rolling(20, min_periods=20).sum() / down_vol.rolling(20, min_periods=20).sum().replace(
        0.0, np.nan
    )
    up_down_50 = up_vol.rolling(50, min_periods=50).sum() / down_vol.rolling(50, min_periods=50).sum().replace(
        0.0, np.nan
    )

    heavy_up = up & avg_vol_50.notna() & (volume >= HEAVY_VOLUME_MULT * avg_vol_50)
    accum = up & prev_volume.notna() & (volume > prev_volume)
    distrib = down & prev_volume.notna() & (volume > prev_volume)

    pivot_high_20 = high.shift(1).rolling(PIVOT_LOOKBACK, min_periods=PIVOT_LOOKBACK).max()
    base_high_50 = high.rolling(BASE_LOOKBACK, min_periods=BASE_LOOKBACK).max()
    level_absorption = (
        pivot_high_20.notna()
        & avg_vol_50.notna()
        & (close > pivot_high_20)
        & (volume >= HEAVY_VOLUME_MULT * avg_vol_50)
    )

    atr = _true_range(clean).rolling(ATR_WINDOW, min_periods=ATR_WINDOW).mean()
    atr_pct = (atr / close.replace(0.0, np.nan)) * 100.0
    gap_pct = open_ / prev_close.replace(0.0, np.nan) - 1.0
    span = high - low
    close_location = pd.Series(np.where(span > 0, (close - low) / span, np.nan), index=clean.index)
    high_52w = high.rolling(WEEK_52, min_periods=WEEK_52).max()
    low_52w = low.rolling(WEEK_52, min_periods=WEEK_52).min()

    features = pd.DataFrame(
        {
            "ticker": symbol,
            "date": clean.index.strftime("%Y-%m-%d"),
            "as_of": session_as_of,
            "source": SCHEMA_VERSION,
            "bar_source": bar_source,
            "close": close.to_numpy(),
            "volume": volume.to_numpy(),
            "ret_1": ret_1.to_numpy(),
            "ret_5": (price / price.shift(5) - 1.0).to_numpy(),
            "ret_20": (price / price.shift(20) - 1.0).to_numpy(),
            "ret_60": (price / price.shift(60) - 1.0).to_numpy(),
            "ret_120": (price / price.shift(120) - 1.0).to_numpy(),
            "sma_50": sma_50.to_numpy(),
            "sma_150": sma_150.to_numpy(),
            "sma_200": sma_200.to_numpy(),
            "sma_50_slope": _rolling_slope_pct(sma_50).to_numpy(),
            "sma_150_slope": _rolling_slope_pct(sma_150).to_numpy(),
            "sma_200_slope": _rolling_slope_pct(sma_200).to_numpy(),
            "rs_spy_20": _align_benchmark_returns(price, spy_bars, 20).to_numpy(),
            "rs_spy_60": _align_benchmark_returns(price, spy_bars, 60).to_numpy(),
            "rs_spy_120": _align_benchmark_returns(price, spy_bars, 120).to_numpy(),
            "rs_iwm_20": _align_benchmark_returns(price, iwm_bars, 20).to_numpy(),
            "rs_iwm_60": _align_benchmark_returns(price, iwm_bars, 60).to_numpy(),
            "rs_iwm_120": _align_benchmark_returns(price, iwm_bars, 120).to_numpy(),
            "up_down_vol_20": up_down_20.to_numpy(),
            "up_down_vol_50": up_down_50.to_numpy(),
            "heavy_up_day": heavy_up.fillna(False).astype(bool).to_numpy(),
            "heavy_up_days_20": heavy_up.astype(float).rolling(20, min_periods=20).sum().to_numpy(),
            "heavy_up_days_50": heavy_up.astype(float).rolling(50, min_periods=50).sum().to_numpy(),
            "accumulation_day": accum.fillna(False).astype(bool).to_numpy(),
            "distribution_day": distrib.fillna(False).astype(bool).to_numpy(),
            "accumulation_days_20": accum.astype(float).rolling(20, min_periods=20).sum().to_numpy(),
            "distribution_days_20": distrib.astype(float).rolling(20, min_periods=20).sum().to_numpy(),
            "accumulation_days_50": accum.astype(float).rolling(50, min_periods=50).sum().to_numpy(),
            "distribution_days_50": distrib.astype(float).rolling(50, min_periods=50).sum().to_numpy(),
            "pivot_high_20": pivot_high_20.to_numpy(),
            "base_high_50": base_high_50.to_numpy(),
            "level_absorption": level_absorption.fillna(False).astype(bool).to_numpy(),
            "atr_pct": atr_pct.to_numpy(),
            "gap_pct": gap_pct.to_numpy(),
            "gap_abs_mean_20": gap_pct.abs().rolling(20, min_periods=20).mean().to_numpy(),
            "close_location": close_location.to_numpy(),
            "dist_52w_high": (close / high_52w - 1.0).to_numpy(),
            "dist_52w_low": (close / low_52w - 1.0).to_numpy(),
            "stage2": _stage2_flags(clean),
        }
    )

    labels = pd.DataFrame(
        {
            "ticker": symbol,
            "date": clean.index.strftime("%Y-%m-%d"),
            "as_of": session_as_of,
            "source": SCHEMA_VERSION,
            "fwd_ret_5": (price.shift(-5) / price - 1.0).to_numpy(),
            "fwd_ret_20": (price.shift(-20) / price - 1.0).to_numpy(),
            "fwd_ret_60": (price.shift(-60) / price - 1.0).to_numpy(),
            "research_only": True,
            "label_note": LABEL_NOTE,
        }
    )
    return features, labels


def feature_partition_path(store_dir: Path, ticker: str) -> Path:
    return Path(store_dir) / "features" / f"ticker={ticker.upper()}" / "part.parquet"


def label_partition_path(store_dir: Path, ticker: str) -> Path:
    return Path(store_dir) / "labels" / f"ticker={ticker.upper()}" / "part.parquet"


def write_ticker_partitions(
    store_dir: Path,
    ticker: str,
    features: pd.DataFrame,
    labels: pd.DataFrame,
) -> None:
    feat_path = feature_partition_path(store_dir, ticker)
    lab_path = label_partition_path(store_dir, ticker)
    feat_path.parent.mkdir(parents=True, exist_ok=True)
    lab_path.parent.mkdir(parents=True, exist_ok=True)
    features.to_parquet(feat_path, index=False)
    labels.to_parquet(lab_path, index=False)


_WORKER_SPY: pd.DataFrame | None = None
_WORKER_IWM: pd.DataFrame | None = None
_WORKER_BAR_SOURCE = "local_daily_bars"


def set_below_normal_priority() -> None:
    try:
        import psutil

        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        return
    except Exception:
        pass
    if os_name_is_windows():
        try:
            import ctypes

            ctypes.windll.kernel32.SetPriorityClass(  # type: ignore[attr-defined]
                ctypes.windll.kernel32.GetCurrentProcess(),  # type: ignore[attr-defined]
                0x00004000,
            )
        except Exception as exc:
            LOG.warning("Could not set BelowNormal priority: %s", exc)


def os_name_is_windows() -> bool:
    import sys

    return sys.platform == "win32"


def worker_init(spy_path: str | None, iwm_path: str | None, bar_source: str) -> None:
    global _WORKER_SPY, _WORKER_IWM, _WORKER_BAR_SOURCE
    set_below_normal_priority()
    _WORKER_BAR_SOURCE = bar_source
    _WORKER_SPY = read_bar_file(Path(spy_path)) if spy_path else None
    _WORKER_IWM = read_bar_file(Path(iwm_path)) if iwm_path else None


def worker_compute(payload: dict[str, str]) -> dict[str, Any]:
    ticker = payload["ticker"]
    bar_path = Path(payload["bar_path"])
    store_dir = Path(payload["store_dir"])
    digest = payload["input_hash"]
    try:
        bars = read_bar_file(bar_path)
        features, labels = compute_ticker_features(
            ticker,
            bars,
            spy_bars=_WORKER_SPY,
            iwm_bars=_WORKER_IWM,
            bar_source=_WORKER_BAR_SOURCE,
        )
        if features.empty:
            return {"ticker": ticker, "status": "empty", "rows": 0, "input_hash": digest, "as_of": None}
        write_ticker_partitions(store_dir, ticker, features, labels)
        as_of = str(features["as_of"].iloc[-1])
        return {
            "ticker": ticker,
            "status": "ok",
            "rows": int(len(features)),
            "input_hash": digest,
            "as_of": as_of,
        }
    except Exception as exc:
        return {
            "ticker": ticker,
            "status": "error",
            "rows": 0,
            "input_hash": digest,
            "as_of": None,
            "error": f"{type(exc).__name__}: {exc}",
        }


def latest_row_payload(features: pd.DataFrame) -> dict[str, Any] | None:
    if features is None or features.empty:
        return None
    row = features.iloc[-1]
    payload: dict[str, Any] = {}
    for key, value in row.items():
        if pd.isna(value):
            payload[str(key)] = None
        elif isinstance(value, (np.bool_, bool)):
            payload[str(key)] = bool(value)
        elif isinstance(value, (np.integer,)):
            payload[str(key)] = int(value)
        elif isinstance(value, (np.floating, float)):
            payload[str(key)] = float(value)
        else:
            payload[str(key)] = value if not hasattr(value, "item") else value.item()
    return payload
