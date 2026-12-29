"""Read completed daily bars from disk. Network fetch stays off by default."""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import pandas as pd

LOG = logging.getLogger(__name__)


def _normalize(frame: pd.DataFrame) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    out = frame.copy()
    out.columns = [str(c).strip().lower() for c in out.columns]
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"])
        out = out.set_index("date")
    if not isinstance(out.index, pd.DatetimeIndex):
        out.index = pd.to_datetime(out.index)
    out = out.sort_index()
    for col in ("open", "high", "low", "close", "volume"):
        if col not in out.columns:
            out[col] = pd.NA
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out[["open", "high", "low", "close", "volume"]].dropna(subset=["close"])


def load_fixture_bars(ticker: str, fixture_dir: Path | None) -> pd.DataFrame | None:
    if fixture_dir is None:
        return None
    path = Path(fixture_dir) / ticker.upper() / "bars.csv"
    if not path.is_file():
        return None
    return _normalize(pd.read_csv(path))


def load_daily_bars(
    ticker: str,
    *,
    skill_dir: Path | None = None,
    as_of: str | date | None = None,
    fixture_dir: Path | None = None,
    allow_fetch: bool | None = None,
) -> pd.DataFrame:
    symbol = ticker.upper().strip()
    frame = load_fixture_bars(symbol, fixture_dir)
    if frame is None:
        try:
            from core.conviction_paper import _cached_daily_bars

            cached = _cached_daily_bars(Path(skill_dir) if skill_dir else Path(__file__).resolve().parents[2], symbol)
            if cached is not None:
                frame = _normalize(cached)
        except Exception as exc:
            LOG.warning("Price cache read failed for %s: %s", symbol, exc)
            frame = None
    if (frame is None or frame.empty) and allow_fetch:
        try:
            from market_data import get_daily_history_with_meta

            hist, _meta = get_daily_history_with_meta(symbol, days=800, skill_dir=skill_dir)
            frame = _normalize(hist)
        except Exception as exc:
            LOG.warning("Optional price fetch failed for %s: %s", symbol, exc)
            frame = pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    if frame is None:
        frame = pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    if as_of is not None:
        cutoff = pd.Timestamp(as_of)
        frame = frame[frame.index <= cutoff]
    return frame


def last_completed_close(bars: pd.DataFrame) -> tuple[float | None, str | None]:
    if bars is None or bars.empty:
        return None, None
    last = bars.iloc[-1]
    stamp = bars.index[-1]
    day = stamp.date().isoformat() if hasattr(stamp, "date") else str(stamp)[:10]
    return float(last["close"]), day


def adv50_usd(bars: pd.DataFrame) -> float | None:
    if bars is None or len(bars) < 50:
        return None
    window = bars.iloc[-50:]
    values = window["close"] * window["volume"]
    if values.isna().all():
        return None
    return float(values.mean())


def completed_sessions(bars: pd.DataFrame, as_of: str | None = None) -> pd.DataFrame:
    if bars is None or bars.empty:
        return bars
    if as_of:
        return bars[bars.index <= pd.Timestamp(as_of)]
    return bars
