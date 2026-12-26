"""Replay Sam's breakout-plus-retest rules on daily bars. Research only. No orders.

Pivot = the base's highest high. Half the slot buys the next open after a
close through the pivot. The other half buys the next open after a pullback
to within ``retest_band`` of the pivot that closes back above it. The book
holds ``book_slots`` equal-weight names. A next-open gap that puts stop risk
above ``max_risk_wide_gap_pct`` is skipped. Exit is the next open after a
weekly close below the 10-week SMA, unless the break week's volume is below
its 10-week average AND weekly volume declined through the pullback AND the
story is intact (weekly close still above the 30-week SMA).
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from core.weekly_bars import with_sma

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class SamReplaySpec:
    name: str = "sam_breakout_retest"
    theme: str = "tokenization"
    base_days: int = 63
    retest_band: float = 0.03
    retest_days: int = 15
    book_slots: int = 5
    equal_weight: bool = True
    entry_breakout_weight: float = 0.5
    entry_retest_weight: float = 0.5
    max_risk_wide_gap_pct: float = 2.0
    stop_pct: float = 0.08
    starting_equity: float = 100_000.0
    min_price: float = 5.0
    entry_mode: str = "breakout_retest"  # breakout_retest | breakout_only | retest_only | sma10_pullback
    exit_mode: str = "weekly_10w"  # weekly_10w | weekly_30w | pivot_fail
    entry_filter: str = "none"  # none | weekly_above_30w
    idea_id: str = "legacy_breakout_retest"

    def to_config(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["retest_band_pct"] = round(self.retest_band * 100.0, 4)
        return payload


def _ohlcv(frame: pd.DataFrame) -> pd.DataFrame:
    cols = {c.lower(): c for c in frame.columns}
    rename = {}
    for need in ("open", "high", "low", "close", "volume"):
        if need in cols:
            rename[cols[need]] = need
        elif need.capitalize() in frame.columns:
            rename[need.capitalize()] = need
    out = frame.rename(columns=rename).copy()
    if "close" not in out.columns:
        raise ValueError("bars need a close column")
    for col in ("open", "high", "low", "close", "volume"):
        if col not in out.columns:
            out[col] = out["close"] if col != "volume" else 0.0
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=["close"])
    if not isinstance(out.index, pd.DatetimeIndex):
        if "date" in out.columns:
            out.index = pd.to_datetime(out["date"])
        else:
            out.index = pd.to_datetime(out.index)
    return out.sort_index()


def _weekly_exit_flags(daily: pd.DataFrame) -> pd.DataFrame:
    weekly = with_sma(daily, window=10)
    if weekly.empty:
        weekly = pd.DataFrame(columns=["close", "volume", "sma_10w", "sma_30w", "vol_sma_10w"])
        return weekly
    weekly = weekly.copy()
    weekly["sma_30w"] = weekly["close"].astype(float).rolling(30, min_periods=10).mean()
    weekly["vol_sma_10w"] = weekly["volume"].astype(float).rolling(10, min_periods=5).mean()
    weekly["vol_declining"] = weekly["volume"].astype(float).diff().rolling(3, min_periods=2).mean() < 0
    return weekly


def replay_universe(
    bars_by_ticker: dict[str, pd.DataFrame],
    spec: SamReplaySpec | None = None,
) -> dict[str, Any]:
    spec = spec or SamReplaySpec()
    prepared: dict[str, pd.DataFrame] = {}
    weekly_by: dict[str, pd.DataFrame] = {}
    for ticker, frame in bars_by_ticker.items():
        try:
            daily = _ohlcv(frame)
        except Exception as exc:
            LOG.warning("Skip %s: %s", ticker, exc)
            continue
        if len(daily) < spec.base_days + 15:
            continue
        prepared[ticker] = daily
        weekly_by[ticker] = _weekly_exit_flags(daily)

    if not prepared:
        return {
            "trades": [],
            "equity_curve": [{"date": None, "equity": spec.starting_equity}],
            "metrics_hint": {"n_trades": 0},
        }

    calendar = sorted(set().union(*[set(df.index) for df in prepared.values()]))
    cash = float(spec.starting_equity)
    slot_value = spec.starting_equity / float(spec.book_slots)
    positions: dict[str, dict[str, Any]] = {}
    pending: list[dict[str, Any]] = []
    watches: dict[str, dict[str, Any]] = {}
    trades: list[dict[str, Any]] = []
    equity_curve: list[dict[str, Any]] = []

    def mark(day: pd.Timestamp) -> float:
        value = cash
        for pos in positions.values():
            frame = prepared[pos["ticker"]]
            if day in frame.index:
                px = float(frame.loc[day, "close"])
            else:
                px = float(pos["last_price"])
            pos["last_price"] = px
            value += pos["shares"] * px
        return value

    for day in calendar:
        # Fill pending entries at today's open.
        still_pending: list[dict[str, Any]] = []
        for order in pending:
            ticker = order["ticker"]
            frame = prepared.get(ticker)
            if frame is None or day not in frame.index:
                still_pending.append(order)
                continue
            if order["fill_on"] != day:
                still_pending.append(order)
                continue
            open_px = float(frame.loc[day, "open"])
            stop = float(order["stop"])
            if open_px <= 0 or not pd.notna(open_px):
                continue
            if float(order.get("weight") or 0) <= 0:
                continue
            stop_pct = ((open_px - stop) / open_px) if open_px > stop else 9.99
            if stop_pct <= 0:
                continue
            if ticker not in positions and len(positions) >= spec.book_slots:
                continue
            dollars = slot_value * float(order["weight"])
            # Keep account risk at or under the 2% floor by shrinking the fill, not by ignoring the cap.
            max_dollars = spec.starting_equity * (spec.max_risk_wide_gap_pct / 100.0) / stop_pct
            if dollars > max_dollars:
                dollars = max_dollars
            if dollars > cash:
                dollars = cash
            if dollars <= 0:
                continue
            shares = dollars / open_px
            cash -= shares * open_px
            pos = positions.get(ticker)
            if pos is None:
                positions[ticker] = {
                    "ticker": ticker,
                    "shares": shares,
                    "cost": shares * open_px,
                    "stop": stop,
                    "pivot": order["pivot"],
                    "entry_date": str(day.date()),
                    "last_price": open_px,
                    "filled_retest": order["tranche"] == "retest",
                    "break_week": order.get("break_week"),
                }
            else:
                pos["shares"] += shares
                pos["cost"] += shares * open_px
                pos["filled_retest"] = pos["filled_retest"] or order["tranche"] == "retest"
        pending = still_pending

        # Exits at today's open if yesterday's week closed weak.
        to_close: list[str] = []
        for ticker, pos in positions.items():
            weekly = weekly_by.get(ticker)
            frame = prepared[ticker]
            if weekly is None or weekly.empty or day not in frame.index:
                continue
            prior_weeks = weekly[weekly.index < day]
            if prior_weeks.empty:
                continue
            last = prior_weeks.iloc[-1]
            # A weekly close can only exit a position that was already open for that week.
            if pd.Timestamp(pos["entry_date"]) >= prior_weeks.index[-1]:
                continue
            sma = last.get("sma_10w")
            close = last.get("close")
            if pd.isna(sma) or pd.isna(close):
                continue
            exit_level = sma
            if spec.exit_mode == "weekly_30w":
                exit_level = last.get("sma_30w")
            if spec.exit_mode == "pivot_fail":
                pivot_px = pos.get("pivot")
                prior_days = frame.index[frame.index < day]
                if pivot_px is None or len(prior_days) == 0:
                    continue
                prior_close = float(frame.loc[prior_days[-1], "close"])
                if prior_close >= float(pivot_px):
                    continue
                to_close.append(ticker)
                continue
            if exit_level is None or pd.isna(exit_level) or float(close) >= float(exit_level):
                continue
            if spec.exit_mode != "weekly_10w":
                to_close.append(ticker)
                continue
            if float(close) >= float(sma):
                continue
            vol = float(last.get("volume") or 0)
            vol_avg = last.get("vol_sma_10w")
            declining = bool(last.get("vol_declining"))
            story = True
            sma30 = last.get("sma_30w")
            if pd.notna(sma30):
                story = float(close) >= float(sma30)
            quiet_break = pd.notna(vol_avg) and vol < float(vol_avg)
            if quiet_break and declining and story:
                continue
            to_close.append(ticker)
        for ticker in to_close:
            pos = positions.pop(ticker)
            frame = prepared[ticker]
            px = float(frame.loc[day, "open"]) if day in frame.index else float(pos["last_price"])
            cash += pos["shares"] * px
            ret = ((px * pos["shares"]) - pos["cost"]) / pos["cost"] * 100.0 if pos["cost"] else 0.0
            entry_px = (pos["cost"] / pos["shares"]) if pos["shares"] else None
            stop_px = pos.get("stop")
            r_mult = None
            if entry_px and stop_px is not None and entry_px > float(stop_px):
                r_mult = (px - entry_px) / (entry_px - float(stop_px))
            trades.append(
                {
                    "ticker": ticker,
                    "entry_date": pos["entry_date"],
                    "exit_date": str(day.date()),
                    "entry_price": round(entry_px, 4) if entry_px else None,
                    "exit_price": round(px, 4),
                    "stop_price": round(float(stop_px), 4) if stop_px is not None else None,
                    "r_multiple": None if r_mult is None else round(r_mult, 4),
                    "return_pct": round(ret, 4),
                    "tranche": "both" if pos.get("filled_retest") else "breakout",
                    "exit_reason": spec.exit_mode,
                }
            )

        # Signals on today's close; fill next session.
        next_days = [d for d in calendar if d > day]
        next_day = next_days[0] if next_days else None
        if next_day is not None:
            for ticker, frame in prepared.items():
                if day not in frame.index:
                    continue
                loc = frame.index.get_loc(day)
                if not isinstance(loc, int) or loc < spec.base_days:
                    continue
                window = frame.iloc[loc - spec.base_days : loc]
                pivot = float(window["high"].max())
                close = float(frame.iloc[loc]["close"])
                low = float(frame.iloc[loc]["low"])
                price = close
                if price < spec.min_price or pivot <= 0:
                    continue
                stop = min(pivot * (1.0 - spec.stop_pct), float(window["low"].min()))
                held = ticker in positions
                already_pending = any(p["ticker"] == ticker for p in pending)
                # Breakout tranche
                weekly = weekly_by.get(ticker)
                week_ok = True
                if weekly is not None and not weekly.empty:
                    prior_weeks = weekly[weekly.index < day]
                    if not prior_weeks.empty and pd.notna(prior_weeks.iloc[-1].get("sma_10w")):
                        week_ok = float(prior_weeks.iloc[-1]["close"]) >= float(prior_weeks.iloc[-1]["sma_10w"])
                    if spec.entry_filter == "weekly_above_30w" and not prior_weeks.empty:
                        sma30 = prior_weeks.iloc[-1].get("sma_30w")
                        if pd.notna(sma30):
                            week_ok = week_ok and float(prior_weeks.iloc[-1]["close"]) >= float(sma30)
                breakout_weight = 1.0 if spec.entry_mode == "breakout_only" else spec.entry_breakout_weight
                allow_breakout = spec.entry_mode in {"breakout_retest", "breakout_only", "retest_only"}
                if spec.entry_mode == "retest_only":
                    breakout_weight = 0.0
                if spec.entry_mode == "sma10_pullback" and weekly is not None and not weekly.empty:
                    prior_weeks = weekly[weekly.index < day]
                    if not prior_weeks.empty and pd.notna(prior_weeks.iloc[-1].get("sma_10w")):
                        sma10 = float(prior_weeks.iloc[-1]["sma_10w"])
                        near = abs(close - sma10) / sma10 <= spec.retest_band if sma10 else False
                        if near and close >= sma10 and not held and not already_pending and week_ok:
                            pending.append(
                                {
                                    "ticker": ticker,
                                    "tranche": "breakout",
                                    "weight": 1.0,
                                    "fill_on": next_day,
                                    "stop": stop,
                                    "pivot": sma10,
                                    "break_week": str(day.date()),
                                }
                            )
                elif allow_breakout and close > pivot and not held and not already_pending and week_ok:
                    if spec.entry_mode == "retest_only":
                        watches[ticker] = {"pivot": pivot, "stop": stop}
                    else:
                        pending.append(
                            {
                                "ticker": ticker,
                                "tranche": "breakout",
                                "weight": breakout_weight,
                                "fill_on": next_day,
                                "stop": stop,
                                "pivot": pivot,
                                "break_week": str(day.date()),
                            }
                        )
                # Retest tranche: after a breakout, pullback within band and close back above.
                pos = positions.get(ticker)
                watch = watches.get(ticker)
                if spec.entry_mode == "retest_only" and watch and not held and not already_pending:
                    band = float(watch["pivot"]) * (1.0 + spec.retest_band)
                    if low <= band and close > float(watch["pivot"]):
                        pending.append(
                            {
                                "ticker": ticker,
                                "tranche": "retest",
                                "weight": 1.0,
                                "fill_on": next_day,
                                "stop": watch["stop"],
                                "pivot": watch["pivot"],
                            }
                        )
                        watches.pop(ticker, None)
                if pos and not pos.get("filled_retest") and spec.entry_mode == "breakout_retest":
                    band = float(pos["pivot"]) * (1.0 + spec.retest_band)
                    if low <= band and close > float(pos["pivot"]):
                        pending.append(
                            {
                                "ticker": ticker,
                                "tranche": "retest",
                                "weight": spec.entry_retest_weight,
                                "fill_on": next_day,
                                "stop": pos["stop"],
                                "pivot": pos["pivot"],
                            }
                        )
                        pos["filled_retest"] = True  # reserve the add so we do not queue twice
                        # The fill still happens next open; reserved flag only blocks duplicate signals.
                        # If the fill is skipped, the slot stays half size.

        equity_curve.append({"date": str(day.date()), "equity": round(mark(day), 2)})

    # Flatten leftovers at last close so metrics are complete.
    if calendar:
        last_day = calendar[-1]
        for ticker, pos in list(positions.items()):
            px = float(pos["last_price"])
            cash += pos["shares"] * px
            ret = ((px * pos["shares"]) - pos["cost"]) / pos["cost"] * 100.0 if pos["cost"] else 0.0
            entry_px = (pos["cost"] / pos["shares"]) if pos["shares"] else None
            stop_px = pos.get("stop")
            r_mult = None
            if entry_px and stop_px is not None and entry_px > float(stop_px):
                r_mult = (px - entry_px) / (entry_px - float(stop_px))
            trades.append(
                {
                    "ticker": ticker,
                    "entry_date": pos["entry_date"],
                    "exit_date": str(last_day.date()),
                    "entry_price": round(entry_px, 4) if entry_px else None,
                    "exit_price": round(px, 4),
                    "stop_price": round(float(stop_px), 4) if stop_px is not None else None,
                    "r_multiple": None if r_mult is None else round(r_mult, 4),
                    "return_pct": round(ret, 4),
                    "tranche": "both" if pos.get("filled_retest") else "breakout",
                    "exit_reason": "end_of_sample",
                }
            )
            positions.pop(ticker)
        if equity_curve:
            equity_curve[-1]["equity"] = round(cash, 2)

    start = str(calendar[0].date()) if calendar else None
    end = str(calendar[-1].date()) if calendar else None
    return {
        "trades": trades,
        "equity_curve": equity_curve,
        "data_start": start,
        "data_end": end,
        "tickers": sorted(prepared),
    }


def synthetic_bars(ticker: str = "TEST", days: int = 420, seed: int = 7) -> pd.DataFrame:
    """Deterministic path with a base, breakout, retest, trend, and a late fade."""
    idx = pd.bdate_range("2023-01-02", periods=days)
    prices = []
    px = 50.0
    for i in range(days):
        if i < 80:
            px += 0.18
        elif i < 160:
            px += 0.04 if i % 2 == 0 else -0.02  # tight rising base
        elif i == 160:
            px = max(px, 70.0) + 3.0  # breakout
        elif i < 175:
            px -= 0.42  # pullback toward the breakout pivot
        elif i < 320:
            px += 0.20
        else:
            px -= 0.28  # fade through the 10-week
        prices.append(max(5.0, px))
    close = pd.Series(prices, index=idx)
    high = close + 0.4
    low = close - 0.4
    open_ = close.shift(1).fillna(close.iloc[0])
    volume = pd.Series([1_000_000 + (i % 7) * 10_000 for i in range(days)], index=idx)
    # Make the late fade weeks print heavier volume so the hold exception does not fire.
    volume.iloc[320:] = 2_000_000
    frame = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": volume})
    frame.attrs["ticker"] = ticker
    _ = seed
    return frame
