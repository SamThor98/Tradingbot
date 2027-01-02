"""Shared helpers for observation-only forward shadow leads. Never trades."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from calendar_nyse import ET, UTC, is_session
from ledger import canonical, sha256_text

HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "shadow_forward_config.json"
REAL_LEDGER = Path(r"C:\TB_data\forward_ledger\ledger.jsonl")
REAL_REGISTRY = Path(r"C:\TB_research\prometheus\registry\experiments.jsonl")
SHADOW_DATA = Path(r"C:\TB_data\forward_ledger")
PRICE_DIRS = [
    Path(r"D:\TradingBot\data\eodhd\compact\eod_extra"),
    Path(r"D:\TradingBot\data\eodhd\compact\eod"),
]
SKIP_TICKERS = {"SPY", "IWM", "RSP", "QQQ", "DIA"}
SLIPPAGE = 0.0015


class ConfigHashError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def config_payload_for_hash(cfg: dict[str, Any]) -> dict[str, Any]:
    body = dict(cfg)
    body.pop("config_sha256", None)
    return body


def compute_config_hash(cfg: dict[str, Any]) -> str:
    return sha256_text(canonical(config_payload_for_hash(cfg)))


def load_frozen_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    expected = str(cfg.get("config_sha256") or "")
    actual = compute_config_hash(cfg)
    if not expected or expected != actual:
        raise ConfigHashError(f"shadow config hash mismatch: stored={expected} computed={actual}")
    if cfg.get("places_order") is not False:
        raise ConfigHashError("shadow config must set places_order false")
    return cfg


def lead_sha256(payload: dict[str, Any]) -> str:
    body = dict(payload)
    body.pop("lead_sha256", None)
    return sha256_text(canonical(body))


def last_completed_session(now: datetime | None = None) -> date:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    local = now.astimezone(ET)
    day = local.date()
    close_et = datetime(day.year, day.month, day.day, 16, 0, tzinfo=ET)
    if is_session(day) and now.astimezone(timezone.utc) >= close_et.astimezone(timezone.utc):
        return day
    cursor = day - timedelta(days=1)
    for _ in range(20):
        if is_session(cursor):
            return cursor
        cursor -= timedelta(days=1)
    raise RuntimeError("no completed session found")


def prev_session(d: date) -> date:
    cursor = d - timedelta(days=1)
    for _ in range(20):
        if is_session(cursor):
            return cursor
        cursor -= timedelta(days=1)
    raise RuntimeError(f"no session before {d}")


def session_close_utc(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, 16, 0, tzinfo=ET).astimezone(UTC)


def price_path(ticker: str, price_dirs: list[Path] | None = None) -> Path | None:
    if not ticker:
        return None
    for folder in price_dirs or PRICE_DIRS:
        path = folder / f"{ticker}.parquet"
        if path.exists():
            return path
    return None


def load_raw_bars(ticker: str, price_dirs: list[Path] | None = None) -> pd.DataFrame | None:
    path = price_path(ticker, price_dirs)
    if path is None:
        return None
    df = pd.read_parquet(path)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
        df = df.set_index("date")
    elif "Date" in df.columns:
        df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None)
        df = df.set_index("Date")
    elif not isinstance(df.index, pd.DatetimeIndex):
        return None
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    return df


def adjusted_ohlc(df: pd.DataFrame) -> pd.DataFrame:
    close = df["close"].astype(float)
    if "adjusted_close" in df.columns:
        adj = df["adjusted_close"].astype(float)
        factor = (adj / close).replace([np.inf, -np.inf], np.nan)
    elif "adj_close" in df.columns:
        adj = df["adj_close"].astype(float)
        factor = (adj / close).replace([np.inf, -np.inf], np.nan)
    else:
        adj = close
        factor = pd.Series(1.0, index=df.index)
    out = pd.DataFrame(
        {
            "open": df["open"].astype(float) * factor,
            "high": df["high"].astype(float) * factor,
            "low": df["low"].astype(float) * factor,
            "close": adj,
            "raw_close": close,
            "volume": df["volume"].astype(float) if "volume" in df.columns else np.nan,
        },
        index=df.index,
    )
    return out


_BAR_CACHE: dict[str, pd.DataFrame | None] = {}


def split_ohlc(df: pd.DataFrame) -> pd.DataFrame:
    """Keep compact split-adjusted OHLC. Store dividend-adjusted open separately."""
    close = df["close"].astype(float)
    if "adjusted_close" in df.columns:
        adj = df["adjusted_close"].astype(float)
    elif "adj_close" in df.columns:
        adj = df["adj_close"].astype(float)
    else:
        adj = close
    factor = (adj / close).replace([np.inf, -np.inf], np.nan)
    return pd.DataFrame(
        {
            "open": df["open"].astype(float),
            "high": df["high"].astype(float),
            "low": df["low"].astype(float),
            "close": close,
            "adjusted_close": adj,
            "adj_open": df["open"].astype(float) * factor,
            "volume": df["volume"].astype(float) if "volume" in df.columns else np.nan,
        },
        index=df.index,
    )


def bars(ticker: str, price_dirs: list[Path] | None = None) -> pd.DataFrame | None:
    key = ticker + "|" + "|".join(str(p) for p in (price_dirs or PRICE_DIRS))
    if key not in _BAR_CACHE:
        raw = load_raw_bars(ticker, price_dirs)
        _BAR_CACHE[key] = None if raw is None else adjusted_ohlc(raw)
    return _BAR_CACHE[key]


_SPLIT_CACHE: dict[str, pd.DataFrame | None] = {}


def split_bars(ticker: str, price_dirs: list[Path] | None = None) -> pd.DataFrame | None:
    key = ticker + "|" + "|".join(str(p) for p in (price_dirs or PRICE_DIRS))
    if key not in _SPLIT_CACHE:
        raw = load_raw_bars(ticker, price_dirs)
        _SPLIT_CACHE[key] = None if raw is None else split_ohlc(raw)
    return _SPLIT_CACHE[key]


def last_bar_date(ticker: str, price_dirs: list[Path] | None = None) -> date | None:
    raw = load_raw_bars(ticker, price_dirs)
    if raw is None or raw.empty:
        return None
    return pd.Timestamp(raw.index.max()).date()


def clear_bar_cache() -> None:
    _BAR_CACHE.clear()
    _SPLIT_CACHE.clear()


def px_on(df: pd.DataFrame, session: date, col: str) -> float | None:
    ts = pd.Timestamp(session)
    if ts not in df.index:
        return None
    val = df.at[ts, col]
    if val is None or not np.isfinite(val) or float(val) <= 0:
        return None
    return float(val)


def net_return(entry: float, exit_px: float, slip: float = SLIPPAGE) -> float:
    return (exit_px * (1.0 - slip)) / (entry * (1.0 + slip)) - 1.0


def net_total_return(entry: float, exit_px: float, dividends: float, slip: float = SLIPPAGE) -> float:
    return (exit_px * (1.0 - slip) + dividends) / (entry * (1.0 + slip)) - 1.0


def list_price_tickers(price_dirs: list[Path] | None = None) -> list[str]:
    names: set[str] = set()
    for folder in price_dirs or PRICE_DIRS:
        if not folder.exists():
            continue
        for path in folder.glob("*.parquet"):
            name = path.stem.upper()
            if "_OLD" in name or name in SKIP_TICKERS:
                continue
            names.add(path.stem)
    return sorted(names)


def append_unique(ledger, rows: list[dict[str, Any]], payload: dict[str, Any], key_fields: tuple[str, ...]) -> dict[str, Any] | None:
    key = tuple(payload.get(k) for k in key_fields)
    for row in rows:
        if row.get("record_type") != payload.get("record_type"):
            continue
        if tuple(row.get(k) for k in key_fields) == key:
            return None
    payload = dict(payload)
    payload["places_order"] = False
    payload.setdefault("paper_portfolio", False)
    payload.setdefault("order_assumption", "none_observation_only")
    return ledger.append(payload, rows)


def row_keyset(rows: list[dict[str, Any]], record_type: str, key_fields: tuple[str, ...]) -> set[tuple[Any, ...]]:
    out: set[tuple[Any, ...]] = set()
    for row in rows:
        if row.get("record_type") == record_type:
            out.add(tuple(row.get(k) for k in key_fields))
    return out
