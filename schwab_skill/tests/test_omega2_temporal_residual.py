"""Residual temporal-integrity fixes for multi-era research."""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import backtest  # noqa: E402
import config  # noqa: E402
import feature_store  # noqa: E402
import prediction_market  # noqa: E402
import sec_enrichment  # noqa: E402
import sector_strength  # noqa: E402
import signal_scanner  # noqa: E402
import sp1500_membership  # noqa: E402
from backtest_intelligence import BacktestIntelligenceConfig  # noqa: E402
from core.entry_timing_live_compare import (  # noqa: E402
    attribute_stage_a_observations,
    extract_live_entry_shadow_metrics,
)
from research import coverage, price_source  # noqa: E402
from research.horizon_replay import replay_horizon  # noqa: E402
from research.infer import attach_scores_to_trades  # noqa: E402
from research.labels import strategy_label_frame_from_trades  # noqa: E402
from research.leakage import purge_gap_mask  # noqa: E402
from scripts import analyze_scan_confidence as scan_conf  # noqa: E402
from scripts import run_multi_era_backtest_schwab_only as runner  # noqa: E402
from scripts import run_three_minds_us_all as us_all  # noqa: E402
from scripts import update_us_all_session as updater  # noqa: E402
from tests.test_backtest_event_driven import _install_common_monkeypatches  # noqa: E402
from tests.test_next_open_clock import _ctx  # noqa: E402


def _bars(n: int = 320, start: str = "2019-01-02", seed: int = 1, base: float = 50.0) -> pd.DataFrame:
    idx = pd.bdate_range(start, periods=n, name="Date")
    rng = np.random.default_rng(seed)
    close = base * np.cumprod(1.0 + rng.normal(0.001, 0.02, n))
    return pd.DataFrame(
        {"open": close, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": 1e6},
        index=idx,
    )


def _iso(frame: pd.DataFrame, i: int) -> str:
    return pd.Timestamp(frame.index[i]).date().isoformat()


# ---------------------------------------------------------------- multi-era


def _clocked_trade(**kw: Any) -> dict[str, Any]:
    row = {
        "ticker": "AAA",
        "entry_date": "2020-01-03T00:00:00",
        "exit_date": "2020-01-06T00:00:00",
        "signal_date": "2020-01-02",
        "entry_fill": "next_open",
        "execution_clock": "next_open_pending",
        "decision_at": "2020-01-02T16:00:00-05:00",
        "fill_at": "2020-01-03T09:30:00-05:00",
        "return": 0.01,
        "net_return": 0.01,
        "stop_pct": 0.05,
        "signal_score": 10.0,
    }
    row.update(kw)
    return row


@pytest.mark.parametrize("augmented", [False, True])
def test_projection_carries_clock_fields(augmented: bool) -> None:
    trade = _clocked_trade()
    row = runner._project_trades([trade], augmented)[0]
    for key in runner.TRADE_CLOCK_KEYS:
        assert row[key] == trade[key]


def test_aggregate_passes_clock_fields_to_portfolio(monkeypatch) -> None:
    seen: list[dict[str, Any]] = []
    real = backtest._simulate_portfolio_equity

    def _spy(trades, **kw):
        seen.extend(trades)
        return real(trades, **kw)

    monkeypatch.setattr(backtest, "_simulate_portfolio_equity", _spy)
    trade = _clocked_trade()
    row = runner._aggregate_era(
        name="crash_recovery",
        start_date="2020-01-01",
        end_date="2021-12-31",
        universe_size=1,
        chunk_payloads=[
            {
                "execution_clock": "next_open_pending",
                "universe_methodology": "pit_membership",
                "data_integrity": {"member_sessions_total": 200, "member_sessions_covered": 150},
                "diagnostics": {"mirofish_withheld": 3},
                "trades": [trade],
            }
        ],
    )
    for key in runner.TRADE_CLOCK_KEYS:
        assert seen[0][key] == trade[key]
    assert row["execution_clock"] == "next_open_pending"
    assert row["universe_methodology"] == "pit_membership"
    assert row["data_integrity"]["member_session_coverage_pct"] == 75.0
    assert row["diagnostics"]["mirofish_withheld"] == 3


@pytest.fixture
def membership_file(monkeypatch, tmp_path: Path) -> Path:
    path = tmp_path / "sp1500_membership.csv"
    path.write_text(
        "ticker,start_date,end_date,index\n"
        "AAA,2010-01-01,,sp500\n"
        "BBB,2010-01-01,2019-06-28,sp400\n"
        "CCC,2021-01-01,,sp600\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(sp1500_membership, "DEFAULT_MEMBERSHIP_PATH", path)
    monkeypatch.setattr(sp1500_membership, "EODHD_SP1500_PATH", tmp_path / "missing.csv")
    monkeypatch.setattr(sp1500_membership, "SP500_PIT_PATH", tmp_path / "missing500.csv")
    return path


def test_universe_methodology_default_and_explicit(membership_file: Path) -> None:
    assert runner._resolve_universe_methodology("sp1500", None)["methodology"] == "pit_membership"
    assert runner._resolve_universe_methodology("sp1500", "fixed_watchlist")["selection"] == "explicit"
    assert runner._resolve_universe_methodology("nasdaq100", None)["methodology"] == "fixed_watchlist"
    with pytest.raises(ValueError):
        runner._resolve_universe_methodology("nasdaq100", "pit_membership")
    assert runner._load_pit_universe("sp1500", "2019-01-01", "2019-12-31", "default") == ["AAA", "BBB"]
    membership_file.unlink()
    fallback = runner._resolve_universe_methodology("sp1500", None)
    assert fallback["methodology"] == "fixed_watchlist"
    assert fallback["selection"] == "default_pit_membership_file_missing"
    with pytest.raises(ValueError):
        runner._resolve_universe_methodology("sp1500", "pit_membership")


def _stub_context(monkeypatch, frames: dict[str, pd.DataFrame]) -> None:
    monkeypatch.setattr(sector_strength, "SECTOR_ETFS", [])
    monkeypatch.setattr(sector_strength, "get_ticker_sector_etf", lambda *_a, **_k: None)
    monkeypatch.setattr(backtest, "DualSchwabAuth", lambda **_k: None)
    monkeypatch.setattr(backtest, "get_backtest_price_source", lambda _sd=None: "default")
    monkeypatch.setattr(
        backtest,
        "_fetch_history_with_meta",
        lambda sym, *_a, **_k: (frames.get(sym, pd.DataFrame()).copy(), {"provider": "schwab", "reason": "ok"}),
    )


def test_explicit_watchlist_can_use_pit_membership(monkeypatch, membership_file: Path) -> None:
    frame = _bars()
    _stub_context(monkeypatch, {"AAA": frame, "BBB": frame, "SPY": frame})
    ctx = backtest._prepare_context(
        "2019-06-03", "2019-07-31", watchlist=["AAA", "BBB"], pit_membership="sp1500", history_pad_days=0
    )
    assert ctx.watchlist == ["AAA", "BBB"]
    assert ctx.data_integrity["membership_filter_mode"] == "historical_membership_per_date"
    assert ctx.membership_book.allows("BBB", date(2019, 6, 28))
    assert not ctx.membership_book.allows("BBB", date(2019, 7, 1))
    assert ctx.data_integrity["member_session_coverage_pct"] == 100.0


def test_single_chunk_records_methodology_and_clock(monkeypatch, tmp_path: Path) -> None:
    calls: list[dict[str, Any]] = []

    def _fake(**kw):
        calls.append(kw)
        return {
            "trades": [_clocked_trade()],
            "excluded_count": 0,
            "entry_fill": "next_open",
            "execution_clock": "next_open_pending",
            "data_integrity": {"membership_filter_mode": "historical_membership_per_date"},
            "diagnostics": {"mirofish_withheld": 2},
        }

    monkeypatch.setattr(backtest, "run_backtest", _fake)
    tickers = tmp_path / "t.json"
    tickers.write_text(json.dumps(["AAA"]), encoding="utf-8")
    out = tmp_path / "c.json"
    rc = runner._run_single_chunk(
        start_date="2020-01-01",
        end_date="2020-12-31",
        era_name="x",
        tickers_file=tickers,
        out_file=out,
        universe_methodology="pit_membership",
        membership_index="sp1500",
        price_source="research_local",
    )
    assert rc == 0
    assert calls[0]["pit_membership"] == "sp1500"
    assert calls[0]["price_source"] == "research_local"
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["execution_clock"] == "next_open_pending"
    assert payload["universe_methodology"] == "pit_membership"
    assert payload["trades"][0]["signal_date"] == "2020-01-02"
    assert payload["diagnostics"]["mirofish_withheld"] == 2


@pytest.fixture
def isolated_runner(monkeypatch, tmp_path: Path, membership_file: Path):
    monkeypatch.setattr(runner, "ARTIFACT_DIR", tmp_path / "default")
    monkeypatch.setattr(runner, "PROGRESS_PATH", tmp_path / "default" / "multi_era_backtest_schwab_only_progress.json")
    monkeypatch.setattr(runner, "_auth_preflight_ok", lambda: True)
    monkeypatch.setattr(runner, "_load_universe_tickers", lambda _p="sp1500": ["ZZZ"])
    launched: list[dict[str, Any]] = []

    def _chunk(**kw):
        launched.append(kw)
        payload = {
            "runner_contract": runner.RUNNER_CONTRACT,
            "execution_clock": "next_open_pending",
            "entry_fill": config.get_backtest_entry_fill(runner._runtime_skill_dir()),
            "universe_methodology": kw["universe_methodology"],
            "price_source": kw["price_source"],
            "trades": [_clocked_trade()],
        }
        (kw["era_dir"] / f"chunk_{kw['idx']:04d}.json").write_text(json.dumps(payload), encoding="utf-8")
        return True, payload, None

    monkeypatch.setattr(runner, "_run_chunk_subprocess", _chunk)
    return launched


def _orchestrate(**kw: Any) -> int:
    args = dict(
        timeout_seconds=120,
        retry_on_fail=0,
        resume=True,
        chunk_size=10,
        max_workers=1,
        run_tag="exp",
        only_eras="volatility_chop",
        price_source="default",
    )
    args.update(kw)
    return runner._orchestrate(**args)


def test_orchestrator_output_dir_and_protection(isolated_runner, tmp_path: Path) -> None:
    out = tmp_path / "exp_out"
    assert _orchestrate(output_dir=str(out)) == 0
    assert isolated_runner[0]["chunk_tickers"] == ["AAA", "BBB"]
    assert isolated_runner[0]["membership_index"] == "sp1500"
    result = json.loads((out / "multi_era_backtest_schwab_only_exp.json").read_text(encoding="utf-8"))
    assert result["universe_methodology"] == "pit_membership"
    assert result["execution_clock"] == "next_open_pending"
    assert result["results"][0]["universe_methodology"] == "pit_membership"
    assert not (tmp_path / "default").exists()

    assert _orchestrate(output_dir=str(out), universe_methodology="fixed_watchlist") == runner.RC_ARTIFACT_PROTECTED

    legacy = tmp_path / "legacy"
    legacy.mkdir()
    old = legacy / "multi_era_backtest_schwab_only_exp.json"
    old.write_text('{"run_id": "exp"}', encoding="utf-8")
    assert _orchestrate(output_dir=str(legacy), resume=False) == runner.RC_ARTIFACT_PROTECTED
    assert old.read_text(encoding="utf-8") == '{"run_id": "exp"}'

    shared = legacy / "multi_era_backtest_schwab_only_progress.json"
    shared.write_text('{"run_id": "exp", "completed": []}', encoding="utf-8")
    assert _orchestrate(output_dir=str(legacy), run_tag=None) == 0
    assert shared.read_text(encoding="utf-8") == '{"run_id": "exp", "completed": []}'


# ---------------------------------------------------------------- joins


def _trades() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"ticker": "AAA", "entry_date": "2020-01-03T00:00:00", "signal_date": "2020-01-02", "net_return": 0.1},
            {"ticker": "BBB", "entry_date": "2020-01-03T00:00:00", "signal_date": None, "net_return": -0.1},
        ]
    )


def _features() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"ticker": "AAA", "asof_date": "2020-01-02", "expected_return_40d": 1.0, "feat": 1.0},
            {"ticker": "AAA", "asof_date": "2020-01-03", "expected_return_40d": 9.0, "feat": 9.0},
            {"ticker": "BBB", "asof_date": "2020-01-03", "expected_return_40d": 2.0, "feat": 2.0},
        ]
    )


def test_research_joins_use_signal_date(monkeypatch) -> None:
    joined = attach_scores_to_trades(_trades(), _features()).set_index("ticker")
    assert joined.loc["AAA", "expected_return_40d"] == 1.0
    assert joined.loc["AAA", "entry_iso"] == "2020-01-03"
    assert joined.loc["BBB", "expected_return_40d"] == 2.0

    labels = strategy_label_frame_from_trades(_trades().assign(stop_pct=0.05)).set_index("ticker")
    assert labels.loc["AAA", "asof_date"] == "2020-01-02"
    assert labels.loc["BBB", "asof_date"] == "2020-01-03"

    fill_only = _features()[_features()["asof_date"] == "2020-01-03"]
    missing = coverage.missing_trade_keys(_trades(), fill_only)
    assert list(missing["ticker"]) == ["AAA"]
    assert list(missing["entry_iso"]) == ["2020-01-02"]

    seen: dict[str, list[str]] = {}

    def _mat(**kw):
        seen[kw["ticker"]] = kw["asof_dates"]
        return pd.DataFrame()

    monkeypatch.setattr(coverage, "materialize_ticker", _mat)
    bars = _bars(5)
    coverage.materialize_trade_entry_features(_trades(), {"AAA": bars, "BBB": bars}, write=False)
    assert seen == {"AAA": ["2020-01-02"], "BBB": ["2020-01-03"]}


def test_scan_confidence_joins_on_signal_date(monkeypatch, tmp_path: Path) -> None:
    panel = tmp_path / "panel.parquet"
    _features().to_parquet(panel)
    monkeypatch.setattr(scan_conf, "LABELED_PANEL", panel)
    monkeypatch.setattr(scan_conf, "SKILL_DIR", tmp_path)
    era = tmp_path / "chunks" / "era"
    era.mkdir(parents=True)
    (era / "chunk_0001.json").write_text(json.dumps({"trades": _trades().to_dict("records")}), encoding="utf-8")
    monkeypatch.setattr(scan_conf, "_chunk_dirs", lambda _r: [tmp_path / "chunks"])

    bare = _trades().drop(columns=["signal_date"])
    bare["entry_date"] = pd.to_datetime(bare["entry_date"])
    keyed = scan_conf._attach_signal_dates(bare, "run")
    merged, _src = scan_conf._merge_full_labeled_panel(keyed)
    merged = merged.set_index("ticker")
    assert merged.loc["AAA", "feat"] == 1.0
    assert merged.loc["AAA", "entry_date"] == pd.Timestamp("2020-01-03")
    assert merged.loc["BBB", "feat"] == 2.0


# ---------------------------------------------------------------- horizon replay


def _flat(days: pd.DatetimeIndex, px: float = 20.0) -> pd.DataFrame:
    return pd.DataFrame(
        {"open": px, "high": px + 0.1, "low": px - 0.1, "close": px, "volume": 1e6}, index=days, dtype=float
    )


def test_horizon_same_day_exit_does_not_fund_open_entry() -> None:
    days = pd.bdate_range("2020-01-01", periods=10)
    frames = {f"S{i}": _flat(days) for i in range(9)}
    signals: dict[str, dict[date, dict[str, Any]]] = {}
    for i in range(5):
        signals[f"S{i}"] = {days[0].date(): {"stop": 18.0, "hold_sessions": 3, "priority": 1.0}}
    for i in range(5, 8):
        signals[f"S{i}"] = {days[1].date(): {"stop": 18.0, "hold_sessions": 2, "priority": 1.0}}
    # All eight exit on days[3]; S8 would fill at that session's open.
    signals["S8"] = {days[2].date(): {"stop": 18.0, "hold_sessions": 2, "priority": 1.0}}
    res = replay_horizon(frames, signals, calendar=days, entry_start=days[0].date(), entry_end=None, simulate_end=None)
    syms = {t["symbol"] for t in res["trades"]}
    assert len(syms) == 8
    assert "S8" not in syms


def test_horizon_same_bar_stop_does_not_resize_next_entry() -> None:
    days = pd.bdate_range("2020-01-01", periods=6)
    a, b = _flat(days), _flat(days)
    a.loc[days[1], "low"] = 10.0
    signals = {
        "A": {days[0].date(): {"stop": 19.0, "hold_sessions": 3, "priority": 2.0}},
        "B": {days[0].date(): {"stop": 19.0, "hold_sessions": 1, "priority": 1.0}},
    }
    res = replay_horizon(
        {"A": a, "B": b},
        signals,
        calendar=days,
        entry_start=days[0].date(),
        entry_end=None,
        simulate_end=None,
        slippage_bps=10.0,
    )
    tb = next(t for t in res["trades"] if t["symbol"] == "B")
    shares = tb["pnl"] / (tb["exit"] - tb["entry"])
    assert shares == pytest.approx(0.0075 / (tb["entry"] - tb["stop"]))


def test_horizon_simulate_end_on_non_session() -> None:
    days = pd.bdate_range("2020-01-06", periods=15)
    res = replay_horizon(
        {"A": _flat(days)},
        {"A": {days[0].date(): {"stop": 18.0, "hold_sessions": 30, "priority": 1.0}}},
        calendar=days,
        entry_start=days[0].date(),
        entry_end=None,
        simulate_end=date(2020, 1, 11),
    )
    trade = res["trades"][0]
    assert trade["exit_date"] == "2020-01-10"
    assert trade["kind"] == "window_end"
    empty = replay_horizon(
        {"A": _flat(days)},
        {"A": {days[0].date(): {"stop": 18.0, "hold_sessions": 3, "priority": 1.0}}},
        calendar=days,
        entry_start=days[0].date(),
        entry_end=None,
        simulate_end=date(2019, 12, 1),
    )
    assert empty["n_closed"] == 0


# ---------------------------------------------------------------- mirofish, pm, purge, registry


def test_replay_withholds_and_counts_mirofish(monkeypatch) -> None:
    import core.mirofish_entry as miro

    def _boom(*_a, **_k):
        raise AssertionError("present-day MiroFish must not run in replay")

    monkeypatch.setattr(miro, "run_mirofish_for_entry", _boom)
    monkeypatch.delenv("BACKTEST_SKIP_MIROFISH", raising=False)
    monkeypatch.setattr(sec_enrichment, "cached_filings_by_ticker", lambda *_a, **_k: {})
    _install_common_monkeypatches(monkeypatch)
    monkeypatch.setattr(backtest, "_attach_liquid_shadow", lambda *_a, **_k: None)
    frame = backtest.add_indicators(_bars())
    monkeypatch.setattr(backtest, "_prepare_context", lambda *a, **k: _ctx({"AAA": frame}))
    out = backtest._run_backtest_core(
        tickers=["AAA"],
        start_date=_iso(frame, 200),
        end_date=_iso(frame, 230),
        include_all_trades=True,
        intelligence_overlay=BacktestIntelligenceConfig.all_off(),
    )
    assert out["diagnostics"]["mirofish_withheld"] > 0
    assert out["diagnostics"]["mirofish_present_day_scored"] == 0
    assert all(t.get("mirofish_conviction") is None for t in out.get("trades") or [])


def test_pm_snapshot_without_updated_ts_is_rejected() -> None:
    snap = prediction_market.PredictionMarketSnapshot(
        event_id="e1",
        event_name="n",
        implied_probability=0.6,
        liquidity=None,
        spread=None,
        volume=None,
        resolution_ts=None,
        updated_ts=None,
        provider="historical_file",
    )
    provider = prediction_market.HistoricalSnapshotProvider(snapshots=[snap], ticker_field={"e1": "AAA"})
    assert provider.rejected_missing_updated_ts == 1
    assert provider.lookup_event(ticker="AAA", as_of=datetime(2026, 1, 1, tzinfo=timezone.utc)) is None


def test_purge_gap_counts_trading_sessions() -> None:
    cal = pd.bdate_range("2021-01-04", periods=120)
    test_day = cal[80]
    train = pd.Series([cal[39], cal[40], cal[41]])
    keep, _ = purge_gap_mask(train, pd.Series([test_day]), purge_days=40, sessions=cal)
    assert list(keep) == [True, False, False]

    # 40 NYSE sessions before 2020-03-16 reaches back into January.
    train = pd.Series(pd.to_datetime(["2020-01-10", "2020-02-03"]))
    keep, _ = purge_gap_mask(train, pd.Series(pd.to_datetime(["2020-03-16"])))
    assert list(keep) == [True, False]


def test_forensic_sloan_is_not_pit_safe() -> None:
    reg = json.loads((SKILL_DIR / "research" / "feature_registry.json").read_text(encoding="utf-8"))
    entry = next(f for f in reg["features"] if f["name"] == "forensic_sloan")
    assert entry["pit_safe"] is False


# ---------------------------------------------------------------- us_all


def test_three_minds_us_all_normalizes_code_case() -> None:
    cmap = pd.DataFrame({"code": ["ABC", "XYZ_old"], "cik": ["1", "2"], "listing": ["active", "delisted"]})
    per = {
        "ABC": {"first": "2010-01-01", "last": "2020-01-01"},
        "XYZ_old": {"first": "2010-01-01", "last": "2015-01-01"},
    }
    kept, dupes = us_all.dedupe_codes(cmap, per)
    assert sorted(kept["code"]) == ["ABC", "XYZ_OLD"]
    assert dupes == []


def test_update_us_all_resumes_from_us_all_end(monkeypatch, tmp_path: Path) -> None:
    compact = tmp_path / "root" / "compact"
    etf = tmp_path / "etf"
    compact.mkdir(parents=True)
    etf.mkdir()
    _bars(3, "2026-12-16").to_parquet(compact / "AAA.parquet")
    _bars(2, "2026-12-01").to_parquet(compact / "OLD_old.parquet")
    _bars(6, "2026-12-16").to_parquet(etf / "SPY.parquet")
    assert updater.us_all_end_date(compact) == date(2026, 12, 18)
    asked: list[str] = []

    def _get(path, params):
        asked.append(params.get("date") or params.get("from"))
        return None

    monkeypatch.setattr(updater, "get", _get)
    monkeypatch.setattr(
        sys, "argv", ["u", "--root", str(tmp_path / "root"), "--etf-cache", str(etf), "--as-of", "2026-12-23"]
    )
    updater.main()
    assert asked == ["2026-12-21"]


# ---------------------------------------------------------------- stage 2b


def test_stage2b_explicit_counters() -> None:
    cands = [
        {"entry_family": "stage2", "entry_timing_shadow": {"would_filter": True}},
        {"entry_family": "both", "entry_timing_shadow": {"would_filter": False}},
        {"entry_family": "horizon", "entry_timing_shadow": {"would_filter": True}},
        {"entry_family": "pead_primary", "entry_timing_shadow": {"would_filter": True}},
    ]
    counts = signal_scanner._enforceable_entry_timing_counts(cands, True, {"want_breakout_quotes": False})
    assert counts == {
        "stage_a_enforceable_candidates": 2,
        "entry_shadow_enforceable_would_filter": 1,
        "breakout_confirm_applied": 0,
    }

    live = extract_live_entry_shadow_metrics(
        {
            "stage_a_candidates": 100,
            "stage_a_enforceable_candidates": 20,
            "entry_shadow_enforceable_would_filter": 0,
            "breakout_confirm_applied": 1,
            "entry_timing_blocked": 30,
            "entry_timing_shadow_mode": "live",
        }
    )
    assert live["compare_denominator"] == 50
    assert live["exempt_stage_a_admits"] == 80
    assert live["breakout_confirm_applied"] is True

    shadow = extract_live_entry_shadow_metrics(
        {
            "stage_a_candidates": 100,
            "stage_a_enforceable_candidates": 40,
            "entry_shadow_enforceable_would_filter": 10,
            "entry_shadow_would_filter_any": 70,
            "entry_timing_shadow_mode": "shadow",
        }
    )
    assert shadow["rate_source"] == "stage_a_enforceable_candidates"
    assert shadow["would_filter_pct"] == 25.0


def test_feature_store_records_rejected_timing_and_family(monkeypatch) -> None:
    rows: list[Any] = []

    class _Db:
        def add(self, rec):
            rows.append(rec)

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(feature_store, "_get_session", lambda _sd=None: _Db())
    timing = {"would_filter": True, "breakout_buffer_pct": 0.004}
    feature_store.log_stage_a_result(
        scan_id="s",
        ticker="AAA",
        result={"ok": False, "reason": "entry_timing_blocked", "entry_timing_at_stage2": timing},
    )
    feature_store.log_stage_a_result(
        scan_id="s",
        ticker="BBB",
        result={"ok": True, "candidate": {"entry_family": "pead_primary", "entry_timing_shadow": timing}},
    )
    rejected, admitted = (json.loads(r.raw_features_json) for r in rows)
    assert rejected["entry_timing_at_stage2"] == timing
    assert admitted["entry_family"] == "pead_primary"
    obs = {
        o["ticker"]: o
        for o in attribute_stage_a_observations(
            [{"ticker": r.ticker, "decision": r.decision, "raw_features_json": r.raw_features_json} for r in rows]
        )
    }
    assert obs["AAA"]["breakout_buffer_pct"] == 0.004
    assert obs["BBB"]["outcome"] == "exempt_would_filter"
    assert obs["BBB"]["in_corrected_denominator"] is False


# ---------------------------------------------------------------- research price source


def _write(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path)


@pytest.fixture
def stores(tmp_path: Path) -> dict[str, Path]:
    compact, shar = tmp_path / "compact", tmp_path / "sharadar"
    live = _bars(600, "2018-01-02", seed=1)
    dead = _bars(400, "2018-01-02", seed=2)
    reuse = _bars(150, "2019-10-01", seed=3)
    end = _iso(live, -1)
    _write(compact / "eod" / "LIVE.parquet", live)
    # The local file for OLD is a later company reusing the ticker.
    _write(compact / "eod" / "OLD.parquet", reuse)
    _write(compact / "eod" / "BAD.parquet", _bars(600, "2018-01-02", seed=4))
    _write(compact / "eod_extra" / "SPY.parquet", _bars(600, "2018-01-02", seed=5))
    _write(shar / "prices" / "LIVE.parquet", live)
    _write(shar / "prices" / "OLD1.parquet", dead)
    _write(shar / "prices" / "BAD1.parquet", _bars(400, "2018-01-02", seed=6))
    pd.DataFrame(
        [
            {
                "ticker": "LIVE",
                "permaticker": 1,
                "name": "LIVE",
                "isdelisted": "N",
                "firstpricedate": "2018-01-02",
                "lastpricedate": end,
            },
            {
                "ticker": "OLD1",
                "permaticker": 2,
                "name": "OLDCO",
                "isdelisted": "Y",
                "firstpricedate": "2018-01-02",
                "lastpricedate": _iso(dead, -1),
            },
            {
                "ticker": "OLD",
                "permaticker": 3,
                "name": "NEWCO",
                "isdelisted": "N",
                "firstpricedate": "2019-10-01",
                "lastpricedate": end,
            },
            {
                "ticker": "BAD1",
                "permaticker": 4,
                "name": "BADCO",
                "isdelisted": "Y",
                "firstpricedate": "2018-01-02",
                "lastpricedate": _iso(dead, -1),
            },
        ]
    ).to_parquet(shar / "tickers.parquet")
    dead_end = _iso(dead, -1)
    (compact / "membership_spells.csv").write_text(
        "index,code,name,start_date,end_date,pre_history_member,is_active_now,is_delisted_flag\n"
        "sp500,LIVE,LIVE,2018-01-02,,False,True,False\n"
        "sp500,OLD,NEWCO,2019-11-01,,False,True,False\n"
        f"sp500,BAD,BADCO,2018-01-02,{dead_end},False,False,True\n",
        encoding="utf-8",
    )
    (compact / "excluded_spells.csv").write_text(
        "index,code,name,start_date,end_date,pre_history_member,is_active_now,is_delisted_flag,excluded\n"
        f"sp500,OLD,NEWCO,2018-01-02,{dead_end},False,False,True,True\n",
        encoding="utf-8",
    )
    member = tmp_path / "membership_sp1500.csv"
    member.write_text(
        "ticker,start_date,end_date,index\n"
        "LIVE,2018-01-02,,sp500\n"
        "OLD,2019-11-01,,sp400\n"
        f"BAD,2018-01-02,{dead_end},sp600\n",
        encoding="utf-8",
    )
    return {"compact": compact, "shar": shar, "member": member}


def _source(stores: dict[str, Path]) -> price_source.ResearchPriceSource:
    return price_source.ResearchPriceSource(
        compact_dir=stores["compact"],
        sharadar_dir=stores["shar"],
        disagreements=[("sp1500_compact", "BAD", "BAD1")],
    )


def test_research_source_does_not_splice_reused_ticker(stores: dict[str, Path]) -> None:
    src = _source(stores)
    book = src.attach_membership(sp1500_membership.load_membership_book(stores["member"]))
    frame, meta = src.history("OLD", "2018-01-02", "2020-03-31", replay_start="2018-06-01")
    assert meta["provider"] == "sharadar_sidecar"
    assert meta["security"] == "OLD1"
    assert meta["other_securities_dropped"] == ["OLD"]
    assert frame.index.max() < pd.Timestamp("2019-10-01")
    view = src.membership_view(book)
    assert view.allows("OLD", date(2018, 7, 2))
    assert not view.allows("OLD", date(2019, 12, 2))

    bad, bad_meta = src.history("BAD", "2018-01-02", "2019-06-28")
    assert bad.empty and bad_meta["reason"] == "identity_disagreement"


def test_research_source_runtime_disagreement(stores: dict[str, Path]) -> None:
    src = price_source.ResearchPriceSource(compact_dir=stores["compact"], sharadar_dir=stores["shar"], disagreements=[])
    src.attach_membership(sp1500_membership.load_membership_book(stores["member"]))
    frame, meta = src.history("BAD", "2018-01-02", "2019-06-28")
    assert frame.empty and meta["reason"] == "identity_disagreement_runtime"


def test_research_source_us_all_fallback_requires_agreement(stores: dict[str, Path], tmp_path: Path) -> None:
    full = pd.read_parquet(stores["compact"] / "eod" / "LIVE.parquet")
    _write(stores["compact"] / "eod" / "LIVE.parquet", full.iloc[400:])
    us = tmp_path / "us_all"
    _write(us / "LIVE.parquet", full)
    src = price_source.ResearchPriceSource(
        compact_dir=stores["compact"], sharadar_dir=stores["shar"], us_all_dir=us, disagreements=[]
    )
    src.attach_membership(sp1500_membership.load_membership_book(stores["member"]))
    frame, meta = src.history("LIVE", "2018-01-02", "2019-06-28")
    assert meta["provider"] == "eodhd_us_all"
    assert frame.index.min() == full.index.min()

    _write(us / "LIVE.parquet", _bars(600, "2018-01-02", seed=99))
    frame, meta = src.history("LIVE", "2018-01-02", "2019-06-28")
    assert meta.get("provider") != "eodhd_us_all"
    assert frame.empty or meta.get("provider") == "sharadar_sidecar"


def test_identity_disagreement_list_has_thirty() -> None:
    assert len(price_source.IDENTITY_DISAGREEMENTS) == 30


def test_backtest_research_source_is_offline_and_reports_coverage(monkeypatch, stores: dict[str, Path]) -> None:
    monkeypatch.setattr(sp1500_membership, "DEFAULT_MEMBERSHIP_PATH", stores["member"].with_name("none.csv"))
    monkeypatch.setattr(sp1500_membership, "EODHD_SP1500_PATH", stores["member"])
    monkeypatch.setattr(sector_strength, "SECTOR_ETFS", [])
    monkeypatch.setattr(sector_strength, "get_ticker_sector_etf", lambda *_a, **_k: None)
    monkeypatch.setattr(backtest, "_load_watchlist", lambda *_a, **_k: ["LIVE"])

    def _no_remote(*_a, **_k):
        raise AssertionError("research source must not fetch remotely")

    monkeypatch.setattr(backtest, "_fetch_history_with_meta", _no_remote)
    monkeypatch.setattr(backtest, "DualSchwabAuth", _no_remote)
    src = _source(stores)
    monkeypatch.setattr(price_source, "ResearchPriceSource", lambda: src)
    ctx = backtest._prepare_context("2019-01-02", "2019-06-28", price_source="research_local", history_pad_days=400)
    assert ctx.watchlist == ["LIVE", "OLD"]
    di = ctx.data_integrity
    assert di["price_source"] == "research_local"
    assert di["membership_excluded_spells_included"] is True
    assert di["member_session_tickers"] == 3
    assert di["member_session_coverage_pct"] == pytest.approx(66.67, abs=0.01)
    assert "SPY" in ctx.sector_perf


def test_price_source_config_default(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("BACKTEST_PRICE_SOURCE", raising=False)
    assert config.get_backtest_price_source(tmp_path) == "default"
    monkeypatch.setenv("BACKTEST_PRICE_SOURCE", "research_local")
    assert config.get_backtest_price_source(tmp_path) == "research_local"
    monkeypatch.setenv("BACKTEST_PRICE_SOURCE", "bogus")
    with pytest.raises(ValueError):
        config.get_backtest_price_source(tmp_path)
