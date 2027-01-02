"""Behavioral tests for ML4T-06 and HOLD_QUAL_60D forward shadow leads."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "research" / "forward_ledger"
sys.path.insert(0, str(PKG))

import resolve_outcomes as resolver
import shadow_common
import shadow_ml4t60 as ml4t
from calendar_nyse import add_sessions
from ledger import Ledger, read_rows, verify_file
from shadow_common import ConfigHashError, compute_config_hash, load_frozen_config
from shadow_dividends import entitled_dividends, net_total_return, total_return
from shadow_features import last_feature_row
from shadow_holdqual import (
    fill_slots,
    monthly_rank_uses_future_month_events,
    quality_pct_asof,
    simulate_hold_stop,
)
from shadow_leads import run_shadow_leads
from shadow_runtime import universe_coverage, wait_for_refresh


def _empty_events(ticker: str, start, end) -> dict:
    return {
        "ticker": ticker,
        "start": start.isoformat() if hasattr(start, "isoformat") else str(start),
        "end": end.isoformat() if hasattr(end, "isoformat") else str(end),
        "dividends": [],
        "splits": [],
        "closes": [],
        "source": "test",
    }


@pytest.fixture(autouse=True)
def _mock_dividends(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(ml4t, "load_events", lambda ticker, start, end, cache_dir=None, fetcher=None: (
        fetcher(ticker, start, end) if fetcher is not None else _empty_events(ticker, start, end)
    ))


def _write_bars(folder: Path, ticker: str, rows: list[tuple[str, float, float, float, float]]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close"])
    df["volume"] = 2_000_000
    df["adjusted_close"] = df["close"]
    df.to_parquet(folder / f"{ticker}.parquet", index=False)


def _session_range(start: str, n: int) -> list[str]:
    from datetime import date, timedelta

    from calendar_nyse import is_session

    out = []
    cur = date.fromisoformat(start)
    while len(out) < n:
        if is_session(cur):
            out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def _tiny_panel(path: Path) -> Path:
    dates = pd.to_datetime(_session_range("2018-01-02", 12)[::1])
    # Keep every date; trainer takes every 3rd unique date.
    rows = []
    rng = np.random.default_rng(42)
    tickers = [f"T{i:03d}" for i in range(80)]
    for dt in dates:
        for i, tk in enumerate(tickers):
            rec = {
                "ticker": tk,
                "signal_date": dt,
                "net_60": float(rng.normal(0.01, 0.05)),
                "pct_52w": 0.5 + 0.01 * i,
                "mom_12_1": rng.normal(),
                "mom_6_1": rng.normal(),
                "resid_mom_12_1": rng.normal(),
                "resid_mom_6_1": rng.normal(),
                "mom_accel": rng.normal(),
                "stage2_ma_slope": bool(i % 2),
                "vcp_contraction": bool(i % 3 == 0),
                "breakout_vol_expansion": bool(i % 5 == 0),
                "breakout_20d": float(i % 2),
                "breakout_55d": float(i % 4 == 0),
                "volume_dryup": float(i % 3 == 0),
                "above_sma200": float(i % 2),
                "tsmom_beats_spy": float(i % 2),
                "log_adv20": 15.0,
                "sue_eps": rng.normal(),
                "rev_surprise_seasonal": rng.normal(),
                "sloan_bs": rng.normal(),
                "cf_accr_avg": rng.normal(),
                "hc_si_accr": rng.normal(),
                "has_fund_pit": 1.0,
                "fresh_earnings_20d": 0.0,
            }
            rows.append(rec)
    pd.DataFrame(rows).to_parquet(path, index=False)
    return path


def _hold_override() -> pd.DataFrame:
    rows = []
    for i, tk in enumerate(["H00", "H01", "H02", "H03", "H04", "H05", "H06", "H07", "H08", "H09"]):
        rec = {
            "ticker": tk,
            "cik": f"{i+1:010d}",
            "signal_date": pd.Timestamp("2026-12-31"),
            "raw_close": 20.0,
            "adv20": 2_000_000.0,
            "rs_126d": 0.1 * (i + 1),
            "stage2": 1,
            "fresh_bo20": 1,
            "iwm_ok": True,
            "f_gross_profitability": 0.1 * (i + 1),
            "f_operating_profitability": 0.1 * (i + 1),
            "f_cash_flow_quality": 0.1 * (i + 1),
            "f_accruals": 0.1 * (i + 1),
            "f_share_dilution": 0.1 * (i + 1),
        }
        rows.append(rec)
    return pd.DataFrame(rows)


def _live_override(n: int = 12) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    rows = []
    for i in range(n):
        rows.append(
            {
                "ticker": f"L{i:02d}",
                "signal_date": pd.Timestamp("2026-12-31"),
                "raw_close": 20.0 + i,
                "adv20": 2_000_000.0,
                "pct_52w": 0.4 + 0.04 * i,
                "mom_12_1": rng.normal(),
                "mom_6_1": rng.normal(),
                "resid_mom_12_1": rng.normal(),
                "resid_mom_6_1": rng.normal(),
                "mom_accel": rng.normal(),
                "stage2_ma_slope": bool(i % 2),
                "vcp_contraction": bool(i % 3 == 0),
                "breakout_vol_expansion": False,
                "breakout_20d": float(i % 2),
                "breakout_55d": 0.0,
                "volume_dryup": 0.0,
                "above_sma200": 1.0,
                "tsmom_beats_spy": 1.0,
                "log_adv20": 15.0,
                "sue_eps": rng.normal(),
                "rev_surprise_seasonal": rng.normal(),
                "sloan_bs": rng.normal(),
                "cf_accr_avg": rng.normal(),
                "hc_si_accr": rng.normal(),
                "has_fund_pit": 1.0,
                "fresh_earnings_20d": 0.0,
                "history_ok": True,
            }
        )
    return pd.DataFrame(rows)


def test_frozen_config_hash_matches() -> None:
    cfg = load_frozen_config()
    assert cfg["places_order"] is False
    assert cfg["config_sha256"] == compute_config_hash(cfg)


def test_hash_mismatch_refuses_picks(tmp_path: Path) -> None:
    cfg = json.loads((PKG / "shadow_forward_config.json").read_text(encoding="utf-8"))
    cfg["cost_bps_side"] = 99.0
    bad = tmp_path / "bad_config.json"
    bad.write_text(json.dumps(cfg), encoding="utf-8")
    with pytest.raises(ConfigHashError):
        load_frozen_config(bad)
    ledger = tmp_path / "ledger.jsonl"
    result = run_shadow_leads(
        ledger,
        dry_run=True,
        config_path=bad,
        workers=1,
        live_override=_live_override(),
        hold_override=_hold_override(),
    )
    assert result["ok"] is False
    assert result["ml4t60"]["status"] == "HASH_MISMATCH"
    assert result["ml4t60"]["picks"] == {}
    assert not ledger.exists()


def test_holdqual_monthly_rank_is_lookahead() -> None:
    events = pd.DataFrame(
        {
            "ticker": ["AAA", "BBB", "CCC"],
            "signal_date": ["2019-01-03", "2019-01-04", "2019-01-31"],
            "f_gross_profitability": [0.9, 0.2, 0.1],
            "f_operating_profitability": [0.8, 0.3, 0.1],
            "f_cash_flow_quality": [0.7, 0.2, 0.05],
            "f_accruals": [0.6, 0.4, 0.1],
            "f_share_dilution": [0.5, 0.4, 0.2],
        }
    )
    probe = monthly_rank_uses_future_month_events(events)
    assert probe["lookahead"] is True
    assert probe["month_n"] > probe["early_n"]
    asof_rank = quality_pct_asof(events, pd.Timestamp("2019-01-03").date())
    assert list(asof_rank.index) == ["AAA"]


def test_pit_fundamentals_exclude_future_filings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fund = pd.DataFrame(
        {
            "ticker": ["AAA", "AAA", "AAA"],
            "cik": ["1", "1", "1"],
            "decision_date": ["2019-01-02", "2019-01-10", "2019-01-03"],
            "available_at": ["2019-01-02T00:00:00", "2019-01-10T00:00:00", "2019-01-05T00:00:00"],
            "eps_actual_sec": [1.0, 9.0, 7.0],
            "sue_eps": [0.1, 9.9, 7.7],
            "rev_surprise_seasonal": [0.0, 8.0, 6.0],
        }
    )
    accr = pd.DataFrame(
        {
            "cik": ["0000000001", "0000000001", "0000000099"],
            "sloan_bs": [0.2, 0.9, 0.55],
            "cf_accr_avg": [0.1, 0.8, 0.55],
            "hc_si_accr": [0.1, 0.8, 0.55],
            "avail_date": pd.to_datetime(["2019-01-02", "2019-01-10", "2019-01-02"]).astype("datetime64[ns]"),
        }
    )
    fund_path = tmp_path / "fund.parquet"
    accr_path = tmp_path / "accr.parquet"
    fund.to_parquet(fund_path, index=False)
    accr.to_parquet(accr_path, index=False)
    monkeypatch.setattr(ml4t, "FUND_PATH", fund_path)
    monkeypatch.setattr(ml4t, "ACCR_PATH", accr_path)
    live = pd.DataFrame(
        {
            "ticker": ["AAA"],
            "signal_date": pd.to_datetime(["2019-01-04"]).astype("datetime64[us]"),
            "raw_close": [10.0],
            "adv20": [2_000_000.0],
        }
    )
    out = ml4t.attach_pit_fundamentals(live, pd.Timestamp("2019-01-04").date())
    assert float(out.loc[0, "sue_eps"]) == pytest.approx(0.1)
    assert float(out.loc[0, "sloan_bs"]) == pytest.approx(0.2)


def test_holdqual_stop_and_slots() -> None:
    sessions = _session_range("2027-01-04", 8)
    rows = []
    px = 100.0
    for i, d in enumerate(sessions):
        low = 87.0 if i == 2 else px - 1
        rows.append((d, px, px + 1, low, px))
    bars = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close"])
    bars["date"] = pd.to_datetime(bars["date"])
    bars = bars.set_index("date")
    stopped = simulate_hold_stop(bars, pd.Timestamp(sessions[0]).date(), hold_sessions=60, stop_pct=0.12)
    assert stopped["status"] == "exited"
    assert stopped["reason"] == "stop"
    assert stopped["exit_price"] == pytest.approx(88.0)

    gap_rows = []
    for i, d in enumerate(sessions):
        op = 80.0 if i == 3 else 100.0
        gap_rows.append((d, op, 101.0, 99.0 if i != 3 else 79.0, 100.0))
    gap = pd.DataFrame(gap_rows, columns=["date", "open", "high", "low", "close"])
    gap["date"] = pd.to_datetime(gap["date"])
    gap = gap.set_index("date")
    gapped = simulate_hold_stop(gap, pd.Timestamp(sessions[0]).date(), hold_sessions=60, stop_pct=0.12)
    assert gapped["reason"] == "gap_stop"
    assert gapped["exit_price"] == pytest.approx(80.0)

    cands = pd.DataFrame({"ticker": ["AAA", "BBB", "CCC"], "rs_126d": [0.1, 0.9, 0.5]})
    held = [{"ticker": "ZZZ", "exit_session": "2027-02-01"}]
    filled = fill_slots(cands, held, pd.Timestamp("2027-01-04").date(), max_slots=3)
    tickers = [x["ticker"] for x in filled]
    assert tickers[0] == "ZZZ"
    assert tickers[1:] == ["BBB", "CCC"]


def test_dry_run_writes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    panel = _tiny_panel(tmp_path / "panel.parquet")
    monkeypatch.setattr(ml4t, "PANEL_PATH", panel)
    ml4t._TRAINED = None
    ledger = tmp_path / "ledger.jsonl"
    Ledger(ledger).append({"record_type": "run", "note": "seed"})
    before = ledger.read_bytes()
    now = datetime(2027, 1, 1, 22, 0, tzinfo=timezone.utc)
    result = run_shadow_leads(
        ledger,
        now=now,
        dry_run=True,
        workers=1,
        panel_path=panel,
        live_override=_live_override(),
        hold_override=_hold_override(),
        facts_path=tmp_path / "missing_facts.parquet",
    )
    assert result["dry_run"] is True
    assert result["holdqual60"]["ok"] is True
    assert result["holdqual60"]["lead"] == "HOLD_QUAL_60D_PIT"
    assert len(result["holdqual60"]["picks"]) == 5
    assert result["ml4t60"]["ok"] is True
    assert len(result["ml4t60"]["picks"]["bayes_60d"]) == 5
    assert ledger.read_bytes() == before
    assert verify_file(ledger)["ok"] is True


def test_schedule_idempotency_entry_and_outcomes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    panel = _tiny_panel(tmp_path / "panel.parquet")
    monkeypatch.setattr(ml4t, "PANEL_PATH", panel)
    ml4t._TRAINED = None
    price_dir = tmp_path / "prices"
    sessions = _session_range("2026-12-31", 70)
    live = _live_override()
    tickers = list(live["ticker"]) + ["SPY", "IWM", "RSP"]
    for i, tk in enumerate(tickers):
        rows = []
        for j, d in enumerate(sessions):
            base = 100.0 + i + 0.1 * j
            rows.append((d, base, base + 1, base - 1, base + 0.2))
        _write_bars(price_dir, tk, rows)
    shadow_common.clear_bar_cache()
    ledger = tmp_path / "ledger.jsonl"
    now = datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc)
    first = ml4t.run_ml4t60(
        ledger,
        now=now,
        dry_run=False,
        price_dirs=[price_dir],
        panel_path=panel,
        workers=1,
        live_override=live,
        config_hash="abc",
    )
    assert first["wrote_ledger"] is True
    rows = read_rows(ledger)
    assert any(r["record_type"] == "ml4t60_schedule" for r in rows)
    picks = [r for r in rows if r["record_type"] == "ml4t60_pick"]
    assert len(picks) == 15
    assert all(r["reference_price"] is None for r in picks)
    assert all(r["record_type"] != "signal" for r in rows)

    again = ml4t.run_ml4t60(
        ledger,
        now=now,
        dry_run=False,
        price_dirs=[price_dir],
        panel_path=panel,
        workers=1,
        live_override=live,
        config_hash="abc",
    )
    rows2 = read_rows(ledger)
    assert len([r for r in rows2 if r["record_type"] == "ml4t60_pick"]) == 15
    assert again["entries_added"] == 0

    after_open = datetime(2027, 1, 4, 22, 0, tzinfo=timezone.utc)
    entered = ml4t.run_ml4t60(
        ledger,
        now=after_open,
        dry_run=False,
        price_dirs=[price_dir],
        panel_path=panel,
        workers=1,
        live_override=live,
        config_hash="abc",
    )
    assert entered["entries_added"] == 15
    rows3 = read_rows(ledger)
    entries = [r for r in rows3 if r["record_type"] == "ml4t60_entry"]
    assert entries[0]["entry_session"] == "2027-01-04"
    original = next(r for r in rows3 if r["record_type"] == "ml4t60_pick")
    assert original["reference_price"] is None

    # Generic resolver must ignore the new record types.
    resolver.PRICE_DIRS = [price_dir]
    resolver._BAR_CACHE.clear()
    resolved = resolver.resolve_once(ledger, now=after_open)
    assert resolved["reference_rows_added"] == 0
    assert resolved["outcome_rows_added"] == 0

    exit_session = add_sessions(pd.Timestamp("2027-01-04").date(), 60)
    after_exit = datetime(exit_session.year, exit_session.month, exit_session.day, 22, 0, tzinfo=timezone.utc)
    done = ml4t.run_ml4t60(
        ledger,
        now=after_exit,
        dry_run=False,
        price_dirs=[price_dir],
        panel_path=panel,
        workers=1,
        live_override=live,
        config_hash="abc",
    )
    assert done["outcomes_added"] == 15
    outcome = next(r for r in read_rows(ledger) if r["record_type"] == "ml4t60_outcome")
    assert outcome["spy_ret"] is not None
    assert outcome["iwm_ret"] is not None
    assert outcome["rsp_ret"] is not None
    assert outcome["cost_bps_side"] == 15.0
    assert verify_file(ledger)["ok"] is True

    rerun = ml4t.run_ml4t60(
        ledger,
        now=after_exit,
        dry_run=False,
        price_dirs=[price_dir],
        panel_path=panel,
        workers=1,
        live_override=live,
        config_hash="abc",
    )
    assert rerun["outcomes_added"] == 0
    assert rerun["entries_added"] == 0


def test_missed_rebalance_does_not_shift_schedule(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    panel = _tiny_panel(tmp_path / "panel.parquet")
    ml4t._TRAINED = None
    ledger = tmp_path / "ledger.jsonl"
    led = Ledger(ledger)
    led.append(
        {
            "record_type": "ml4t60_schedule",
            "source": "ml4t60_shadow",
            "first_signal_session": "2026-12-31",
            "rebalance_every_sessions": 60,
            "config_hash": "abc",
        }
    )
    led.append(
        {
            "record_type": "ml4t60_rebalance",
            "signal_session": "2026-12-31",
            "scheduled_session": "2026-12-31",
        }
    )
    # 60 sessions after 2026-12-31, then one extra session with no rebalance logged.
    due = add_sessions(pd.Timestamp("2026-12-31").date(), 60)
    later = add_sessions(due, 1)
    now = datetime(later.year, later.month, later.day, 22, 0, tzinfo=timezone.utc)
    ml4t.run_ml4t60(
        ledger,
        now=now,
        dry_run=False,
        panel_path=panel,
        workers=1,
        live_override=_live_override(),
        config_hash="abc",
    )
    rows = read_rows(ledger)
    missed = [r for r in rows if r["record_type"] == "ml4t60_rebalance_missed"]
    assert missed
    assert missed[0]["scheduled_session"] == due.isoformat()
    assert missed[0]["schedule_unshifted"] is True
    schedule = next(r for r in rows if r["record_type"] == "ml4t60_schedule")
    assert schedule["first_signal_session"] == "2026-12-31"
    retry = [r for r in rows if r.get("record_type") == "ml4t60_rebalance" and r.get("scheduled_session") == due.isoformat()]
    assert retry
    assert retry[0]["signal_session"] == later.isoformat()
    picks = [r for r in rows if r.get("record_type") == "ml4t60_pick" and r.get("scheduled_session") == due.isoformat()]
    assert len(picks) == 15


def test_register_dry_run_does_not_touch_real_registry(tmp_path: Path) -> None:
    from register_shadow import REAL_REGISTRY, register

    before = REAL_REGISTRY.read_bytes()
    preview = register(REAL_REGISTRY, dry_run=True)
    assert preview["dry_run"] is True
    assert REAL_REGISTRY.read_bytes() == before
    copy = tmp_path / "experiments.jsonl"
    copy.write_bytes(b"")
    applied = register(copy, dry_run=False, write_real=False)
    assert applied["ok"] is True
    assert "PROM-ML4T-06-FWD-SHADOW" in applied["appended"]
    again = register(copy, dry_run=False, write_real=False)
    assert again["ok"] is True
    assert again["appended"] == []
    rows = [json.loads(line) for line in copy.read_text(encoding="utf-8").splitlines() if line.strip()]
    child = next(r for r in rows if r.get("experiment_id") == "PROM-ML4T-06-FWD-SHADOW" and r.get("event_type") == "PREREGISTER")
    assert child["preregistration"]["frozen_parameters"]["slots_per_model"] == 5
    assert child["preregistration"]["lead_sha256"]
    assert REAL_REGISTRY.read_bytes() == before


def test_register_fails_on_changed_lead_hash(tmp_path: Path) -> None:
    from register_shadow import register

    path = tmp_path / "experiments.jsonl"
    path.write_text(
        json.dumps(
            {
                "event_type": "PREREGISTER",
                "experiment_id": "PROM-ML4T-06-FWD-SHADOW",
                "lead_sha256": "0" * 64,
                "preregistration": {"lead_sha256": "0" * 64},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    result = register(path, dry_run=False, write_real=False)
    assert result["ok"] is False
    assert result["error"] == "existing_entry_hash_mismatch"


def _long_bars(folder: Path, tickers: list[str], start: str = "2026-12-31", n: int = 70) -> list[str]:
    sessions = _session_range(start, n)
    for i, tk in enumerate(tickers):
        rows = []
        for j, d in enumerate(sessions):
            base = 100.0 + i + 0.1 * j
            rows.append((d, base, base + 1, base - 1, base + 0.2))
        _write_bars(folder, tk, rows)
    return sessions


def test_total_return_dividend_window_and_pending_on_fetch_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    price_dir = tmp_path / "prices"
    sessions = _long_bars(price_dir, ["AAA", "SPY", "IWM", "RSP"])
    shadow_common.clear_bar_cache()
    ledger = tmp_path / "ledger.jsonl"
    led = Ledger(ledger)
    entry = sessions[1]
    exit_session = sessions[61]
    led.append(
        {
            "record_type": "ml4t60_pick",
            "pick_id": "ml4t60:ridge_60d:2026-12-31:AAA",
            "ticker": "AAA",
            "model": "ridge_60d",
            "generated_at": "2026-12-31T22:30:00Z",
            "entry_session": entry,
        }
    )
    events = {
        "AAA": [
            {"ex_date": entry, "amount": 9.0},
            {"ex_date": sessions[10], "amount": 1.5},
            {"ex_date": exit_session, "amount": 0.5},
            {"ex_date": sessions[62], "amount": 4.0},
        ],
        "SPY": [{"ex_date": sessions[10], "amount": 2.0}],
        "IWM": [],
        "RSP": [],
    }

    def fetcher(ticker, start, end):
        payload = _empty_events(ticker, start, end)
        payload["dividends"] = events.get(ticker, [])
        return payload

    after_entry = datetime(2027, 1, 5, 22, 0, tzinfo=timezone.utc)
    ml4t.resolve_ml4t_rows(Ledger(ledger), read_rows(ledger), after_entry, price_dirs=[price_dir], dividend_fetcher=fetcher)
    after_exit = datetime.fromisoformat(exit_session + "T22:00:00+00:00")
    # session close is enough; use a stamp after the exit open
    from datetime import date as date_cls

    exit_day = date_cls.fromisoformat(exit_session)
    after_exit = datetime(exit_day.year, exit_day.month, exit_day.day, 22, 0, tzinfo=timezone.utc)
    done = ml4t.resolve_ml4t_rows(
        Ledger(ledger),
        read_rows(ledger),
        after_exit,
        price_dirs=[price_dir],
        dividend_fetcher=fetcher,
        cache_dir=tmp_path / "divcache",
    )
    assert done["outcomes_added"] == 1
    outcome = next(r for r in read_rows(ledger) if r["record_type"] == "ml4t60_outcome")
    assert outcome["dividends_cash"] == pytest.approx(2.0)
    entry_px = 100.0 + 0 + 0.1 * 1
    # AAA index 0, entry session index 1: open = 100 + 0.1
    entry_px = 100.1
    exit_px = 100.0 + 0.1 * 61
    expected = net_total_return(entry_px, exit_px, 2.0, 0.0015)
    assert outcome["ret_net_15bps"] == pytest.approx(expected)
    spy_entry = 101.1
    spy_exit = 101.0 + 0.1 * 61
    assert outcome["spy_ret"] == pytest.approx(total_return(spy_entry, spy_exit, 2.0))

    entitled = entitled_dividends(
        {"dividends": events["AAA"], "splits": []},
        date_cls.fromisoformat(entry),
        date_cls.fromisoformat(exit_session),
    )
    assert [x["ex_date"] for x in entitled] == [sessions[10], exit_session]

    ledger2 = tmp_path / "ledger2.jsonl"
    led2 = Ledger(ledger2)
    led2.append(
        {
            "record_type": "ml4t60_pick",
            "pick_id": "ml4t60:ridge_60d:2026-12-31:AAA",
            "ticker": "AAA",
            "model": "ridge_60d",
            "generated_at": "2026-12-31T22:30:00Z",
            "entry_session": entry,
        }
    )

    def boom(ticker, start, end):
        raise ml4t.DividendDataError("mocked_network_failure")

    pending = ml4t.resolve_ml4t_rows(
        Ledger(ledger2),
        read_rows(ledger2),
        after_exit,
        price_dirs=[price_dir],
        dividend_fetcher=boom,
    )
    assert pending["outcomes_added"] == 0
    assert not any(r["record_type"] == "ml4t60_outcome" for r in read_rows(ledger2))


def test_missing_exit_bar_stays_pending_without_delist_evidence(tmp_path: Path) -> None:
    price_dir = tmp_path / "prices"
    sessions = _long_bars(price_dir, ["AAA", "SPY", "IWM", "RSP"], n=20)
    shadow_common.clear_bar_cache()
    ledger = tmp_path / "ledger.jsonl"
    Ledger(ledger).append(
        {
            "record_type": "ml4t60_pick",
            "pick_id": "p1",
            "ticker": "AAA",
            "model": "ridge_60d",
            "generated_at": "2026-12-31T22:30:00Z",
            "entry_session": sessions[1],
        }
    )
    from datetime import date as date_cls

    later = add_sessions(date_cls.fromisoformat(sessions[1]), 60)
    now = datetime(later.year, later.month, later.day, 22, 0, tzinfo=timezone.utc)
    pending = ml4t.resolve_ml4t_rows(
        Ledger(ledger),
        read_rows(ledger),
        now,
        price_dirs=[price_dir],
        delist_lookup=lambda *a, **k: {"confirmed": False, "reason": "no_evidence"},
    )
    assert pending["outcomes_added"] == 0
    assert not any(r["record_type"] == "ml4t60_outcome" for r in read_rows(ledger))

    confirmed = ml4t.resolve_ml4t_rows(
        Ledger(ledger),
        read_rows(ledger),
        now,
        price_dirs=[price_dir],
        delist_lookup=lambda *a, **k: {"confirmed": True, "reason": "test_delist"},
    )
    # SPY also ends before the planned exit, so confirmed delist still needs a terminal mark
    # only if the local series ended; here AAA last bar is before exit.
    assert confirmed["outcomes_added"] == 1
    outcome = next(r for r in read_rows(ledger) if r["record_type"] == "ml4t60_outcome")
    assert outcome["terminal_mark"] is True


def test_outcome_requires_all_benchmarks(tmp_path: Path) -> None:
    price_dir = tmp_path / "prices"
    sessions = _long_bars(price_dir, ["AAA", "SPY", "IWM"], n=70)
    shadow_common.clear_bar_cache()
    ledger = tmp_path / "ledger.jsonl"
    Ledger(ledger).append(
        {
            "record_type": "ml4t60_pick",
            "pick_id": "p1",
            "ticker": "AAA",
            "model": "ridge_60d",
            "generated_at": "2026-12-31T22:30:00Z",
            "entry_session": sessions[1],
        }
    )
    from datetime import date as date_cls

    exit_day = date_cls.fromisoformat(sessions[61])
    now = datetime(exit_day.year, exit_day.month, exit_day.day, 22, 0, tzinfo=timezone.utc)
    pending = ml4t.resolve_ml4t_rows(Ledger(ledger), read_rows(ledger), now, price_dirs=[price_dir])
    assert pending["outcomes_added"] == 0


def test_split_rewrite_uses_current_series_for_entry_and_exit(tmp_path: Path) -> None:
    price_dir = tmp_path / "prices"
    sessions = _long_bars(price_dir, ["AAA", "SPY", "IWM", "RSP"], n=70)
    shadow_common.clear_bar_cache()
    ledger = tmp_path / "ledger.jsonl"
    Ledger(ledger).append(
        {
            "record_type": "ml4t60_pick",
            "pick_id": "p1",
            "ticker": "AAA",
            "model": "ridge_60d",
            "generated_at": "2026-12-31T22:30:00Z",
            "entry_session": sessions[1],
        }
    )
    from datetime import date as date_cls

    entry_day = date_cls.fromisoformat(sessions[1])
    after_entry = datetime(2027, 1, 5, 22, 0, tzinfo=timezone.utc)
    ml4t.resolve_ml4t_rows(Ledger(ledger), read_rows(ledger), after_entry, price_dirs=[price_dir])
    entry_row = next(r for r in read_rows(ledger) if r["record_type"] == "ml4t60_entry")
    assert entry_row["entry_price"] == pytest.approx(100.1)
    # Rewrite the stored series as if a later split rebased history.
    raw = pd.read_parquet(price_dir / "AAA.parquet")
    for col in ("open", "high", "low", "close", "adjusted_close"):
        raw[col] = raw[col] / 2.0
    raw.to_parquet(price_dir / "AAA.parquet", index=False)
    shadow_common.clear_bar_cache()
    exit_day = date_cls.fromisoformat(sessions[61])
    now = datetime(exit_day.year, exit_day.month, exit_day.day, 22, 0, tzinfo=timezone.utc)
    done = ml4t.resolve_ml4t_rows(Ledger(ledger), read_rows(ledger), now, price_dirs=[price_dir])
    assert done["outcomes_added"] == 1
    outcome = next(r for r in read_rows(ledger) if r["record_type"] == "ml4t60_outcome")
    assert outcome["entry_price"] == pytest.approx(50.05)
    assert outcome["exit_price"] == pytest.approx((100.0 + 0.1 * 61) / 2.0)
    assert outcome["ret_gross_total"] == pytest.approx(outcome["exit_price"] / outcome["entry_price"] - 1.0)
    assert entry_day.isoformat() == sessions[1]


def test_feature_row_ignores_future_spike_bar() -> None:
    sessions = _session_range("2025-01-02", 260)
    rows = []
    for i, d in enumerate(sessions):
        px = 50.0 + 0.01 * i
        rows.append((d, px, px + 0.2, px - 0.2, px))
    stock = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close"])
    stock["volume"] = 2_000_000
    stock["adjusted_close"] = stock["close"]
    spy = stock.copy()
    asof = pd.Timestamp(sessions[-2])
    base = last_feature_row(stock.iloc[:-1], spy.iloc[:-1], asof)
    spiked = stock.copy()
    spiked.loc[spiked.index[-1], ["open", "high", "low", "close", "adjusted_close"]] = 0.01
    leaked = last_feature_row(spiked, spy, asof)
    assert base is not None and leaked is not None
    assert leaked["mom_12_1"] == pytest.approx(base["mom_12_1"])
    assert leaked["raw_close"] == pytest.approx(base["raw_close"])


def test_coverage_blocks_partial_universe(tmp_path: Path) -> None:
    price_dir = tmp_path / "prices"
    sessions = _session_range("2026-12-30", 2)
    _write_bars(price_dir, "SPY", [(sessions[1], 100, 101, 99, 100)])
    for i in range(10):
        day = sessions[1] if i < 8 else sessions[0]
        _write_bars(price_dir, f"T{i}", [(sessions[0], 10, 11, 9, 10), (day, 10, 11, 9, 10)] if day == sessions[1] else [(sessions[0], 10, 11, 9, 10)])
    cov = universe_coverage(pd.Timestamp(sessions[1]).date(), price_dirs=[price_dir], min_frac=0.95)
    assert cov["blocked"] is True
    spy_missing = universe_coverage(pd.Timestamp(sessions[1]).date(), price_dirs=[price_dir])
    assert spy_missing["spy_ok"] is True


def test_refresh_wait_and_dry_run_does_not_query(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def query():
        calls["n"] += 1
        if calls["n"] < 2:
            return "Status: Running\n"
        return "Status: Ready\n"

    waited = wait_for_refresh(timeout_s=5, poll_s=0, query=query, sleeper=lambda s: None)
    assert waited["timed_out"] is False
    panel = _tiny_panel(tmp_path / "panel.parquet")
    monkeypatch.setattr(ml4t, "PANEL_PATH", panel)
    ml4t._TRAINED = None
    queried = {"n": 0}

    def boom():
        queried["n"] += 1
        raise AssertionError("dry-run must not query refresh")

    result = ml4t.run_ml4t60(
        tmp_path / "ledger.jsonl",
        now=datetime(2027, 1, 1, 22, 0, tzinfo=timezone.utc),
        dry_run=True,
        panel_path=panel,
        workers=1,
        live_override=_live_override(),
        refresh_query=boom,
    )
    assert result["ok"] is True
    assert queried["n"] == 0
    assert not (tmp_path / "ledger.jsonl").exists()


def test_incomplete_rebalance_recovers_without_duplicates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    panel = _tiny_panel(tmp_path / "panel.parquet")
    monkeypatch.setattr(ml4t, "PANEL_PATH", panel)
    ml4t._TRAINED = None
    live = _live_override()
    ledger = tmp_path / "ledger.jsonl"
    now = datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc)
    first = ml4t.run_ml4t60(
        ledger,
        now=now,
        dry_run=False,
        panel_path=panel,
        workers=1,
        live_override=live,
        config_hash="abc",
    )
    assert first["wrote_ledger"] is True
    rows = read_rows(ledger)
    picks = [r for r in rows if r["record_type"] == "ml4t60_pick"]
    assert len(picks) == 15
    # Simulate a crash that kept the rebalance payload but lost some pick rows.
    kept = [r for r in rows if not (r["record_type"] == "ml4t60_pick" and r["rank"] > 3)]
    ledger.write_text("", encoding="utf-8")
    led = Ledger(ledger)
    for row in kept:
        payload = {k: v for k, v in row.items() if k not in {"seq", "prev_hash", "row_hash", "schema"}}
        led.append(payload)
    recovered = ml4t.run_ml4t60(
        ledger,
        now=now,
        dry_run=False,
        panel_path=panel,
        workers=1,
        live_override=live,
        config_hash="abc",
    )
    rows2 = read_rows(ledger)
    assert len([r for r in rows2 if r["record_type"] == "ml4t60_pick"]) == 15
    assert recovered["ok"] is True
    again = ml4t.run_ml4t60(
        ledger,
        now=now,
        dry_run=False,
        panel_path=panel,
        workers=1,
        live_override=live,
        config_hash="abc",
    )
    assert len([r for r in read_rows(ledger) if r["record_type"] == "ml4t60_pick"]) == 15
    assert again["ok"] is True


def test_schedule_hash_mismatch_still_resolves_entries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    panel = _tiny_panel(tmp_path / "panel.parquet")
    ml4t._TRAINED = None
    price_dir = tmp_path / "prices"
    live = _live_override()
    _long_bars(price_dir, list(live["ticker"]) + ["SPY", "IWM", "RSP"], n=5)
    shadow_common.clear_bar_cache()
    ledger = tmp_path / "ledger.jsonl"
    led = Ledger(ledger)
    led.append(
        {
            "record_type": "ml4t60_schedule",
            "first_signal_session": "2026-12-31",
            "rebalance_every_sessions": 60,
            "config_hash": "old-hash",
        }
    )
    led.append(
        {
            "record_type": "ml4t60_pick",
            "pick_id": "ml4t60:ridge_60d:2026-12-31:L00",
            "ticker": "L00",
            "model": "ridge_60d",
            "generated_at": "2026-12-31T22:30:00Z",
            "entry_session": "2027-01-04",
            "signal_session": "2026-12-31",
        }
    )
    result = ml4t.run_ml4t60(
        ledger,
        now=datetime(2027, 1, 5, 22, 0, tzinfo=timezone.utc),
        dry_run=False,
        price_dirs=[price_dir],
        panel_path=panel,
        workers=1,
        live_override=live,
        config_hash="new-hash",
    )
    assert result["status"] == "HASH_MISMATCH"
    assert any(r["record_type"] == "ml4t60_entry" for r in read_rows(ledger))
    assert not any(r.get("record_type") == "ml4t60_rebalance" and r.get("signal_session") == "2027-01-05" for r in read_rows(ledger))


def test_generated_at_stamped_after_scoring_when_now_omitted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    panel = _tiny_panel(tmp_path / "panel.parquet")
    monkeypatch.setattr(ml4t, "PANEL_PATH", panel)
    ml4t._TRAINED = None
    stamps = [
        datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc),
        datetime(2026, 12, 31, 22, 40, tzinfo=timezone.utc),
    ]

    class FakeDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            stamp = stamps.pop(0) if stamps else datetime(2026, 12, 31, 22, 40, tzinfo=timezone.utc)
            return stamp if tz is None else stamp.astimezone(tz)

    monkeypatch.setattr(ml4t, "datetime", FakeDateTime)
    ledger = tmp_path / "ledger.jsonl"
    ml4t.run_ml4t60(
        ledger,
        now=None,
        dry_run=False,
        panel_path=panel,
        workers=1,
        live_override=_live_override(),
        config_hash="abc",
        now_explicit=False,
    )
    reb = next(r for r in read_rows(ledger) if r["record_type"] == "ml4t60_rebalance")
    assert reb["generated_at"] == "2026-12-31T22:40:00Z"


def test_first_blocked_run_does_not_anchor_schedule(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    panel = _tiny_panel(tmp_path / "panel.parquet")
    ml4t._TRAINED = None
    ledger = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(
        ml4t,
        "generate_picks",
        lambda *a, **k: {"ok": False, "status": "DATA_BLOCKED", "reason": "partial_universe_missing_asof_bar", "picks": {}},
    )
    blocked = ml4t.run_ml4t60(
        ledger,
        now=datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc),
        dry_run=False,
        panel_path=panel,
        workers=1,
        live_override=_live_override(),
        config_hash="abc",
    )
    assert blocked["status"] == "DATA_BLOCKED"
    rows = read_rows(ledger)
    assert not any(r["record_type"] == "ml4t60_schedule" for r in rows)
    assert any(r["record_type"] == "ml4t60_rebalance_blocked" for r in rows)


def test_yahoo_dividends_are_not_split_adjusted_twice():
    import datetime as _dt
    events = {
        "dividends": [{"ex_date": "2014-05-08", "amount": 0.1175}],
        "splits": [{"date": "2014-06-09", "numerator": 7.0, "denominator": 1.0}],
    }
    got = entitled_dividends(events, _dt.date(2014, 5, 1), _dt.date(2014, 7, 1))
    assert len(got) == 1
    assert got[0]["amount_split_adjusted"] == 0.1175
