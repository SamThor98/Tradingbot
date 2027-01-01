"""Resolve discretionary-call outcomes from completed daily bars.

R definition
------------
1R is the stop-tier distance from the fill: 25% of entry for tier 1, 12% for
tiers 2-4. Round-trip costs follow the frozen prospective protocol base case
of 15 bps per side. Net R = (exit - entry) / (entry * stop_pct) minus
(0.0015 * entry + 0.0015 * exit) / (entry * stop_pct).

Stops trigger on the session low. A gap through the stop exits at the open.
Missing bars leave the call unresolved; sessions are never skipped to force a
result. Outcomes append idempotently as new hash-chained rows.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from core.discretionary_call_ledger import CallLedger, ledger_lock, utc_now_iso
from core.discretionary_call_prices import bar_on, completed_bars, load_bars
from core.discretionary_calls import (
    STOP_TIER_PCT,
    load_ledger_rows,
    resolve_safe_calls_path,
)
from core.providers.market_provider import is_session, last_completed_session

LOG = logging.getLogger(__name__)

COST_BPS_PER_SIDE = 15.0
HORIZONS = (20, 60)
BENCHMARKS = ("SPY", "IWM", "RSP")

BarLoader = Callable[[str], pd.DataFrame | None]


def next_session_after(day: date) -> date:
    cursor = day + timedelta(days=1)
    for _ in range(15):
        if is_session(cursor):
            return cursor
        cursor += timedelta(days=1)
    raise RuntimeError(f"no session after {day}")


def add_sessions(start: date, n: int) -> date:
    """Session that is n sessions after start, counting start as session 0."""
    cursor = start
    left = n
    while left:
        cursor += timedelta(days=1)
        if is_session(cursor):
            left -= 1
    return cursor


def horizon_exit_session(entry_session: date, horizon: int) -> date:
    """Close session for a horizon. Entry session counts as session 1."""
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    return add_sessions(entry_session, horizon - 1)


def sessions_inclusive(start: date, end: date) -> list[date]:
    out: list[date] = []
    cursor = start
    while cursor <= end:
        if is_session(cursor):
            out.append(cursor)
        cursor += timedelta(days=1)
    return out


def entry_session_for(call: dict[str, Any]) -> date | None:
    raw = str(call.get("call_date") or "")[:10]
    try:
        call_date = date.fromisoformat(raw)
    except ValueError:
        return None
    return next_session_after(call_date)


def _cost_r(entry: float, exit_px: float, stop_pct: float) -> float:
    risk = entry * stop_pct
    if risk <= 0:
        return 0.0
    costs = (COST_BPS_PER_SIDE / 10000.0) * entry + (COST_BPS_PER_SIDE / 10000.0) * exit_px
    return costs / risk


def r_multiple(entry: float, exit_px: float, stop_pct: float) -> float:
    risk = entry * stop_pct
    if risk <= 0:
        raise ValueError("stop distance must be positive")
    gross = (exit_px - entry) / risk
    return gross - _cost_r(entry, exit_px, stop_pct)


def walk_stop(
    bars: pd.DataFrame,
    sessions: list[date],
    entry: float,
    stop: float,
) -> dict[str, Any] | None:
    """Walk completed sessions. None means a required bar is missing."""
    for session in sessions:
        bar = bar_on(bars, session)
        if bar is None:
            return None
        if bar["open"] <= stop:
            return {
                "stop_hit": True,
                "exit_price": bar["open"],
                "exit_session": session.isoformat(),
                "exit_reason": "gap_open",
            }
        if bar["low"] <= stop:
            return {
                "stop_hit": True,
                "exit_price": stop,
                "exit_session": session.isoformat(),
                "exit_reason": "intraday_low",
            }
    last = sessions[-1]
    bar = bar_on(bars, last)
    if bar is None:
        return None
    return {
        "stop_hit": False,
        "exit_price": bar["close"],
        "exit_session": last.isoformat(),
        "exit_reason": "horizon_close",
    }


def _window_complete(bars: pd.DataFrame, sessions: list[date]) -> bool:
    return all(bar_on(bars, session) is not None for session in sessions)


def _hold_return(bars: pd.DataFrame, entry_session: date, exit_session: date, entry: float) -> float | None:
    bar = bar_on(bars, exit_session)
    if bar is None or entry <= 0:
        return None
    return bar["close"] / entry - 1.0


def resolve_call(
    call: dict[str, Any],
    *,
    now: datetime | None = None,
    load: BarLoader | None = None,
) -> dict[int, dict[str, Any]]:
    """Return matured horizon outcomes. Missing data yields an empty dict."""
    stamp = now or datetime.now(timezone.utc)
    stop_tier = call.get("stop_tier")
    stop_pct = call.get("stop_pct")
    if stop_tier not in STOP_TIER_PCT or stop_pct in (None, ""):
        return {}
    stop_pct = float(stop_pct)
    entry_session = entry_session_for(call)
    if entry_session is None:
        return {}
    last = last_completed_session(stamp)
    loader = load or (lambda ticker: completed_bars(load_bars(ticker), stamp))
    ticker = str(call.get("ticker") or "").upper()
    stock = loader(ticker)
    if stock is None:
        return {}
    benches = {name: loader(name) for name in BENCHMARKS}
    if any(frame is None for frame in benches.values()):
        return {}
    entry_bar = bar_on(stock, entry_session)
    if entry_bar is None:
        return {}
    explicit = call.get("entry_price")
    if explicit not in (None, "") and call.get("entry_rule") == "explicit_price":
        try:
            entry = float(explicit)
        except (TypeError, ValueError):
            return {}
        if entry <= 0:
            return {}
    else:
        entry = entry_bar["open"]
    stop = entry * (1.0 - stop_pct)
    out: dict[int, dict[str, Any]] = {}
    for horizon in HORIZONS:
        exit_session = horizon_exit_session(entry_session, horizon)
        if exit_session > last:
            continue
        window = sessions_inclusive(entry_session, exit_session)
        if len(window) != horizon:
            continue
        if not _window_complete(stock, window):
            continue
        if any(not _window_complete(frame, window) for frame in benches.values() if frame is not None):
            continue
        walked = walk_stop(stock, window, entry, stop)
        if walked is None:
            continue
        hold_ret = _hold_return(stock, entry_session, exit_session, entry)
        if hold_ret is None:
            continue
        excess = {}
        bench_rets = {}
        missing_bench = False
        for name, frame in benches.items():
            assert frame is not None
            bench_entry_bar = bar_on(frame, entry_session)
            bench_exit_bar = bar_on(frame, exit_session)
            if bench_entry_bar is None or bench_exit_bar is None:
                missing_bench = True
                break
            bench_entry = bench_entry_bar["open"]
            bench_ret = bench_exit_bar["close"] / bench_entry - 1.0
            bench_rets[name] = bench_ret
            excess[name] = hold_ret - bench_ret
        if missing_bench:
            continue
        managed_ret = walked["exit_price"] / entry - 1.0
        payload = {
            "horizon": horizon,
            "resolved_20d": horizon == 20,
            "resolved_60d": horizon == 60,
            "entry_session": entry_session.isoformat(),
            "exit_session": walked["exit_session"] if walked["stop_hit"] else exit_session.isoformat(),
            "horizon_exit_session": exit_session.isoformat(),
            "entry_price": entry,
            "exit_price": walked["exit_price"],
            "stop_price": stop,
            "stop_hit": walked["stop_hit"],
            "exit_reason": walked["exit_reason"],
            "ret": hold_ret,
            "managed_ret": managed_ret,
            "r_multiple": r_multiple(entry, float(walked["exit_price"]), stop_pct),
            "spy_ret": bench_rets["SPY"],
            "iwm_ret": bench_rets["IWM"],
            "rsp_ret": bench_rets["RSP"],
            "excess_vs_spy": excess["SPY"],
            "excess_vs_iwm": excess["IWM"],
            "excess_vs_rsp": excess["RSP"],
            "cost_bps_per_side": COST_BPS_PER_SIDE,
            "r_definition": "1R = stop-tier distance; net of 15 bps per side",
        }
        out[horizon] = payload
    return out


def _existing_outcomes(rows: list[dict[str, Any]]) -> set[tuple[str, int]]:
    keys: set[tuple[str, int]] = set()
    for row in rows:
        if row.get("record_type") == "outcome":
            keys.add((str(row.get("entry_id") or ""), int(row.get("horizon") or 0)))
    return keys


def resolve_once(
    path: Path | None = None,
    *,
    now: datetime | None = None,
    load: BarLoader | None = None,
) -> dict[str, Any]:
    target = resolve_safe_calls_path(path)
    stamp = now or datetime.now(timezone.utc)
    added = 0
    pending = 0
    skipped = 0
    with ledger_lock(target):
        ledger = CallLedger(target)
        rows = ledger.load_verified() if target.is_file() else []
        keys = _existing_outcomes(rows)
        calls = [row for row in rows if row.get("record_type") == "call"]
        for call in calls:
            entry_id = str(call.get("entry_id") or "")
            if not entry_id or not call.get("ticker"):
                skipped += 1
                continue
            matured = resolve_call(call, now=stamp, load=load)
            if not matured:
                pending += 1
                continue
            for horizon, payload in matured.items():
                key = (entry_id, horizon)
                if key in keys:
                    continue
                ledger.append(
                    {
                        "record_type": "outcome",
                        "entry_id": entry_id,
                        "ticker": call.get("ticker"),
                        "places_order": False,
                        "resolved_at": utc_now_iso(),
                        **payload,
                    },
                    rows,
                )
                keys.add(key)
                added += 1
            if 20 not in matured and (entry_id, 20) not in keys:
                pending += 1
    head = rows[-1]["row_hash"] if rows else "0" * 64
    return {
        "ok": True,
        "outcomes_added": added,
        "pending": pending,
        "skipped": skipped,
        "rows": len(rows),
        "head_hash": head,
        "path": str(target),
        "places_order": False,
    }


def load_verified_rows(path: Path | None = None) -> list[dict[str, Any]]:
    return load_ledger_rows(path)
