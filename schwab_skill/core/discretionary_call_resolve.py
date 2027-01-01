"""Resolve discretionary-call outcomes from completed daily bars.

R definition
------------
1R is the stop-tier distance from the fill: 25% of entry for tier 1, 12% for
tiers 2-4. Round-trip costs follow the frozen prospective protocol base case
of 15 bps per side. Net R = (exit - entry) / (entry * stop_pct) minus
(0.0015 * entry + 0.0015 * exit) / (entry * stop_pct).

Calls without a stop tier still resolve 20/60-session hold returns and excess
versus SPY, IWM, and RSP. Stop-dependent fields stay null.

Non-seeded blank-entry calls use the first session whose 09:30 ET open is
strictly after ``logged_at``, matching the forward ledger. An explicit fill
is converted onto the adjusted bar basis and checked from that session.
Seeded calls keep their original call date.

Stops trigger on the session low. A gap through the stop exits at the open.
Missing bars leave the call unresolved; sessions are never skipped to force a
result. Outcomes append idempotently as new hash-chained rows.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import pandas as pd

from core.discretionary_call_ledger import CallLedger, ledger_lock, read_rows, utc_now_iso
from core.discretionary_call_prices import (
    adjusted_explicit_price,
    bar_on,
    begin_bar_cache,
    completed_bars,
    load_bars,
)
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
ET = ZoneInfo("America/New_York")

BarLoader = Callable[..., pd.DataFrame | None]


def next_session_on_or_after(day: date) -> date:
    cursor = day
    for _ in range(15):
        if is_session(cursor):
            return cursor
        cursor += timedelta(days=1)
    raise RuntimeError(f"no session on or after {day}")


def next_session_after(day: date) -> date:
    return next_session_on_or_after(day + timedelta(days=1))


def previous_session_on_or_before(day: date) -> date:
    cursor = day
    for _ in range(15):
        if is_session(cursor):
            return cursor
        cursor -= timedelta(days=1)
    raise RuntimeError(f"no session on or before {day}")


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


def session_open_utc(day: date) -> datetime:
    return datetime.combine(day, time(9, 30), ET).astimezone(timezone.utc)


def parse_utc(value: Any) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def first_open_strictly_after(stamp: datetime) -> date:
    """First session whose 09:30 ET open is strictly after stamp.

    A timestamp before the open on a session day uses that day's open.
    A timestamp at or after the open uses the next session open.
    """
    if stamp.tzinfo is None:
        raise ValueError("logged_at must be timezone-aware")
    stamp = stamp.astimezone(timezone.utc)
    local_day = stamp.astimezone(ET).date()
    candidate = next_session_on_or_after(local_day)
    if session_open_utc(candidate) <= stamp:
        candidate = next_session_after(candidate)
    if session_open_utc(candidate) <= stamp:
        raise RuntimeError("entry session open is not after logged_at")
    return candidate


def _call_date(call: dict[str, Any]) -> date | None:
    raw = str(call.get("call_date") or "")[:10]
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _explicit_fill(call: dict[str, Any]) -> bool:
    return call.get("entry_price") not in (None, "") and call.get("entry_rule") == "explicit_price"


def entry_session_for(call: dict[str, Any]) -> date | None:
    call_date = _call_date(call)
    seeded = bool(call.get("seeded"))
    explicit = _explicit_fill(call)
    if seeded:
        if call_date is None:
            return None
        if explicit:
            return next_session_on_or_after(call_date)
        return next_session_after(call_date)
    logged = parse_utc(call.get("logged_at"))
    if explicit:
        # Treat the fill as happening on the logging session. Daily bars cannot
        # see the fill clock, so stops are checked from that session onward.
        if logged is not None:
            logged_day = logged.astimezone(ET).date()
            if is_session(logged_day):
                return logged_day
            return previous_session_on_or_before(logged_day)
        if call_date is None:
            return None
        return next_session_on_or_after(call_date)
    if logged is None:
        if call_date is None:
            return None
        return next_session_after(call_date)
    return first_open_strictly_after(logged)


def needed_sessions_for(call: dict[str, Any], now: datetime | None = None) -> list[date]:
    stamp = now or datetime.now(timezone.utc)
    entry_session = entry_session_for(call)
    if entry_session is None:
        return []
    last = last_completed_session(stamp)
    needed = [entry_session]
    for horizon in HORIZONS:
        exit_session = horizon_exit_session(entry_session, horizon)
        if exit_session > last:
            continue
        needed.extend(sessions_inclusive(entry_session, exit_session))
    # Preserve order while dropping duplicates.
    seen: set[date] = set()
    out: list[date] = []
    for session in needed:
        if session not in seen:
            seen.add(session)
            out.append(session)
    return out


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
    *,
    skip_entry_gap: bool = False,
) -> dict[str, Any] | None:
    """Walk completed sessions. None means a required bar is missing."""
    for index, session in enumerate(sessions):
        bar = bar_on(bars, session)
        if bar is None:
            return None
        check_gap = not (skip_entry_gap and index == 0)
        if check_gap and bar["open"] <= stop:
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


def _load_frame(loader: BarLoader, ticker: str, needed: list[date]) -> pd.DataFrame | None:
    try:
        return loader(ticker, needed_sessions=needed)
    except TypeError:
        return loader(ticker)


def resolve_call(
    call: dict[str, Any],
    *,
    now: datetime | None = None,
    load: BarLoader | None = None,
) -> dict[int, dict[str, Any]]:
    """Return matured horizon outcomes. Missing data yields an empty dict."""
    stamp = now or datetime.now(timezone.utc)
    entry_session = entry_session_for(call)
    if entry_session is None:
        return {}
    last = last_completed_session(stamp)
    needed = needed_sessions_for(call, stamp)
    loader = load or _default_loader(stamp)
    ticker = str(call.get("ticker") or "").upper()
    stock = _load_frame(loader, ticker, needed)
    if stock is None:
        return {}
    benches: dict[str, pd.DataFrame | None] = {}
    for name in BENCHMARKS:
        benches[name] = _load_frame(loader, name, needed)
    if any(frame is None for frame in benches.values()):
        return {}
    entry_bar = bar_on(stock, entry_session)
    if entry_bar is None:
        return {}
    explicit = _explicit_fill(call)
    if explicit:
        try:
            raw_entry = float(call.get("entry_price"))
        except (TypeError, ValueError):
            return {}
        entry = adjusted_explicit_price(raw_entry, entry_bar)
        if entry is None or entry <= 0:
            return {}
    else:
        entry = entry_bar["open"]
    stop_tier = call.get("stop_tier")
    stop_pct_raw = call.get("stop_pct")
    has_stop = stop_tier in STOP_TIER_PCT and stop_pct_raw not in (None, "")
    stop_pct = float(stop_pct_raw) if has_stop else None
    stop = entry * (1.0 - stop_pct) if stop_pct is not None else None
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
        walked = None
        if has_stop and stop is not None and stop_pct is not None:
            walked = walk_stop(stock, window, entry, stop, skip_entry_gap=explicit)
            if walked is None:
                continue
        horizon_close = bar_on(stock, exit_session)
        payload = {
            "horizon": horizon,
            "resolved_20d": horizon == 20,
            "resolved_60d": horizon == 60,
            "entry_session": entry_session.isoformat(),
            "exit_session": (walked["exit_session"] if walked and walked["stop_hit"] else exit_session.isoformat()),
            "horizon_exit_session": exit_session.isoformat(),
            "entry_price": entry,
            "exit_price": None if walked is None else walked["exit_price"],
            "stop_price": stop,
            "stop_hit": None if walked is None else walked["stop_hit"],
            "exit_reason": None if walked is None else walked["exit_reason"],
            "ret": hold_ret,
            "managed_ret": None
            if walked is None
            else walked["exit_price"] / entry - 1.0,
            "r_multiple": None
            if walked is None or stop_pct is None
            else r_multiple(entry, float(walked["exit_price"]), stop_pct),
            "spy_ret": bench_rets["SPY"],
            "iwm_ret": bench_rets["IWM"],
            "rsp_ret": bench_rets["RSP"],
            "excess_vs_spy": excess["SPY"],
            "excess_vs_iwm": excess["IWM"],
            "excess_vs_rsp": excess["RSP"],
            "cost_bps_per_side": COST_BPS_PER_SIDE,
            "r_definition": "1R = stop-tier distance; net of 15 bps per side",
            "horizon_close": None if horizon_close is None else horizon_close["close"],
        }
        if walked is None:
            payload["exit_price"] = None if horizon_close is None else horizon_close["close"]
            payload["exit_reason"] = "horizon_close"
        out[horizon] = payload
    return out


def _existing_outcomes(rows: list[dict[str, Any]]) -> set[tuple[str, int]]:
    keys: set[tuple[str, int]] = set()
    for row in rows:
        if row.get("record_type") == "outcome":
            keys.add((str(row.get("entry_id") or ""), int(row.get("horizon") or 0)))
    return keys


def _default_loader(stamp: datetime) -> BarLoader:
    def load(ticker: str, needed_sessions: list[date] | None = None) -> pd.DataFrame | None:
        frame = load_bars(ticker, needed_sessions=needed_sessions)
        return completed_bars(frame, stamp)

    return load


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
    begin_bar_cache()
    snapshot: list[dict[str, Any]] = []
    if target.is_file():
        snapshot = read_rows(target)
    calls = [row for row in snapshot if row.get("record_type") == "call"]
    loader = load or _default_loader(stamp)
    if load is None:
        for call in calls:
            ticker = str(call.get("ticker") or "").upper()
            if not ticker:
                continue
            needed = needed_sessions_for(call, stamp)
            loader(ticker, needed_sessions=needed)
            for name in BENCHMARKS:
                loader(name, needed_sessions=needed)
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
            matured = resolve_call(call, now=stamp, load=loader)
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
