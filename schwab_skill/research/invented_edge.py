"""Locked invented-edge signals for the swarm in docs/INVENTED_EDGE_SWARM.md.

Every check reads bars, membership, and filings on or before the signal day.
Research only.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable, Mapping

import numpy as np
import pandas as pd

from research.horizon_replay import liquidity_ok
from research.sec_balance_book import BalanceBook
from research.sec_eps_book import EpsBook, oneil_c_a_status
from sp1500_membership import MembershipBook

DEV_START = date(2012, 4, 1)
DEV_END = date(2019, 12, 31)
HOLD_START = date(2020, 1, 1)


@dataclass(frozen=True)
class BookSpec:
    name: str
    hold_sessions: int
    max_stop_pct: float


BOOKS: tuple[BookSpec, ...] = (
    BookSpec("deletion_bounce", 21, 0.08),
    BookSpec("addition_drift", 21, 0.08),
    BookSpec("buyback_shrink", 63, 0.10),
    BookSpec("conservative_compounder", 63, 0.10),
    BookSpec("eps_beat_pullback", 42, 0.08),
    BookSpec("monthly_random", 63, 0.10),
)


def _as_date(value: Any) -> date:
    return pd.Timestamp(value).date()


def merge_union_spells(
    intervals: Mapping[str, list[tuple[date, date]]],
    *,
    join_gap_days: int = 5,
) -> dict[str, list[tuple[date, date]]]:
    """Merge overlapping or nearly adjacent index spells into S&P 1500 union spells."""
    out: dict[str, list[tuple[date, date]]] = {}
    for sym, spans in intervals.items():
        ordered = sorted(spans)
        merged: list[list[date]] = []
        for start, end in ordered:
            if not merged:
                merged.append([start, end])
                continue
            prev_end = merged[-1][1]
            join_before = date.max if prev_end >= date.max - timedelta(days=join_gap_days) else prev_end + timedelta(days=join_gap_days)
            if start <= join_before:
                merged[-1][1] = max(prev_end, end)
            else:
                merged.append([start, end])
        out[sym] = [(a, b) for a, b in merged]
    return out


def union_events(
    membership: MembershipBook,
) -> tuple[list[tuple[str, date]], list[tuple[str, date]]]:
    """Additions and deletions of the S&P 1500 union. Pre-history starts are omitted."""
    merged = merge_union_spells(membership.intervals)
    adds: list[tuple[str, date]] = []
    deletes: list[tuple[str, date]] = []
    for sym, spans in merged.items():
        for i, (start, end) in enumerate(spans):
            if start != date.min:
                adds.append((sym, start))
            if end != date.max:
                nxt = spans[i + 1][0] if i + 1 < len(spans) else None
                if nxt is None or nxt > end + timedelta(days=5):
                    deletes.append((sym, end))
    return adds, deletes


def first_session_on_or_after(calendar: list[date], day: date) -> date | None:
    for item in calendar:
        if item >= day:
            return item
    return None


def month_starts(calendar: list[date], start: date, end: date | None) -> list[date]:
    seen: set[tuple[int, int]] = set()
    out: list[date] = []
    for day in calendar:
        if day < start:
            continue
        if end is not None and day > end:
            break
        key = (day.year, day.month)
        if key in seen:
            continue
        seen.add(key)
        out.append(day)
    return out


def _stop(close: float, pct: float) -> float:
    return close * (1.0 - pct)


def _sma(frame: pd.DataFrame, window: int) -> pd.Series:
    return frame["close"].rolling(window, min_periods=window).mean()


def _in_window(day: date, start: date, end: date | None) -> bool:
    if day < start:
        return False
    if end is not None and day > end:
        return False
    return True


def _adv(frame: pd.DataFrame, day: date) -> float:
    idx = [_as_date(d) for d in frame.index]
    try:
        i = idx.index(day)
    except ValueError:
        return 0.0
    if i < 50:
        return 0.0
    window = frame.iloc[i - 50 : i]
    return float((window["close"] * window["volume"]).mean())


def signals_deletion_bounce(
    frames: Mapping[str, pd.DataFrame],
    membership: MembershipBook,
    calendar: list[date],
    spec: BookSpec,
    window: tuple[date, date | None],
) -> dict[str, dict[date, dict[str, Any]]]:
    _adds, deletes = union_events(membership)
    start, end = window
    out: dict[str, dict[date, dict[str, Any]]] = {}
    for sym, end_day in deletes:
        frame = frames.get(sym)
        if frame is None:
            continue
        # Membership end dates are inclusive, so the first non-member session is the next day.
        signal = first_session_on_or_after(calendar, end_day + timedelta(days=1))
        if signal is None or not _in_window(signal, start, end):
            continue
        if membership.allows(sym, signal):
            continue
        if not liquidity_ok(frame, signal):
            continue
        close = float(frame.loc[pd.Timestamp(signal), "close"])
        out.setdefault(sym, {})[signal] = {
            "stop": _stop(close, spec.max_stop_pct),
            "hold_sessions": spec.hold_sessions,
            "priority": _adv(frame, signal),
        }
    return out


def signals_addition_drift(
    frames: Mapping[str, pd.DataFrame],
    membership: MembershipBook,
    calendar: list[date],
    spec: BookSpec,
    window: tuple[date, date | None],
) -> dict[str, dict[date, dict[str, Any]]]:
    adds, _deletes = union_events(membership)
    start, end = window
    out: dict[str, dict[date, dict[str, Any]]] = {}
    for sym, start_day in adds:
        frame = frames.get(sym)
        if frame is None:
            continue
        signal = first_session_on_or_after(calendar, start_day)
        if signal is None or not _in_window(signal, start, end):
            continue
        if not membership.allows(sym, signal):
            continue
        if not liquidity_ok(frame, signal):
            continue
        close = float(frame.loc[pd.Timestamp(signal), "close"])
        out.setdefault(sym, {})[signal] = {
            "stop": _stop(close, spec.max_stop_pct),
            "hold_sessions": spec.hold_sessions,
            "priority": _adv(frame, signal),
        }
    return out


def _member_frames(
    frames: Mapping[str, pd.DataFrame],
    membership: MembershipBook,
    day: date,
) -> list[str]:
    names = []
    for sym, frame in frames.items():
        if membership.allows(sym, day) and liquidity_ok(frame, day):
            names.append(sym)
    return names


def signals_buyback_shrink(
    frames: Mapping[str, pd.DataFrame],
    membership: MembershipBook,
    calendar: list[date],
    spec: BookSpec,
    window: tuple[date, date | None],
    balance: BalanceBook,
) -> dict[str, dict[date, dict[str, Any]]]:
    start, end = window
    out: dict[str, dict[date, dict[str, Any]]] = {}
    for day in month_starts(calendar, start, end):
        for sym in _member_frames(frames, membership, day):
            state = balance.as_of(sym, day)
            if state is None or state.shares_yoy is None or state.shares_yoy > -0.03:
                continue
            frame = frames[sym]
            sma = _sma(frame, 200)
            ts = pd.Timestamp(day)
            if ts not in sma.index or not np.isfinite(sma.loc[ts]):
                continue
            close = float(frame.loc[ts, "close"])
            if close <= float(sma.loc[ts]):
                continue
            out.setdefault(sym, {})[day] = {
                "stop": _stop(close, spec.max_stop_pct),
                "hold_sessions": spec.hold_sessions,
                "priority": float(-state.shares_yoy),
            }
    return out


def signals_conservative_compounder(
    frames: Mapping[str, pd.DataFrame],
    membership: MembershipBook,
    calendar: list[date],
    spec: BookSpec,
    window: tuple[date, date | None],
    balance: BalanceBook,
) -> dict[str, dict[date, dict[str, Any]]]:
    start, end = window
    out: dict[str, dict[date, dict[str, Any]]] = {}
    for day in month_starts(calendar, start, end):
        scored: list[tuple[str, float, float]] = []
        gp_vals: list[float] = []
        for sym in _member_frames(frames, membership, day):
            state = balance.as_of(sym, day)
            if state is None or state.asset_growth is None or state.gp_to_assets is None:
                continue
            gp_vals.append(float(state.gp_to_assets))
            scored.append((sym, float(state.asset_growth), float(state.gp_to_assets)))
        if not gp_vals:
            continue
        median = float(np.median(gp_vals))
        for sym, growth, gp in scored:
            if growth > 0.05 or gp < median:
                continue
            frame = frames[sym]
            sma = _sma(frame, 200)
            ts = pd.Timestamp(day)
            if ts not in sma.index or not np.isfinite(sma.loc[ts]):
                continue
            close = float(frame.loc[ts, "close"])
            if close <= float(sma.loc[ts]):
                continue
            out.setdefault(sym, {})[day] = {
                "stop": _stop(close, spec.max_stop_pct),
                "hold_sessions": spec.hold_sessions,
                "priority": gp,
            }
    return out


def signals_eps_beat_pullback(
    frames: Mapping[str, pd.DataFrame],
    membership: MembershipBook,
    calendar: list[date],
    spec: BookSpec,
    window: tuple[date, date | None],
    eps: EpsBook,
) -> dict[str, dict[date, dict[str, Any]]]:
    start, end = window
    cal_set = set(calendar)
    out: dict[str, dict[date, dict[str, Any]]] = {}
    for sym, frame in frames.items():
        if sym not in eps.symbols:
            continue
        sma50 = _sma(frame, 50)
        days = [_as_date(d) for d in frame.index]
        closes = frame["close"].to_numpy(dtype=np.float64)
        # Filing dates that pass C/A, then the first qualifying pullback within 20 sessions.
        filed_days = []
        # Walk unique filing dates from the book's timeline via as_of changes.
        prev_filed = None
        for day in days:
            state = eps.as_of(sym, day)
            if state is None:
                continue
            if prev_filed == state.filed:
                continue
            prev_filed = state.filed
            if oneil_c_a_status(state) == "pass":
                filed_days.append(state.filed)
        for filed in filed_days:
            # First session on or after the filing.
            i0 = None
            for i, day in enumerate(days):
                if day >= filed:
                    i0 = i
                    break
            if i0 is None:
                continue
            peak = closes[i0]
            taken = False
            for j in range(i0, min(i0 + 20, len(days))):
                day = days[j]
                peak = max(peak, float(closes[j]))
                if taken or day not in cal_set or not _in_window(day, start, end):
                    continue
                if not membership.allows(sym, day) or not liquidity_ok(frame, day):
                    continue
                ts = pd.Timestamp(day)
                if ts not in sma50.index or not np.isfinite(sma50.loc[ts]):
                    continue
                close = float(closes[j])
                if close <= float(sma50.loc[ts]):
                    continue
                if peak <= 0:
                    continue
                pull = 1.0 - close / peak
                if pull < 0.05 - 1e-12 or pull > 0.12 + 1e-12:
                    continue
                state = eps.as_of(sym, day)
                yoy = 0.0 if state is None or state.quarter_yoy is None else float(state.quarter_yoy)
                out.setdefault(sym, {})[day] = {
                    "stop": _stop(close, spec.max_stop_pct),
                    "hold_sessions": spec.hold_sessions,
                    "priority": yoy,
                }
                taken = True
    return out


def signals_monthly_random(
    frames: Mapping[str, pd.DataFrame],
    membership: MembershipBook,
    calendar: list[date],
    spec: BookSpec,
    window: tuple[date, date | None],
    *,
    seed: int = 42,
) -> dict[str, dict[date, dict[str, Any]]]:
    start, end = window
    rng = random.Random(seed)
    out: dict[str, dict[date, dict[str, Any]]] = {}
    for day in month_starts(calendar, start, end):
        names = _member_frames(frames, membership, day)
        names.sort()
        rng.shuffle(names)
        for rank, sym in enumerate(names[:5]):
            frame = frames[sym]
            close = float(frame.loc[pd.Timestamp(day), "close"])
            out.setdefault(sym, {})[day] = {
                "stop": _stop(close, spec.max_stop_pct),
                "hold_sessions": spec.hold_sessions,
                "priority": float(5 - rank),
            }
    return out


BUILDERS: dict[str, Callable[..., dict[str, dict[date, dict[str, Any]]]]] = {
    "deletion_bounce": signals_deletion_bounce,
    "addition_drift": signals_addition_drift,
    "buyback_shrink": signals_buyback_shrink,
    "conservative_compounder": signals_conservative_compounder,
    "eps_beat_pullback": signals_eps_beat_pullback,
    "monthly_random": signals_monthly_random,
}
