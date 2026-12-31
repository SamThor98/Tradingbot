"""Signal Lab event study on a synthetic fixture. Not real performance."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.signal_lab import (
    SignalContext,
    cache_stamp_for,
    condition_accumulation,
    condition_gap_up,
    condition_high_52w,
    condition_volume_breakout,
    emit_high_52w,
    events_for_symbol,
    forward_window_return,
    honesty_block,
    list_signals,
    load_adapter_extras,
    load_lab_bars,
    run_event_study,
)
from webapp.routes import signal_lab as signal_lab_routes
from webapp.routes.signal_lab import router


def _bdays(start: str, n: int) -> pd.DatetimeIndex:
    return pd.bdate_range(start, periods=n)


def _flat_bars(index: pd.DatetimeIndex, price: float = 10.0, volume: float = 1_000_000) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "open": price,
            "high": price,
            "low": price,
            "close": price,
            "volume": volume,
        },
        index=index,
    )


def _write_bars(folder: Path, ticker: str, frame: pd.DataFrame) -> None:
    out = frame.copy()
    out = out.reset_index().rename(columns={"index": "date"})
    if "date" not in out.columns:
        out.insert(0, "date", frame.index)
    out.to_csv(folder / f"{ticker}.csv", index=False)


def _synth_universe(tmp_path: Path) -> Path:
    """Build a tiny cache that can fire each price signal. Unit-test only."""
    cache = tmp_path / "bars"
    cache.mkdir()
    index = _bdays("2018-01-02", 420)
    spy = _flat_bars(index, 100.0, 5_000_000)
    iwm = _flat_bars(index, 50.0, 4_000_000)
    rsp = _flat_bars(index, 80.0, 3_000_000)
    # IWM drifts above a late 200-day average so the regime can open.
    iwm = iwm.copy()
    iwm.iloc[250:, iwm.columns.get_loc("close")] = 55.0
    iwm.iloc[250:, iwm.columns.get_loc("open")] = 55.0
    iwm.iloc[250:, iwm.columns.get_loc("high")] = 55.0
    iwm.iloc[250:, iwm.columns.get_loc("low")] = 55.0

    aaa = _flat_bars(index, 20.0, 1_000_000)
    # Volume breakout: close through the prior 20-day high on 1.5x volume.
    aaa.iloc[300, aaa.columns.get_loc("close")] = 22.0
    aaa.iloc[300, aaa.columns.get_loc("high")] = 22.0
    aaa.iloc[300, aaa.columns.get_loc("volume")] = 2_000_000
    # Follow-through so forward windows exist and are positive.
    for i in range(301, 370):
        px = 22.0 + 0.05 * (i - 300)
        aaa.iloc[i, aaa.columns.get_loc("open")] = px
        aaa.iloc[i, aaa.columns.get_loc("high")] = px
        aaa.iloc[i, aaa.columns.get_loc("low")] = px
        aaa.iloc[i, aaa.columns.get_loc("close")] = px

    bbb = _flat_bars(index, 15.0, 800_000)
    # Gap up 5% on 2x volume.
    bbb.iloc[310, bbb.columns.get_loc("open")] = 15.0 * 1.06
    bbb.iloc[310, bbb.columns.get_loc("high")] = 16.0
    bbb.iloc[310, bbb.columns.get_loc("close")] = 15.9
    bbb.iloc[310, bbb.columns.get_loc("volume")] = 2_000_000
    for i in range(311, 380):
        px = 15.9 + 0.02 * (i - 310)
        bbb.iloc[i, bbb.columns.get_loc("open")] = px
        bbb.iloc[i, bbb.columns.get_loc("close")] = px
        bbb.iloc[i, bbb.columns.get_loc("high")] = px
        bbb.iloc[i, bbb.columns.get_loc("low")] = px

    ccc = _flat_bars(index, 12.0, 900_000)
    # 20-session window ending at bar 299: light down volume, heavy up volume.
    px = 12.0
    for i in range(280, 300):
        if i < 285:
            px -= 0.05
            vol = 400_000
        else:
            px += 0.1
            vol = 1_500_000
        ccc.iloc[i, ccc.columns.get_loc("close")] = px
        ccc.iloc[i, ccc.columns.get_loc("open")] = px
        ccc.iloc[i, ccc.columns.get_loc("high")] = px
        ccc.iloc[i, ccc.columns.get_loc("low")] = px
        ccc.iloc[i, ccc.columns.get_loc("volume")] = vol

    _write_bars(cache, "SPY", spy)
    _write_bars(cache, "IWM", iwm)
    _write_bars(cache, "RSP", rsp)
    _write_bars(cache, "AAA", aaa)
    _write_bars(cache, "BBB", bbb)
    _write_bars(cache, "CCC", ccc)
    return cache


def test_breakout_gap_accumulation_and_high_fire_on_synthetic_bars(tmp_path: Path) -> None:
    cache = _synth_universe(tmp_path)
    aaa = load_lab_bars(cache, "AAA")
    bbb = load_lab_bars(cache, "BBB")
    ccc = load_lab_bars(cache, "CCC")
    assert aaa is not None and bbb is not None and ccc is not None
    assert bool(condition_volume_breakout(aaa).iloc[300])
    assert bool(condition_gap_up(bbb).iloc[310])
    assert bool(condition_accumulation(ccc).iloc[299])
    assert bool(condition_high_52w(aaa).iloc[300])


def test_forward_return_uses_next_open_and_horizon_close(tmp_path: Path) -> None:
    cache = _synth_universe(tmp_path)
    aaa = load_lab_bars(cache, "AAA")
    assert aaa is not None
    event = aaa.index[300].date().isoformat()
    ret = forward_window_return(aaa, event, 5)
    entry = float(aaa["open"].iloc[301])
    exit_px = float(aaa["close"].iloc[305])
    event_close = float(aaa["close"].iloc[300])
    assert ret == pytest.approx(exit_px / entry - 1.0)
    assert ret != pytest.approx(exit_px / event_close - 1.0)
    assert aaa.index[301] > aaa.index[300]


def test_and_combination_requires_both_conditions(tmp_path: Path) -> None:
    cache = _synth_universe(tmp_path)
    aaa = load_lab_bars(cache, "AAA")
    iwm = load_lab_bars(cache, "IWM")
    spy = load_lab_bars(cache, "SPY")
    rsp = load_lab_bars(cache, "RSP")
    assert aaa is not None
    ctx = SignalContext(
        symbol="AAA",
        bars=aaa,
        start=date(2018, 1, 2),
        end=date(2019, 12, 31),
        universe=("AAA",),
        benchmarks={"SPY": spy, "IWM": iwm, "RSP": rsp},
        extras={},
    )
    both = events_for_symbol(["volume_breakout", "high_52w"], ctx)
    only_gap = events_for_symbol(["volume_breakout", "gap_up"], ctx)
    assert both
    assert only_gap == []


def test_event_study_reports_horizons_honesty_and_price_only(tmp_path: Path) -> None:
    cache = _synth_universe(tmp_path)
    result = run_event_study(
        signal_ids=["volume_breakout"],
        tickers=["AAA", "BBB", "CCC"],
        cache_dir=cache,
        start=date(2018, 1, 2),
        end=date(2019, 12, 31),
        universe="cached",
        skill_dir=tmp_path,
        workers=1,
        n_boot=50,
        timeout_sec=20,
        use_result_cache=False,
    )
    assert result["status"] == "ok"
    assert result["research_only"] is True
    assert result["orders"] is False
    assert result["return_basis"] == "price_only"
    assert "Price-only" in result["return_basis_note"]
    h20 = result["horizons"]["20"]
    assert h20["raw"]["n"] >= 1
    assert h20["excess_spy"]["n"] >= 1
    assert "hit_rate" in h20["raw"]
    assert "median" in h20["raw"]
    honesty = result["honesty"]
    assert honesty["window_label"] == "dev"
    assert honesty["verdict"] in {"inconclusive", "candidate"}
    assert honesty["edge_label_forbidden"] is True
    assert honesty["survivorship_flag"] is True
    assert any("n=" in w or "below 30" in w for w in honesty["warnings"])
    blob = str(result).lower()
    assert "edge" not in honesty["verdict"]
    assert "synthetic fixture" not in blob  # fixture stays in tests, not in the payload label as performance theater
    assert result["provenance"]["source"] == "local_bar_cache"


def test_missing_cache_fails_closed(tmp_path: Path) -> None:
    result = run_event_study(
        signal_ids=["gap_up"],
        tickers=["AAA"],
        cache_dir=tmp_path / "missing",
        skill_dir=tmp_path,
        workers=1,
        use_result_cache=False,
    )
    assert result["status"] == "no data yet"
    assert "no data yet" in str(result["reason"])


def test_adapter_stays_empty_until_flagged(tmp_path: Path) -> None:
    rows = {row["id"]: row for row in list_signals(tmp_path, extras={})}
    assert rows["insider_cluster_buy"]["available"] is False
    assert "no data yet" in rows["insider_cluster_buy"]["reason"]
    cache = _synth_universe(tmp_path)
    result = run_event_study(
        signal_ids=["insider_cluster_buy"],
        tickers=["AAA"],
        cache_dir=cache,
        skill_dir=tmp_path,
        workers=1,
        use_result_cache=False,
    )
    assert result["status"] == "no data yet"


def test_candidate_requires_both_dev_and_holdout_ci(tmp_path: Path) -> None:
    blocked = honesty_block(
        start=date(2012, 1, 1),
        end=date(2019, 12, 31),
        sample_n=40,
        session_tests=1,
        universe_has_delisted=True,
        universe_name="cached",
        dev_summary={"n": 40, "ci95": {"lo": 0.01, "hi": 0.03}},
        holdout_summary={"n": 40, "ci95": {"lo": -0.01, "hi": 0.02}},
    )
    assert blocked["verdict"] == "inconclusive"
    assert blocked["candidate"] is False
    passed = honesty_block(
        start=date(2012, 1, 1),
        end=date(2019, 12, 31),
        sample_n=40,
        session_tests=2,
        universe_has_delisted=True,
        universe_name="cached",
        dev_summary={"n": 40, "ci95": {"lo": 0.01, "hi": 0.03}},
        holdout_summary={"n": 40, "ci95": {"lo": 0.005, "hi": 0.02}},
    )
    assert passed["verdict"] == "candidate"
    assert passed["session_tests"] == 2
    assert passed["bonferroni_alpha"] == pytest.approx(0.025)
    negative = honesty_block(
        start=date(2012, 1, 1),
        end=date(2019, 12, 31),
        sample_n=40,
        session_tests=1,
        universe_has_delisted=True,
        universe_name="cached",
        dev_summary={"n": 40, "ci95": {"lo": -0.04, "hi": -0.01}},
        holdout_summary={"n": 40, "ci95": {"lo": -0.03, "hi": -0.005}},
    )
    assert negative["verdict"] == "inconclusive"
    assert negative["candidate"] is False


def test_holdout_window_is_labeled() -> None:
    honesty = honesty_block(
        start=date(2020, 1, 1),
        end=date(2021, 12, 31),
        sample_n=12,
        session_tests=1,
        universe_has_delisted=False,
        universe_name="bench",
        dev_summary=None,
        holdout_summary=None,
    )
    assert honesty["window_label"] == "holdout"
    assert honesty["small_sample"] is True
    assert honesty["survivorship_flag"] is True


def test_api_signals_and_run_with_synthetic_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = _synth_universe(tmp_path)
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    monkeypatch.setenv("SIGNAL_LAB_WORKERS", "1")
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setattr(signal_lab_routes, "SKILL_DIR", tmp_path)
    monkeypatch.setattr(signal_lab_routes, "resolve_lab_cache_dir", lambda *_a, **_k: cache)
    monkeypatch.setattr(signal_lab_routes, "resolve_universe", lambda *_a, **_k: (["AAA", "BBB", "CCC"], None))
    monkeypatch.setattr(signal_lab_routes, "_filing_events", lambda _db: [])
    app = FastAPI()
    app.include_router(router)

    def _db():
        yield None

    from webapp.db import get_db

    app.dependency_overrides[get_db] = _db
    client = TestClient(app)
    headers = {"X-API-Key": "pytest-operator-key"}
    listed = client.get("/api/signal-lab/signals", headers=headers)
    assert listed.status_code == 200
    body = listed.json()
    assert body["ok"] is True
    ids = {row["id"] for row in body["data"]["signals"]}
    assert {"volume_breakout", "accumulation", "gap_up", "high_52w", "iwm_regime"} <= ids
    run = client.post(
        "/api/signal-lab/run",
        headers=headers,
        json={
            "signal_ids": ["gap_up"],
            "universe": "cached",
            "start": "2018-01-02",
            "end": "2019-12-31",
            "session_id": "test-session",
        },
    )
    assert run.status_code == 200
    payload = run.json()
    assert payload["ok"] is True
    assert payload["data"]["research_only"] is True
    assert payload["data"]["honesty"]["edge_label_forbidden"] is True
    assert payload["data"]["entry_rule"] == "next_open_after_event_close"
    assert payload["data"]["honesty"]["window_label"] == "dev"
    client.cookies.clear()
    client.headers.pop("X-API-Key", None)
    unauth = client.get("/api/signal-lab/signals")
    assert unauth.status_code == 401
    bad_date = client.post(
        "/api/signal-lab/run",
        headers=headers,
        json={"signal_ids": ["gap_up"], "start": "not-a-date", "end": "2019-12-31"},
    )
    assert bad_date.status_code == 200
    assert bad_date.json()["ok"] is False
    sneaky = client.post(
        "/api/signal-lab/run",
        headers=headers,
        json={
            "signal_ids": ["gap_up"],
            "universe": "cached",
            "start": "2018-01-02",
            "end": "2019-12-31",
            "cache_dir": r"C:\Windows",
            "session_id": "test-session",
        },
    )
    assert sneaky.json()["ok"] is True
    assert sneaky.json()["data"]["status"] == "ok"


def test_api_rejects_unknown_universe_and_ignores_client_cache_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setattr(signal_lab_routes, "SKILL_DIR", tmp_path)
    app = FastAPI()
    app.include_router(router)

    def _db():
        yield None

    from webapp.db import get_db

    app.dependency_overrides[get_db] = _db
    client = TestClient(app)
    headers = {"X-API-Key": "pytest-operator-key"}
    unknown = client.post(
        "/api/signal-lab/run",
        headers=headers,
        json={"signal_ids": ["gap_up"], "universe": "not-a-universe"},
    )
    assert unknown.json()["ok"] is False
    sneaky = client.post(
        "/api/signal-lab/run",
        headers=headers,
        json={"signal_ids": ["gap_up"], "universe": "cached", "cache_dir": r"C:\Windows"},
    )
    body = sneaky.json()
    assert body["ok"] is True
    provenance = (body.get("data") or {}).get("provenance") or {}
    assert "Windows" not in str(provenance.get("cache_dir") or "")
    assert "Windows" not in str(body)


def test_high_52w_emits_onset_only(tmp_path: Path) -> None:
    cache = _synth_universe(tmp_path)
    aaa = load_lab_bars(cache, "AAA")
    assert aaa is not None
    ctx = SignalContext(
        symbol="AAA",
        bars=aaa,
        start=date(2018, 1, 2),
        end=date(2019, 12, 31),
        universe=("AAA",),
        benchmarks={},
        extras={},
    )
    events = emit_high_52w(ctx)
    true_days = [
        ts.date().isoformat()
        for ts, flag in condition_high_52w(aaa).fillna(False).items()
        if bool(flag) and date(2018, 1, 2) <= ts.date() <= date(2019, 12, 31)
    ]
    assert len(true_days) > 1
    assert len(events) == 1
    assert events[0][1] == true_days[0]


def test_cache_stamp_includes_every_ticker(tmp_path: Path) -> None:
    cache = tmp_path / "bars"
    cache.mkdir()
    tickers = [f"T{i:02d}" for i in range(13)]
    for ticker in tickers:
        (cache / f"{ticker}.csv").write_text(
            "date,open,high,low,close,volume\n2018-01-02,1,1,1,1,1\n", encoding="utf-8"
        )
    before = cache_stamp_for(cache, tickers)
    (cache / "T12.csv").write_text(
        "date,open,high,low,close,volume\n2018-01-02,2,2,2,2,2\n2018-01-03,2,2,2,2,2\n",
        encoding="utf-8",
    )
    after = cache_stamp_for(cache, tickers)
    assert before != after


def test_windows_pool_workers_complete(tmp_path: Path) -> None:
    cache = _synth_universe(tmp_path)
    result = run_event_study(
        signal_ids=["gap_up"],
        tickers=["AAA", "BBB", "CCC"],
        cache_dir=cache,
        start=date(2018, 1, 2),
        end=date(2019, 12, 31),
        skill_dir=tmp_path,
        workers=2,
        n_boot=20,
        timeout_sec=20,
        use_result_cache=False,
    )
    assert result["status"] == "ok"
    assert result["n_events"] >= 1
    assert result["honesty"]["verdict"] in {"inconclusive", "candidate"}


def test_adapters_read_integrated_secdata_and_mktdata_caches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secdata = tmp_path / "secdata"
    platform = tmp_path / "platform_data"
    (secdata / "fundamentals").mkdir(parents=True)
    (platform / "short_interest").mkdir(parents=True)
    (secdata / "cluster_buys.json").write_text(
        '{"items":[{"symbol":"ACME","accepted_at":"2018-03-20T16:05:00Z","window_end":"2018-04-07"}]}',
        encoding="utf-8",
    )
    (secdata / "fundamentals" / "ACME.json").write_text(
        '{"status":"ok","symbol":"ACME","accepted_at":"2018-05-01T12:00:00Z",'
        '"latest":{"period_end":"2018-03-31"},'
        '"inflection":{"revenue_growth_accelerating":true}}',
        encoding="utf-8",
    )
    (platform / "short_interest" / "shrt20181130.json").write_text(
        '{"settlement_date":"2018-11-30","rows":['
        '{"symbol":"ACME","settlement_date":"2018-11-30","change_shares":-1200},'
        '{"symbol":"ZZZZ","settlement_date":"2018-11-30","change_shares":800}'
        "]}",
        encoding="utf-8",
    )
    monkeypatch.setenv("SECDATA_CACHE_DIR", str(secdata))
    monkeypatch.setenv("TRADINGBOT_PLATFORM_DATA_DIR", str(platform))
    extras = load_adapter_extras(tmp_path)
    assert extras["insider_cluster_buy"] == [{"symbol": "ACME", "event_date": "2018-03-20"}]
    assert extras["xbrl_revenue_accel"] == [{"symbol": "ACME", "event_date": "2018-05-01"}]
    assert extras["short_interest_decline"] == [{"symbol": "ACME", "event_date": "2018-11-30"}]


def test_adapters_fail_closed_when_integrated_caches_are_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SECDATA_CACHE_DIR", str(tmp_path / "missing-secdata"))
    monkeypatch.setenv("TRADINGBOT_PLATFORM_DATA_DIR", str(tmp_path / "missing-platform"))
    extras = load_adapter_extras(tmp_path)
    assert extras["insider_cluster_buy"] == []
    assert extras["xbrl_revenue_accel"] == []
    assert extras["short_interest_decline"] == []
