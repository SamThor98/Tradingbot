"""Normalize local cached daily bars. Never fetches or invents prices."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from core.trading_os.bars import load_cached, load_compact


def _as_date(value: Any) -> date | None:
    if value is None or (isinstance(value, float) and value != value):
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
        try:
            parsed = pd.to_datetime(text, utc=False, errors="coerce")
        except Exception:
            return None
        if pd.isna(parsed):
            return None
        return parsed.date()


def normalize_daily(frame: pd.DataFrame | None) -> pd.DataFrame | None:
    """Return a date-indexed frame with a ``close`` column, or None."""
    if frame is None or frame.empty:
        return None
    out = frame.copy()
    if not isinstance(out.index, pd.DatetimeIndex):
        date_col = None
        for name in ("date", "Date", "datetime", "Datetime", "timestamp"):
            if name in out.columns:
                date_col = name
                break
        if date_col is None:
            try:
                out.index = pd.to_datetime(out.index, errors="coerce")
            except Exception:
                return None
        else:
            out[date_col] = pd.to_datetime(out[date_col], errors="coerce")
            out = out.dropna(subset=[date_col]).set_index(date_col)
    close_col = None
    for name in ("close", "Close", "adj_close", "Adj Close", "adjclose"):
        if name in out.columns:
            close_col = name
            break
    if close_col is None:
        return None
    out = out.rename(columns={close_col: "close"})
    out["close"] = pd.to_numeric(out["close"], errors="coerce")
    out = out.dropna(subset=["close"])
    if out.empty:
        return None
    out = out.sort_index()
    out.index = pd.to_datetime(out.index).tz_localize(None)
    return out


def load_local_bars(ticker: str, skill_dir: Path | None = None) -> pd.DataFrame | None:
    """Read cached daily bars only. Missing cache returns None."""
    return normalize_daily(load_cached(ticker, skill_dir))


def freshest_bar_stamp(ticker: str, skill_dir: Path | None = None) -> tuple[date | None, str | None]:
    """Latest local bar date across price_cache and compact stores.

    Journal scoring still reads ``price_cache`` only. Freshness uses the newer
    of the two stores so a compact nightly refresh is visible even before sync.
    """
    best_stamp: date | None = None
    best_source: str | None = None
    for source, loader in (("price_cache", load_cached), ("eodhd_compact", load_compact)):
        stamp = last_bar_date(loader(ticker, skill_dir))
        if stamp is None:
            continue
        if best_stamp is None or stamp > best_stamp:
            best_stamp = stamp
            best_source = source
    return best_stamp, best_source


def last_bar_date(frame: pd.DataFrame | None) -> date | None:
    daily = normalize_daily(frame) if frame is not None else None
    if daily is None or daily.empty:
        return None
    stamp = daily.index[-1]
    return _as_date(stamp)


def close_on_or_after(frame: pd.DataFrame, day: date) -> tuple[date, float] | None:
    daily = normalize_daily(frame)
    if daily is None:
        return None
    target = pd.Timestamp(day)
    later = daily.loc[daily.index >= target]
    if later.empty:
        return None
    stamp = later.index[0]
    price = float(later.iloc[0]["close"])
    if price <= 0:
        return None
    return _as_date(stamp) or day, price


def session_close_after(frame: pd.DataFrame, day: date, sessions: int) -> float | None:
    """Close ``sessions`` trading days after ``day``. None if the bar is not in yet."""
    daily = normalize_daily(frame)
    if daily is None or sessions <= 0:
        return None
    target = pd.Timestamp(day)
    later = daily.loc[daily.index > target]
    if len(later) < sessions:
        return None
    price = float(later.iloc[sessions - 1]["close"])
    if price <= 0:
        return None
    return price
