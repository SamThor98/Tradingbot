"""Refresh wait, coverage gates, and delisting evidence for shadow leads."""

from __future__ import annotations

import subprocess
import time
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
from calendar_nyse import is_session
from shadow_common import (
    PRICE_DIRS,
    last_bar_date,
    list_price_tickers,
    load_raw_bars,
    price_path,
)

REFRESH_TASK = "TradingBot Backtest Data Refresh"
REFRESH_WAIT_SECONDS = 45 * 60
REFRESH_POLL_SECONDS = 30
COVERAGE_MIN_FRAC = 0.95
SYMBOLS_PATH = Path(r"C:\Users\Sam Thoresen\stack_export\symbols_us_all.parquet")
MAP_PATH = Path(r"C:\TB_data\xbrl_full\ticker_cik_map_full.parquet")

QueryFn = Callable[[], str]


def query_refresh_task(runner: QueryFn | None = None) -> dict[str, Any]:
    if runner is not None:
        text = runner()
    else:
        proc = subprocess.run(
            ["schtasks", "/Query", "/TN", REFRESH_TASK, "/FO", "LIST"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        text = (proc.stdout or "") + "\n" + (proc.stderr or "")
    status = ""
    for line in text.splitlines():
        if line.strip().lower().startswith("status:"):
            status = line.split(":", 1)[1].strip()
            break
    running = status.lower() == "running"
    return {"status": status or "unknown", "running": running, "raw_ok": bool(status)}


def wait_for_refresh(
    timeout_s: int = REFRESH_WAIT_SECONDS,
    poll_s: int = REFRESH_POLL_SECONDS,
    query: QueryFn | None = None,
    sleeper: Callable[[float], None] | None = None,
    clock: Callable[[], float] | None = None,
) -> dict[str, Any]:
    sleep = sleeper or time.sleep
    now = clock or time.monotonic
    started = now()
    polls = 0
    last = query_refresh_task(query)
    while last.get("running") and (now() - started) < timeout_s:
        sleep(poll_s)
        polls += 1
        last = query_refresh_task(query)
    waited = now() - started
    return {
        "waited_s": waited,
        "polls": polls,
        "running_after_wait": bool(last.get("running")),
        "status": last.get("status"),
        "timed_out": bool(last.get("running")),
    }


def prev_session_date(d: date) -> date:
    cursor = d - timedelta(days=1)
    for _ in range(20):
        if is_session(cursor):
            return cursor
        cursor -= timedelta(days=1)
    raise RuntimeError(f"no session before {d}")


def universe_coverage(
    asof: date,
    price_dirs: list[Path] | None = None,
    min_frac: float = COVERAGE_MIN_FRAC,
) -> dict[str, Any]:
    dirs = price_dirs or PRICE_DIRS
    spy_last = last_bar_date("SPY", dirs)
    spy_ok = spy_last == asof
    prev = prev_session_date(asof)
    active = 0
    missing = 0
    for ticker in list_price_tickers(dirs):
        last = last_bar_date(ticker, dirs)
        if last is None:
            continue
        if last < prev:
            continue
        active += 1
        if last < asof:
            missing += 1
    frac = 1.0 if active == 0 else (active - missing) / active
    blocked = (not spy_ok) or (active > 0 and frac < min_frac)
    reason = None
    if not spy_ok:
        reason = "spy_missing_asof_bar"
    elif active > 0 and frac < min_frac:
        reason = "partial_universe_missing_asof_bar"
    return {
        "asof": asof.isoformat(),
        "spy_last": None if spy_last is None else spy_last.isoformat(),
        "spy_ok": spy_ok,
        "recently_active": active,
        "missing_asof": missing,
        "coverage_frac": frac,
        "blocked": blocked,
        "reason": reason,
    }


def _symbols_status(ticker: str) -> str | None:
    if not SYMBOLS_PATH.exists():
        return None
    try:
        frame = pd.read_parquet(SYMBOLS_PATH, columns=["Code", "listing_status"])
    except Exception:  # noqa: BLE001
        return None
    hit = frame[frame["Code"].astype(str).str.upper() == ticker.upper()]
    if hit.empty:
        return None
    statuses = {str(x).lower() for x in hit["listing_status"].dropna().tolist()}
    if "delisted" in statuses and "active" not in statuses:
        return "delisted"
    if "active" in statuses:
        return "active"
    return next(iter(statuses), None)


def _map_alive(ticker: str) -> int | None:
    if not MAP_PATH.exists():
        return None
    try:
        frame = pd.read_parquet(MAP_PATH, columns=["ticker", "alive"])
    except Exception:  # noqa: BLE001
        return None
    hit = frame[frame["ticker"].astype(str).str.upper() == ticker.upper()]
    if hit.empty:
        return None
    return int(hit["alive"].iloc[0])


def confirmed_delisting(
    ticker: str,
    last_bar: date | None,
    asof: date,
    spy_last: date | None,
    yahoo_error: str | None = None,
    evidence_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Require explicit delisting evidence. A missing recent bar is not enough."""
    if evidence_override is not None:
        return evidence_override
    if last_bar is None or spy_last is None:
        return {"confirmed": False, "reason": "missing_bars"}
    if spy_last < asof:
        return {"confirmed": False, "reason": "benchmark_also_stale"}
    if last_bar >= asof:
        return {"confirmed": False, "reason": "still_printing"}
    reasons = []
    status = _symbols_status(ticker)
    if status == "delisted":
        reasons.append("symbols_us_all_delisted")
    alive = _map_alive(ticker)
    if alive == 0:
        reasons.append("ticker_map_alive_0")
    err = (yahoo_error or "").lower()
    if "delist" in err:
        reasons.append("yahoo_delisted")
    confirmed = bool(reasons) and last_bar < spy_last
    return {
        "confirmed": confirmed,
        "reason": ",".join(reasons) if confirmed else "no_confirmed_delisting_evidence",
        "last_bar": last_bar.isoformat(),
        "spy_last": spy_last.isoformat(),
    }


def last_local_bar(ticker: str, price_dirs: list[Path] | None = None) -> date | None:
    df = load_raw_bars(ticker, price_dirs)
    if df is None or df.empty:
        return None
    return pd.Timestamp(df.index.max()).date()


def spy_has_asof(asof: date, price_dirs: list[Path] | None = None) -> bool:
    return last_bar_date("SPY", price_dirs) == asof


def price_file_exists(ticker: str, price_dirs: list[Path] | None = None) -> bool:
    return price_path(ticker, price_dirs) is not None
