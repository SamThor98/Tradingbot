"""Behavioral tests for HOLD_QUAL_60D_PIT forward shadow. No network, no real ledger."""

from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "research" / "forward_ledger"
sys.path.insert(0, str(PKG))

from calendar_nyse import add_sessions, is_session
from holdqual_pit_rank import QUALITY_COLS, pit_quality_ranks
from ledger import Ledger, read_rows, verify_file
from shadow_holdqual import fill_slots, simulate_hold_stop
from shadow_holdqual_pit import (
    build_reference_events,
    check_sec_snapshot_age,
    clear_pit_bar_cache,
    facts_cache_needs_rebuild,
    facts_snapshot_date,
    load_pit_config,
    maybe_refresh_pit_facts,
    resolve_holdqual_pit_rows,
    run_holdqual_pit,
    select_picks,
    stage2_feature_frame,
)
from shadow_leads import run_shadow_leads


def _sessions(start: str, n: int) -> list[str]:
    out = []
    cur = date.fromisoformat(start)
    while len(out) < n:
        if is_session(cur):
            out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def _write_bars(folder: Path, ticker: str, rows: list[tuple[str, float, float, float, float]], volume: float = 2_000_000) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close"])
    df["volume"] = volume
    df["adjusted_close"] = df["close"]
    df.to_parquet(folder / f"{ticker}.parquet", index=False)


def _override(asof: str = "2026-12-31") -> pd.DataFrame:
    rows = []
    for i, tk in enumerate(["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH", "III", "JJJ"]):
        rec = {
            "ticker": tk,
            "cik": f"{i+1:010d}",
            "signal_date": pd.Timestamp(asof),
            "rs_126d": 0.05 * (i + 1),
            "stage2": 1,
            "iwm_ok": True,
        }
        for col in QUALITY_COLS:
            rec[col] = 0.2 + 0.1 * i
        rows.append(rec)
    return pd.DataFrame(rows)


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
def _mock_dividends(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "shadow_holdqual_pit.load_events",
        lambda ticker, start, end, cache_dir=None, fetcher=None, use_cache=True: (
            fetcher(ticker, start, end) if fetcher is not None else _empty_events(ticker, start, end)
        ),
    )


def test_pit_config_hash_and_ml4t_hash_untouched() -> None:
    pit = load_pit_config()
    assert pit["places_order"] is False
    assert pit["arm_id"] == "HOLD_QUAL_60D_PIT"
    assert pit["lead_sha256"]
    assert pit["config_sha256"]
    frozen = json.loads((PKG / "shadow_forward_config.json").read_text(encoding="utf-8"))
    assert frozen["config_sha256"] == "ade8ed55f2d06a73c40e8bbbb26893e1db9f836c8eaa8e2a3a790d5579c3912f"
    assert frozen["ml4t60"]["lead_sha256"] == "47eb0d7b7cf5127c91a452b33d81f1951b4b9fc29d405a1c0c6166168d212245"


def test_trailing_pit_rank_ignores_future_events() -> None:
    sessions = pd.to_datetime(_sessions("2019-01-02", 8))
    rows = []
    for i, d in enumerate(sessions):
        for k, tk in enumerate(["AAA", "BBB"]):
            rec = {"ticker": tk, "signal_date": d, "stage2": 1, "ev_id": i * 2 + k}
            for col in QUALITY_COLS:
                rec[col] = 0.1 * (k + 1) + 0.01 * i
            rows.append(rec)
    ev = pd.DataFrame(rows)
    base = pit_quality_ranks(ev, sessions, window_sessions=5)
    future = ev.copy()
    extra = ev.iloc[:2].copy()
    extra["signal_date"] = sessions[-1] + pd.Timedelta(days=3)
    extra["ev_id"] = extra["ev_id"] + 100
    for col in QUALITY_COLS:
        extra[col] = 9.0
    future = pd.concat([future, extra], ignore_index=True)
    later = pit_quality_ranks(future, list(sessions) + [sessions[-1] + pd.Timedelta(days=3)], window_sessions=5)
    left = base[base["signal_date"] <= sessions[-2]][["ev_id", "fund_quality_pct_pit"]].sort_values("ev_id")
    right = later[later["ev_id"].isin(left["ev_id"])][["ev_id", "fund_quality_pct_pit"]].sort_values("ev_id")
    assert np.allclose(left["fund_quality_pct_pit"], right["fund_quality_pct_pit"])


def test_stage2_selection_requires_trend_and_fresh_breakout() -> None:
    sessions = _sessions("2025-01-02", 230)
    rows = []
    px = 10.0
    for i, d in enumerate(sessions):
        px = 10.0 + 0.05 * i
        high = px + 0.1
        rows.append((d, px, high, px - 0.1, px))
    # Keep the prior 20 sessions inside a range, then break out on the last bar.
    base_high = rows[-21][2]
    for j in range(-21, -1):
        d, _op, high, low, close = rows[j]
        capped = min(close, base_high - 0.2)
        rows[j] = (d, capped, min(high, base_high), min(low, capped - 0.1), capped)
    last = list(rows[-1])
    last[4] = base_high + 1.5
    last[2] = last[4] + 0.2
    last[1] = last[4]
    last[3] = last[4] - 0.2
    rows[-1] = tuple(last)
    bars = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close"])
    bars["date"] = pd.to_datetime(bars["date"])
    bars = bars.set_index("date")
    framed = pd.DataFrame(
        {
            "adj_close": bars["close"],
            "adj_high": bars["high"],
            "raw_close": bars["close"],
            "volume": 2_000_000.0,
        },
        index=bars.index,
    )
    feat = stage2_feature_frame(framed, pd.Timestamp(sessions[-1]).date())
    last_row = feat.iloc[-1]
    assert bool(last_row["stage2"]) is True
    assert bool(last_row["fresh_bo20"]) is True
    # A later spike must not change the as-of features.
    spiked = framed.copy()
    spiked.loc[spiked.index[-1], ["adj_close", "adj_high", "raw_close"]] = 0.01
    earlier = stage2_feature_frame(framed.iloc[:-1], pd.Timestamp(sessions[-2]).date())
    leaked = stage2_feature_frame(spiked, pd.Timestamp(sessions[-2]).date())
    assert bool(leaked.iloc[-1]["stage2"]) == bool(earlier.iloc[-1]["stage2"])


def test_slots_rank_and_skip_held_ticker() -> None:
    cands = pd.DataFrame({"ticker": ["AAA", "BBB", "CCC"], "rs_126d": [0.1, 0.9, 0.5], "fund_quality_pct_pit": [0.7, 0.8, 0.9]})
    held = [{"ticker": "BBB", "exit_session": "2027-02-01"}]
    filled = fill_slots(cands, held, date(2027, 1, 4), max_slots=3)
    assert [x["ticker"] for x in filled] == ["BBB", "CCC", "AAA"]
    day = cands.copy()
    picks = select_picks(day, held, date(2027, 1, 4), True)
    assert [p["ticker"] for p in picks] == ["CCC", "AAA"]


def test_next_open_entry_and_stop_time_exits(tmp_path: Path) -> None:
    price_dir = tmp_path / "prices"
    sessions = _sessions("2026-12-31", 70)
    for i, tk in enumerate(["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH", "III", "JJJ", "SPY", "IWM", "RSP"]):
        start_px = 100.0 + i
        rows = []
        for j, d in enumerate(sessions):
            px = start_px + 0.1 * j
            rows.append((d, px, px + 1, px - 1, px + 0.2))
        _write_bars(price_dir, tk, rows)
    clear_pit_bar_cache()
    ledger = tmp_path / "ledger.jsonl"
    now = datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc)
    override = _override()
    first = run_holdqual_pit(
        ledger,
        now=now,
        dry_run=False,
        price_dirs=[price_dir],
        live_override=override,
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
        workers=1,
    )
    assert first["ok"] is True
    picks = [r for r in read_rows(ledger) if r["record_type"] == "holdqual_pit_pick"]
    assert len(picks) == 5
    assert all(r["reference_price"] is None for r in picks)
    after_open = datetime(2027, 1, 4, 22, 0, tzinfo=timezone.utc)
    entered = run_holdqual_pit(
        ledger,
        now=after_open,
        dry_run=False,
        price_dirs=[price_dir],
        live_override=override,
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
        workers=1,
        dividend_fetcher=_empty_events,
    )
    assert entered["entries_added"] == 5
    entries = [r for r in read_rows(ledger) if r["record_type"] == "holdqual_pit_entry"]
    assert entries[0]["entry_session"] == "2027-01-04"
    bars = pd.DataFrame(
        {
            "open": [100.0, 100.0, 100.0],
            "high": [101.0, 101.0, 101.0],
            "low": [99.0, 87.0, 99.0],
            "close": [100.0, 90.0, 100.0],
        },
        index=pd.to_datetime(["2027-01-04", "2027-01-05", "2027-01-06"]),
    )
    stopped = simulate_hold_stop(bars, date(2027, 1, 4), hold_sessions=60, stop_pct=0.12)
    assert stopped["reason"] == "stop"
    time_sessions = _sessions("2027-01-04", 61)
    time_rows = [(d, 100.0, 101.0, 99.0, 100.0 + 0.01 * i) for i, d in enumerate(time_sessions)]
    time_bars = pd.DataFrame(time_rows, columns=["date", "open", "high", "low", "close"])
    time_bars["date"] = pd.to_datetime(time_bars["date"])
    timed = simulate_hold_stop(time_bars.set_index("date"), date(2027, 1, 4), hold_sessions=60, stop_pct=0.12)
    assert timed["reason"] == "time"
    assert timed["exit_session"] == time_sessions[60]


def test_outcomes_include_benchmarks_and_are_idempotent(tmp_path: Path) -> None:
    price_dir = tmp_path / "prices"
    sessions = _sessions("2026-12-31", 70)
    for i, tk in enumerate(["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH", "III", "JJJ", "SPY", "IWM", "RSP"]):
        rows = []
        for j, d in enumerate(sessions):
            px = 50.0 + i + 0.05 * j
            rows.append((d, px, px + 0.5, px - 0.5, px + 0.1))
        _write_bars(price_dir, tk, rows)
    clear_pit_bar_cache()
    ledger = tmp_path / "ledger.jsonl"
    override = _override()
    run_holdqual_pit(
        ledger,
        now=datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc),
        dry_run=False,
        price_dirs=[price_dir],
        live_override=override,
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
        workers=1,
    )
    exit_session = add_sessions(date(2027, 1, 4), 60)
    done = run_holdqual_pit(
        ledger,
        now=datetime(exit_session.year, exit_session.month, exit_session.day, 22, 0, tzinfo=timezone.utc),
        dry_run=False,
        price_dirs=[price_dir],
        live_override=override,
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
        workers=1,
        dividend_fetcher=_empty_events,
        cache_dir=tmp_path / "div",
    )
    outcomes = [r for r in read_rows(ledger) if r["record_type"] == "holdqual_pit_outcome"]
    assert outcomes
    assert outcomes[0]["spy_ret"] is not None
    assert outcomes[0]["iwm_ret"] is not None
    assert outcomes[0]["rsp_ret"] is not None
    assert outcomes[0]["ret_net_15bps"] is not None
    assert outcomes[0]["ret_net_30bps"] is not None
    again = run_holdqual_pit(
        ledger,
        now=datetime(exit_session.year, exit_session.month, exit_session.day, 22, 0, tzinfo=timezone.utc),
        dry_run=False,
        price_dirs=[price_dir],
        live_override=override,
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
        workers=1,
        dividend_fetcher=_empty_events,
        cache_dir=tmp_path / "div",
    )
    assert again["outcomes_added"] == 0
    assert len([r for r in read_rows(ledger) if r["record_type"] == "holdqual_pit_pick"]) == 5
    assert verify_file(ledger)["ok"] is True
    assert done["ok"] is True


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    ledger = tmp_path / "ledger.jsonl"
    Ledger(ledger).append({"record_type": "run", "note": "seed"})
    before = ledger.read_bytes()
    result = run_holdqual_pit(
        ledger,
        now=datetime(2026, 12, 31, 22, 0, tzinfo=timezone.utc),
        dry_run=True,
        live_override=_override(),
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
        workers=1,
    )
    assert result["dry_run"] is True
    assert result["wrote_ledger"] is False
    assert len(result["picks"]) == 5
    assert ledger.read_bytes() == before
    assert not (tmp_path / "ref.parquet").exists()


def _write_snapshot_files(tmp_path: Path, pit_day: str | None, ml4t_day: str | None) -> tuple[Path, Path, Path]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    facts = tmp_path / "facts.parquet"
    meta = tmp_path / "facts_meta.json"
    fund = tmp_path / "fundamentals.parquet"
    if pit_day is not None:
        pd.DataFrame({"available_at": [pit_day]}).to_parquet(facts, index=False)
        meta.write_text(json.dumps({"available_at_max": pit_day}), encoding="utf-8")
    if ml4t_day is not None:
        pd.DataFrame({"decision_date": [ml4t_day]}).to_parquet(fund, index=False)
    return facts, meta, fund


def test_sec_snapshot_age_ops_check(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    facts, meta, fund = _write_snapshot_files(tmp_path, "2026-10-01", "2026-12-31")
    dry = check_sec_snapshot_age(
        asof=date(2026, 12, 31),
        dry_run=True,
        log_dir=log_dir,
        facts_path=facts,
        meta_path=meta,
        ml4t_fund_path=fund,
    )
    assert dry["stale"] is True
    assert dry["wrote_log"] is False
    assert dry["asof_clock"] == "last_completed_session"
    assert not log_dir.exists()
    live = check_sec_snapshot_age(
        asof=date(2026, 12, 31),
        dry_run=False,
        log_dir=log_dir,
        facts_path=facts,
        meta_path=meta,
        ml4t_fund_path=fund,
    )
    assert live["stale"] is True
    assert live["pit_cache"]["stale"] is True
    assert live["ml4t_fundamentals"]["stale"] is False
    assert live["wrote_log"] is True
    text = (log_dir / "sec_fundamentals_snapshot.log").read_text(encoding="utf-8")
    assert "SEC_SNAPSHOT_AGE" in text
    assert "ml4t_snapshot=" in text
    facts2, meta2, fund2 = _write_snapshot_files(tmp_path / "fresh", "2026-10-10", "2026-10-10")
    fresh = check_sec_snapshot_age(
        asof=date(2026, 10, 20),
        dry_run=True,
        log_dir=log_dir,
        facts_path=facts2,
        meta_path=meta2,
        ml4t_fund_path=fund2,
    )
    assert fresh["stale"] is False
    missing_facts, missing_meta, fund_ok = _write_snapshot_files(tmp_path / "missing", None, "2026-12-31")
    zip_path = tmp_path / "companyfacts.zip"
    zip_path.write_bytes(b"zip")
    missing = check_sec_snapshot_age(
        asof=date(2026, 12, 31),
        dry_run=True,
        log_dir=log_dir,
        facts_path=missing_facts,
        meta_path=missing_meta,
        ml4t_fund_path=fund_ok,
    )
    assert missing["pit_cache"]["missing"] is True
    assert missing["stale"] is True
    assert facts_snapshot_date(missing_facts, missing_meta) is None
    stale_ml4t_facts, stale_ml4t_meta, stale_ml4t = _write_snapshot_files(tmp_path / "ml4t", "2026-12-31", "2026-10-01")
    ml4t_stale = check_sec_snapshot_age(
        asof=date(2026, 12, 31),
        dry_run=True,
        facts_path=stale_ml4t_facts,
        meta_path=stale_ml4t_meta,
        ml4t_fund_path=stale_ml4t,
    )
    assert ml4t_stale["ml4t_fundamentals"]["stale"] is True
    assert ml4t_stale["stale"] is True


def test_shadow_dry_run_does_not_touch_real_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from shadow_common import REAL_LEDGER

    before = REAL_LEDGER.read_bytes() if REAL_LEDGER.exists() else None
    panel = tmp_path / "panel.parquet"
    # Reuse a tiny ML4T panel from the sibling test module helpers by writing a stub via monkeypatch.
    import shadow_ml4t60 as ml4t

    dates = pd.to_datetime(_sessions("2018-01-02", 12))
    rows = []
    rng = np.random.default_rng(1)
    for dt in dates:
        for i in range(40):
            rec = {c: 0.1 for c in ml4t.BASE_FEATURES}
            rec.update({"ticker": f"T{i:03d}", "signal_date": dt, "net_60": float(rng.normal(0.01, 0.05))})
            rows.append(rec)
    pd.DataFrame(rows).to_parquet(panel, index=False)
    monkeypatch.setattr(ml4t, "PANEL_PATH", panel)
    ml4t._TRAINED = None
    live = []
    rng = np.random.default_rng(7)
    for i in range(12):
        rec = {c: float(rng.normal()) for c in ml4t.BASE_FEATURES}
        rec.update({"ticker": f"L{i:02d}", "signal_date": pd.Timestamp("2026-12-31"), "raw_close": 20.0, "adv20": 2_000_000.0, "history_ok": True})
        live.append(rec)
    result = run_shadow_leads(
        tmp_path / "ledger.jsonl",
        now=datetime(2027, 1, 1, 22, 0, tzinfo=timezone.utc),
        dry_run=True,
        workers=1,
        panel_path=panel,
        live_override=pd.DataFrame(live),
        hold_override=_override("2026-12-31"),
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
    )
    assert result["dry_run"] is True
    assert result["holdqual60"]["picks"]
    if before is None:
        assert not REAL_LEDGER.exists()
    else:
        assert REAL_LEDGER.read_bytes() == before


def test_refresh_timeout_blocks_without_caching_partial_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    queried = {"n": 0}

    def boom():
        queried["n"] += 1
        raise AssertionError("refresh query should be mocked via wait_for_refresh")

    monkeypatch.setattr(
        "shadow_holdqual_pit.wait_for_refresh",
        lambda query=None: {"timed_out": True, "running_after_wait": True, "waited_s": 1.0, "polls": 1, "status": "Running"},
    )
    ledger = tmp_path / "ledger.jsonl"
    ref = tmp_path / "ref.parquet"
    result = run_holdqual_pit(
        ledger,
        now=datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc),
        dry_run=False,
        live_override=_override(),
        facts_path=tmp_path / "facts.parquet",
        ref_path=ref,
        workers=1,
        skip_refresh_wait=False,
        refresh_query=boom,
    )
    assert result["status"] == "DATA_BLOCKED"
    assert result["reason"] == "refresh_still_running_after_wait"
    assert not ref.exists()
    rows = read_rows(ledger)
    assert any(r["record_type"] == "holdqual_pit_blocked" for r in rows)
    assert not any(r["record_type"] == "holdqual_pit_scan" for r in rows)
    assert queried["n"] == 0


def test_partial_universe_blocks_without_caching(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    price_dir = tmp_path / "prices"
    sessions = _sessions("2026-12-30", 2)
    _write_bars(price_dir, "SPY", [(sessions[0], 100, 101, 99, 100), (sessions[1], 100, 101, 99, 100)])
    for i in range(10):
        if i < 7:
            _write_bars(price_dir, f"T{i}", [(sessions[0], 10, 11, 9, 10), (sessions[1], 10, 11, 9, 10)])
        else:
            _write_bars(price_dir, f"T{i}", [(sessions[0], 10, 11, 9, 10)])
    clear_pit_bar_cache()
    monkeypatch.setattr(
        "shadow_holdqual_pit.wait_for_refresh",
        lambda query=None: {"timed_out": False, "running_after_wait": False, "waited_s": 0.0, "polls": 0, "status": "Ready"},
    )
    ledger = tmp_path / "ledger.jsonl"
    ref = tmp_path / "ref.parquet"
    result = run_holdqual_pit(
        ledger,
        now=datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc),
        dry_run=False,
        price_dirs=[price_dir],
        facts_path=tmp_path / "facts.parquet",
        ref_path=ref,
        workers=1,
        skip_refresh_wait=False,
    )
    assert result["status"] == "DATA_BLOCKED"
    assert result["reason"] == "partial_universe_missing_asof_bar"
    assert not ref.exists()
    assert not any(r["record_type"] == "holdqual_pit_scan" for r in read_rows(ledger))


def test_ml4t_refresh_timeout_skips_second_wait(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def wait(query=None):
        calls["n"] += 1
        return {"timed_out": False, "running_after_wait": False, "waited_s": 0.0, "polls": 0, "status": "Ready"}

    monkeypatch.setattr("shadow_holdqual_pit.wait_for_refresh", wait)
    ledger = tmp_path / "ledger.jsonl"
    result = run_holdqual_pit(
        ledger,
        now=datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc),
        dry_run=False,
        live_override=_override(),
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
        workers=1,
        skip_refresh_wait=False,
        ml4t_refresh_wait={"timed_out": True, "status": "Running"},
    )
    assert result["status"] == "DATA_BLOCKED"
    assert result["skipped_second_wait"] is True
    assert calls["n"] == 0


def test_dry_run_does_not_query_refresh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(query=None):
        raise AssertionError("dry-run must not wait for refresh")

    monkeypatch.setattr("shadow_holdqual_pit.wait_for_refresh", boom)
    result = run_holdqual_pit(
        tmp_path / "ledger.jsonl",
        now=datetime(2026, 12, 31, 22, 0, tzinfo=timezone.utc),
        dry_run=True,
        live_override=_override(),
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
        workers=1,
    )
    assert result["ok"] is True
    assert result["wrote_ledger"] is False
    assert not (tmp_path / "ledger.jsonl").exists()


def test_generated_at_uses_actual_record_time_unless_explicit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stamps = [
        datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc),
        datetime(2026, 12, 31, 22, 40, tzinfo=timezone.utc),
    ]

    class FakeDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            stamp = stamps.pop(0) if stamps else datetime(2026, 12, 31, 22, 40, tzinfo=timezone.utc)
            return stamp if tz is None else stamp.astimezone(tz)

    monkeypatch.setattr("shadow_holdqual_pit.datetime", FakeDateTime)
    ledger = tmp_path / "ledger.jsonl"
    run_holdqual_pit(
        ledger,
        now=None,
        dry_run=False,
        live_override=_override(),
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
        workers=1,
        now_explicit=False,
    )
    scan = next(r for r in read_rows(ledger) if r["record_type"] == "holdqual_pit_scan")
    assert scan["generated_at"] == "2026-12-31T22:40:00Z"
    pick = next(r for r in read_rows(ledger) if r["record_type"] == "holdqual_pit_pick")
    assert pick["generated_at"] == "2026-12-31T22:40:00Z"

    ledger2 = tmp_path / "ledger2.jsonl"
    run_holdqual_pit(
        ledger2,
        now=datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc),
        dry_run=False,
        live_override=_override(),
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref2.parquet",
        workers=1,
        now_explicit=True,
    )
    scan2 = next(r for r in read_rows(ledger2) if r["record_type"] == "holdqual_pit_scan")
    assert scan2["generated_at"] == "2026-12-31T22:30:00Z"


def test_generated_at_after_next_open_uses_following_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stamps = [
        datetime(2027, 1, 4, 14, 0, tzinfo=timezone.utc),
        datetime(2027, 1, 4, 14, 31, tzinfo=timezone.utc),
    ]

    class FakeDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            stamp = stamps.pop(0) if stamps else datetime(2027, 1, 4, 14, 31, tzinfo=timezone.utc)
            return stamp if tz is None else stamp.astimezone(tz)

    monkeypatch.setattr("shadow_holdqual_pit.datetime", FakeDateTime)
    ledger = tmp_path / "ledger.jsonl"
    run_holdqual_pit(
        ledger,
        now=None,
        dry_run=False,
        live_override=_override("2026-12-31"),
        facts_path=tmp_path / "facts.parquet",
        ref_path=tmp_path / "ref.parquet",
        workers=1,
        now_explicit=False,
    )
    scan = next(r for r in read_rows(ledger) if r["record_type"] == "holdqual_pit_scan")
    assert scan["generated_at"] == "2027-01-04T14:31:00Z"
    assert scan["entry_session"] == "2027-01-05"
    assert scan["signal_session"] == "2026-12-31"


def test_resolve_ignores_bars_after_last_completed_session(tmp_path: Path) -> None:
    price_dir = tmp_path / "prices"
    sessions = _sessions("2026-12-31", 8)
    for i, tk in enumerate(["AAA", "SPY", "IWM", "RSP"]):
        rows = []
        for j, d in enumerate(sessions):
            px = 100.0 + i
            low = 80.0 if tk == "AAA" and d == sessions[3] else px - 1
            rows.append((d, px, px + 1, low, px))
        _write_bars(price_dir, tk, rows)
    clear_pit_bar_cache()
    ledger_path = tmp_path / "ledger.jsonl"
    led = Ledger(ledger_path)
    led.append(
        {
            "record_type": "holdqual_pit_pick",
            "pick_id": "holdqual_pit:2026-12-31:AAA",
            "ticker": "AAA",
            "generated_at": "2026-12-31T22:30:00Z",
            "entry_session": sessions[1],
            "signal_session": "2026-12-31",
        }
    )
    asof_now = datetime.fromisoformat(sessions[2] + "T22:00:00+00:00")
    pending = resolve_holdqual_pit_rows(
        Ledger(ledger_path),
        read_rows(ledger_path),
        asof_now,
        price_dirs=[price_dir],
        dividend_fetcher=_empty_events,
    )
    assert pending["outcomes_added"] == 0
    assert not any(r["record_type"] == "holdqual_pit_outcome" for r in read_rows(ledger_path))
    later = datetime.fromisoformat(sessions[3] + "T22:00:00+00:00")
    done = resolve_holdqual_pit_rows(
        Ledger(ledger_path),
        read_rows(ledger_path),
        later,
        price_dirs=[price_dir],
        dividend_fetcher=_empty_events,
    )
    assert done["outcomes_added"] == 1
    outcome = next(r for r in read_rows(ledger_path) if r["record_type"] == "holdqual_pit_outcome")
    assert outcome["exit_session"] == sessions[3]
    assert outcome["exit_reason"] == "stop"


def test_cached_reference_events_after_asof_are_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    asof = date(2026, 12, 31)
    sessions = [pd.Timestamp(x) for x in _sessions("2026-12-28", 4)]
    rows = []
    for d in sessions:
        for i, tk in enumerate(["AAA", "BBB"]):
            rec = {
                "ticker": tk,
                "cik": f"{i+1:010d}",
                "signal_date": d,
                "stage2": 1,
                "rs_126d": 0.1,
            }
            for col in QUALITY_COLS:
                rec[col] = 0.2 + 0.1 * i
            rows.append(rec)
    future = dict(rows[0])
    future["signal_date"] = pd.Timestamp("2027-01-04")
    future["ticker"] = "ZZZ"
    for col in QUALITY_COLS:
        future[col] = 9.0
    cached = pd.DataFrame(rows + [future])
    ref = tmp_path / "ref.parquet"
    cached.to_parquet(ref, index=False)
    (tmp_path / "ref_coverage.json").write_text(
        json.dumps({"sessions": [pd.Timestamp(x).date().isoformat() for x in sessions], "asof": asof.isoformat()}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "shadow_holdqual_pit.session_window",
        lambda asof_date, n, price_dirs=None: [pd.Timestamp(x).date() for x in sessions],
    )
    events = build_reference_events(asof, ref_path=ref, write_cache=False, facts_path=tmp_path / "facts.parquet")
    assert pd.Timestamp("2027-01-04") not in set(pd.to_datetime(events["signal_date"]))
    assert "ZZZ" not in set(events["ticker"])


def test_facts_refresh_dry_run_and_source_mtime(tmp_path: Path) -> None:
    facts = tmp_path / "facts.parquet"
    meta = tmp_path / "meta.json"
    zip_path = tmp_path / "companyfacts.zip"
    acc = tmp_path / "acc.parquet"
    zip_path.write_bytes(b"zip")
    acc.write_bytes(b"acc")
    pd.DataFrame({"available_at": ["2026-12-31"]}).to_parquet(facts, index=False)
    meta.write_text(
        json.dumps(
            {
                "available_at_max": "2026-12-31",
                "source_zip_mtime": zip_path.stat().st_mtime,
                "source_acceptance_mtime": acc.stat().st_mtime,
            }
        ),
        encoding="utf-8",
    )
    assert facts_cache_needs_rebuild(facts, meta, zip_path, acc) is False
    dry = maybe_refresh_pit_facts(dry_run=True, facts_path=facts, meta_path=meta, zip_path=zip_path, acc_path=acc)
    assert dry["wrote"] is False
    assert dry["rebuilt"] is False
    before = facts.read_bytes()
    zip_path.write_bytes(b"zip-newer")
    os_later = zip_path.stat().st_mtime + 5
    os.utime(zip_path, (os_later, os_later))
    assert facts_cache_needs_rebuild(facts, meta, zip_path, acc) is True

    def fake_extract(**kwargs):
        pd.DataFrame({"available_at": ["2027-01-01"]}).to_parquet(kwargs["out_path"], index=False)
        kwargs["meta_path"].write_text(json.dumps({"available_at_max": "2027-01-01"}), encoding="utf-8")
        return {"rows": 1}

    rebuilt = maybe_refresh_pit_facts(
        dry_run=False,
        facts_path=facts,
        meta_path=meta,
        zip_path=zip_path,
        acc_path=acc,
        extractor=fake_extract,
    )
    assert rebuilt["rebuilt"] is True
    assert facts.read_bytes() != before
    dry_run_ledger = tmp_path / "ledger.jsonl"
    missing_facts = tmp_path / "missing_facts.parquet"
    result = run_holdqual_pit(
        dry_run_ledger,
        now=datetime(2026, 12, 31, 22, 0, tzinfo=timezone.utc),
        dry_run=True,
        live_override=_override(),
        facts_path=missing_facts,
        ref_path=tmp_path / "ref.parquet",
        workers=1,
        facts_extractor=fake_extract,
    )
    assert result["facts_refresh"]["wrote"] is False
    assert not missing_facts.exists()


def test_pit_registration_transition_uses_pit_config_hash(tmp_path: Path) -> None:
    from register_shadow import register
    from shadow_common import load_frozen_config

    copy = tmp_path / "experiments.jsonl"
    copy.write_bytes(b"")
    applied = register(copy, dry_run=False, write_real=False)
    assert applied["ok"] is True
    rows = [json.loads(line) for line in copy.read_text(encoding="utf-8").splitlines() if line.strip()]
    pit = load_pit_config()
    frozen = load_frozen_config()
    pit_tr = next(
        r
        for r in rows
        if r.get("experiment_id") == "PROM-HOLD-QUAL-60D-PIT-FWD-SHADOW" and r.get("event_type") == "TRANSITION"
    )
    ml4t_tr = next(
        r for r in rows if r.get("experiment_id") == "PROM-ML4T-06-FWD-SHADOW" and r.get("event_type") == "TRANSITION"
    )
    assert pit_tr["metrics"]["config_sha256"] == pit["config_sha256"]
    assert pit_tr["metrics"]["config_sha256"] != frozen["config_sha256"]
    assert ml4t_tr["metrics"]["config_sha256"] == frozen["config_sha256"]
