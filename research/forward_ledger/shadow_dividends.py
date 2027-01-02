"""Cash-dividend total returns for forward shadow outcomes. Observation only."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from shadow_common import SHADOW_DATA, load_raw_bars, px_on

ET = ZoneInfo("America/New_York")
CACHE_DIR = SHADOW_DATA / "dividend_cache"
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
USER_AGENT = "Mozilla/5.0"
CLOSE_MATCH_TOL = 0.02
SPLIT_JUMP_TOL = 0.15

Fetcher = Callable[[str, date, date], dict[str, Any]]


class DividendDataError(RuntimeError):
    """Dividend or split events could not be loaded or reconciled."""


def cache_path(ticker: str, cache_dir: Path | None = None) -> Path:
    folder = cache_dir or CACHE_DIR
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{ticker.upper()}.json"


def _yahoo_date(ts: float) -> date:
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).astimezone(ET).date()


def fetch_yahoo_chart(ticker: str, start: date, end: date, opener: Any = None) -> dict[str, Any]:
    """Read-only Yahoo chart events. Tests inject opener to avoid the network."""
    period1 = int(datetime(start.year, start.month, start.day, tzinfo=timezone.utc).timestamp())
    period2 = int(
        datetime(end.year, end.month, end.day, tzinfo=timezone.utc).timestamp() + 86400
    )
    query = urllib.parse.urlencode(
        {
            "period1": period1,
            "period2": period2,
            "interval": "1d",
            "events": "div,splits",
            "includeAdjustedClose": "true",
        }
    )
    url = YAHOO_CHART.format(ticker=urllib.parse.quote(ticker)) + "?" + query
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        handle = opener(req, timeout=20) if opener is not None else urllib.request.urlopen(req, timeout=20)
        with handle as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        raise DividendDataError(f"yahoo_fetch_failed:{ticker}:{type(exc).__name__}") from exc
    chart = payload.get("chart") if isinstance(payload, dict) else None
    if not isinstance(chart, dict):
        raise DividendDataError(f"yahoo_bad_payload:{ticker}")
    err = chart.get("error")
    if err:
        desc = ""
        if isinstance(err, dict):
            desc = str(err.get("description") or err.get("code") or err)
        raise DividendDataError(f"yahoo_chart_error:{ticker}:{desc}")
    results = chart.get("result") or []
    if not results:
        raise DividendDataError(f"yahoo_empty_result:{ticker}")
    result = results[0]
    events = result.get("events") or {}
    dividends = []
    for item in (events.get("dividends") or {}).values():
        if not isinstance(item, dict) or item.get("amount") is None or item.get("date") is None:
            continue
        dividends.append({"ex_date": _yahoo_date(item["date"]).isoformat(), "amount": float(item["amount"])})
    splits = []
    for item in (events.get("splits") or {}).values():
        if not isinstance(item, dict) or item.get("date") is None:
            continue
        num = float(item.get("numerator") or 0.0)
        den = float(item.get("denominator") or 0.0)
        if num <= 0 or den <= 0:
            continue
        splits.append(
            {
                "date": _yahoo_date(item["date"]).isoformat(),
                "numerator": num,
                "denominator": den,
            }
        )
    closes = []
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    close_vals = quote.get("close") or []
    for ts, close in zip(timestamps, close_vals):
        if close is None or not np.isfinite(close) or float(close) <= 0:
            continue
        closes.append({"date": _yahoo_date(ts).isoformat(), "close": float(close)})
    meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
    return {
        "ticker": ticker.upper(),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "dividends": dividends,
        "splits": splits,
        "closes": closes,
        "meta": {
            "symbol": meta.get("symbol"),
            "instrumentType": meta.get("instrumentType"),
            "exchangeName": meta.get("exchangeName"),
        },
        "fetched_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "source": "yahoo_chart_v8",
    }


def _covers(cached: dict[str, Any], start: date, end: date) -> bool:
    try:
        c_start = date.fromisoformat(str(cached["start"]))
        c_end = date.fromisoformat(str(cached["end"]))
    except (KeyError, ValueError):
        return False
    return c_start <= start and c_end >= end


def load_events(
    ticker: str,
    start: date,
    end: date,
    cache_dir: Path | None = None,
    fetcher: Fetcher | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    path = cache_path(ticker, cache_dir)
    if use_cache and path.exists():
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            cached = None
        if isinstance(cached, dict) and _covers(cached, start, end):
            return cached
    fetch = fetcher or fetch_yahoo_chart
    payload = fetch(ticker, start, end)
    if use_cache:
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def split_factor_after(splits: list[dict[str, Any]], ex_date: date, asof: date) -> float:
    """Shares outstanding multiplier after ex_date through asof. 2-for-1 => 2."""
    factor = 1.0
    for item in splits:
        split_day = date.fromisoformat(str(item["date"]))
        if ex_date < split_day <= asof:
            factor *= float(item["numerator"]) / float(item["denominator"])
    return factor if factor > 0 else 1.0


def entitled_dividends(
    events: dict[str, Any],
    entry_session: date,
    exit_session: date,
    asof: date | None = None,
) -> list[dict[str, Any]]:
    """Dividends with entry_session < ex_date <= exit_session, split-adjusted to asof.

    Buyer at the open on an ex-date does not receive that dividend.
    Seller at the open on an ex-date does receive it.
    """
    asof = asof or exit_session
    out = []
    for item in events.get("dividends") or []:
        ex_date = date.fromisoformat(str(item["ex_date"]))
        if not (entry_session < ex_date <= exit_session):
            continue
        raw = float(item["amount"])
        # Yahoo chart dividend amounts are already adjusted for all subsequent splits.
        out.append(
            {
                "ex_date": ex_date.isoformat(),
                "amount_as_paid": raw,
                "amount_split_adjusted": raw,
            }
        )
    return out


def dividend_sum(entitled: list[dict[str, Any]]) -> float:
    return float(sum(float(x["amount_split_adjusted"]) for x in entitled))


def check_split_compatibility(
    local: pd.DataFrame,
    events: dict[str, Any],
    start: date,
    end: date,
) -> dict[str, Any]:
    """Fail closed if Yahoo and compact closes disagree or a split is not in the local series."""
    yahoo = {
        date.fromisoformat(str(row["date"])): float(row["close"])
        for row in events.get("closes") or []
        if start <= date.fromisoformat(str(row["date"])) <= end
    }
    compared = 0
    mismatches = 0
    for session, y_close in yahoo.items():
        loc = px_on(local, session, "close")
        if loc is None:
            continue
        compared += 1
        if abs(loc / y_close - 1.0) > CLOSE_MATCH_TOL:
            mismatches += 1
    if compared >= 3 and mismatches / compared > 0.25:
        raise DividendDataError("split_or_close_mismatch_vs_yahoo")
    for item in events.get("splits") or []:
        split_day = date.fromisoformat(str(item["date"]))
        if split_day < start or split_day > end:
            continue
        prev = None
        cursor = split_day - timedelta(days=1)
        for _ in range(10):
            prev = px_on(local, cursor, "close")
            if prev is not None:
                break
            cursor -= timedelta(days=1)
        now_px = px_on(local, split_day, "close")
        if prev is None or now_px is None:
            continue
        ratio = now_px / prev
        # Compact bars are already split-adjusted, so a split day should not jump by the split ratio.
        split_ratio = float(item["denominator"]) / float(item["numerator"])
        if abs(ratio - split_ratio) / max(split_ratio, 1e-9) < SPLIT_JUMP_TOL and abs(ratio - 1.0) > SPLIT_JUMP_TOL:
            raise DividendDataError(f"local_series_not_split_adjusted:{split_day.isoformat()}")
    return {"compared": compared, "mismatches": mismatches}


def total_return(entry_open: float, exit_open: float, dividends: float) -> float:
    return (exit_open + dividends) / entry_open - 1.0


def net_total_return(entry_open: float, exit_open: float, dividends: float, slip: float) -> float:
    """Costs apply to the traded open prices. Cash dividends are added unslipped."""
    return (exit_open * (1.0 - slip) + dividends) / (entry_open * (1.0 + slip)) - 1.0


def load_local_split_bars(ticker: str, price_dirs: list[Path] | None = None) -> pd.DataFrame | None:
    raw = load_raw_bars(ticker, price_dirs)
    if raw is None or raw.empty:
        return None
    close = raw["close"].astype(float)
    if "adjusted_close" in raw.columns:
        adj = raw["adjusted_close"].astype(float)
    elif "adj_close" in raw.columns:
        adj = raw["adj_close"].astype(float)
    else:
        adj = close
    factor = (adj / close).replace([np.inf, -np.inf], np.nan)
    return pd.DataFrame(
        {
            "open": raw["open"].astype(float),
            "high": raw["high"].astype(float),
            "low": raw["low"].astype(float),
            "close": close,
            "adjusted_close": adj,
            "adj_open": raw["open"].astype(float) * factor,
            "volume": raw["volume"].astype(float) if "volume" in raw.columns else np.nan,
        },
        index=raw.index,
    )


CONVENTION = (
    "Total return uses split-adjusted opens from the current compact series plus cash "
    "dividends whose ex-date is after the entry session and on or before the exit session. "
    "A buyer at the open on an ex-date does not receive that dividend; a seller at the open "
    "on an ex-date does. Dividend cash is converted to the current split-adjusted share basis. "
    "Stock net return applies 15 bps per side to the opens and adds unslipped dividends. "
    "Benchmarks use the same dividend window without costs. Outcomes stay pending if dividend "
    "events cannot be fetched or reconciled."
)
