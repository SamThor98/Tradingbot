"""Property-based checks of portfolio accounting and execution in the replay engine.

Every property runs under a fixed Hypothesis seed with shrinking enabled, so a
failure is reproducible and reported as a minimized counterexample.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from types import FrameType
from typing import Any

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, Phase, example, given, seed, settings
from hypothesis import strategies as st

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import backtest  # noqa: E402
from backtest_intelligence import BacktestIntelligenceConfig  # noqa: E402
from core import neutral_rank  # noqa: E402
from core.paper_book_ledger import score_book  # noqa: E402
from tests import test_omega2_temporal as temporal  # noqa: E402
from tests.test_next_open_clock import _ctx, _curve_map, _ohlc  # noqa: E402
from tests.test_omega2_temporal import _day, _trend, _upto, replay  # noqa: E402,F401

OMEGA2_SEED = 20261228
START_EQUITY = 100_000.0
_REAL_POSITION = backtest.ActivePosition
_REAL_COSTS = backtest._net_return_after_costs
_REAL_STAMP = neutral_rank.stamp_neutral_rank


def prop(examples: int = 40) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Seeded Hypothesis settings. No example database, shrinking on."""

    def wrap(fn: Callable[..., Any]) -> Callable[..., Any]:
        configured = settings(
            max_examples=examples,
            deadline=None,
            database=None,
            print_blob=True,
            phases=(Phase.explicit, Phase.generate, Phase.shrink),
            suppress_health_check=(HealthCheck.function_scoped_fixture, HealthCheck.too_slow),
        )(fn)
        return seed(OMEGA2_SEED)(configured)

    return wrap


def money(lo: float, hi: float) -> st.SearchStrategy[float]:
    return st.floats(min_value=lo, max_value=hi, allow_nan=False, allow_infinity=False)


def cents(lo: int, hi: int) -> st.SearchStrategy[float]:
    """Prices on a 0.01 grid so the 4-decimal trade record is exact."""
    return st.integers(min_value=lo * 100, max_value=hi * 100).map(lambda c: c / 100.0)


# ---------------------------------------------------------------------------
# Replay harness
# ---------------------------------------------------------------------------


def _path(base: float, moves: list[int], gaps: list[int]) -> pd.DataFrame:
    """200 flat warmup bars followed by generated sessions."""
    n = 200 + len(moves)
    frame = _ohlc(n, open_px=base, close_px=base)
    close = base
    rows = []
    for move, gap in zip(moves, gaps, strict=True):
        open_px = round(close * (1.0 + gap / 1000.0), 2)
        close = round(open_px * (1.0 + move / 1000.0), 2)
        rows.append((open_px, max(open_px, close) + 0.5, min(open_px, close) - 0.5, close))
    frame.iloc[200:, :4] = np.array(rows)
    frame["sma_50"] = frame["close"].rolling(50, min_periods=1).mean()
    return frame


@st.composite
def books(draw, min_names: int = 1, max_names: int = 3, sessions: tuple[int, int] = (4, 10)):
    count = draw(st.integers(min_value=min_names, max_value=max_names))
    length = draw(st.integers(min_value=sessions[0], max_value=sessions[1]))
    out: dict[str, pd.DataFrame] = {}
    for i in range(count):
        base = draw(cents(20, 200))
        moves = draw(st.lists(st.integers(-80, 80), min_size=length, max_size=length))
        gaps = draw(st.lists(st.integers(-60, 60), min_size=length, max_size=length))
        out[f"T{i}"] = _path(base, moves, gaps)
    return out


def _core_locals() -> dict[str, Any]:
    frame: FrameType | None = sys._getframe(1)
    while frame is not None and frame.f_code.co_name != "_run_backtest_core":
        frame = frame.f_back
    assert frame is not None
    return frame.f_locals


def _book_locals() -> dict[str, Any]:
    frame: FrameType | None = sys._getframe(1)
    while frame is not None and frame.f_code.co_name != "_book_ranked_candidates":
        frame = frame.f_back
    assert frame is not None
    return frame.f_locals


class Probe:
    """Observes the live cash and position state inside ``_run_backtest_core``."""

    def __init__(self) -> None:
        self.fills: list[dict[str, Any]] = []
        self.exits: list[dict[str, Any]] = []
        self.sessions: list[dict[str, Any]] = []

    def install(self, monkeypatch: pytest.MonkeyPatch) -> Probe:
        def position(**kwargs):
            core = _core_locals()
            book = _book_locals()
            self.fills.append(
                {
                    "ticker": kwargs["ticker"],
                    "day": pd.Timestamp(kwargs["entry_date"]),
                    "price": float(kwargs["entry_price"]),
                    "qty": int(kwargs["qty"]),
                    "cash_after": float(core["current_cash"]),
                    "held_before": tuple(sorted(core["active_positions"])),
                    "day_equity": float(book["day_equity"]),
                    "signal_day": pd.Timestamp(kwargs["signal"]["entry_date"]),
                }
            )
            return _REAL_POSITION(**kwargs)

        def costs(**kwargs):
            net, ctx = _REAL_COSTS(**kwargs)
            core = _core_locals()
            self.exits.append(
                {
                    "ticker": core["pos"].ticker,
                    "cash_before": float(core["current_cash"]),
                    "proceeds": float(kwargs["entry_price"]) * float(kwargs["qty"]) * (1.0 + net),
                }
            )
            return net, ctx

        def stamp(*args, **kwargs):
            core = _core_locals()
            self.sessions.append(
                {
                    "day": pd.Timestamp(core["day_ts"]),
                    "cash": float(core["current_cash"]),
                    "held": {
                        t: (int(p.qty), float(p.entry_price), pd.Timestamp(p.entry_date))
                        for t, p in core["active_positions"].items()
                    },
                    "pending": {t: pd.Timestamp(p.signal_date) for t, p in core["pending_next_open"].items()},
                    "candidates": tuple(c.ticker for c in core["candidates"]),
                    "closed": len(core["all_trades"]),
                }
            )
            return _REAL_STAMP(*args, **kwargs)

        monkeypatch.setattr(backtest, "ActivePosition", position)
        monkeypatch.setattr(backtest, "_net_return_after_costs", costs)
        monkeypatch.setattr(neutral_rank, "stamp_neutral_rank", stamp)
        return self


def _limits(monkeypatch, *, slots: int = 10, equity: float = START_EQUITY, size: float = 0.05, risk: float = 0.0):
    monkeypatch.setattr(backtest, "get_backtest_portfolio_max_positions", lambda _sd: slots)
    monkeypatch.setattr(backtest, "get_backtest_portfolio_starting_equity", lambda _sd: equity)
    monkeypatch.setattr(backtest, "get_backtest_position_size_pct", lambda _sd: size)
    monkeypatch.setattr(backtest, "get_backtest_risk_per_trade_pct", lambda _sd: risk)
    monkeypatch.setattr(backtest, "_load_adaptive_guardrail_policy", lambda _sd: None)


def _replay(run, frames: dict[str, pd.DataFrame], start: int = 200, end: int = -1, **kw):
    first = next(iter(frames.values()))
    return run(frames, start=_day(first, start), end=_day(first, end), **kw)


def _mark(frame: pd.DataFrame, day: pd.Timestamp, entry: float) -> float:
    window = frame.loc[:day, "close"]
    px = float(window.iloc[-1]) if len(window) else entry
    return px if px > 0 else entry


# ---------------------------------------------------------------------------
# Portfolio accounting
# ---------------------------------------------------------------------------


@prop(12)
@given(frames=books(), slip=money(0.0, 30.0), fee=money(0.0, 0.02))
def test_cash_moves_only_on_fills_and_exits(replay, monkeypatch, frames, slip, fee) -> None:  # noqa: F811
    _limits(monkeypatch)
    probe = Probe().install(monkeypatch)
    first = next(iter(frames.values()))
    monkeypatch.setattr(backtest, "_prepare_context", lambda *a, **k: _ctx(frames))
    out = backtest._run_backtest_core(
        tickers=list(frames),
        start_date=_day(first, 200),
        end_date=_day(first, -1),
        slippage_bps_per_side=slip,
        fee_per_share=fee,
        min_fee_per_order=1.0,
        include_all_trades=True,
        intelligence_overlay=BacktestIntelligenceConfig.all_off(),
    )
    assert probe.fills
    assert len(probe.fills) == len(probe.exits) == out["total_trades"]
    trades = out["trades"]
    cash = START_EQUITY
    held: dict[str, tuple[int, float]] = {}
    fills = list(probe.fills)
    exits = list(zip(probe.exits, trades, strict=True))
    for snap in probe.sessions:
        while fills and fills[0]["day"] <= snap["day"]:
            fill = fills.pop(0)
            cash -= fill["price"] * fill["qty"]
            held[fill["ticker"]] = (fill["qty"], fill["price"])
            assert fill["cash_after"] == pytest.approx(cash, abs=1e-6)
            assert cash >= -1e-6
        while (
            exits
            and exits[0][1]["exit_reason"] != "final_liquidation"
            and (pd.Timestamp(exits[0][1]["exit_date"]) <= snap["day"])
        ):
            event, trade = exits.pop(0)
            assert event["cash_before"] == pytest.approx(cash, abs=1e-6)
            cash += event["proceeds"]
            held.pop(trade["ticker"])
        assert snap["cash"] == pytest.approx(cash, abs=1e-6)
        assert {t: v[:2] for t, v in snap["held"].items()} == held
        # Equity is cash plus positions marked at the latest close.
        equity = cash + sum(qty * _mark(frames[t], snap["day"], px) for t, (qty, px) in held.items())
        curve = {pd.Timestamp(r["date"]): r["equity"] for r in out["equity_curve"][:-1]}
        assert curve[snap["day"]] == pytest.approx(equity, abs=0.006)
    for event, _trade in exits:
        assert event["cash_before"] == pytest.approx(cash, abs=1e-6)
        cash += event["proceeds"]
    assert out["portfolio_summary"]["ending_equity"] == pytest.approx(cash, abs=1e-6)
    pnl = sum(t["entry_price"] * t["qty_estimate"] * t["net_return"] for t in trades)
    assert cash == pytest.approx(START_EQUITY + pnl, abs=1e-4)
    for t in trades:
        assert t["net_return"] == pytest.approx(t["return"] - t["slippage_pct"] - t["fees_pct"], abs=1e-12)


@prop(10)
@given(frames=books(sessions=(2, 6)))
def test_signal_generation_alone_creates_no_position(replay, monkeypatch, frames) -> None:  # noqa: F811
    _limits(monkeypatch)
    probe = Probe().install(monkeypatch)
    out, decisions = _replay(replay, frames, start=200, end=200)
    assert len(decisions) == len(frames)
    assert probe.fills == [] and out["total_trades"] == 0
    assert out["portfolio_summary"]["ending_equity"] == START_EQUITY
    assert out["diagnostics"]["pending_orders_cancelled_no_session"] == len(decisions)

    probe = Probe().install(monkeypatch)
    out, decisions = _replay(replay, frames)
    queued = {(t, pd.Timestamp(d)) for t, d, *_ in decisions}
    for snap in probe.sessions:
        for ticker in snap["candidates"]:
            assert ticker not in snap["held"]
        for ticker, (_q, _p, entered) in snap["held"].items():
            assert entered <= snap["day"]
    for fill in probe.fills:
        assert (fill["ticker"], fill["signal_day"]) in queued
        assert fill["day"] > fill["signal_day"]


@prop(8)
@given(frames=books(min_names=2, max_names=3, sessions=(3, 6)), copies=st.integers(2, 4))
def test_duplicate_inputs_do_not_duplicate_trades(replay, monkeypatch, frames, copies) -> None:  # noqa: F811
    _limits(monkeypatch)
    raw = {t: f[["open", "high", "low", "close", "volume"]].rename_axis("date") for t, f in frames.items()}
    first = next(iter(raw.values()))

    def fetch(symbol, *_a, **_k):
        return raw.get(symbol, pd.DataFrame()).copy(), {"provider": "schwab", "used_fallback": False}

    monkeypatch.setattr(backtest, "_fetch_history_with_meta", fetch)
    monkeypatch.setattr(backtest, "_prepare_context", temporal._REAL_PREPARE)

    def run(tickers: list[str]) -> dict[str, Any]:
        return backtest._run_backtest_core(
            tickers=tickers,
            start_date=_day(first, 200),
            end_date=_day(first, -1),
            slippage_bps_per_side=0.0,
            fee_per_share=0.0,
            min_fee_per_order=0.0,
            include_all_trades=True,
            intelligence_overlay=BacktestIntelligenceConfig.all_off(),
        )

    once = run(list(raw))
    many = run([t.lower() if i % 2 else t for i in range(copies) for t in raw])
    assert once["total_trades"] > 0
    assert many["trades"] == once["trades"]
    assert many["equity_curve"] == once["equity_curve"]
    keys = [(t["ticker"], t["entry_date"]) for t in once["trades"]]
    assert len(keys) == len(set(keys))

    doubled = pd.concat([first, first])
    normalized = backtest._normalize_ohlcv_frame(doubled.reset_index())
    assert normalized.index.is_unique and len(normalized) == len(first)


@prop(30)
@given(
    rows=st.lists(st.tuples(st.sampled_from("ABCD"), st.integers(1, 5), money(50, 150)), min_size=1, max_size=8),
    copies=st.integers(2, 3),
)
def test_duplicate_ledger_rows_are_scored_once(rows, copies) -> None:
    lock = date(2026, 11, 30)
    positions = [
        {
            "symbol": sym,
            "entry_date": (lock + timedelta(days=off)).isoformat(),
            "entry_price": 100.0,
            "cut_price": 80.0,
            "closed_date": (lock + timedelta(days=off + 3)).isoformat(),
            "exit_price": px,
        }
        for sym, off, px in rows
    ]
    asof = lock + timedelta(days=30)
    left = score_book("conviction", positions, {}, asof, lock=lock, min_closed=30)
    right = score_book("conviction", positions * copies, {}, asof, lock=lock, min_closed=30)
    assert left == right
    ids = [p["id"] for p in left["positions"]]
    assert len(ids) == len(set(ids)) == len({(s, o) for s, o, _ in rows})


@prop(12)
@given(
    frames=books(min_names=2, max_names=4, sessions=(3, 8)),
    slots=st.integers(1, 3),
    size=money(0.02, 0.5),
    risk=st.sampled_from((0.0, 0.0075, 0.02)),
    equity=money(5_000, 200_000),
)
def test_position_and_exposure_limits_hold_at_the_fill(replay, monkeypatch, frames, slots, size, risk, equity) -> None:  # noqa: F811
    _limits(monkeypatch, slots=slots, equity=equity, size=size, risk=risk)
    probe = Probe().install(monkeypatch)
    out, decisions = _replay(replay, frames)
    # Signals are queued without regard to capacity; the cap applies at the open.
    assert sum(1 for _t, d, *_ in decisions if d == _day(next(iter(frames.values())), 200)) == len(frames)
    for fill in probe.fills:
        assert len(fill["held_before"]) < slots
        notional = fill["price"] * fill["qty"]
        assert notional <= 0.10 * fill["day_equity"] + 1e-6
        wanted = fill["day_equity"] * (risk / 0.05 if risk > 0 else size)
        assert notional <= wanted + 1e-6
        assert fill["cash_after"] >= -1e-6
    for snap in probe.sessions:
        assert len(snap["held"]) <= slots
    assert out["portfolio_summary"]["peak_concurrent"] <= slots


def test_open_fill_waits_for_capacity_released_at_the_close(replay, monkeypatch) -> None:  # noqa: F811
    _limits(monkeypatch, slots=1)
    a = _ohlc(206, open_px=100.0, close_px=100.0)
    a.iloc[202, a.columns.get_loc("close")] = 90.0
    a.iloc[202, a.columns.get_loc("low")] = 89.0
    b = _ohlc(206, open_px=100.0, close_px=100.0)
    monkeypatch.setattr(
        backtest,
        "compute_signal_components",
        lambda w, mirofish_conviction=None, mirofish_result=None: {"score": 70.0, "avg_vcp_volume_ratio": 0.5},
    )
    probe = Probe().install(monkeypatch)
    out, _ = _replay(replay, {"A": a, "B": b})
    first = out["trades"][0]
    assert first["ticker"] == "A" and pd.Timestamp(first["exit_date"]) == a.index[202]
    assert [f["day"] for f in probe.fills].count(a.index[202]) == 0
    assert probe.fills[1]["day"] == a.index[203]


@st.composite
def trade_lists(draw, max_size: int = 12):
    n = draw(st.integers(1, max_size))
    base = date(2024, 1, 2)
    rows = []
    for i in range(n):
        entry = base + timedelta(days=draw(st.integers(0, 20)))
        hold = draw(st.integers(0, 10))
        rows.append(
            {
                "ticker": f"S{i}",
                "entry_date": entry.isoformat(),
                "exit_date": (entry + timedelta(days=hold)).isoformat(),
                "net_return": draw(money(-0.3, 0.4)),
                "stop_pct": draw(money(0.02, 0.15)),
                "signal_score": draw(money(0, 100)),
                "entry_fill": "next_open",
            }
        )
    return rows


def _simulate(trades, slots=3, size=0.2, risk=0.0):
    return backtest._simulate_portfolio_equity(
        trades,
        starting_equity=START_EQUITY,
        max_concurrent_positions=slots,
        position_size_pct=size,
        risk_per_trade_pct=risk,
    )


@prop(60)
@given(trades=trade_lists(), slots=st.integers(1, 5), size=money(0.05, 1.0), risk=st.sampled_from((0.0, 0.01)))
def test_aggregate_book_respects_capacity_and_reconciles(trades, slots, size, risk) -> None:
    sim = _simulate(trades, slots, size, risk)
    by_ticker = {t["ticker"]: t for t in trades}
    admitted = [by_ticker[r["ticker"]] for r in sim["admitted"]]
    assert len(admitted) + sim["capacity_filtered"] == len(trades)
    assert sim["peak_concurrent"] <= slots
    equity, win, loss = START_EQUITY, 0.0, 0.0
    open_rows: list[tuple[Any, float]] = []
    for t in admitted:
        due = [r for r in open_rows if r[0]["exit_date"] < t["entry_date"]]
        open_rows = [r for r in open_rows if r[0]["exit_date"] >= t["entry_date"]]
        for row, alloc in due:
            pnl = alloc * row["net_return"]
            equity += pnl
            win, loss = win + max(pnl, 0.0), loss + max(-pnl, 0.0)
        assert len(open_rows) < slots
        room = equity - sum(a for _r, a in open_rows)
        want = min(equity, equity * risk / t["stop_pct"]) if risk > 0 else equity * size
        alloc = min(want, room)
        assert alloc > 0
        open_rows.append((t, alloc))
    for row, alloc in open_rows:
        pnl = alloc * row["net_return"]
        equity += pnl
        win, loss = win + max(pnl, 0.0), loss + max(-pnl, 0.0)
    assert sim["ending_equity"] == pytest.approx(equity, rel=1e-9, abs=1e-6)
    if loss > 0:
        assert sim["profit_factor_dollar"] == pytest.approx(win / loss, abs=1e-4)
    else:
        assert sim["profit_factor_dollar"] is None


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------


@prop(12)
@given(frames=books(sessions=(3, 8)), drop=st.integers(1, 2))
def test_fills_land_on_the_next_available_session(replay, monkeypatch, frames, drop) -> None:  # noqa: F811
    _limits(monkeypatch)
    frames = dict(frames)
    frames["T0"] = frames["T0"].drop(index=frames["T0"].index[201 : 201 + drop])
    probe = Probe().install(monkeypatch)
    last = max(f.index[-1] for f in frames.values())
    first = frames["T0"].index[200]
    out, decisions = replay(frames, start=first.date().isoformat(), end=last.date().isoformat())
    assert out["execution_clock"] == "next_open_pending"
    for t in out.get("trades") or []:
        frame = frames[t["ticker"]]
        signal = pd.Timestamp(t["signal_date"])
        entry = pd.Timestamp(t["entry_date"])
        assert entry == frame.index[frame.index.get_loc(signal) + 1]
        assert t["entry_price"] == pytest.approx(float(frame.loc[entry, "open"]), abs=1e-4)
        assert pd.Timestamp(t["fill_at"]) > pd.Timestamp(t["decision_at"])
        assert pd.Timestamp(t["exit_date"]) >= entry
        assert pd.Timestamp(t["exit_date"]) <= last
    for snap in probe.sessions:
        for ticker, signal in snap["pending"].items():
            # A pending order survives a session only when that ticker had no bar.
            assert snap["day"] not in frames[ticker].index
            assert signal < snap["day"] and ticker not in snap["held"]
    diag = out["diagnostics"]
    assert diag["pending_orders_queued"] == len(decisions)
    assert diag["pending_orders_filled"] == diag["entries"] == out["total_trades"]


@prop(8)
@given(frames=books(min_names=2, max_names=2, sessions=(6, 9)), shock=money(0.3, 2.5), cut=st.integers(1, 3))
def test_future_execution_prices_do_not_move_earlier_state(replay, monkeypatch, frames, shock, cut) -> None:  # noqa: F811
    _limits(monkeypatch, slots=2)
    t = 200 + cut
    changed = {k: v.copy() for k, v in frames.items()}
    for frame in changed.values():
        frame.iloc[t + 1 :, :4] = (frame.iloc[t + 1 :, :4] * shock).round(2)
    left_probe = Probe().install(monkeypatch)
    left, left_dec = _replay(replay, frames)
    right_probe = Probe().install(monkeypatch)
    right, right_dec = _replay(replay, changed)
    ref = frames["T0"]
    cutoff = ref.index[t]
    assert left_dec and _upto(left_dec, _day(ref, t)) == _upto(right_dec, _day(ref, t))
    assert [s for s in left_probe.sessions if s["day"] <= cutoff] == [
        s for s in right_probe.sessions if s["day"] <= cutoff
    ]
    assert [f for f in left_probe.fills if f["day"] <= cutoff] == [f for f in right_probe.fills if f["day"] <= cutoff]
    lc, rc = _curve_map(left), _curve_map(right)
    for day in ref.index[200 : t + 1]:
        assert lc[day] == rc[day]


@prop(8)
@given(frames=books(min_names=2, max_names=2, sessions=(4, 6)), shock=money(0.5, 1.5))
def test_same_session_close_does_not_size_the_open_fill(replay, monkeypatch, frames, shock) -> None:  # noqa: F811
    _limits(monkeypatch, slots=2, size=0.08)
    frames = {k: v.copy() for k, v in frames.items()}
    # T1 signals one session after T0, so T1 fills while T0 is held.
    t1 = frames["T1"]
    t1.iloc[0, t1.columns.get_loc("volume")] = 123.0
    monkeypatch.setattr(backtest, "is_stage_2", lambda w, _sd: not (len(w) == 201 and w["volume"].iloc[0] == 123.0))

    changed = {k: v.copy() for k, v in frames.items()}
    for frame in changed.values():
        col = frame.columns.get_loc("close")
        frame.iloc[202, col] = round(float(frame.iloc[202, col]) * shock, 2)
    left = Probe().install(monkeypatch)
    _replay(replay, frames)
    right = Probe().install(monkeypatch)
    _replay(replay, changed)
    day = t1.index[202]
    lf = [f for f in left.fills if f["day"] <= day]
    rf = [f for f in right.fills if f["day"] <= day]
    assert lf == rf


@prop(10)
@given(frames=books(min_names=2, max_names=2, sessions=(4, 6)))
def test_pending_orders_are_not_completed_trades(replay, monkeypatch, frames) -> None:  # noqa: F811
    _limits(monkeypatch)
    frames = dict(frames)
    ref = frames["T1"]
    frames["T0"] = frames["T0"].iloc[:201].copy()
    probe = Probe().install(monkeypatch)
    seen: list[int] = []
    monkeypatch.setattr(backtest, "_prepare_context", lambda *a, **k: _ctx(frames))
    out = backtest._run_backtest_core(
        tickers=list(frames),
        start_date=_day(ref, 200),
        end_date=_day(ref, -1),
        slippage_bps_per_side=0.0,
        fee_per_share=0.0,
        min_fee_per_order=0.0,
        include_all_trades=True,
        intelligence_overlay=BacktestIntelligenceConfig.all_off(),
        on_progress=lambda p: seen.append(p["progress"]["closed"]),
    )
    assert all(t["ticker"] == "T1" for t in out["trades"])
    assert all("T0" in s["pending"] and "T0" not in s["held"] for s in probe.sessions[1:])
    for snap in probe.sessions:
        done = [t for t in out["trades"] if t["exit_reason"] != "final_liquidation"]
        assert snap["closed"] == sum(1 for t in done if pd.Timestamp(t["exit_date"]) <= snap["day"])
    assert seen == sorted(seen) and seen[-1] == out["total_trades"]
    assert out["diagnostics"]["pending_orders_cancelled_no_session"] >= 1


_BAD_PRICE = st.sampled_from((0.0, -0.0, -1.0, -50.0, float("nan"), float("inf"), float("-inf")))


@prop(10)
@given(base=cents(20, 200), bad=_BAD_PRICE)
@example(base=100.0, bad=float("nan"))
def test_invalid_open_creates_no_position(replay, monkeypatch, base, bad) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(204, open_px=base, close_px=base)
    frame.iloc[201, frame.columns.get_loc("open")] = bad
    probe = Probe().install(monkeypatch)
    out, _ = _replay(replay, {"AAA": frame})
    assert out["diagnostics"]["pending_orders_cancelled_invalid_open"] == 1
    assert all(f["day"] != frame.index[201] for f in probe.fills)
    snap = probe.sessions[1]
    assert snap["day"] == frame.index[201] and snap["cash"] == START_EQUITY and snap["held"] == {}
    assert backtest.resolve_session_open_fill(frame, 201) is None
    assert backtest.resolve_entry_fill(frame, 200, "next_open") is None


@prop(10)
@given(base=cents(20, 200), bad=_BAD_PRICE, at=st.integers(202, 204))
@example(base=100.0, bad=0.0, at=202)
@example(base=100.0, bad=float("nan"), at=204)
def test_invalid_close_is_never_an_exit_price(replay, monkeypatch, base, bad, at) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(205, open_px=base, close_px=base)
    frame.iloc[at, frame.columns.get_loc("close")] = bad
    out, _ = _replay(replay, {"AAA": frame})
    assert out["trades"]
    for t in out["trades"]:
        assert math.isfinite(t["exit_price"]) and t["exit_price"] > 0
        assert math.isfinite(t["net_return"])
    assert out["portfolio_summary"]["ending_equity"] == pytest.approx(START_EQUITY)
    assert all(math.isfinite(r["equity"]) for r in out["equity_curve"])


@prop(8)
@given(base=cents(20, 200), bad=st.sampled_from((float("inf"), float("nan"))))
def test_non_finite_volume_does_not_abort_the_replay(replay, monkeypatch, base, bad) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(204, open_px=base, close_px=base)
    frame.iloc[200, frame.columns.get_loc("volume")] = bad
    out, _ = _replay(replay, {"AAA": frame})
    assert math.isfinite(out["portfolio_summary"]["ending_equity"])
    for t in out.get("trades") or []:
        assert t["qty_estimate"] > 0


@prop(40)
@given(trades=trade_lists(max_size=4), bad=st.sampled_from((float("nan"), float("inf"), float("-inf"))))
def test_aggregate_book_ignores_non_finite_returns(trades, bad) -> None:
    poisoned = [*trades, {**trades[0], "ticker": "BAD", "net_return": bad}]
    sim = _simulate(poisoned)
    assert math.isfinite(sim["ending_equity"])
    assert "BAD" not in {r["ticker"] for r in sim["admitted"]}
    assert sim == _simulate(trades)


@prop(8)
@given(frames=books(sessions=(3, 7)), slots=st.integers(1, 3))
def test_replay_is_deterministic(replay, monkeypatch, frames, slots) -> None:  # noqa: F811
    _limits(monkeypatch, slots=slots)
    left, left_dec = _replay(replay, frames)
    right, right_dec = _replay(replay, {k: v.copy() for k, v in frames.items()})
    assert left_dec == right_dec
    assert json.dumps(left, sort_keys=True, default=str) == json.dumps(right, sort_keys=True, default=str)


@prop(40)
@given(trades=trade_lists(), data=st.data())
def test_aggregate_book_ignores_input_order(trades, data) -> None:
    shuffled = data.draw(st.permutations(trades))
    assert _simulate(list(shuffled)) == _simulate(trades)


@prop(6)
@given(s=st.integers(0, 10_000))
def test_real_context_replay_is_deterministic(replay, monkeypatch, s) -> None:  # noqa: F811
    _limits(monkeypatch)
    frames = {"AAA": _trend(206, seed=s), "BBB": _trend(206, seed=s + 1)}
    left, _ = _replay(replay, frames, real_context=True)
    right, _ = _replay(replay, dict(reversed(list(frames.items()))), real_context=True)
    assert json.dumps(left, sort_keys=True, default=str) == json.dumps(right, sort_keys=True, default=str)
