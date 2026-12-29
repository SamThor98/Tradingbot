"""Metamorphic temporal-integrity checks on the production research paths.

Each case changes only information that arrives after a decision time T and
requires the decision at or before T to stay the same.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import backtest  # noqa: E402
import earnings_signal  # noqa: E402
import forensic_accounting  # noqa: E402
import sec_enrichment  # noqa: E402
import sector_strength  # noqa: E402
import sharadar_research  # noqa: E402
import sp1500_membership  # noqa: E402
from backtest_intelligence import BacktestIntelligenceConfig, evaluate_event_risk_for_backtest  # noqa: E402
from core.horizon_strategies import resample_weekly  # noqa: E402
from research.pit_fundamentals import (  # noqa: E402
    FUNDAMENTAL_RAW_FIELDS,
    attach_fundamentals_asof,
    attach_insider_windows,
)
from research.providers.sharadar_pit import sp500_members_asof  # noqa: E402
from sector_regime_analysis import build_spy_regime_series  # noqa: E402
from sharadar_data import art_row_asof  # noqa: E402
from sharadar_research import qualifying_corporate_events  # noqa: E402
from stage_analysis import add_indicators, compute_signal_components, stage2_mask  # noqa: E402
from tests.test_backtest_event_driven import _install_common_monkeypatches  # noqa: E402
from tests.test_next_open_clock import _ctx, _curve_map, _ohlc  # noqa: E402

SEEDS = (7, 19, 2026)
_REAL_PREPARE = backtest._prepare_context
_REAL_PENDING = backtest.PendingNextOpen


def _trend(n: int = 320, seed: int | None = None, start: str = "2019-01-02", base: float = 50.0) -> pd.DataFrame:
    idx = pd.bdate_range(start, periods=n)
    if seed is None:
        close = base * np.cumprod(np.full(n, 1.002))
        volume = np.full(n, 1_000_000.0)
    else:
        rng = np.random.default_rng(seed)
        close = base * np.cumprod(1.0 + rng.normal(0.0015, 0.01, n))
        volume = rng.uniform(5e5, 2e6, n)
    frame = pd.DataFrame(
        {"open": close * 0.998, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": volume},
        index=idx,
    )
    frame.index.name = "date"
    return frame


def _day(frame: pd.DataFrame, i: int) -> str:
    return pd.Timestamp(frame.index[i]).date().isoformat()


@pytest.fixture
def replay(monkeypatch, tmp_path: Path):
    """Run ``_run_backtest_core`` and capture every queued next-open decision."""
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(sector_strength, "SECTOR_ETFS", [])
    monkeypatch.setattr(sector_strength, "get_ticker_sector_etf", lambda *_a, **_k: None)
    monkeypatch.setattr(sec_enrichment, "cached_filings_by_ticker", lambda *_a, **_k: {})
    _install_common_monkeypatches(monkeypatch)
    monkeypatch.setattr(backtest, "get_backtest_entry_fill", lambda _sd=None: "next_open")
    monkeypatch.setattr(backtest, "_run_mirofish_for_entry", lambda *_a, **_k: {"conviction_score": 50.0})
    monkeypatch.setattr(backtest, "get_backtest_price_quality_enabled", lambda _sd=None: True)
    monkeypatch.setattr(backtest, "get_backtest_price_quality_move_pct", lambda _sd=None: 0.5)
    monkeypatch.setattr(backtest, "get_backtest_price_quality_min_reversals", lambda _sd=None: 2)
    monkeypatch.setattr(backtest, "_attach_liquid_shadow", lambda *_a, **_k: None)

    def _run(
        frames: dict[str, pd.DataFrame],
        *,
        start: str,
        end: str,
        real_context: bool = False,
        spy: pd.DataFrame | None = None,
    ) -> tuple[dict[str, Any], list[tuple[str, str, float, float]]]:
        decisions: list[tuple[str, str, float, float]] = []

        def _record(**kwargs):
            cand = kwargs["candidate"]
            decisions.append(
                (
                    cand.ticker,
                    pd.Timestamp(kwargs["signal_date"]).date().isoformat(),
                    float(cand.signal.get("signal_score") or 0.0),
                    float(cand.entry_price),
                )
            )
            return _REAL_PENDING(**kwargs)

        monkeypatch.setattr(backtest, "PendingNextOpen", _record)
        if real_context:
            source = dict(frames)
            if spy is not None:
                source["SPY"] = spy

            def _fetch(symbol, start_date, end_date, schwab_auth=None, cache_dir=None):
                frame = source.get(symbol, pd.DataFrame())
                return frame.copy(), {"provider": "schwab", "used_fallback": False, "reason": "schwab_ok"}

            monkeypatch.setattr(backtest, "_fetch_history_with_meta", _fetch)
            monkeypatch.setattr(backtest, "_prepare_context", _REAL_PREPARE)
        else:
            monkeypatch.setattr(backtest, "_prepare_context", lambda *a, **k: _ctx(frames))
        out = backtest._run_backtest_core(
            tickers=list(frames),
            start_date=start,
            end_date=end,
            slippage_bps_per_side=0.0,
            fee_per_share=0.0,
            min_fee_per_order=0.0,
            include_all_trades=True,
            intelligence_overlay=BacktestIntelligenceConfig.all_off(),
        )
        return out, decisions

    return _run


def _upto(decisions: list[tuple[str, str, float, float]], cutoff: str) -> list[tuple[str, str, float, float]]:
    return [row for row in decisions if row[1] <= cutoff]


# 1. Future market observations -------------------------------------------------


@pytest.mark.parametrize("seed", (None, *SEEDS))
def test_future_bars_do_not_change_indicators_or_regime(seed) -> None:
    frame = _trend(seed=seed)
    t = 270
    prefix = frame.iloc[: t + 1]
    left, right = add_indicators(prefix), add_indicators(frame).iloc[: t + 1]
    for col in ("sma_50", "sma_150", "sma_200", "avg_vol_50", "atr_14"):
        np.testing.assert_allclose(left[col].to_numpy(), right[col].to_numpy(), equal_nan=True)
    assert stage2_mask(prefix).tolist() == stage2_mask(frame)[: t + 1].tolist()
    assert compute_signal_components(left) == compute_signal_components(right)
    above_l, bucket_l = build_spy_regime_series(prefix)
    above_r, bucket_r = build_spy_regime_series(frame)
    assert above_l.tolist() == above_r.iloc[: t + 1].tolist()
    assert bucket_l.tolist() == bucket_r.iloc[: t + 1].tolist()


def test_incomplete_week_is_not_a_weekly_bar() -> None:
    frame = _trend(60)
    wednesday = next(i for i in range(30, 60) if frame.index[i].weekday() == 2)
    now = backtest._session_close_now(frame.index[wednesday])
    weekly = resample_weekly(frame.iloc[: wednesday + 1], now=now)
    assert weekly.index[-1] < frame.index[wednesday]


@pytest.mark.parametrize("seed", (None, *SEEDS))
def test_appending_future_bars_keeps_prior_replay_decisions(replay, seed) -> None:
    # The prefix is shorter than the old 260-bar full-window floor.
    frame = _trend(300, seed=seed)
    spy = _trend(300, seed=None if seed is None else seed + 1, base=200.0)
    t = 215
    start, cutoff = _day(frame, 200), _day(frame, t)
    _short, before = replay(
        {"AAA": frame.iloc[: t + 1]}, start=start, end=cutoff, real_context=True, spy=spy.iloc[: t + 1]
    )
    _long, after = replay({"AAA": frame}, start=start, end=_day(frame, -1), real_context=True, spy=spy)
    assert before
    assert before == _upto(after, cutoff)


def test_final_liquidation_stays_inside_the_replay_window(replay) -> None:
    frame = _ohlc(230)
    end = _day(frame, 201)
    out, _ = replay({"AAA": frame}, start=_day(frame, 200), end=end)
    trades = out.get("trades") or []
    assert trades
    assert all(pd.Timestamp(t["exit_date"]) <= pd.Timestamp(end) for t in trades)


# 2. Future opening prices ------------------------------------------------------


def _book_on(out: dict[str, Any], day: pd.Timestamp) -> tuple[float, list[tuple[str, int, float]]]:
    held = []
    cash = 100_000.0
    for trade in out.get("trades") or []:
        entry = pd.Timestamp(trade["entry_date"]).normalize()
        exit_ = pd.Timestamp(trade["exit_date"]).normalize()
        if entry > day:
            continue
        notional = float(trade["entry_price"]) * int(trade["qty_estimate"])
        if exit_ <= day and trade["exit_reason"] != "final_liquidation":
            cash += notional * float(trade["net_return"])
            continue
        cash -= notional
        held.append((trade["ticker"], int(trade["qty_estimate"]), float(trade["entry_price"])))
    return cash, sorted(held)


@pytest.mark.parametrize("seed", (None, *SEEDS))
def test_future_opens_do_not_move_signal_day_book(replay, seed) -> None:
    base = {"AAA": _ohlc(240), "BBB": _ohlc(240, open_px=90.0)}
    t = 225
    changed = {k: v.copy() for k, v in base.items()}
    rng = np.random.default_rng(seed or 0)
    for frame in changed.values():
        n = len(frame) - (t + 1)
        opens = np.full(n, 40.0) if seed is None else rng.uniform(20.0, 180.0, n)
        frame.iloc[t + 1 :, frame.columns.get_loc("open")] = opens
        frame.iloc[t + 1 :, frame.columns.get_loc("high")] = np.maximum(opens, 100.0) + 1.0
        frame.iloc[t + 1 :, frame.columns.get_loc("low")] = np.minimum(opens, 100.0) - 1.0
    start, end = _day(base["AAA"], 200), _day(base["AAA"], -1)
    left, left_dec = replay(base, start=start, end=end)
    right, right_dec = replay(changed, start=start, end=end)
    cutoff = _day(base["AAA"], t)
    assert left_dec and _upto(left_dec, cutoff) == _upto(right_dec, cutoff)
    lc, rc = _curve_map(left), _curve_map(right)
    for i in range(200, t + 1):
        day = pd.Timestamp(base["AAA"].index[i]).normalize()
        assert lc[day] == pytest.approx(rc[day])
        cash_l, held_l = _book_on(left, day)
        cash_r, held_r = _book_on(right, day)
        assert cash_l == pytest.approx(cash_r)
        assert held_l == held_r
    for trade in left["trades"]:
        assert trade["execution_clock"] == "next_open_pending"
        assert pd.Timestamp(trade["fill_at"]) > pd.Timestamp(trade["decision_at"])


def test_unstamped_next_open_books_are_not_comparable() -> None:
    legacy = backtest.execution_clock_status({"entry_fill": "next_open"})
    assert legacy["execution_clock"] == "unstamped"
    assert legacy["definitive"] is False and legacy["promotion_comparable"] is False
    current = backtest.execution_clock_status({"execution_clock": "next_open_pending"})
    assert current["promotion_comparable"] is True


def test_open_fill_cannot_reuse_same_session_exit_capital() -> None:
    book = [
        {
            "ticker": "A",
            "entry_date": "2024-06-03",
            "exit_date": "2024-06-05",
            "net_return": 0.1,
            "entry_fill": "next_open",
        },
        {
            "ticker": "B",
            "entry_date": "2024-06-05",
            "exit_date": "2024-06-10",
            "net_return": 0.1,
            "entry_fill": "next_open",
        },
    ]
    sim = backtest._simulate_portfolio_equity(
        book, starting_equity=100_000.0, max_concurrent_positions=1, position_size_pct=0.5, risk_per_trade_pct=0.0
    )
    assert [row["ticker"] for row in sim["admitted"]] == ["A"]


# 3. Future fundamentals --------------------------------------------------------


def _art(filed: str, netinc: float, ncfo: float = 10.0) -> dict[str, Any]:
    return {"dimension": "ART", "datekey": filed, "netinc": netinc, "ncfo": ncfo, "assets": 100.0}


def _enable_forensic(monkeypatch, history: dict[str, list[dict[str, Any]]], mode: str = "hard") -> None:
    monkeypatch.setattr(backtest, "get_forensic_enabled", lambda _sd: True)
    monkeypatch.setattr(backtest, "get_forensic_filter_mode", lambda _sd: mode)
    monkeypatch.setattr(backtest, "get_forensic_sloan_max", lambda _sd: 0.10)
    monkeypatch.setattr(sharadar_research, "load_pit_forensic_history", lambda _sd=None: history)

    def _live(*_a, **_k):
        raise AssertionError("backtest must not read present-day forensic snapshots")

    monkeypatch.setattr(forensic_accounting, "compute_forensic_snapshot", _live)


def test_missing_pit_forensic_is_withheld_and_recorded(replay, monkeypatch) -> None:
    _enable_forensic(monkeypatch, {}, mode="shadow")
    frame = _ohlc(210)
    out, decisions = replay({"AAA": frame}, start=_day(frame, 200), end=_day(frame, -1))
    assert decisions
    diag = out["diagnostics"]
    assert diag["forensic_pit_unavailable"] >= 1
    assert diag["forensic_pit_available"] == 0
    assert diag["forensic_pit_policy"] == "filed_before_signal_else_withheld"
    trade = out["trades"][0]
    assert trade["forensic_sloan"] is None and trade["forensic_flags"] == []
    assert trade["forensic_pit_status"] == "unavailable"


@pytest.mark.parametrize("seed", (None, *SEEDS))
def test_future_fundamentals_do_not_change_historical_eligibility(replay, monkeypatch, seed) -> None:
    frame = _ohlc(212)
    start, end = _day(frame, 200), _day(frame, -1)
    known = [_art("2020-06-01", 12.0)]
    rng = np.random.default_rng(seed or 0)
    later_day = pd.Timestamp(end) + pd.Timedelta(days=1 if seed is None else int(rng.integers(1, 90)))
    future = _art(later_day.date().isoformat(), 90.0 if seed is None else float(rng.uniform(30, 200)))
    _enable_forensic(monkeypatch, {"AAA": known})
    left, left_dec = replay({"AAA": frame}, start=start, end=end)
    _enable_forensic(monkeypatch, {"AAA": [future, *known]})
    right, right_dec = replay({"AAA": frame}, start=start, end=end)
    assert left_dec and left_dec == right_dec
    assert left["trades"][0]["forensic_sloan"] == right["trades"][0]["forensic_sloan"]
    assert right["diagnostics"]["forensic_filtered"] == 0


def test_forensic_asof_rejects_same_day_undated_and_restated_rows() -> None:
    rows = [
        _art("2020-06-01", 90.0),
        {"calendardate": "2020-03-31", "netinc": 90.0, "ncfo": 1.0, "assets": 100.0},
        {**_art("2020-05-01", 90.0), "dimension": "MRT"},
    ]
    snap = sharadar_research.forensic_snapshot_asof("AAA", "2020-06-01", rows)
    assert snap["ok"] is False and snap["pit_status"] == "unavailable"
    assert sharadar_research.forensic_snapshot_asof("AAA", "2020-06-02", rows)["ok"] is True


def test_pit_forensic_history_loader(tmp_path: Path) -> None:
    assert sharadar_research.load_pit_forensic_history(tmp_path) == {}
    path = tmp_path / sharadar_research.PIT_FORENSIC_HISTORY_FILE
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"aaa": [_art("2020-01-01", 1.0)]}), encoding="utf-8")
    assert list(sharadar_research.load_pit_forensic_history(tmp_path)) == ["AAA"]


def _earnings_dir(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    (tmp_path / ".env").write_text(
        "PEAD_DATA_PROVIDER=finnhub\nFINNHUB_API_KEY=test-key\nPEAD_MIN_HISTORY_ROWS=1\nPEAD_CACHE_ENABLED=true\n",
        encoding="utf-8",
    )
    payload = {"AAA": {"stored_at": time.time(), "provider": "finnhub", "rows": rows}}
    (tmp_path / earnings_signal.EARNINGS_CACHE_FILE).write_text(json.dumps(payload), encoding="utf-8")
    earnings_signal.clear_earnings_cache_memo(tmp_path)
    return tmp_path


@pytest.mark.parametrize("seed", (None, *SEEDS))
def test_future_earnings_do_not_change_historical_pead(tmp_path: Path, monkeypatch, seed) -> None:
    from config import clear_env_cache

    for key in ("PEAD_DATA_PROVIDER", "FINNHUB_API_KEY", "PEAD_MIN_HISTORY_ROWS", "PEAD_CACHE_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    clear_env_cache()
    rng = np.random.default_rng(seed or 0)
    known = {"date": "2024-01-25", "actual_eps": 2.2, "estimate_eps": 2.0, "source": "yfinance"}
    future = {
        "date": "2024-01-30"
        if seed is None
        else (date(2024, 1, 30) + timedelta(days=int(rng.integers(0, 5)))).isoformat(),
        "actual_eps": -1.0 if seed is None else float(rng.uniform(-3, 3)),
        "estimate_eps": 1.0,
        "source": "yfinance",
    }
    fiscal = {"date": "2024-01-28", "actual_eps": 9.0, "estimate_eps": 1.0, "source": "stock/earnings"}
    try:
        sd = _earnings_dir(tmp_path, [known])
        left = earnings_signal.check_earnings_at_date("AAA", "2024-01-30", lookback_days=10, skill_dir=sd)
        sd = _earnings_dir(tmp_path, [future, fiscal, known])
        right = earnings_signal.check_earnings_at_date("AAA", "2024-01-30", lookback_days=10, skill_dir=sd)
    finally:
        earnings_signal.clear_earnings_cache_memo(tmp_path)
        clear_env_cache()
    assert left is not None and left["earnings_date"] == "2024-01-25"
    assert left == right


def test_event_risk_ignores_earnings_reported_after_the_decision() -> None:
    policy = evaluate_event_risk_for_backtest(
        ticker="AAA",
        entry_date=pd.Timestamp("2024-04-01"),
        pead_info={"earnings_date": "2024-04-02", "days_until_earnings": 1},
        skill_dir=SKILL_DIR,
        mode="live",
    )
    assert policy["flagged"] is False


@pytest.mark.parametrize("seed", (None, *SEEDS))
def test_future_filings_do_not_change_pit_joins(seed) -> None:
    rng = np.random.default_rng(seed or 0)
    filings = [{"form": "10-K", "date": "2024-02-01"}]
    later = {"form": "8-K", "date": "2024-06-03", "items": ["4.02"], "description": "restatement"}
    assert sec_enrichment.pit_business_from_filings(filings, "2024-06-03") == sec_enrichment.pit_business_from_filings(
        [later, *filings], "2024-06-03"
    )

    trades = pd.DataFrame(
        {
            "ticker": ["AAA", "BBB"],
            "entry_date": ["2024-06-04", "2024-06-04"],
            "signal_date": ["2024-06-03", "2024-06-03"],
        }
    )

    def fund(ticker: str, day: str, value: float) -> dict[str, Any]:
        return {"ticker": ticker, "pit_date": day, **{f: value for f in FUNDAMENTAL_RAW_FIELDS}}

    base = [fund("AAA", "2024-05-01", 1.0)]
    extra = [fund("AAA", "2024-06-03", float(rng.uniform(2, 9))), fund("BBB", "2024-07-01", 5.0)]
    left = attach_fundamentals_asof(trades, pd.DataFrame(base))
    right = attach_fundamentals_asof(trades, pd.DataFrame(base + extra))
    pd.testing.assert_frame_equal(left, right)

    def ins(ticker: str, day: str) -> dict[str, Any]:
        return {
            "ticker": ticker,
            "pit_date": day,
            "buy_value": 10.0,
            "sell_value": 0.0,
            "n_buys": 1,
            "n_sells": 0,
            "n_insider_buyers_senior": 0,
        }

    ins_l = attach_insider_windows(trades, pd.DataFrame([ins("AAA", "2024-05-01")]))
    ins_r = attach_insider_windows(trades, pd.DataFrame([ins("AAA", "2024-05-01"), ins("BBB", "2024-08-01")]))
    pd.testing.assert_frame_equal(ins_l, ins_r)

    rows = [{"datekey": "2024-05-01", "roe": 0.1}]
    noisy = [{"calendardate": "2024-03-31", "roe": 9.0}, {"datekey": "2024-07-01", "roe": 9.0}, *rows]
    assert art_row_asof(rows, "2024-06-03") == art_row_asof(noisy, "2024-06-03")


def test_conviction_book_stamps_restatements_on_their_filing_day(monkeypatch) -> None:
    from research import conviction_entry

    monkeypatch.setattr(conviction_entry, "fact_identity_matches", lambda **_k: True)

    def fact(metric: str, concept: str, end: str, filed: str, value: float, days: int | None) -> dict[str, Any]:
        return {
            "symbol": "AAA",
            "cik": "1",
            "entity_name": "A",
            "metric": metric,
            "concept": concept,
            "period_end": end,
            "filed": filed,
            "value": value,
            "duration_days": days,
        }

    rows = [
        fact("revenue", "Revenues", "2018-03-31", "2018-05-01", 100.0, 90),
        fact("revenue", "Revenues", "2019-03-31", "2019-05-01", 120.0, 90),
    ]
    restated = fact("revenue", "Revenues", "2018-03-31", "2019-08-01", 200.0, 90)
    companies = pd.DataFrame([{"symbol": "AAA", "cik": "1", "entity_name": "A"}])
    left = conviction_entry.build_book_from_frames(pd.DataFrame(rows), companies, ["AAA"])
    right = conviction_entry.build_book_from_frames(pd.DataFrame([*rows, restated]), companies, ["AAA"])
    assert left.as_of("AAA", date(2019, 6, 1)) is not None
    assert left.as_of("AAA", date(2019, 6, 1)) == right.as_of("AAA", date(2019, 6, 1))
    assert right.as_of("AAA", date(2019, 8, 1)).filed == date(2019, 8, 1)


# 4. Future splits and corporate events -----------------------------------------


@pytest.mark.parametrize("seed", (None, *SEEDS))
def test_future_split_leaves_prior_decisions_unchanged(replay, seed) -> None:
    frame = _trend(300, seed=seed)
    t = 260
    ratio = 2.0 if seed is None else float(np.random.default_rng(seed).choice([2.0, 3.0, 4.0, 0.5]))
    split = frame.copy()
    split.iloc[t + 1 :, :4] = split.iloc[t + 1 :, :4] / ratio
    split.iloc[t + 1 :, split.columns.get_loc("volume")] *= ratio
    start, end, cutoff = _day(frame, 240), _day(frame, -1), _day(frame, t)
    _l, left = replay({"AAA": frame}, start=start, end=end, real_context=True)
    _r, right = replay({"AAA": split}, start=start, end=end, real_context=True)
    assert left and _upto(left, cutoff) == _upto(right, cutoff)

    # Documented backward adjustment rescales the whole prefix by one factor.
    adjusted = frame.copy()
    adjusted.iloc[: t + 1, :4] = adjusted.iloc[: t + 1, :4] / ratio
    adjusted.iloc[: t + 1, adjusted.columns.get_loc("volume")] *= ratio
    adjusted.iloc[t + 1 :] = split.iloc[t + 1 :]
    assert stage2_mask(frame.iloc[: t + 1]).tolist() == stage2_mask(adjusted.iloc[: t + 1]).tolist()
    a = compute_signal_components(frame.iloc[: t + 1])
    b = compute_signal_components(adjusted.iloc[: t + 1])
    assert a["score"] == pytest.approx(b["score"], abs=0.02)


def test_future_corporate_events_are_hidden_before_their_date() -> None:
    known = [{"date": "2020-01-10", "action": "dividend", "value": 0.5}]
    future = [{"date": "2020-08-31", "action": "split", "value": 4.0}, {"action": "split"}]
    assert qualifying_corporate_events(known, [], as_of="2020-06-01") == qualifying_corporate_events(
        known + future, future, as_of="2020-06-01"
    )


# 5. Future index constituents --------------------------------------------------


def _membership(path: Path, rows: list[tuple[str, str, str]]) -> Path:
    body = "".join(f"{t},{s},{e},sp500\n" for t, s, e in rows)
    path.write_text("ticker,start_date,end_date,index\n" + body, encoding="utf-8")
    return path


@pytest.mark.parametrize("seed", (None, *SEEDS))
def test_future_constituents_do_not_change_historical_membership(tmp_path: Path, seed) -> None:
    rng = np.random.default_rng(seed or 0)
    as_of = date(2020, 6, 1)
    base = [("OLD", "2010-01-01", "2020-06-01"), ("KEEP", "2015-01-01", "")]
    future = [("NEW", "2020-06-02", "")]
    if seed is not None:
        future = [(f"N{i}", (as_of + timedelta(days=int(rng.integers(1, 400)))).isoformat(), "") for i in range(20)]
    left = _membership(tmp_path / "left.csv", base)
    right = _membership(tmp_path / "right.csv", future + base)
    assert sp1500_membership.tickers_as_of(as_of, left) == sp1500_membership.tickers_as_of(as_of, right)
    lb, rb = sp1500_membership.load_membership_book(left), sp1500_membership.load_membership_book(right)
    assert lb.members_as_of(as_of) == rb.members_as_of(as_of) == frozenset({"OLD", "KEEP"})

    current = {"KEEP", "NEW"}
    events = [("2020-06-02", "added", "NEW"), ("2020-06-02", "removed", "OLD")]
    assert sp500_members_asof(current, events, as_of.isoformat()) == {"KEEP", "OLD"}


def test_future_constituent_does_not_enter_earlier_replay_sessions(replay, monkeypatch, tmp_path: Path) -> None:
    frame = _trend(240)
    path = _membership(tmp_path / "m.csv", [("AAA", "2010-01-01", ""), ("NEW", _day(frame, 230), "")])
    book = sp1500_membership.load_membership_book(path)
    real_ctx = _ctx

    def _with_book(frames):
        ctx = real_ctx(frames)
        ctx.membership_book = book
        return ctx

    monkeypatch.setattr(sys.modules[__name__], "_ctx", _with_book)
    frames = {"AAA": add_indicators(frame), "NEW": add_indicators(frame)}
    _out, decisions = replay(frames, start=_day(frame, 200), end=_day(frame, -1))
    new_days = [d for tkr, d, *_ in decisions if tkr == "NEW"]
    assert new_days and min(new_days) >= _day(frame, 230)


# 6. Future price-quality anomalies ---------------------------------------------


@pytest.mark.parametrize("kind", ("zero", "reversal"))
@pytest.mark.parametrize("seed", (None, *SEEDS))
def test_future_price_quality_anomaly_does_not_exclude_prior_sessions(replay, kind, seed) -> None:
    frame = _trend(300, seed=seed)
    rng = np.random.default_rng(seed or 0)
    t = 250 if seed is None else int(rng.integers(240, 270))
    bad = frame.copy()
    col = bad.columns.get_loc("close")
    if kind == "zero":
        bad.iloc[t + 1, col] = 0.0
    else:
        level = float(bad.iloc[t, col])
        for offset, mult in ((1, 2.0), (2, 0.8), (3, 1.8), (4, 0.7)):
            bad.iloc[t + offset, col] = level * mult
    cutoff = _day(frame, t)
    assert backtest.screen_price_quality(bad) is not None
    assert backtest.screen_price_quality(bad, as_of=cutoff) is None
    assert backtest.first_price_quality_block_index(bad) > t

    start, end = _day(frame, 230), _day(frame, -1)
    _l, left = replay({"AAA": frame}, start=start, end=end, real_context=True)
    out, right = replay({"AAA": bad}, start=start, end=end, real_context=True)
    assert _upto(left, cutoff) and _upto(left, cutoff) == _upto(right, cutoff)
    record = out["data_integrity"]["price_quality_excluded"][0]
    assert record["scope"] == "retrospective_full_window"
    assert record["diagnostic_only"] is True
    assert record["block_date"] > cutoff
    assert all(d < record["block_date"] for _t, d, *_ in right)


def test_later_cache_gap_does_not_relabel_earlier_provider() -> None:
    meta = {
        "provider": "cache+schwab",
        "reason": "cache_partial",
        "cache_status": "partial",
        "gaps": [{"start": "2024-06-01", "end": "2024-07-01"}],
    }
    assert backtest._provider_asof(meta, "2024-05-01") == ("cache", "cache_hit")
    assert backtest._provider_asof(meta, "2024-06-03") == ("cache+schwab", "cache_partial")
