"""Daily bars for discretionary-call resolution.

Prefers DuckDB ``v_schwab_daily`` / ``v_benchmarks``, then the compact Schwab
parquet cache that actually holds current ETON, RSKD, SPY, IWM, and RSP bars.
Stale EODHD dumps (cut off 2026-12-18) are not used. Never invents prices.
"""

from __future__ import annotations

import logging
import math
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from core.providers.market_provider import last_completed_session

LOG = logging.getLogger(__name__)

DUCKDB_ENV = "TB_DATALAYER_DUCKDB"
DEFAULT_DUCKDB = Path(r"C:\TB_data\datalayer\tb.duckdb")
COMPACT_EXTRA = Path(r"D:\TradingBot\data\eodhd\compact\eod_extra")
COMPACT_EOD = Path(r"D:\TradingBot\data\eodhd\compact\eod")
PRICE_CACHE = Path(r"C:\TradingBot\price_cache")
BARS_DIR_ENV = "DISCRETIONARY_BARS_DIR"
BENCHMARKS = ("SPY", "IWM", "RSP")


def duckdb_path() -> Path:
    configured = (os.getenv(DUCKDB_ENV) or os.getenv("TRADINGBOT_DATALAYER_DB") or "").strip()
    return Path(configured) if configured else DEFAULT_DUCKDB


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
        parsed = pd.to_datetime(text, errors="coerce")
        if pd.isna(parsed):
            return None
        return parsed.date()


def _finite_positive(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def normalize_ohlc(frame: pd.DataFrame | None) -> pd.DataFrame | None:
    """Return date-indexed adjusted OHLC. Missing frames stay missing."""
    if frame is None or frame.empty:
        return None
    out = frame.copy()
    if not isinstance(out.index, pd.DatetimeIndex):
        date_col = None
        for name in ("session_date", "date", "Date", "datetime"):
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
    out = out[~out.index.duplicated(keep="last")].sort_index()
    out.index = pd.to_datetime(out.index).tz_localize(None).normalize()
    cols = {str(col).lower(): col for col in out.columns}
    close_col = cols.get("close")
    if close_col is None:
        return None
    close = pd.to_numeric(out[close_col], errors="coerce")
    adj_col = cols.get("adj_close") or cols.get("adjusted_close")
    if adj_col is not None:
        adj = pd.to_numeric(out[adj_col], errors="coerce")
        factor = (adj / close).replace([math.inf, -math.inf], math.nan)
    else:
        adj = close
        factor = pd.Series(1.0, index=out.index)
    open_col = cols.get("open")
    high_col = cols.get("high")
    low_col = cols.get("low")
    raw_open = pd.to_numeric(out[open_col], errors="coerce") if open_col is not None else close
    raw_high = pd.to_numeric(out[high_col], errors="coerce") if high_col is not None else close
    raw_low = pd.to_numeric(out[low_col], errors="coerce") if low_col is not None else close
    result = pd.DataFrame(
        {
            "open": raw_open * factor,
            "high": raw_high * factor,
            "low": raw_low * factor,
            "close": adj,
            "raw_close": close,
        },
        index=out.index,
    )
    result = result.dropna(subset=["open", "high", "low", "close"])
    result = result[(result["open"] > 0) & (result["high"] > 0) & (result["low"] > 0) & (result["close"] > 0)]
    if result.empty:
        return None
    return result


def _read_parquet(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    try:
        return normalize_ohlc(pd.read_parquet(path))
    except Exception as exc:
        LOG.warning("Could not read bars %s: %s", path, exc)
        return None


def _bars_from_dir(ticker: str) -> pd.DataFrame | None:
    configured = (os.getenv(BARS_DIR_ENV) or "").strip()
    folders = [Path(configured)] if configured else [COMPACT_EXTRA, COMPACT_EOD, PRICE_CACHE]
    names = (f"{ticker}.parquet", f"{ticker}.csv")
    for folder in folders:
        for name in names:
            path = folder / name
            if path.suffix.lower() == ".csv" and path.is_file():
                try:
                    frame = normalize_ohlc(pd.read_csv(path))
                except Exception as exc:
                    LOG.warning("Could not read bars %s: %s", path, exc)
                    frame = None
            else:
                frame = _read_parquet(path)
            if frame is not None:
                return frame
    return None


def _duckdb_bars(ticker: str, *, benchmark: bool) -> pd.DataFrame | None:
    path = duckdb_path()
    if not path.is_file():
        return None
    view = "v_benchmarks" if benchmark else "v_schwab_daily"
    try:
        import duckdb
    except ImportError:
        return None
    try:
        con = duckdb.connect(str(path), read_only=True)
        try:
            frame = con.execute(
                f"SELECT session_date, open, high, low, close, adj_close, volume FROM {view} WHERE ticker = ? ORDER BY session_date",
                [ticker],
            ).df()
        finally:
            con.close()
    except Exception as exc:
        LOG.warning("DuckDB bars unavailable for %s: %s", ticker, exc)
        return None
    return normalize_ohlc(frame)


def _schwab_bars(ticker: str) -> pd.DataFrame | None:
    if (os.getenv("DISCRETIONARY_DISABLE_SCHWAB") or "").strip().lower() in {"1", "true", "yes"}:
        return None
    try:
        from market_data import get_daily_history
    except Exception:
        return None
    try:
        frame = get_daily_history(ticker, days=400)
    except Exception as exc:
        LOG.warning("Schwab daily history failed for %s: %s", ticker, exc)
        return None
    return normalize_ohlc(frame)


def load_bars(ticker: str, *, benchmark: bool = False, allow_schwab: bool = True) -> pd.DataFrame | None:
    symbol = str(ticker or "").strip().upper()
    if not symbol:
        return None
    frame = _duckdb_bars(symbol, benchmark=benchmark or symbol in BENCHMARKS)
    if frame is None and (benchmark or symbol in BENCHMARKS):
        frame = _duckdb_bars(symbol, benchmark=False)
    if frame is None:
        frame = _bars_from_dir(symbol)
    if frame is None and allow_schwab:
        frame = _schwab_bars(symbol)
    return frame


def completed_bars(frame: pd.DataFrame | None, now: datetime | None = None) -> pd.DataFrame | None:
    if frame is None or frame.empty:
        return None
    stamp = now or datetime.now().astimezone()
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=datetime.now().astimezone().tzinfo)
    last = last_completed_session(stamp)
    cut = frame[frame.index.date <= last]
    if cut.empty:
        return None
    return cut


def bar_on(frame: pd.DataFrame, session: date) -> dict[str, float] | None:
    ts = pd.Timestamp(session)
    if ts not in frame.index:
        return None
    row = frame.loc[ts]
    payload = {
        "open": _finite_positive(row["open"]),
        "high": _finite_positive(row["high"]),
        "low": _finite_positive(row["low"]),
        "close": _finite_positive(row["close"]),
    }
    if any(value is None for value in payload.values()):
        return None
    return {key: float(value) for key, value in payload.items() if value is not None}


def source_coverage(tickers: tuple[str, ...] = ("ETON", "RSKD", "SPY", "IWM", "RSP")) -> dict[str, Any]:
    """Read-only coverage snapshot used by operators and tests."""
    out: dict[str, Any] = {}
    for ticker in tickers:
        frame = load_bars(ticker, benchmark=ticker in BENCHMARKS, allow_schwab=False)
        if frame is None or frame.empty:
            out[ticker] = {"ok": False, "last": None, "rows": 0}
            continue
        last = frame.index.max().date().isoformat()
        out[ticker] = {"ok": True, "last": last, "rows": int(len(frame))}
    return out
