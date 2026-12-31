"""Read-only capital-flow universe scanner: metrics, workers, API, auth."""

from __future__ import annotations

import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.capital_flow_scanner import (
    clear_snapshot_memo,
    detect_level_absorption,
    discover_universe,
    filter_snapshot,
    in_close_blackout,
    load_latest_snapshot,
    load_ohlcv_bars,
    nightly_window_open,
    run_scan,
    score_bars,
    score_ticker_job,
    snapshot_memo_stats,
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
            rows[idx]["high"] = max(rows[idx]["high"], rows[idx]["close"], rows[idx]["open"])
            rows[idx]["low"] = min(rows[idx]["low"], rows[idx]["close"], rows[idx]["open"])
            rows[idx]["volume"] = max(rows[idx]["volume"], rows[idx - 1]["volume"] + 10_000)
    return rows


def _to_bars(rows: list[dict]) -> list[dict]:
    return [
        {
            "date": date.fromisoformat(row["date"]) if isinstance(row["date"], str) else row["date"],
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": row["volume"],
        }
        for row in rows
    ]


def _mixed_bars(count: int = 70) -> list[dict]:
    rows = []
    price = 50.0
    for idx, stamp in enumerate(_weekdays(date(2026, 1, 2), count)):
        delta = 0.35 if idx % 3 else -0.25
        close = round(price + delta, 4)
        volume = 1_000_000 + (idx % 5) * 80_000
        rows.append(
            {
                "date": stamp.isoformat(),
                "open": price,
                "high": max(price, close) + 0.2,
                "low": min(price, close) - 0.2,
                "close": close,
                "volume": float(volume),
            }
        )
        price = close
    return rows


def _write_parquet(folder: Path, ticker: str, rows: list[dict]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{ticker}.parquet"
    pd.DataFrame(rows).to_parquet(path, index=False)
    return path


def _end_with(rows: list[dict], reference: list[dict]) -> list[dict]:
    """Shift synthetic bars so both series end on the reference's last date."""
    cursor = date.fromisoformat(reference[-1]["date"])
    days: list[date] = []
    while len(days) < len(rows):
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    days.reverse()
    return [{**row, "date": day.isoformat()} for row, day in zip(rows, days, strict=True)]


def _compact_tree(tmp_path: Path) -> Path:
    compact = tmp_path / "compact"
    eod = compact / "eod"
    extra = compact / "eod_extra"
    _write_parquet(eod, "LEAD", _absorbing_bars())
    _write_parquet(extra, "LAG", _end_with(_plain_bars(70, start_px=40.0), _absorbing_bars()))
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


def _independent_up_down(bars: list[dict], length: int) -> float | None:
    window = bars[-(length + 1) :]
    up = 0.0
    down = 0.0
    for idx in range(1, len(window)):
        if window[idx]["close"] > window[idx - 1]["close"]:
            up += window[idx]["volume"]
        elif window[idx]["close"] < window[idx - 1]["close"]:
            down += window[idx]["volume"]
    if down <= 0:
        return None if up <= 0 else 99.0
    return up / down


def _independent_accum(bars: list[dict], length: int) -> tuple[int, int]:
    window = bars[-(length + 1) :]
    accum = 0
    dist = 0
    for idx in range(1, len(window)):
        if window[idx]["close"] > window[idx - 1]["close"] and window[idx]["volume"] > window[idx - 1]["volume"]:
            accum += 1
        elif window[idx]["close"] < window[idx - 1]["close"] and window[idx]["volume"] > window[idx - 1]["volume"]:
            dist += 1
    return accum, dist


def test_up_down_volume_and_accum_metrics() -> None:
    bars = _to_bars(_absorbing_bars())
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


def test_pillar1_metrics_match_independent_windows() -> None:
    bars = _to_bars(_mixed_bars())
    scored = score_bars("MIX", bars)
    assert scored is not None
    avg_50 = sum(bar["volume"] for bar in bars[-50:]) / 50
    last_20 = bars[-21:]
    up_vols = [
        last_20[idx]["volume"] for idx in range(1, len(last_20)) if last_20[idx]["close"] > last_20[idx - 1]["close"]
    ]
    heavy = sum(1 for volume in up_vols if volume >= 1.5 * avg_50)
    accum_20, dist_20 = _independent_accum(bars, 20)
    accum_50, dist_50 = _independent_accum(bars, 50)
    assert scored["up_down_vol_ratio_20d"] == pytest.approx(round(_independent_up_down(bars, 20) or 0.0, 4))
    assert scored["up_down_vol_ratio_50d"] == pytest.approx(round(_independent_up_down(bars, 50) or 0.0, 4))
    assert scored["up_vol_vs_50d_avg"] == pytest.approx(round((sum(up_vols) / len(up_vols)) / avg_50, 4))
    assert scored["heavy_up_days_20d"] == heavy
    assert scored["accum_days_20d"] == accum_20
    assert scored["dist_days_20d"] == dist_20
    assert scored["accum_days_50d"] == accum_50
    assert scored["dist_days_50d"] == dist_50
    assert scored["accum_days_20d"] > 0
    assert scored["dist_days_20d"] > 0


def test_level_absorption_detects_held_breakout() -> None:
    bars = _to_bars(_absorbing_bars())
    absorbed = detect_level_absorption(bars)
    assert absorbed["absorbed_levels_count"] >= 1
    assert absorbed["top_absorbed_level"] == pytest.approx(100.0)
    assert absorbed["ease_score"] > 0

    failed = [dict(item) for item in bars]
    failed[62]["close"] = 99.0
    failed[62]["low"] = 98.5
    missed = detect_level_absorption(failed)
    assert missed["absorbed_levels_count"] == 0


def test_level_absorption_uses_breakout_day_volume_average() -> None:
    held = _absorbing_bars()
    for idx in range(66, 80):
        held[idx]["open"] = 95.0
        held[idx]["high"] = 96.0
        held[idx]["low"] = 94.0
        held[idx]["close"] = 95.0
        held[idx]["volume"] = 1_000_000
    control = detect_level_absorption(_to_bars(held))
    assert control["absorbed_levels_count"] >= 1
    assert control["top_absorbed_level"] == pytest.approx(100.0)

    exploded = [dict(row) for row in held]
    for idx in range(66, 80):
        exploded[idx]["volume"] = 12_000_000
    still_held = detect_level_absorption(_to_bars(exploded))
    assert still_held["absorbed_levels_count"] >= 1
    assert still_held["top_absorbed_level"] == pytest.approx(100.0)

    weak = _absorbing_bars()
    for idx in range(0, 60):
        weak[idx]["volume"] = 4_000_000
    weak[60]["volume"] = 2_500_000
    for idx in range(61, 80):
        weak[idx]["volume"] = 200_000
    rejected = detect_level_absorption(_to_bars(weak))
    assert rejected["absorbed_levels_count"] == 0


def test_scan_workers_one_and_two_match(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    eod = compact / "eod"
    for idx in range(10):
        ticker = f"T{idx:02d}"
        rows = _absorbing_bars() if idx % 2 == 0 else _end_with(_plain_bars(70, start_px=30.0 + idx), _absorbing_bars())
        _write_parquet(eod, ticker, rows)
    cache = tmp_path / "empty_cache"
    cache.mkdir()
    out1 = tmp_path / "scan1.json"
    out2 = tmp_path / "scan2.json"
    first = run_scan(
        workers=1,
        compact_dir=compact,
        price_cache_dir=cache,
        output_path=out1,
        use_disk_cache=False,
    )
    second = run_scan(
        workers=2,
        compact_dir=compact,
        price_cache_dir=cache,
        output_path=out2,
        use_disk_cache=False,
    )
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
    assert filter_snapshot(snapshot, ticker="123")["rows"] == []
    assert filter_snapshot(snapshot, ticker="!!!")["rows"] == []
    assert len(filter_snapshot(snapshot, limit=2)["rows"]) == 2


def test_blackout_and_nightly_window() -> None:
    midday = datetime(2026, 12, 31, 15, 30, tzinfo=CHICAGO)
    evening = datetime(2026, 12, 31, 18, 5, tzinfo=CHICAGO)
    morning = datetime(2026, 12, 31, 10, 0, tzinfo=CHICAGO)
    start = datetime(2026, 12, 31, 15, 0, tzinfo=CHICAGO)
    last_blackout = datetime(2026, 12, 31, 16, 45, 59, tzinfo=CHICAGO)
    after_blackout = datetime(2026, 12, 31, 16, 46, tzinfo=CHICAGO)
    before_nightly = datetime(2026, 12, 31, 17, 59, 59, tzinfo=CHICAGO)
    nightly_open = datetime(2026, 12, 31, 18, 0, tzinfo=CHICAGO)
    assert in_close_blackout(midday) is True
    assert in_close_blackout(start) is True
    assert in_close_blackout(last_blackout) is True
    assert in_close_blackout(after_blackout) is False
    assert nightly_window_open(midday) is False
    assert nightly_window_open(evening) is True
    assert nightly_window_open(morning) is False
    assert nightly_window_open(before_nightly) is False
    assert nightly_window_open(nightly_open) is True
    skipped = tick_nightly_scan(now_ct=midday)
    assert skipped["skipped"] is True
    assert skipped["reason"] == "close_blackout"
    late_blackout = tick_nightly_scan(now_ct=last_blackout)
    assert late_blackout["skipped"] is True
    assert late_blackout["reason"] == "close_blackout"
    weekend = tick_nightly_scan(now_ct=datetime(2026, 12, 26, 18, 5, tzinfo=CHICAGO))
    assert weekend["skipped"] is True
    assert weekend["reason"] == "weekend"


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
    monkeypatch.setattr("webapp.routes.capital_flow_scanner.in_close_blackout", lambda: False)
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
    bogus = client.get("/api/capital-flow-scanner", params={"ticker": "123"})
    assert bogus.json()["ok"] is True
    assert bogus.json()["data"]["rows"] == []


def test_load_ohlcv_rejects_inverted_bars_and_keeps_last_duplicate(tmp_path: Path) -> None:
    rows = _plain_bars(70)
    rows[5]["high"] = 1.0
    rows[5]["low"] = 9.0
    dup = dict(rows[10])
    dup["close"] = float(dup["close"]) + 1.25
    dup["high"] = max(float(dup["high"]), float(dup["close"]))
    unsorted = rows[::-1]
    unsorted.append(dup)
    path = _write_parquet(tmp_path, "AAA", unsorted)
    bars = load_ohlcv_bars(path)
    assert all(bar["high"] >= bar["low"] for bar in bars)
    assert all(bar["low"] <= bar["close"] <= bar["high"] for bar in bars)
    matched = [bar for bar in bars if bar["date"].isoformat() == rows[10]["date"]]
    assert len(matched) == 1
    assert matched[0]["close"] == pytest.approx(dup["close"])
    cutoff = bars[20]["date"]
    clipped = load_ohlcv_bars(path, as_of=cutoff)
    assert clipped[-1]["date"] == cutoff
    assert all(bar["date"] <= cutoff for bar in clipped)


def test_top_does_not_truncate_persisted_snapshot(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    eod = compact / "eod"
    for ticker in ("T00", "T01", "T02"):
        _write_parquet(eod, ticker, _plain_bars(70, start_px=20.0))
    cache = tmp_path / "empty_cache"
    cache.mkdir()
    out = tmp_path / "top.json"
    snapshot = run_scan(
        workers=1,
        top=1,
        compact_dir=compact,
        price_cache_dir=cache,
        output_path=out,
    )
    assert len(snapshot["rows"]) == 1
    assert snapshot["scored_count"] == 3
    loaded = load_latest_snapshot(out)
    assert loaded["scored_count"] == 3
    assert len(loaded["rows"]) == 3


def test_nightly_state_write_is_atomic_and_corrupt_state_fail_soft(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    compact = _compact_tree(tmp_path)
    cache = tmp_path / "empty_cache"
    cache.mkdir()
    out = tmp_path / "latest.json"
    monkeypatch.setenv("CAPITAL_FLOW_SCAN_COMPACT_DIR", str(compact))
    monkeypatch.setenv("CAPITAL_FLOW_SCAN_PRICE_CACHE_DIR", str(cache))
    monkeypatch.setenv("CAPITAL_FLOW_SCAN_OUTPUT_PATH", str(out))
    evening = datetime(2026, 12, 31, 18, 5, tzinfo=CHICAGO)
    first = tick_nightly_scan(now_ct=evening)
    assert first["skipped"] is False
    state_path = out.with_name("capital_flow_scan_state.json")
    assert state_path.is_file()
    assert not list(tmp_path.glob("*.tmp"))
    state_path.write_text("{not json", encoding="utf-8")
    rerun = tick_nightly_scan(now_ct=evening, force=True)
    assert rerun["skipped"] is False
    again = tick_nightly_scan(now_ct=evening)
    assert again["skipped"] is True
    assert again["reason"] == "already_ran"


def test_as_of_cutoff_and_invalid_as_of(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    rows = _plain_bars(70, start_px=40.0)
    path = _write_parquet(compact / "eod", "AAA", rows)
    cache = tmp_path / "empty_cache"
    cache.mkdir()
    bars = load_ohlcv_bars(path)
    cutoff = bars[-5]["date"]
    future_cut = load_ohlcv_bars(path, as_of=cutoff)
    assert future_cut[-1]["date"] == cutoff
    assert all(bar["date"] <= cutoff for bar in future_cut)
    snapshot = run_scan(
        as_of=cutoff.isoformat(),
        workers=1,
        compact_dir=compact,
        price_cache_dir=cache,
        output_path=tmp_path / "asof.json",
    )
    assert snapshot["as_of"] == cutoff.isoformat()
    assert snapshot["rows"][0]["as_of"] == cutoff.isoformat()
    with pytest.raises(ValueError, match="invalid_as_of"):
        run_scan(
            as_of="yesterday",
            workers=1,
            compact_dir=compact,
            price_cache_dir=cache,
            output_path=tmp_path / "bad.json",
        )


def test_scan_does_not_rewrite_parquet_cache(tmp_path: Path) -> None:
    compact = _compact_tree(tmp_path)
    cache = tmp_path / "empty_cache"
    cache.mkdir()
    parquet = compact / "eod" / "LEAD.parquet"
    before = parquet.read_bytes()
    mtime = parquet.stat().st_mtime_ns
    run_scan(
        workers=1,
        compact_dir=compact,
        price_cache_dir=cache,
        output_path=tmp_path / "snap.json",
    )
    assert parquet.read_bytes() == before
    assert parquet.stat().st_mtime_ns == mtime
    assert (tmp_path / "snap.json").is_file()


def test_post_refuses_close_blackout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webapp.routes.capital_flow_scanner.in_close_blackout", lambda: True)
    client = _client()
    ran = client.post("/api/capital-flow-scanner/run", json={"workers": 1})
    assert ran.status_code == 200
    body = ran.json()
    assert body["ok"] is False
    assert body["error"] == "close_blackout"


def test_cli_refuses_blackout_and_invalid_as_of(monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib.util
    import sys

    script = Path(__file__).resolve().parents[1] / "scripts" / "run_capital_flow_scan.py"
    spec = importlib.util.spec_from_file_location("run_capital_flow_scan", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    monkeypatch.setattr(
        "core.capital_flow_scanner.chicago_now",
        lambda now=None: datetime(2026, 12, 31, 16, 45, 30, tzinfo=CHICAGO),
    )
    monkeypatch.setattr(sys, "argv", ["run_capital_flow_scan.py", "--allow-anytime"])
    assert module.main() == 2

    monkeypatch.setattr(
        "core.capital_flow_scanner.chicago_now",
        lambda now=None: datetime(2026, 12, 31, 10, 0, tzinfo=CHICAGO),
    )
    monkeypatch.setattr(sys, "argv", ["run_capital_flow_scan.py", "--allow-anytime", "--as-of", "yesterday"])
    assert module.main() == 2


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


def _universe_compact(tmp_path: Path, count: int) -> Path:
    compact = tmp_path / "compact"
    eod = compact / "eod"
    for idx in range(count):
        ticker = f"U{idx:03d}"
        rows = _absorbing_bars() if idx % 3 == 0 else _end_with(_mixed_bars(70), _absorbing_bars())
        _write_parquet(eod, ticker, rows)
    return compact


def _row_signature(snapshot: dict) -> list[tuple]:
    return [
        (
            row["ticker"],
            row["flow_score"],
            row["pillar1_score"],
            row["as_of"],
            row["accum_days_20d"],
            row["absorbed_levels_count"],
        )
        for row in snapshot["rows"]
    ]


def test_cold_multicore_chunked_matches_single_core(tmp_path: Path) -> None:
    compact = _universe_compact(tmp_path, 40)
    cache = tmp_path / "empty_cache"
    cache.mkdir()
    serial = run_scan(
        workers=1,
        compact_dir=compact,
        price_cache_dir=cache,
        output_path=tmp_path / "serial.json",
        cache_path=tmp_path / "serial_cache.json",
        use_disk_cache=False,
    )
    parallel = run_scan(
        workers=max(2, os.cpu_count() or 2),
        compact_dir=compact,
        price_cache_dir=cache,
        output_path=tmp_path / "parallel.json",
        cache_path=tmp_path / "parallel_cache.json",
        use_disk_cache=False,
    )
    assert serial["workers"] == 1
    assert parallel["workers"] > 1
    assert parallel["chunk_size"] == 32
    assert serial["scored_count"] == 40
    assert _row_signature(serial) == _row_signature(parallel)


def test_warm_cache_hits_and_invalidates_on_mtime_or_size(tmp_path: Path) -> None:
    compact = _universe_compact(tmp_path, 12)
    price_cache = tmp_path / "empty_cache"
    price_cache.mkdir()
    disk_cache = tmp_path / ".capital_flow_scan_cache.json"
    first = run_scan(
        workers=1,
        compact_dir=compact,
        price_cache_dir=price_cache,
        output_path=tmp_path / "cold.json",
        cache_path=disk_cache,
    )
    assert first["cache_misses"] == 12
    assert first["cache_hits"] == 0
    assert disk_cache.is_file()
    warm = run_scan(
        workers=1,
        compact_dir=compact,
        price_cache_dir=price_cache,
        output_path=tmp_path / "warm.json",
        cache_path=disk_cache,
    )
    assert warm["cache_hits"] == 12
    assert warm["cache_misses"] == 0
    assert _row_signature(first) == _row_signature(warm)

    target = compact / "eod" / "U000.parquet"
    before = target.stat()
    os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns + 5_000_000))
    mtime_bust = run_scan(
        workers=1,
        compact_dir=compact,
        price_cache_dir=price_cache,
        output_path=tmp_path / "mtime.json",
        cache_path=disk_cache,
    )
    assert mtime_bust["cache_misses"] == 1
    assert mtime_bust["cache_hits"] == 11

    rewritten = _end_with(_mixed_bars(72), _absorbing_bars())
    _write_parquet(compact / "eod", "U001", rewritten)
    size_bust = run_scan(
        workers=1,
        compact_dir=compact,
        price_cache_dir=price_cache,
        output_path=tmp_path / "size.json",
        cache_path=disk_cache,
    )
    assert size_bust["cache_misses"] == 1
    assert size_bust["cache_hits"] == 11
    changed = next(row for row in size_bust["rows"] if row["ticker"] == "U001")
    assert changed["bars"] == 72


def test_get_snapshot_memo_skips_reparse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _compact_tree(tmp_path)
    cache = tmp_path / "empty_cache"
    cache.mkdir()
    out = tmp_path / "latest.json"
    monkeypatch.setenv("CAPITAL_FLOW_SCAN_COMPACT_DIR", str(compact))
    monkeypatch.setenv("CAPITAL_FLOW_SCAN_PRICE_CACHE_DIR", str(cache))
    monkeypatch.setenv("CAPITAL_FLOW_SCAN_OUTPUT_PATH", str(out))
    monkeypatch.setattr("webapp.routes.capital_flow_scanner.in_close_blackout", lambda: False)
    clear_snapshot_memo()
    client = _client()
    ran = client.post("/api/capital-flow-scanner/run", json={"workers": 1, "limit": 10})
    assert ran.json()["ok"] is True
    first = client.get("/api/capital-flow-scanner")
    second = client.get("/api/capital-flow-scanner")
    assert first.json()["ok"] is True
    assert second.json()["data"]["scored_count"] == first.json()["data"]["scored_count"]
    stats = snapshot_memo_stats()
    assert stats["hits"] >= 1
    assert stats["misses"] >= 1


def test_synthetic_universe_cold_parallel_and_warm_cache(tmp_path: Path) -> None:
    compact = _universe_compact(tmp_path, 200)
    price_cache = tmp_path / "empty_cache"
    price_cache.mkdir()
    disk_cache = tmp_path / ".capital_flow_scan_cache.json"
    workers = max(2, os.cpu_count() or 2)
    started = time.perf_counter()
    cold = run_scan(
        workers=workers,
        compact_dir=compact,
        price_cache_dir=price_cache,
        output_path=tmp_path / "cold200.json",
        cache_path=disk_cache,
    )
    cold_s = time.perf_counter() - started
    started = time.perf_counter()
    warm = run_scan(
        workers=workers,
        compact_dir=compact,
        price_cache_dir=price_cache,
        output_path=tmp_path / "warm200.json",
        cache_path=disk_cache,
    )
    warm_s = time.perf_counter() - started
    serial = run_scan(
        workers=1,
        compact_dir=compact,
        price_cache_dir=price_cache,
        output_path=tmp_path / "serial200.json",
        cache_path=tmp_path / "serial_cache.json",
        use_disk_cache=False,
    )
    assert cold["scored_count"] == 200
    assert cold["workers"] > 1
    assert cold["cache_misses"] == 200
    assert warm["cache_hits"] == 200
    assert warm["cache_misses"] == 0
    assert _row_signature(cold) == _row_signature(warm) == _row_signature(serial)
    assert warm_s < cold_s
    print(f"capital_flow_bench cold_s={cold_s:.4f} warm_s={warm_s:.4f} workers={cold['workers']}")


def test_scan_excludes_bars_more_than_five_trading_days_stale(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    eod = compact / "eod"
    price_cache = tmp_path / "empty_cache"
    price_cache.mkdir()
    disk_cache = tmp_path / ".capital_flow_scan_cache.json"

    sessions: list[date] = []
    # Dec 25, 2026 is a market holiday; weekends also do not age a ticker.
    cursor = date(2026, 12, 30)
    holidays = {date(2026, 11, 26), date(2026, 12, 25)}
    while len(sessions) < 80:
        if cursor.weekday() < 5 and cursor not in holidays:
            sessions.append(cursor)
        cursor -= timedelta(days=1)
    sessions.reverse()

    def series(days: list[date]) -> list[dict]:
        return [{**row, "date": day.isoformat()} for row, day in zip(_plain_bars(70), days, strict=True)]

    _write_parquet(eod, "FRESH", series(sessions[-70:]))
    _write_parquet(eod, "FIVE", series(sessions[-75:-5]))
    _write_parquet(eod, "SIX", series(sessions[-76:-6]))
    old_days = _weekdays(date(2016, 8, 25), 70)
    _write_parquet(eod, "APOL", series(old_days))

    def scan(*, as_of: str | None = None, top: int | None = None) -> dict:
        return run_scan(
            workers=1,
            compact_dir=compact,
            price_cache_dir=price_cache,
            output_path=tmp_path / "latest.json",
            cache_path=disk_cache,
            as_of=as_of,
            top=top,
        )

    first = scan(top=3)
    assert {row["ticker"] for row in first["rows"]} == {"FRESH", "FIVE"}
    assert [row["rank"] for row in first["rows"]] == [1, 2]
    assert first["as_of"] == "2026-12-30"
    assert first["universe_count"] == 4
    assert first["scored_count"] == 2
    assert first["stale_excluded_count"] == 2

    warm = scan()
    assert warm["cache_hits"] == 4
    assert {row["ticker"] for row in warm["rows"]} == {"FRESH", "FIVE"}
    assert warm["stale_excluded_count"] == 2

    # A newer universe bar must also expire previously fresh cached rows.
    _write_parquet(eod, "NEXT", series([*sessions[-69:], date(2026, 12, 31)]))
    newer = scan()
    assert {row["ticker"] for row in newer["rows"]} == {"FRESH", "NEXT"}
    assert newer["stale_excluded_count"] == 3

    historical = scan(as_of=old_days[-1].isoformat())
    assert [row["ticker"] for row in historical["rows"]] == ["APOL"]
    assert historical["as_of"] == old_days[-1].isoformat()
