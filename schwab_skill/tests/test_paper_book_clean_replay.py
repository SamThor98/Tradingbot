"""Clean paper-book replay: next open, gap stop, liquidity, PIT, and the gate."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from core.paper_book_lock import load_spec
from core.paper_risk_envelope import RiskEnvelopeSettings
from research.paper_book_clean_replay import (
    CLEAN_MIN_DOLLAR_VOLUME,
    ConvictionExitSpec,
    _conviction_v2_kind,
    _Position,
    _scale_out_shares,
    _Symbol,
    _trade,
    run_clean_replay,
)
from research.paper_book_validation_gate import judge_book, numeric_pass_reasons, top5_r_share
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


def _symbol_from_close(close: list[float], sma50: list[float], sma20: list[float] | None = None) -> _Symbol:
    values: np.ndarray = np.asarray(close, dtype=float)
    n = int(values.size)
    zeros: np.ndarray = np.zeros(n)
    slow: np.ndarray = values if sma20 is None else np.asarray(sma20, dtype=float)
    return _Symbol(
        symbol="AAA",
        cal_pos=np.arange(n, dtype=np.int32),
        open=values.copy(),
        high=values.copy(),
        low=values.copy(),
        close=values.copy(),
        volume=np.full(n, 1.0),
        dates=np.arange(np.datetime64("2020-01-01"), np.datetime64("2020-01-01") + n),
        atr=np.full(n, 2.0),
        adv_excl=zeros,
        vol_avg=zeros,
        sma21=values.copy(),
        sma20=slow,
        sma50=np.asarray(sma50, dtype=float),
        above50=np.ones(n, dtype=bool),
        above200=np.ones(n, dtype=bool),
        rise50=np.ones(n, dtype=bool),
        rise200=np.ones(n, dtype=bool),
        off_high=zeros,
        off_close=zeros,
        r21=zeros,
        r63=zeros,
        r126=zeros,
        run=zeros,
        bars=np.arange(1, n + 1),
        code=np.zeros(n, dtype=np.int8),
        base_low=zeros,
        base_high=zeros,
        base_range=zeros,
        sector_id=-1,
    )


def _open_position() -> _Position:
    return _Position(
        symbol="AAA",
        index=0,
        book="conviction",
        signal_day=0,
        fill_own=1,
        entry_fill=100.0,
        signal_close=99.0,
        stop=88.0,
        shares=30,
        remaining=30,
        planned=360.0,
        heat_per_share=10.0,
        peak=100.0,
        entry_date=date(2020, 1, 2),
        signal_date=date(2020, 1, 1),
        realized=0.0,
        partial_shares=10,
        target_1r=112.0,
        target_2r=124.0,
        initial_stop=88.0,
        risk_per_share=12.0,
    )


def test_v2_partial_then_sma50_trail_and_blended_r() -> None:
    spec = ConvictionExitSpec("v2")
    assert spec.describe().startswith("sell one third at +2R")
    assert _scale_out_shares(30) == 10
    assert _scale_out_shares(2) == 1
    assert _scale_out_shares(1) == 1
    series = _symbol_from_close([100.0, 130.0, 110.0], [90.0, 95.0, 120.0])
    pos = _open_position()
    series.close[0] = 80.0
    assert _conviction_v2_kind(pos, series, 0, date(2020, 1, 6), spec) == "max_pain"
    series.close[1] = 130.0
    pos.peak = 130.0
    assert _conviction_v2_kind(pos, series, 1, date(2020, 2, 20), spec) == "partial"
    pos.trail_armed = True
    pos.remaining = 20
    pos.realized = 10 * (128.0 - 100.0)
    pos.peak = 130.0
    assert _conviction_v2_kind(pos, series, 2, date(2020, 3, 2), spec) == "trailed_out"
    series.close[2] = 121.0
    assert _conviction_v2_kind(pos, series, 2, date(2020, 3, 2), spec) is None
    closed = _trade(pos, exit_date=date(2020, 3, 3), exit_fill=109.0, kind="trailed_out")
    rest = 20 * (109.0 - 100.0)
    assert closed["pnl"] == pytest_pnl(pos.realized, rest)
    assert closed["r"] == closed["pnl"] / 360.0
    assert closed["had_partial"] is True
    assert top5_r_share([{"r": 5.0}, {"r": 1.0}, {"r": -1.0}]) == 1.0


def pytest_pnl(realized: float, rest: float) -> float:
    return realized + rest


def test_v2_time_stop_and_chandelier_replace_the_initial_stop() -> None:
    series = _symbol_from_close([100.0, 105.0], [90.0, 90.0])
    pos = _open_position()
    pos.entry_date = date(2020, 1, 2)
    timed = ConvictionExitSpec("time_stop_8w", time_stop_days=56)
    assert _conviction_v2_kind(pos, series, 1, date(2020, 3, 10), timed) == "time_stop"
    pos.peak = 113.0
    assert _conviction_v2_kind(pos, series, 1, date(2020, 3, 10), timed) is None
    pos.trail_armed = True
    pos.peak = 130.0
    pos.stop = 88.0
    chandelier = ConvictionExitSpec("chandelier_3atr", trail="chandelier", chandelier_atr=3.0)
    kind = _conviction_v2_kind(pos, series, 1, date(2020, 4, 1), chandelier)
    assert kind == "chandelier"
    assert pos.stop == 130.0 - 6.0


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
    assert "survivorship_biased" not in numeric_pass_reasons(judged)
    assert "expectancy_below_0.3R" in numeric_pass_reasons(judged)
    assert judged["monte_carlo"]["n"] == 2
    assert judged["walk_forward"]


def test_close_on_last_bar_exits_a_delisted_name_at_its_final_close() -> None:
    count = 320
    close = _trend(count)
    stock = _ohlc(close, np.full(count, 2_000_000.0)).iloc[:270]
    frames = {"AAA": stock, **_regime(count)}
    common = dict(
        settings=_settings(),
        price_basis="split_only",
        sector_of={"AAA": "XLK"},
        etfs=["XLK"],
        run_books=("conviction",),
        conviction_exit=ConvictionExitSpec("v2", partial_r=2.0, trail="sma50"),
    )
    held = run_clean_replay(frames, **common)["conviction"]["trades"]
    closed = run_clean_replay(frames, close_on_last_bar=True, **common)["conviction"]["trades"]
    last_day = stock.index[-1].date().isoformat()
    assert [row["kind"] for row in held] == ["liquidate_at_end"]
    assert [row["kind"] for row in closed] == ["delisted_last_close"]
    assert closed[0]["exit_date"] == last_day
    assert closed[0]["exit_fill"] < float(stock["close"].iloc[-1])


def test_entry_signals_replace_the_locked_trigger_and_set_the_stop() -> None:
    count = 300
    stock = _ohlc(_trend(count), np.full(count, 2_000_000.0))
    signal_day = stock.index[270].date()
    stop = float(stock["close"].iloc[270]) * 0.92
    result = run_clean_replay(
        {"AAA": stock, **_regime(count)},
        settings=_settings(),
        price_basis="split_only",
        etfs=["XLK"],
        run_books=("conviction",),
        entry_signals={"AAA": {signal_day: stop}},
    )
    trades = result["conviction"]["trades"]
    assert [row["signal_date"] for row in trades] == [signal_day.isoformat()]
    assert trades[0]["entry_date"] == stock.index[271].date().isoformat()
    none = run_clean_replay(
        {"AAA": stock, **_regime(count)},
        settings=_settings(),
        price_basis="split_only",
        etfs=["XLK"],
        run_books=("conviction",),
        entry_signals={},
    )
    assert none["conviction"]["trades"] == []


def test_entry_signals_second_tranche_adds_at_the_next_open_with_one_stop() -> None:
    count = 300
    stock = _ohlc(_trend(count), np.full(count, 2_000_000.0))
    signal_day = stock.index[270].date()
    addon_day = stock.index[274].date()
    stop = float(stock["close"].iloc[270]) * 0.92

    def run(value):
        return run_clean_replay(
            {"AAA": stock, **_regime(count)},
            settings=_settings(),
            price_basis="split_only",
            etfs=["XLK"],
            run_books=("conviction",),
            entry_signals={"AAA": {signal_day: value}},
        )["conviction"]["trades"]

    full = run(stop)[0]
    half = run({"stop": stop, "fraction": 0.5, "addon_date": None})[0]
    both = run({"stop": stop, "fraction": 0.5, "addon_date": addon_day})[0]
    assert not half["addon_filled"] and half["shares"] == full["shares"] // 2
    assert both["addon_filled"] and both["shares"] == full["shares"]
    a_fill = float(full["entry_fill"])
    b_fill = float(stock["open"].iloc[275]) * (1.0 + 15.0 / 10_000.0)
    expected = (a_fill * half["shares"] + b_fill * (full["shares"] - half["shares"])) / full["shares"]
    assert abs(float(both["entry_fill"]) - expected) < 1e-6
