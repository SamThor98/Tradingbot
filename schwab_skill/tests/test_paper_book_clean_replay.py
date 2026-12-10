"""Clean paper-book replay: next open, gap stop, liquidity, PIT, and the gate."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from core.paper_book_lock import load_spec
from core.paper_risk_envelope import RiskEnvelopeSettings
from research.paper_book_clean_replay import CLEAN_MIN_DOLLAR_VOLUME, run_clean_replay
from research.paper_book_validation_gate import judge_book
from sp1500_membership import MembershipBook


def _index(count: int, start: str = "2016-01-04") -> pd.DatetimeIndex:
    return pd.bdate_range(start, periods=count)


def _ohlc(close: np.ndarray, volume: np.ndarray, start: str = "2016-01-04") -> pd.DataFrame:
    index = _index(len(close), start)
    opened = np.empty_like(close)
    opened[0] = close[0]
    opened[1:] = close[:-1] * 1.01
    return pd.DataFrame(
        {
            "open": opened,
            "high": np.maximum(opened, close) * 1.002,
            "low": np.minimum(opened, close) * 0.998,
            "close": close,
            "volume": volume,
        },
        index=index,
    )


def _trend(count: int = 280, volume: float = 2_000_000.0) -> np.ndarray:
    return 10.0 * np.power(1.005, np.arange(count, dtype=float))


def _regime(count: int, vix: float = 15.0) -> dict[str, pd.DataFrame]:
    up = _trend(count, volume=5_000_000)
    flat = np.full(count, vix)
    return {
        "SPY": _ohlc(up, np.full(count, 80_000_000.0)),
        "QQQ": _ohlc(up, np.full(count, 50_000_000.0)),
        "VIX": _ohlc(flat, np.full(count, 1_000_000.0)),
        "XLK": _ohlc(up * 1.2, np.full(count, 20_000_000.0)),
    }


def _settings(**overrides: float) -> RiskEnvelopeSettings:
    base = dict(enabled=True, account_equity=100_000.0, risk_fraction=0.0075, heat_cap=0.06, atr_multiple=1.0)
    base.update(overrides)
    return RiskEnvelopeSettings(**base)


def test_locked_rule_file_is_unchanged() -> None:
    spec = load_spec()
    assert spec["spec_id"] == "paper_book_rules_v1"
    assert spec["lock_date"] == "2026-11-30"
    assert spec["auto_tune"] is False
    assert spec["conviction"]["fingerprint"]["exit_id"] == "max_pain_close_or_never_worked"
    assert spec["swing"]["fingerprint"]["shares"] == 3


def test_next_open_fill_gap_stop_and_liquidation() -> None:
    count = 280
    close = _trend(count)
    volume = np.full(count, 2_000_000.0)
    stock = _ohlc(close, volume)
    # Gap the open two sessions after a late signal through a 12% stop.
    stock.iloc[-3, stock.columns.get_loc("open")] = float(stock.iloc[-4]["close"]) * 0.5
    frames = {"AAA": stock, **_regime(count)}
    result = run_clean_replay(
        frames,
        settings=_settings(),
        price_basis="split_only",
        sector_of={"AAA": "XLK"},
        etfs=["XLK"],
    )
    trades = result["conviction"]["trades"]
    assert trades, "expected a conviction trade on the constructed uptrend"
    entered = trades[0]
    assert entered["entry_fill"] != entered["signal_close"]
    assert entered["entry_date"] > entered["signal_date"]
    gap = [row for row in trades if row["kind"] == "gap_stop"]
    assert gap
    assert gap[0]["exit_fill"] < float(stock.iloc[-3]["open"])
    assert gap[0]["exit_fill"] < gap[0]["entry_fill"]
    judged = judge_book(
        book="conviction",
        trades=trades,
        equity=result["conviction"]["equity"],
        stress_trades=trades,
        survivorship_biased=True,
        price_basis="split_only",
        sector_historical=None,
    )
    assert judged["DEPLOY_READY"] is False
    assert judged["n_closed"] == len(trades)
    assert result["meta"]["fill"] == "next_open"
    assert result["meta"]["min_avg_dollar_volume"] == CLEAN_MIN_DOLLAR_VOLUME


def test_liquidity_excludes_the_signal_day_and_pit_blocks_early_dates() -> None:
    count = 280
    close = _trend(count)
    volume = np.full(count, 10_000.0)
    volume[-2] = 1_000_000_000.0
    frames = {"AAA": _ohlc(close, volume), **_regime(count)}
    thin = run_clean_replay(frames, settings=_settings(), price_basis="split_only", etfs=["XLK"])
    assert thin["conviction"]["trades"] == []
    member = MembershipBook({"AAA": [(date(2099, 1, 1), date(2099, 12, 31))]})
    rich = _ohlc(close, np.full(count, 2_000_000.0))
    blocked = run_clean_replay(
        {"AAA": rich, **_regime(count)},
        settings=_settings(),
        membership=member,
        price_basis="split_only",
        etfs=["XLK"],
    )
    assert blocked["conviction"]["trades"] == []
    assert blocked["meta"]["pit_applied"] is True
    assert blocked["meta"]["survivorship_biased"] is True


def test_heat_cap_does_not_refill_and_slippage_worsens_the_buy() -> None:
    count = 280
    close = _trend(count)
    volume = np.full(count, 2_000_000.0)
    frames = {
        "AAA": _ohlc(close, volume),
        "BBB": _ohlc(close * 1.01, volume * 0.9),
        **_regime(count),
    }
    tight = run_clean_replay(
        frames,
        settings=_settings(heat_cap=0.008),
        price_basis="yahoo_split_adjusted",
        etfs=["XLK"],
    )
    symbols = {row["symbol"] for row in tight["conviction"]["trades"]}
    assert len(symbols) == 1
    cheap = run_clean_replay(frames, settings=_settings(), slippage_bps=0.0, price_basis="split_only", etfs=["XLK"])
    costly = run_clean_replay(frames, settings=_settings(), slippage_bps=50.0, price_basis="split_only", etfs=["XLK"])
    cheap_fill = cheap["conviction"]["trades"][0]["entry_fill"]
    costly_fill = costly["conviction"]["trades"][0]["entry_fill"]
    assert costly_fill > cheap_fill


def test_swing_fills_the_next_open_and_liquidates() -> None:
    count = 300
    index = _index(count)
    fridays = [i for i, day in enumerate(index) if day.weekday() == 4 and i + 1 < count - 1]
    sig = fridays[-8]
    close = _trend(count)
    level = float(close[sig - 20])
    close[sig - 20 : sig] = level
    close[sig:] = level * 1.04
    volume = np.full(count, 2_000_000.0)
    volume[sig] = 6_000_000.0
    opened = close.copy()
    opened[1:] = close[:-1]
    high = np.maximum(opened, close) * 1.001
    low = np.minimum(opened, close) * 0.999
    high[sig - 20 : sig] = level * 1.005
    low[sig - 20 : sig] = level * 0.995
    opened[sig - 20 : sig] = level
    stock = pd.DataFrame(
        {"open": opened, "high": high, "low": low, "close": close, "volume": volume},
        index=index,
    )
    frames = {"AAA": stock, **_regime(count)}
    result = run_clean_replay(
        frames,
        settings=_settings(),
        price_basis="split_only",
        sector_of={"AAA": "XLK"},
        etfs=["XLK"],
    )
    trades = result["swing"]["trades"]
    assert len(trades) == 1
    trade = trades[0]
    assert trade["signal_date"] == index[sig].date().isoformat()
    assert trade["entry_date"] == index[sig + 1].date().isoformat()
    assert trade["entry_fill"] != trade["signal_close"]
    assert trade["kind"] == "liquidate_at_end"
    assert result["meta"]["marking"] == "closed_trades_plus_liquidate_at_end"
    assert result["meta"]["sector_limitation"] == "today_gics_static"


def test_gate_rejects_a_thin_losing_book() -> None:
    trades = [
        {"entry_date": "2020-01-06", "r": -0.2, "pnl": -100.0},
        {"entry_date": "2021-01-04", "r": -0.1, "pnl": -50.0},
    ]
    judged = judge_book(
        book="swing",
        trades=trades,
        equity=[100_000, 99_900, 99_850],
        stress_trades=trades,
        survivorship_biased=True,
        price_basis="unspecified",
        sector_historical=False,
    )
    assert judged["DEPLOY_READY"] is False
    assert judged["expectancy_r"] < 0.3
    assert "survivorship_biased" in judged["deploy_ready_reasons"]
    assert "sector_map_not_historical" in judged["deploy_ready_reasons"]
    assert judged["monte_carlo"]["n"] == 2
    assert judged["walk_forward"]
