"""Resting-stop fills, explicit stop models, and the IWM 200-day regime gate."""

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
from config import (  # noqa: E402
    get_backtest_regime_ticker,
    get_backtest_stop_eval_mode,
    get_backtest_stop_model,
)
from tests.test_backtest_event_driven import _install_common_monkeypatches, _price_df  # noqa: E402


def _ohlc_frame(
    rows: list[tuple[float, float, float, float]],
    *,
    start: str = "2024-01-02",
) -> pd.DataFrame:
    idx = pd.bdate_range(start, periods=len(rows))
    opens, highs, lows, closes = zip(*rows)
    return pd.DataFrame(
        {
            "open": list(opens),
            "high": list(highs),
            "low": list(lows),
            "close": list(closes),
            "volume": [1_000_000.0] * len(rows),
        },
        index=idx,
    )


def test_default_stop_eval_mode_is_resting(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BACKTEST_STOP_EVAL_MODE", raising=False)
    assert get_backtest_stop_eval_mode(tmp_path) == "resting"
    monkeypatch.setenv("BACKTEST_STOP_EVAL_MODE", "close_only")
    assert get_backtest_stop_eval_mode(tmp_path) == "close_only"


def test_default_regime_ticker_is_iwm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BACKTEST_REGIME_TICKER", raising=False)
    assert get_backtest_regime_ticker(tmp_path) == "IWM"
    monkeypatch.setenv("BACKTEST_REGIME_TICKER", "SPY")
    assert get_backtest_regime_ticker(tmp_path) == "SPY"


def test_resting_stop_fills_at_stop_when_low_breaches_and_close_recovers() -> None:
    # Entry 100, 10% stop = 90. Day 1 low 89, close recovers to 99.
    frame = _ohlc_frame(
        [
            (100.0, 101.0, 99.0, 100.0),
            (99.0, 100.0, 89.0, 99.0),
            (99.0, 100.0, 98.0, 99.5),
        ]
    )
    price, when, reason = backtest._simulate_exit(
        frame,
        0,
        2,
        0.10,
        min_hold_before_trail=0,
        entry_price=100.0,
        stop_eval_mode="resting",
    )
    assert reason == "resting_stop"
    assert price == pytest.approx(90.0)
    assert pd.Timestamp(when) == frame.index[1]


def test_gap_through_stop_fills_at_open() -> None:
    frame = _ohlc_frame(
        [
            (100.0, 101.0, 99.0, 100.0),
            (85.0, 86.0, 84.0, 85.5),
            (85.0, 86.0, 84.0, 85.0),
        ]
    )
    price, when, reason = backtest._simulate_exit(
        frame,
        0,
        2,
        0.10,
        min_hold_before_trail=0,
        entry_price=100.0,
        stop_eval_mode="resting",
    )
    assert reason == "gap_through_stop"
    assert price == pytest.approx(85.0)
    assert pd.Timestamp(when) == frame.index[1]


def test_close_only_ignores_intraday_low_that_recovers_by_close() -> None:
    frame = _ohlc_frame(
        [
            (100.0, 101.0, 99.0, 100.0),
            (99.0, 100.0, 50.0, 99.0),
            (98.0, 99.0, 97.0, 98.0),
            (97.0, 98.0, 96.0, 97.0),
        ]
    )
    price, when, reason = backtest._simulate_exit(
        frame,
        0,
        3,
        0.10,
        min_hold_before_trail=0,
        entry_price=100.0,
        stop_eval_mode="close_only",
    )
    assert reason == "time_exit"
    assert price == pytest.approx(97.0)
    assert pd.Timestamp(when) == frame.index[-1]


def test_stop_models_set_expected_stop_pct(monkeypatch: pytest.MonkeyPatch) -> None:
    frame = _ohlc_frame([(100.0, 101.0, 99.0, 100.0)] * 5)
    frame["atr_14"] = 2.0
    monkeypatch.setenv("BACKTEST_STOP_MODEL", "tier1_25")
    assert backtest._resolve_stop_pct_for_entry(frame, 4) == pytest.approx(0.25)
    monkeypatch.setenv("BACKTEST_STOP_MODEL", "tiers2_4_12")
    assert backtest._resolve_stop_pct_for_entry(frame, 4) == pytest.approx(0.12)
    monkeypatch.setenv("BACKTEST_STOP_MODEL", "adaptive_5_12")
    monkeypatch.setenv("ADAPTIVE_STOP_ENABLED", "true")
    adaptive = backtest._resolve_stop_pct_for_entry(frame, 4)
    assert 0.05 <= adaptive <= 0.12
    assert get_backtest_stop_model() == "adaptive_5_12"


def _regime_frame(closes: list[float], start: str = "2020-01-01") -> pd.DataFrame:
    idx = pd.date_range(start, periods=len(closes), freq="B")
    return pd.DataFrame(
        {
            "open": closes,
            "high": [c + 1.0 for c in closes],
            "low": [c - 1.0 for c in closes],
            "close": closes,
            "volume": [1_000_000.0] * len(closes),
        },
        index=idx,
    )


def _run_with_regime(monkeypatch: pytest.MonkeyPatch, sector_perf: dict[str, pd.DataFrame]) -> dict:
    _install_common_monkeypatches(monkeypatch)
    monkeypatch.setattr(backtest, "get_backtest_entry_fill", lambda _sd=None: "same_close")
    df = _price_df([100.0] * 230)
    ctx = backtest.BacktestContext(
        watchlist=["AAA"],
        price_data={"AAA": df},
        sector_etf_by_ticker={},
        sector_perf=sector_perf,
        excluded_tickers=[],
        data_integrity={},
        history_meta_by_ticker={},
    )
    monkeypatch.setattr(backtest, "_prepare_context", lambda *args, **kwargs: ctx)
    monkeypatch.setattr(
        backtest,
        "_run_mirofish_for_entry",
        lambda ticker, _window, skill_dir=None: {"conviction_score": 60.0},
    )
    return backtest._run_backtest_core(
        tickers=["AAA"],
        start_date="2020-01-01",
        end_date="2020-12-31",
        include_all_trades=True,
        intelligence_overlay=BacktestIntelligenceConfig.all_off(),
    )


def test_default_regime_gate_uses_iwm_above_200d(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BACKTEST_REGIME_TICKER", raising=False)
    iwm_bull = _regime_frame([100.0 + i * 0.2 for i in range(230)])
    spy_bear = _regime_frame([200.0 - i * 0.2 for i in range(230)])
    out = _run_with_regime(monkeypatch, {"IWM": iwm_bull, "SPY": spy_bear})
    assert out.get("regime_ticker") == "IWM"
    assert int((out.get("diagnostics") or {}).get("entries") or 0) >= 1
    trades = out.get("trades") or []
    assert trades
    assert trades[0].get("regime_ticker") == "IWM"
    assert trades[0].get("stop_eval_mode") == "resting"


def test_iwm_below_200d_blocks_entries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BACKTEST_REGIME_TICKER", raising=False)
    iwm_bear = _regime_frame([200.0 - i * 0.2 for i in range(230)])
    spy_bull = _regime_frame([100.0 + i * 0.2 for i in range(230)])
    out = _run_with_regime(monkeypatch, {"IWM": iwm_bear, "SPY": spy_bull})
    assert out.get("regime_ticker") == "IWM"
    assert int((out.get("diagnostics") or {}).get("regime_blocked") or 0) > 0
    assert int(out.get("total_trades") or 0) == 0
    assert not (out.get("trades") or [])
