"""Next-open execution chronology for the portfolio replay.

Signal close queues a pending order. Cash, slots, and positions move only
when that order fills at a later session open.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import backtest  # noqa: E402
from backtest_intelligence import BacktestIntelligenceConfig  # noqa: E402
from tests.test_backtest_event_driven import _install_common_monkeypatches  # noqa: E402


def _ohlc(
    n: int = 230,
    *,
    open_px: float = 80.0,
    close_px: float = 100.0,
    start: str = "2020-01-01",
) -> pd.DataFrame:
    idx = pd.date_range(start, periods=n, freq="B")
    return pd.DataFrame(
        {
            "open": [open_px] * n,
            "high": [max(open_px, close_px) + 1.0] * n,
            "low": [min(open_px, close_px) - 1.0] * n,
            "close": [close_px] * n,
            "volume": [1_000_000.0] * n,
            "avg_vol_50": [1_000_000.0] * n,
            "sma_50": [close_px] * n,
        },
        index=idx,
    )


def _ctx(frames: dict[str, pd.DataFrame]) -> backtest.BacktestContext:
    return backtest.BacktestContext(
        watchlist=list(frames),
        price_data=frames,
        sector_etf_by_ticker={},
        sector_perf={},
        excluded_tickers=[],
        data_integrity={},
        history_meta_by_ticker={},
    )


def _run(monkeypatch, frames: dict[str, pd.DataFrame], **kwargs):
    starting_equity = kwargs.pop("starting_equity", None)
    max_positions = kwargs.pop("max_positions", None)
    _install_common_monkeypatches(monkeypatch)
    monkeypatch.setattr(backtest, "get_backtest_entry_fill", lambda _sd=None: "next_open")
    if starting_equity is not None:
        monkeypatch.setattr(backtest, "get_backtest_portfolio_starting_equity", lambda _sd: float(starting_equity))
    if max_positions is not None:
        monkeypatch.setattr(backtest, "get_backtest_portfolio_max_positions", lambda _sd: int(max_positions))
    monkeypatch.setattr(backtest, "_prepare_context", lambda *args, **kw: _ctx(frames))
    monkeypatch.setattr(
        backtest,
        "_run_mirofish_for_entry",
        lambda ticker, _window, skill_dir=None: {
            "conviction_score": 80.0 if ticker == "AAA" else 20.0
        },
    )
    params = {
        "tickers": list(frames),
        "start_date": "2020-01-01",
        "end_date": "2020-12-31",
        "slippage_bps_per_side": 0.0,
        "fee_per_share": 0.0,
        "min_fee_per_order": 0.0,
        "include_all_trades": True,
        "intelligence_overlay": BacktestIntelligenceConfig.all_off(),
    }
    params.update(kwargs)
    return backtest._run_backtest_core(**params)


def _curve_map(out: dict) -> dict[pd.Timestamp, float]:
    mapped: dict[pd.Timestamp, float] = {}
    for row in out.get("equity_curve") or []:
        stamp = row.get("date")
        if not stamp:
            continue
        mapped[pd.Timestamp(stamp).normalize()] = float(row["equity"])
    return mapped


def test_monday_signal_fills_tuesday_open_without_signal_day_booking(monkeypatch) -> None:
    df = _ohlc()
    monday = pd.Timestamp(df.index[200]).normalize()
    tuesday = pd.Timestamp(df.index[201]).normalize()
    out = _run(monkeypatch, {"AAA": df})
    trades = out.get("trades") or []
    assert trades
    trade = trades[0]
    assert out["execution_clock"] == "next_open_pending"
    assert pd.Timestamp(trade["entry_date"]).normalize() > pd.Timestamp(trade["signal_date"]).normalize()
    assert pd.Timestamp(trade["entry_date"]).normalize() == (
        pd.Timestamp(trade["signal_date"]).normalize() + pd.tseries.offsets.BDay(1)
    )
    assert monday <= pd.Timestamp(trade["signal_date"]).normalize()
    assert tuesday <= pd.Timestamp(trade["entry_date"]).normalize()
    assert float(trade["entry_price"]) == 80.0
    curve = _curve_map(out)
    signal_day = pd.Timestamp(trade["signal_date"]).normalize()
    fill_day = pd.Timestamp(trade["entry_date"]).normalize()
    assert curve[signal_day] == pytest.approx(100_000.0)
    assert fill_day in curve
    assert curve[fill_day] != pytest.approx(100_000.0)
    diag = out.get("diagnostics") or {}
    assert int(diag.get("pending_orders_queued") or 0) >= 1
    assert int(diag.get("pending_orders_filled") or 0) >= 1


def test_friday_signal_fills_monday_open(monkeypatch) -> None:
    df = _ohlc()
    friday_idx = next(i for i, ts in enumerate(df.index) if i >= 200 and pd.Timestamp(ts).weekday() == 4)
    monday = pd.Timestamp(df.index[friday_idx + 1]).normalize()
    assert pd.Timestamp(df.index[friday_idx]).weekday() == 4
    assert monday.weekday() == 0
    out = _run(
        monkeypatch,
        {"AAA": df},
        start_date=pd.Timestamp(df.index[friday_idx]).date().isoformat(),
        end_date=pd.Timestamp(df.index[min(friday_idx + 8, len(df) - 1)]).date().isoformat(),
    )
    trades = out.get("trades") or []
    assert trades
    trade = trades[0]
    assert pd.Timestamp(trade["signal_date"]).normalize() == pd.Timestamp(df.index[friday_idx]).normalize()
    assert pd.Timestamp(trade["entry_date"]).normalize() == monday
    assert float(trade["entry_price"]) == 80.0


def test_holiday_gap_fills_next_available_session(monkeypatch) -> None:
    df = _ohlc()
    signal_idx = 200
    holiday = df.index[signal_idx + 1]
    gapped = df.drop(index=holiday)
    out = _run(monkeypatch, {"AAA": gapped})
    trades = out.get("trades") or []
    assert trades
    trade = trades[0]
    assert pd.Timestamp(trade["signal_date"]).normalize() == pd.Timestamp(df.index[signal_idx]).normalize()
    assert pd.Timestamp(trade["entry_date"]).normalize() == pd.Timestamp(df.index[signal_idx + 2]).normalize()
    curve = _curve_map(out)
    assert curve[pd.Timestamp(df.index[signal_idx]).normalize()] == pytest.approx(100_000.0)


def test_missing_next_session_bar_waits_for_later_bar(monkeypatch) -> None:
    df = _ohlc()
    missing = df.index[201]
    gapped = df.drop(index=missing)
    out = _run(monkeypatch, {"AAA": gapped})
    trade = (out.get("trades") or [None])[0]
    assert trade is not None
    assert pd.Timestamp(trade["entry_date"]).normalize() == pd.Timestamp(df.index[202]).normalize()


def test_simultaneous_signals_compete_at_the_fill_open(monkeypatch) -> None:
    frames = {"AAA": _ohlc(), "BBB": _ohlc()}
    _install_common_monkeypatches(monkeypatch)
    monkeypatch.setattr(backtest, "get_backtest_entry_fill", lambda _sd=None: "next_open")
    monkeypatch.setattr(backtest, "get_backtest_portfolio_max_positions", lambda _sd: 1)
    monkeypatch.setattr(backtest, "_prepare_context", lambda *args, **kw: _ctx(frames))
    monkeypatch.setattr(
        backtest,
        "_run_mirofish_for_entry",
        lambda ticker, _window, skill_dir=None: {"conviction_score": 80.0 if ticker == "AAA" else 20.0},
    )
    monkeypatch.setattr(
        backtest,
        "compute_signal_components",
        lambda _window, mirofish_conviction=None, mirofish_result=None: {
            "score": float(mirofish_conviction or 0.0),
            "avg_vcp_volume_ratio": 0.55,
        },
    )
    out = backtest._run_backtest_core(
        tickers=["AAA", "BBB"],
        start_date="2020-01-01",
        end_date="2020-12-31",
        slippage_bps_per_side=0.0,
        fee_per_share=0.0,
        min_fee_per_order=0.0,
        include_all_trades=True,
        intelligence_overlay=BacktestIntelligenceConfig.all_off(),
    )
    trades = out.get("trades") or []
    assert trades
    assert trades[0]["ticker"] == "AAA"
    first_signal = pd.Timestamp(trades[0]["signal_date"]).normalize()
    curve = _curve_map(out)
    assert curve[first_signal] == pytest.approx(100_000.0)


def test_insufficient_capital_at_execution_cancels_fill(monkeypatch) -> None:
    df = _ohlc(open_px=100.0, close_px=100.0)
    out = _run(monkeypatch, {"AAA": df}, starting_equity=50.0)
    assert not (out.get("trades") or [])
    diag = out.get("diagnostics") or {}
    assert int(diag.get("pending_orders_queued") or 0) >= 1
    assert int(diag.get("pending_orders_filled") or 0) == 0
    curve = _curve_map(out)
    assert all(value == pytest.approx(50.0) for value in curve.values())


def test_opening_gap_sizes_from_the_fill_open_not_the_signal_close(monkeypatch) -> None:
    df = _ohlc(open_px=100.0, close_px=100.0)
    df.iloc[201:, df.columns.get_loc("open")] = 150.0
    df.iloc[201:, df.columns.get_loc("high")] = 151.0
    out = _run(monkeypatch, {"AAA": df})
    trade = (out.get("trades") or [None])[0]
    assert trade is not None
    assert float(trade["entry_price"]) == 150.0
    qty_at_gap = int(trade["qty_estimate"])
    cheap = _ohlc(open_px=100.0, close_px=100.0)
    cheap_out = _run(monkeypatch, {"AAA": cheap})
    cheap_trade = (cheap_out.get("trades") or [None])[0]
    assert cheap_trade is not None
    assert int(cheap_trade["qty_estimate"]) > qty_at_gap
    curve = _curve_map(out)
    assert curve[pd.Timestamp(trade["signal_date"]).normalize()] == pytest.approx(100_000.0)


def test_invalid_open_cancels_pending_order(monkeypatch) -> None:
    df = _ohlc()
    df.iloc[201, df.columns.get_loc("open")] = 0.0
    out = _run(monkeypatch, {"AAA": df})
    trades = out.get("trades") or []
    diag = out.get("diagnostics") or {}
    assert int(diag.get("pending_orders_cancelled_invalid_open") or 0) >= 1
    if trades:
        assert pd.Timestamp(trades[0]["entry_date"]).normalize() != pd.Timestamp(df.index[201]).normalize()


def test_same_session_stop_after_valid_open_fill(monkeypatch) -> None:
    df = _ohlc(open_px=100.0, close_px=100.0)
    df.iloc[201, df.columns.get_loc("close")] = 90.0
    df.iloc[201, df.columns.get_loc("low")] = 89.0
    out = _run(monkeypatch, {"AAA": df})
    trades = out.get("trades") or []
    assert trades
    trade = trades[0]
    assert pd.Timestamp(trade["entry_date"]).normalize() == pd.Timestamp(df.index[201]).normalize()
    assert pd.Timestamp(trade["exit_date"]).normalize() == pd.Timestamp(df.index[201]).normalize()
    assert str(trade["exit_reason"]) in {"trailing_stop", "gap_through_stop"}


def test_signal_day_equity_ignores_future_open(monkeypatch) -> None:
    base = _ohlc()
    crashed = base.copy()
    crashed.iloc[201:, crashed.columns.get_loc("open")] = 1.0
    crashed.iloc[201:, crashed.columns.get_loc("low")] = 0.5
    left = _run(monkeypatch, {"AAA": base})
    right = _run(monkeypatch, {"AAA": crashed})
    left_trade = (left.get("trades") or [None])[0]
    right_trade = (right.get("trades") or [None])[0]
    assert left_trade is not None and right_trade is not None
    signal_day = pd.Timestamp(left_trade["signal_date"]).normalize()
    assert _curve_map(left)[signal_day] == pytest.approx(100_000.0)
    assert _curve_map(right)[signal_day] == pytest.approx(100_000.0)
    assert float(left_trade["entry_price"]) == 80.0
    assert float(right_trade["entry_price"]) == 1.0


def test_duplicate_replay_is_stable(monkeypatch) -> None:
    df = _ohlc()
    first = _run(monkeypatch, {"AAA": df})
    second = _run(monkeypatch, {"AAA": df})
    assert first.get("total_trades") == second.get("total_trades")
    assert first.get("diagnostics", {}).get("pending_orders_filled") == second.get("diagnostics", {}).get(
        "pending_orders_filled"
    )
    left = first.get("trades") or []
    right = second.get("trades") or []
    assert [t["entry_date"] for t in left] == [t["entry_date"] for t in right]
    assert [t["entry_price"] for t in left] == [t["entry_price"] for t in right]


def test_end_of_backtest_signal_without_fill_session_is_cancelled(monkeypatch) -> None:
    df = _ohlc()
    signal_day = pd.Timestamp(df.index[200]).date().isoformat()
    out = _run(monkeypatch, {"AAA": df}, start_date=signal_day, end_date=signal_day)
    assert not (out.get("trades") or [])
    diag = out.get("diagnostics") or {}
    queued = int(diag.get("pending_orders_queued") or 0)
    cancelled = int(diag.get("pending_orders_cancelled_no_session") or 0)
    assert queued >= 1
    assert cancelled >= 1
    curve = _curve_map(out)
    if curve:
        assert all(value == pytest.approx(100_000.0) for value in curve.values())


def test_sliced_last_bar_queues_then_cancels_without_future_bars(monkeypatch) -> None:
    df = _ohlc()
    signal_idx = 200
    sliced = df.iloc[: signal_idx + 1].copy()
    signal_day = pd.Timestamp(sliced.index[-1]).date().isoformat()
    out = _run(monkeypatch, {"AAA": sliced}, start_date=signal_day, end_date=signal_day)
    assert not (out.get("trades") or [])
    diag = out.get("diagnostics") or {}
    assert int(diag.get("pending_orders_queued") or 0) >= 1
    assert int(diag.get("pending_orders_cancelled_no_session") or 0) >= 1
    curve = _curve_map(out)
    if curve:
        assert all(value == pytest.approx(100_000.0) for value in curve.values())
