"""Read-only capital-flow universe scanner: metrics, workers, API, auth."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.capital_flow_scanner import (
    detect_level_absorption,
    discover_universe,
    filter_snapshot,
    in_close_blackout,
    load_latest_snapshot,
    nightly_window_open,
    run_scan,
    score_bars,
    score_ticker_job,
    tick_nightly_scan,
)
from webapp.routes.capital_flow_scanner import router

CHICAGO = ZoneInfo("America/Chicago")


def _weekdays(start: date, count: int) -> list[date]:
    days: list[date] = []
    cursor = start
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor += timedelta(days=1)
    return days


def _plain_bars(count: int = 70, *, start_px: float = 50.0, volume: float = 1_000_000) -> list[dict]:
    rows = []
    price = start_px
    for stamp in _weekdays(date(2026, 1, 2), count):
        rows.append(
            {
                "date": stamp.isoformat(),
                "open": price,
                "high": price + 0.4,
                "low": price - 0.4,
                "close": price,
                "volume": volume,
            }
        )
        price += 0.05
    return rows


def _absorbing_bars() -> list[dict]:
    rows = _plain_bars(80, start_px=80.0, volume=1_000_000)
    # Pivot high near 100, then a volume breakout that holds for 5 sessions.
    pivot = 50
    rows[pivot]["high"] = 100.0
    rows[pivot]["close"] = 97.0
    rows[pivot]["open"] = 96.5
    rows[pivot]["low"] = 96.0
    for idx in range(pivot + 1, 60):
        rows[idx]["high"] = 96.5
        rows[idx]["close"] = 95.5
        rows[idx]["open"] = 95.2
        rows[idx]["low"] = 94.8
        rows[idx]["volume"] = 900_000
    rows[60]["open"] = 99.5
    rows[60]["high"] = 102.0
    rows[60]["low"] = 99.2
    rows[60]["close"] = 101.5
    rows[60]["volume"] = 3_000_000
    for idx in range(61, 66):
        rows[idx]["open"] = 101.2
        rows[idx]["high"] = 102.4
        rows[idx]["low"] = 100.4
        rows[idx]["close"] = 101.8
        rows[idx]["volume"] = 1_400_000
    for idx in range(66, 80):
        rows[idx]["open"] = 102.0
        rows[idx]["high"] = 103.0
        rows[idx]["low"] = 101.2
        rows[idx]["close"] = 102.5
        rows[idx]["volume"] = 1_200_000
    # Make the last 20 sessions accumulation-heavy.
    for idx in range(60, 80):
        if idx > 0:
            rows[idx]["close"] = max(rows[idx]["close"], rows[idx - 1]["close"] + 0.2)
            rows[idx]["volume"] = max(rows[idx]["volume"], rows[idx - 1]["volume"] + 10_000)
    return rows


def _write_parquet(folder: Path, ticker: str, rows: list[dict]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{ticker}.parquet"
    pd.DataFrame(rows).to_parquet(path, index=False)
    return path


def _compact_tree(tmp_path: Path) -> Path:
    compact = tmp_path / "compact"
    eod = compact / "eod"
    extra = compact / "eod_extra"
    _write_parquet(eod, "LEAD", _absorbing_bars())
    _write_parquet(extra, "LAG", _plain_bars(70, start_px=40.0))
    _write_parquet(eod, "SHORT", _plain_bars(40))
    return compact


def test_score_requires_sixty_bars() -> None:
    assert score_bars("SHORT", []) is None
    bars = [
        {
            "date": date(2026, 1, 2) + timedelta(days=i),
            "open": 10.0,
            "high": 10.5,
            "low": 9.5,
            "close": 10.0,
            "volume": 1000.0,
        }
        for i in range(40)
    ]
    assert score_bars("SHORT", bars) is None


def test_up_down_volume_and_accum_metrics() -> None:
    rows = _absorbing_bars()
    bars = [
        {
            "date": date.fromisoformat(row["date"]),
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": row["volume"],
        }
        for row in rows
    ]
    scored = score_bars("LEAD", bars)
    assert scored is not None
    assert scored["up_down_vol_ratio_20d"] is not None
    assert scored["up_down_vol_ratio_50d"] is not None
    assert scored["up_vol_vs_50d_avg"] is not None
    assert scored["heavy_up_days_20d"] >= 1
    assert scored["accum_days_20d"] >= scored["dist_days_20d"]
    assert 1 <= scored["pillar1_score"] <= 5
    assert 0 <= scored["flow_score"] <= 100
    assert scored["places_order"] is False


def test_level_absorption_detects_held_breakout() -> None:
    rows = _absorbing_bars()
    bars = [
        {
            "date": date.fromisoformat(row["date"]),
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": row["volume"],
        }
        for row in rows
    ]
    absorbed = detect_level_absorption(bars)
    assert absorbed["absorbed_levels_count"] >= 1
    assert absorbed["top_absorbed_level"] == pytest.approx(100.0)
    assert absorbed["ease_score"] > 0

    failed = [dict(item) for item in bars]
    failed[62]["close"] = 99.0
    failed[62]["low"] = 98.5
    missed = detect_level_absorption(failed)
    assert missed["absorbed_levels_count"] == 0


def test_scan_workers_one_and_two_match(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    eod = compact / "eod"
    for idx in range(10):
        ticker = f"T{idx:02d}"
        rows = _absorbing_bars() if idx % 2 == 0 else _plain_bars(70, start_px=30.0 + idx)
        _write_parquet(eod, ticker, rows)
    cache = tmp_path / "empty_cache"
    cache.mkdir()
    out1 = tmp_path / "scan1.json"
    out2 = tmp_path / "scan2.json"
    first = run_scan(workers=1, compact_dir=compact, price_cache_dir=cache, output_path=out1)
    second = run_scan(workers=2, compact_dir=compact, price_cache_dir=cache, output_path=out2)
    assert first["workers"] == 1
    assert second["workers"] == 2
    assert first["scored_count"] == 10
    assert [row["ticker"] for row in first["rows"]] == [row["ticker"] for row in second["rows"]]
    assert [row["flow_score"] for row in first["rows"]] == [row["flow_score"] for row in second["rows"]]
    loaded = load_latest_snapshot(out2)
    assert loaded["scored_count"] == 10
    assert loaded["places_order"] is False


def test_tiny_universe_stays_sequential(tmp_path: Path) -> None:
    compact = _compact_tree(tmp_path)
    cache = tmp_path / "empty_cache"
    cache.mkdir()
    snapshot = run_scan(
        workers=4,
        compact_dir=compact,
        price_cache_dir=cache,
        output_path=tmp_path / "tiny.json",
    )
    assert snapshot["workers"] == 1
    tickers = {row["ticker"] for row in snapshot["rows"]}
    assert "LEAD" in tickers
    assert "LAG" in tickers
    assert "SHORT" not in tickers
    lead = next(row for row in snapshot["rows"] if row["ticker"] == "LEAD")
    assert lead["absorbed_levels_count"] >= 1


def test_worker_scores_one_parquet(tmp_path: Path) -> None:
    path = _write_parquet(tmp_path, "LEAD", _absorbing_bars())
    scored = score_ticker_job({"ticker": "LEAD", "path": str(path), "as_of": None})
    assert scored is not None
    assert scored["ticker"] == "LEAD"


def test_discover_prefers_compact_over_price_cache(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    _write_parquet(compact / "eod", "AAA", _plain_bars(70))
    cache = tmp_path / "price_cache"
    _write_parquet(cache, "AAA", _plain_bars(70, start_px=10.0))
    _write_parquet(cache, "BBB", _plain_bars(70, start_px=12.0))
    universe = discover_universe(compact, cache)
    by_ticker = {row["ticker"]: row["path"] for row in universe}
    assert "eod" in by_ticker["AAA"]
    assert by_ticker["BBB"].endswith("BBB.parquet")


def test_filter_snapshot_limit_min_score_ticker() -> None:
    snapshot = {
        "rows": [
            {"ticker": "AAA", "flow_score": 80},
            {"ticker": "BBB", "flow_score": 40},
            {"ticker": "CCC", "flow_score": 10},
        ]
    }
    assert [row["ticker"] for row in filter_snapshot(snapshot, min_score=50)["rows"]] == ["AAA"]
    assert [row["ticker"] for row in filter_snapshot(snapshot, ticker="bbb")["rows"]] == ["BBB"]
    assert len(filter_snapshot(snapshot, limit=2)["rows"]) == 2


def test_blackout_and_nightly_window() -> None:
    midday = datetime(2026, 12, 31, 15, 30, tzinfo=CHICAGO)
    evening = datetime(2026, 12, 31, 18, 5, tzinfo=CHICAGO)
    morning = datetime(2026, 12, 31, 10, 0, tzinfo=CHICAGO)
    assert in_close_blackout(midday) is True
    assert nightly_window_open(midday) is False
    assert nightly_window_open(evening) is True
    assert nightly_window_open(morning) is False
    skipped = tick_nightly_scan(now_ct=midday)
    assert skipped["skipped"] is True
    assert skipped["reason"] == "close_blackout"


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_get_fails_soft_when_unrun(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAPITAL_FLOW_SCAN_OUTPUT_PATH", str(tmp_path / "missing.json"))
    client = _client()
    got = client.get("/api/capital-flow-scanner")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    assert body["data"]["status"] == "unrun"
    assert body["data"]["rows"] == []
    assert body["data"]["places_order"] is False


def test_post_run_and_get_filters(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _compact_tree(tmp_path)
    cache = tmp_path / "empty_cache"
    cache.mkdir()
    out = tmp_path / "latest.json"
    monkeypatch.setenv("CAPITAL_FLOW_SCAN_COMPACT_DIR", str(compact))
    monkeypatch.setenv("CAPITAL_FLOW_SCAN_PRICE_CACHE_DIR", str(cache))
    monkeypatch.setenv("CAPITAL_FLOW_SCAN_OUTPUT_PATH", str(out))
    client = _client()
    ran = client.post("/api/capital-flow-scanner/run", json={"workers": 1, "limit": 10})
    assert ran.status_code == 200
    payload = ran.json()
    assert payload["ok"] is True
    assert payload["data"]["scored_count"] >= 2
    assert payload["data"]["rows"]
    lead = client.get("/api/capital-flow-scanner", params={"ticker": "LEAD", "min_score": 0, "limit": 5})
    assert lead.json()["ok"] is True
    rows = lead.json()["data"]["rows"]
    assert len(rows) == 1
    assert rows[0]["ticker"] == "LEAD"


@pytest.mark.raw_auth
def test_routes_require_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "flowscan-operator-key")
    client = _client()
    denied_get = client.get("/api/capital-flow-scanner")
    denied_post = client.post("/api/capital-flow-scanner/run", json={})
    assert denied_get.status_code in {401, 503}
    assert denied_post.status_code in {401, 503}
    headers = {"X-API-Key": "flowscan-operator-key"}
    allowed = client.get("/api/capital-flow-scanner", headers=headers)
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True
