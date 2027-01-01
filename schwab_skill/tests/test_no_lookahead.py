"""Future bars must not change signals or decisions at or before a fixed date.

These tests do not retune gates. If a strategy function reads past ``t``,
the test should fail. The next-open portfolio clock must keep cash and
positions unchanged until the fill session.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from backtest import _evaluate_backtest_entry_admit, _simulate_exit, resolve_entry_fill
from core.conviction_paper import evaluate_symbol as evaluate_conviction
from core.setup_rule_search import baseline_report
from core.swing_paper import evaluate_symbol as evaluate_swing
from core.tab_agent_book import stop_fill, walk_long_position
from stage_analysis import check_vcp_volume, compute_signal_components, is_stage_2, stage2_mask
from webapp.backtest_hub import result_metrics_summary, sample_split_disclosure


def _frame(n: int = 280) -> pd.DataFrame:
    idx = pd.bdate_range("2020-01-02", periods=n)
    close = np.linspace(20.0, 80.0, n)
    return pd.DataFrame(
        {
            "open": close - 0.2,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": np.full(n, 150_000.0),
        },
        index=idx,
    )


def _crash_after(frame: pd.DataFrame, t: int) -> pd.DataFrame:
    out = frame.copy()
    out.iloc[t + 1 :, out.columns.get_loc("open")] = 1.0
    out.iloc[t + 1 :, out.columns.get_loc("high")] = 1.2
    out.iloc[t + 1 :, out.columns.get_loc("low")] = 0.5
    out.iloc[t + 1 :, out.columns.get_loc("close")] = 1.0
    out.iloc[t + 1 :, out.columns.get_loc("volume")] = 1.0
    return out


def test_stage2_mask_ignores_bars_after_t() -> None:
    frame = _frame()
    t = 250
    kwargs = {"pct_min_override": 0.75, "sma_upward_days_override": 5}
    prefix = stage2_mask(frame.iloc[: t + 1], **kwargs)
    full = stage2_mask(frame, **kwargs)
    crashed = stage2_mask(_crash_after(frame, t), **kwargs)
    assert prefix.tolist() == full[: t + 1].tolist()
    assert prefix.tolist() == crashed[: t + 1].tolist()
    assert bool(prefix[-1]) is True


def test_stage2_last_bar_uses_that_bar() -> None:
    frame = _frame()
    t = 250
    kwargs = {"pct_min_override": 0.75, "sma_upward_days_override": 5}
    prefix = frame.iloc[: t + 1].copy()
    assert is_stage_2(prefix, **kwargs) is True
    prefix.iloc[-1, prefix.columns.get_loc("close")] = 1.0
    prefix.iloc[-1, prefix.columns.get_loc("high")] = 1.2
    assert is_stage_2(prefix, **kwargs) is False


def test_vcp_and_score_ignore_bars_after_t() -> None:
    frame = _frame()
    t = 250
    prefix = frame.iloc[: t + 1]
    crashed_prefix = _crash_after(frame, t).iloc[: t + 1]
    assert check_vcp_volume(prefix, exclude_last_bars=0) == check_vcp_volume(crashed_prefix, exclude_last_bars=0)
    left = compute_signal_components(prefix)
    right = compute_signal_components(crashed_prefix)
    assert left["score"] == right["score"]
    assert left["pts_52w"] == right["pts_52w"]


def test_backtest_entry_admit_ignores_bars_after_t() -> None:
    frame = _frame()
    t = 250
    day = pd.Timestamp(frame.index[t])
    skill = Path(__file__).resolve().parents[1]
    left = _evaluate_backtest_entry_admit(
        frame.iloc[: t + 1],
        skill_dir=skill,
        entry_family="stage2",
        strategy_ids=None,
        day_ts=day,
        diagnostics={},
    )
    right = _evaluate_backtest_entry_admit(
        _crash_after(frame, t).iloc[: t + 1],
        skill_dir=skill,
        entry_family="stage2",
        strategy_ids=None,
        day_ts=day,
        diagnostics={},
    )
    assert left.admitted == right.admitted
    assert left.stage2_ok == right.stage2_ok
    assert left.family == right.family


def test_next_open_portfolio_clock_does_not_book_on_the_signal_day(monkeypatch) -> None:
    """Pending next-open intents must not move cash or positions on the signal day."""
    import pandas as pd

    from tests.test_next_open_clock import _curve_map, _ohlc, _run

    out = _run(monkeypatch, {"AAA": _ohlc()})
    trades = out.get("trades") or []
    assert trades
    trade = trades[0]
    assert out.get("execution_clock") == "next_open_pending"
    signal_day = pd.Timestamp(trade["signal_date"]).normalize()
    fill_day = pd.Timestamp(trade["entry_date"]).normalize()
    assert fill_day > signal_day
    curve = _curve_map(out)
    assert curve[signal_day] == 100_000.0
    assert curve[fill_day] != 100_000.0
    diag = out.get("diagnostics") or {}
    assert int(diag.get("pending_orders_queued") or 0) >= 1
    assert int(diag.get("pending_orders_filled") or 0) >= 1


def test_entry_fill_does_not_read_past_the_fill_bar() -> None:
    frame = _frame(40)
    signal_idx = 10
    base = resolve_entry_fill(frame, signal_idx, "next_open")
    assert base is not None
    crashed = _crash_after(frame, int(base["fill_idx"]))
    again = resolve_entry_fill(crashed, signal_idx, "next_open")
    assert again is not None
    assert again["entry_price"] == base["entry_price"]
    assert again["fill_idx"] == base["fill_idx"]


def test_portfolio_replay_stop_uses_the_close_not_an_intraday_touch() -> None:
    """Documented fill rule: this replay does not fill because the low touched the stop."""
    idx = pd.bdate_range("2024-01-02", periods=4)
    frame = pd.DataFrame(
        {
            "open": [100.0, 99.0, 98.0, 97.0],
            "high": [101.0, 100.0, 99.0, 98.0],
            "low": [99.0, 50.0, 97.0, 96.0],
            "close": [100.0, 99.0, 98.0, 97.0],
            "volume": [1_000.0, 1_000.0, 1_000.0, 1_000.0],
        },
        index=idx,
    )
    price, when, reason = _simulate_exit(
        frame,
        0,
        3,
        0.10,
        min_hold_before_trail=0,
        entry_price=100.0,
        stop_eval_mode="close_only",
    )
    assert reason == "time_exit"
    assert price == 97.0
    assert pd.Timestamp(when) == idx[-1]


def test_conviction_and_swing_paper_ignore_bars_after_asof() -> None:
    frame = _frame()
    t = 260
    asof = pd.Timestamp(frame.index[t]).date().isoformat()
    crashed = _crash_after(frame, t)
    conviction = evaluate_conviction("AAPL", frame, asof)
    conviction_crashed = evaluate_conviction("AAPL", crashed, asof)
    assert conviction["paper_entry"] == conviction_crashed["paper_entry"]
    assert conviction["reject_reason"] == conviction_crashed["reject_reason"]
    assert conviction.get("close") == conviction_crashed.get("close")
    swing = evaluate_swing("AAPL", frame, asof)
    swing_crashed = evaluate_swing("AAPL", crashed, asof)
    assert swing["qualified"] == swing_crashed["qualified"]
    assert swing["reject_reason"] == swing_crashed["reject_reason"]
    assert swing.get("close") == swing_crashed.get("close")


def test_tab_agent_walk_ignores_bars_after_the_horizon() -> None:
    frame = _frame(30)
    signal = pd.Timestamp(frame.index[5]).date().isoformat()
    base = walk_long_position(frame, signal_date=signal, horizon_days=3, stop_price=None)
    crashed = _crash_after(frame, 5 + 3)
    again = walk_long_position(crashed, signal_date=signal, horizon_days=3, stop_price=None)
    assert base is not None and again is not None
    assert base["entry_price"] == again["entry_price"]
    assert base["exit_price"] == again["exit_price"]
    assert base["gross_return"] == again["gross_return"]


def test_tab_agent_stop_fills_when_the_low_touches_the_stop() -> None:
    """Documented fill rule for the tab-agent book, not the portfolio replay."""
    idx = pd.bdate_range("2024-01-02", periods=3)
    frame = pd.DataFrame(
        {
            "open": [100.0, 99.0, 98.0],
            "high": [101.0, 100.0, 99.0],
            "low": [99.0, 90.0, 97.0],
            "close": [100.0, 98.0, 97.5],
            "volume": [1.0, 1.0, 1.0],
        },
        index=idx,
    )
    # Signal on the first bar. The next session's low touches 95 while the close does not.
    walked = walk_long_position(
        frame,
        signal_date=pd.Timestamp(idx[0]).date().isoformat(),
        horizon_days=2,
        stop_price=95.0,
    )
    assert walked is not None
    assert walked["stopped"] is True
    assert walked["exit_price"] == stop_fill(95.0, 99.0)
    assert walked["stop_fill"] == "min_stop_open"


def test_backtest_summary_does_not_pretend_to_split_samples() -> None:
    disclosure = sample_split_disclosure(
        {"start_date": "2020-01-01", "end_date": "2020-12-31", "entry_fill": "next_open"}
    )
    assert disclosure["separated"] is False
    assert disclosure["in_sample"] is None
    assert disclosure["out_of_sample"] is None
    assert disclosure["stop_fill"] == "gap_open_else_close"
    summary = result_metrics_summary(
        {
            "total_trades": 3,
            "start_date": "2020-01-01",
            "end_date": "2020-12-31",
            "entry_fill": "next_open",
        }
    )
    assert summary is not None
    assert summary["sample_split"]["separated"] is False


def test_setup_rule_baseline_reports_discovery_and_oos_separately() -> None:
    frame = pd.DataFrame(
        {
            "net_return": [0.10, -0.05, 0.20],
            "r_multiple": [1.0, -0.5, 2.0],
            "entry_day": np.array(["2021-06-01", "2021-12-01", "2022-03-01"], dtype="datetime64[D]"),
            "exit_day": np.array(["2021-07-01", "2022-01-15", "2022-04-01"], dtype="datetime64[D]"),
        }
    )
    report = baseline_report(frame)
    assert report["discovery"]["n"] == 2
    assert report["oos"]["n"] == 1
    assert report["all"]["n"] == 3
