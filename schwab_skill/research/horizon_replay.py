"""Fixed-horizon replay for research books that are not trend-following breakouts.

Signal on the completed close, fill at the next open, stop or time exit.
Does not place orders. Does not read live scanner config.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from typing import Any, Mapping

import numpy as np
import pandas as pd

RISK_FRAC = 0.0075
HEAT_CAP = 0.06
MAX_NEW_PER_DAY = 5
MIN_PRICE = 10.0
MIN_DOLLAR_VOLUME = 10_000_000.0
MIN_BARS = 252
DEFAULT_SLIPPAGE_BPS = 15.0


@dataclass
class _Pos:
    symbol: str
    signal_date: date
    entry_date: date
    entry_px: float
    stop: float
    shares: float
    risk_ps: float
    hold_sessions: int
    sessions_held: int = 0


def _as_date(value: Any) -> date:
    return pd.Timestamp(value).date()


def _profit_factor(pnls: list[float]) -> float | None:
    gains = sum(p for p in pnls if p > 0)
    losses = sum(-p for p in pnls if p < 0)
    if losses <= 0:
        return None if gains <= 0 else float("inf")
    return gains / losses


def replay_horizon(
    frames: Mapping[str, pd.DataFrame],
    signals: Mapping[str, Mapping[date, Mapping[str, Any]]],
    *,
    calendar: pd.DatetimeIndex,
    entry_start: date,
    entry_end: date | None,
    simulate_end: date | None,
    slippage_bps: float = DEFAULT_SLIPPAGE_BPS,
) -> dict[str, Any]:
    """Replay precomputed signals. ``signals[sym][day]`` needs ``stop``, ``hold_sessions``, ``priority``."""
    slip = float(slippage_bps) / 10_000.0
    cal = [_as_date(d) for d in calendar]
    cal_index = {d: i for i, d in enumerate(cal)}
    if simulate_end is None:
        last_i = len(cal) - 1
    else:
        # The last calendar session on or before simulate_end.
        last_i = bisect_right(cal, _as_date(simulate_end)) - 1
    last_day = cal[last_i] if last_i >= 0 else date.min

    bars: dict[str, dict[str, np.ndarray]] = {}
    loc: dict[str, dict[date, int]] = {}
    for sym, frame in frames.items():
        if frame is None or frame.empty:
            continue
        idx = [_as_date(d) for d in frame.index]
        bars[sym] = {
            "open": frame["open"].to_numpy(dtype=np.float64),
            "high": frame["high"].to_numpy(dtype=np.float64),
            "low": frame["low"].to_numpy(dtype=np.float64),
            "close": frame["close"].to_numpy(dtype=np.float64),
        }
        loc[sym] = {d: i for i, d in enumerate(idx)}

    pending: dict[date, list[tuple[str, date, dict[str, Any]]]] = {}
    for sym, by_day in signals.items():
        for day, spec in by_day.items():
            i = cal_index.get(day)
            if i is None or i + 1 >= len(cal):
                continue
            pending.setdefault(cal[i + 1], []).append((sym, day, dict(spec)))

    equity = 1.0
    peak = 1.0
    max_dd = 0.0
    open_pos: dict[str, _Pos] = {}
    trades: list[dict[str, Any]] = []

    def close_pos(pos: _Pos, day: date, raw_px: float, kind: str) -> None:
        nonlocal equity, peak, max_dd
        fill = raw_px * (1.0 - slip)
        pnl_ps = fill - pos.entry_px
        r_mult = pnl_ps / pos.risk_ps if pos.risk_ps > 0 else 0.0
        pnl = pnl_ps * pos.shares
        equity += pnl
        peak = max(peak, equity)
        if peak > 0:
            max_dd = max(max_dd, (peak - equity) / peak)
        trades.append(
            {
                "symbol": pos.symbol,
                "signal_date": pos.signal_date.isoformat(),
                "entry_date": pos.entry_date.isoformat(),
                "exit_date": day.isoformat(),
                "entry": pos.entry_px,
                "exit": fill,
                "stop": pos.stop,
                "r": r_mult,
                "pnl": pnl,
                "kind": kind,
                "hold_sessions": pos.sessions_held,
            }
        )
        open_pos.pop(pos.symbol, None)

    for i, day in enumerate(cal):
        if i > last_i:
            break

        # A series that ended on an earlier session is already closed.
        for sym in list(open_pos):
            if loc.get(sym, {}).get(day) is None:
                frame_days = loc.get(sym) or {}
                if frame_days and max(frame_days) < day:
                    last_sym_day = max(frame_days)
                    jj = frame_days[last_sym_day]
                    close_pos(open_pos[sym], last_sym_day, float(bars[sym]["close"][jj]), "last_bar")

        # New entries at today's open, from yesterday's signals. Today's exits
        # are booked afterwards, so they cannot fund or resize these entries.
        cands = pending.get(day, [])
        cands.sort(key=lambda row: float(row[2].get("priority") or 0.0), reverse=True)
        taken = 0
        heat = sum(RISK_FRAC for _ in open_pos)
        entered: list[tuple[str, int, float]] = []
        for sym, signal_day, spec in cands:
            if taken >= MAX_NEW_PER_DAY:
                break
            if heat + RISK_FRAC > HEAT_CAP + 1e-12:
                break
            if signal_day < entry_start:
                continue
            if entry_end is not None and signal_day > entry_end:
                continue
            if day > last_day:
                continue
            if sym in open_pos:
                continue
            j = loc.get(sym, {}).get(day)
            if j is None:
                continue
            raw_open = float(bars[sym]["open"][j])
            stop = float(spec["stop"])
            fill = raw_open * (1.0 + slip)
            if not np.isfinite(fill) or not np.isfinite(stop) or fill <= stop or fill <= 0:
                continue
            risk_ps = fill - stop
            risk_dollars = equity * RISK_FRAC
            shares = risk_dollars / risk_ps
            open_pos[sym] = _Pos(
                symbol=sym,
                signal_date=signal_day,
                entry_date=day,
                entry_px=fill,
                stop=stop,
                shares=shares,
                risk_ps=risk_ps,
                hold_sessions=int(spec["hold_sessions"]),
            )
            taken += 1
            heat += RISK_FRAC
            entered.append((sym, j, raw_open))

        # Stops and time exits on names held into today, using today's bar.
        new_syms = {sym for sym, _, _ in entered}
        for sym in list(open_pos):
            if sym in new_syms:
                continue
            pos = open_pos[sym]
            j = loc.get(sym, {}).get(day)
            if j is None:
                continue
            o = float(bars[sym]["open"][j])
            low = float(bars[sym]["low"][j])
            c = float(bars[sym]["close"][j])
            pos.sessions_held += 1
            if o <= pos.stop:
                close_pos(pos, day, o, "gap_stop")
                continue
            if low <= pos.stop:
                close_pos(pos, day, pos.stop, "stop")
                continue
            if pos.sessions_held >= pos.hold_sessions:
                close_pos(pos, day, c, "time")
                continue
            if day >= last_day:
                close_pos(pos, day, c, "window_end")

        # Same-bar exits after every open fill of the session.
        for sym, j, raw_open in entered:
            pos = open_pos[sym]
            low = float(bars[sym]["low"][j])
            c = float(bars[sym]["close"][j])
            pos.sessions_held = 1
            if low <= pos.stop:
                close_pos(
                    pos,
                    day,
                    pos.stop if raw_open > pos.stop else raw_open,
                    "gap_stop" if raw_open <= pos.stop else "stop",
                )
            elif pos.hold_sessions <= 1:
                close_pos(pos, day, c, "time")
            elif day >= last_day:
                close_pos(pos, day, c, "window_end")

        if day >= last_day:
            for sym in list(open_pos):
                pos = open_pos[sym]
                j = loc.get(sym, {}).get(day)
                if j is not None:
                    close_pos(pos, day, float(bars[sym]["close"][j]), "window_end")
                    continue
                prior = [d for d in loc.get(sym, {}) if d <= day]
                if prior:
                    last_sym_day = max(prior)
                    jj = loc[sym][last_sym_day]
                    close_pos(pos, last_sym_day, float(bars[sym]["close"][jj]), "last_bar")
                else:
                    close_pos(pos, pos.entry_date, pos.entry_px, "no_bars")
            break

    for sym in list(open_pos):
        pos = open_pos[sym]
        frame_days = loc.get(sym) or {}
        if not frame_days:
            close_pos(pos, pos.entry_date, pos.entry_px, "no_bars")
            continue
        last_sym_day = max(frame_days)
        j = frame_days[last_sym_day]
        close_pos(pos, last_sym_day, float(bars[sym]["close"][j]), "last_bar")

    rs = [float(t["r"]) for t in trades]
    pnls = [float(t["pnl"]) for t in trades]
    n = len(trades)
    exp = float(np.mean(rs)) if rs else None
    pf = _profit_factor(pnls)
    kinds: dict[str, int] = {}
    for t in trades:
        kinds[t["kind"]] = kinds.get(t["kind"], 0) + 1
    return {
        "n_closed": n,
        "expectancy_r": None if exp is None else round(exp, 4),
        "profit_factor": None if pf is None or pf == float("inf") else round(float(pf), 4),
        "net_r": round(float(sum(rs)), 4) if rs else 0.0,
        "max_drawdown_pct": round(100.0 * max_dd, 4),
        "median_hold_sessions": None if not trades else float(np.median([t["hold_sessions"] for t in trades])),
        "exit_kinds": kinds,
        "trades": trades,
        "ending_equity": equity,
    }


def liquidity_ok(frame: pd.DataFrame, day: date) -> bool:
    """Close, history, and prior-50 dollar volume on ``day``. The signal day is excluded from ADV."""
    if frame is None or frame.empty:
        return False
    idx = [_as_date(d) for d in frame.index]
    try:
        i = idx.index(day)
    except ValueError:
        return False
    if i + 1 < MIN_BARS:
        return False
    close = float(frame["close"].iloc[i])
    if not np.isfinite(close) or close < MIN_PRICE:
        return False
    if i < 50:
        return False
    window = frame.iloc[i - 50 : i]
    adv = float((window["close"] * window["volume"]).mean())
    return bool(np.isfinite(adv) and adv >= MIN_DOLLAR_VOLUME)
