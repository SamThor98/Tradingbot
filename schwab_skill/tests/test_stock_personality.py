"""Stock personality stats stay display-only and read local daily bars."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.stock_personality import (
    INTRADAY_TODO,
    _gap_behavior,
    compute_stock_personality,
    load_daily_ohlcv,
    normalize_ticker,
)
from webapp.routes.stock_personality import router


def _weekdays(end: date, count: int) -> list[date]:
    stamps: list[date] = []
    cursor = end
    while len(stamps) < count:
        if cursor.weekday() < 5:
            stamps.append(cursor)
        cursor -= timedelta(days=1)
    stamps.reverse()
    return stamps


def _bar(stamp: date, open_px: float, high: float, low: float, close: float, volume: float = 1_000_000.0) -> dict:
    return {
        "date": stamp.isoformat(),
        "open": open_px,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    }


def _flat_clv_bars(count: int = 25) -> list[dict]:
    stamps = _weekdays(date(2026, 12, 30), count)
    # CLV = (9.5 - 8.0) / (10.0 - 8.0) = 0.75 exactly.
    return [_bar(stamp, 9.0, 10.0, 8.0, 9.5) for stamp in stamps]


def _write_csv(path: Path, bars: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["date,open,high,low,close,volume"]
    for row in bars:
        lines.append(
            f"{row['date']},{row['open']},{row['high']},{row['low']},{row['close']},{row['volume']}"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_normalize_ticker_rejects_invalid_symbols() -> None:
    assert normalize_ticker("plab") == "PLAB"
    assert normalize_ticker("BRK.B") == "BRK.B"
    assert normalize_ticker("../NVDA") == ""
    assert normalize_ticker("BAD_TICKER") == ""
    assert normalize_ticker("") == ""


def test_exact_clv_and_quartile_share() -> None:
    payload = compute_stock_personality("PLAB", bars=_flat_clv_bars(25))
    assert payload["status"] == "ok"
    assert payload["display_only"] is True
    clv20 = payload["close_location"]["20d"]
    assert clv20["mean_clv"] == pytest.approx(0.75)
    assert clv20["top_quartile_pct"] == pytest.approx(100.0)
    assert clv20["bottom_quartile_pct"] == pytest.approx(0.0)
    clv60 = payload["close_location"]["60d"]
    assert clv60["mean_clv"] == pytest.approx(0.75)
    assert clv60["sample_bars"] == 25


def test_gap_and_go_versus_gap_fade() -> None:
    stamps = _weekdays(date(2026, 12, 30), 8)
    bars = [_bar(stamps[0], 100.0, 101.0, 99.0, 100.0)]
    # +2% gap, close above open -> gap-and-go
    bars.append(_bar(stamps[1], 102.0, 104.0, 101.5, 103.5))
    # +2% gap from 103.5, close below open -> gap-fade
    bars.append(_bar(stamps[2], 105.57, 106.0, 104.0, 104.5))
    for stamp in stamps[3:]:
        prev = bars[-1]["close"]
        bars.append(_bar(stamp, prev, prev + 0.4, prev - 0.4, prev + 0.1))
    payload = compute_stock_personality("KLIC", bars=bars)
    gaps = payload["gap_behavior"]["20d"]
    assert gaps["gap_event_count"] == 2
    assert gaps["gap_and_go_count"] == 1
    assert gaps["gap_fade_count"] == 1
    assert gaps["gap_and_go_rate"] == pytest.approx(0.5)
    assert gaps["gap_fade_rate"] == pytest.approx(0.5)
    first_gap = (102.0 - 100.0) / 100.0 * 100.0
    second_gap = (105.57 - 103.5) / 103.5 * 100.0
    assert first_gap == pytest.approx(2.0)
    assert second_gap == pytest.approx(2.0)
    assert gaps["gap_up_count"] >= 2


def test_pullback_depth_classifies_a_three_percent_dip() -> None:
    stamps = _weekdays(date(2026, 12, 30), 30)
    bars: list[dict] = []
    close = 100.0
    for stamp in stamps[:-1]:
        close += 0.4
        bars.append(_bar(stamp, close - 0.1, close + 0.2, close - 0.3, close))
    swing_high = 120.0
    # (120 - 116.4) / 120 * 100 = 3.0 exactly.
    bars.append(_bar(stamps[-1], 118.0, swing_high, 116.4, 117.0))
    payload = compute_stock_personality("NTCT", bars=bars)
    pull = payload["pullback_depth"]["20d"]
    expected = (swing_high - 116.4) / swing_high * 100.0
    assert expected == pytest.approx(3.0)
    assert pull["status"] == "ok"
    assert pull["classification"] == "tight"
    assert pull["typical_range_pct"] == pytest.approx(0.5938)
    assert pull["median_pullback_pct"] == pytest.approx(0.4554)
    assert pull["p75_pullback_pct"] == pytest.approx(0.4596)
    last_depth = (120.0 - 116.4) / 120.0 * 100.0
    assert last_depth == pytest.approx(3.0)
    assert pull["avg_pullback_from_5d_high_pct"] is not None
    assert pull["avg_pullback_from_5d_high_pct"] < 3.0


def test_level_behavior_counts_a_held_breakout() -> None:
    stamps = _weekdays(date(2026, 12, 30), 24)
    bars: list[dict] = []
    for idx, stamp in enumerate(stamps):
        bars.append(_bar(stamp, 100.0, 101.0, 99.0, 100.0))
        if idx == 6:
            bars[-1] = _bar(stamp, 100.0, 110.0, 99.5, 101.0)  # pivot high 110
    # Close above the prior pivot, then five holding closes.
    bars[10] = _bar(stamps[10], 109.0, 112.0, 108.5, 111.0)
    for idx in range(11, 16):
        bars[idx] = _bar(stamps[idx], 111.0, 113.0, 110.5, 112.0)
    payload = compute_stock_personality("PEGA", bars=bars)
    levels = payload["level_behavior"]["20d"]
    assert levels["pivot_high_count"] >= 1
    assert levels["sma_20"] is not None
    assert levels["breakout_count"] >= 1
    assert levels["breakout_count"] == 4
    assert levels["breakout_follow_through_rate"] == pytest.approx(0.25)
    assert levels["rejection_rate"] == pytest.approx(0.0)
    assert "personality_summary" in payload
    assert payload["personality_summary"]


def test_missing_cache_is_fail_soft(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = tmp_path / "compact"
    (compact / "eod").mkdir(parents=True)
    monkeypatch.setenv("STOCK_PERSONALITY_COMPACT_DIR", str(compact))
    monkeypatch.setenv("STOCK_PERSONALITY_PRICE_CACHE_DIR", str(tmp_path / "missing_cache"))
    payload = compute_stock_personality("USLM")
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "price_file_missing"
    assert payload["display_only"] is True
    assert payload["intraday_source"] == "daily_fallback"
    assert payload["intraday_todo"] == INTRADAY_TODO
    assert payload["places_order"] is False


def test_reads_compact_csv_and_sets_intraday_todo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = tmp_path / "compact"
    _write_csv(compact / "eod" / "STAA.csv", _flat_clv_bars(22))
    monkeypatch.setenv("STOCK_PERSONALITY_COMPACT_DIR", str(compact))
    payload = compute_stock_personality("STAA")
    assert payload["status"] == "ok"
    assert payload["close_location"]["20d"]["mean_clv"] == pytest.approx(0.75)
    assert payload["intraday_source"] == "daily_fallback"
    assert payload["intraday_todo"] == INTRADAY_TODO
    assert payload["display_only"] is True


def test_invalid_ticker_is_rejected() -> None:
    payload = compute_stock_personality("../PLAB")
    assert payload["status"] == "invalid"
    assert payload["reason"] == "invalid_ticker"
    assert payload["display_only"] is True


def test_flat_range_clv_is_midpoint_without_dividing_by_zero() -> None:
    stamps = _weekdays(date(2026, 12, 30), 8)
    bars = [_bar(stamp, 10.0, 10.0, 10.0, 10.0) for stamp in stamps]
    payload = compute_stock_personality("PLAB", bars=bars)
    assert payload["status"] == "ok"
    clv20 = payload["close_location"]["20d"]
    assert clv20["mean_clv"] == pytest.approx(0.5)
    assert clv20["top_quartile_pct"] == pytest.approx(0.0)
    assert clv20["bottom_quartile_pct"] == pytest.approx(0.0)
    assert payload["pullback_depth"]["20d"]["typical_range_pct"] == pytest.approx(0.0)
    assert payload["gap_behavior"]["20d"]["avg_abs_gap_pct"] == pytest.approx(0.0)


def test_zero_prev_close_does_not_divide_and_fail_softs() -> None:
    stamps = _weekdays(date(2026, 12, 30), 4)
    bars = [
        _bar(stamps[0], 10.0, 11.0, 9.0, 10.0),
        _bar(stamps[1], 10.0, 11.0, 9.0, 0.0),
        _bar(stamps[2], 10.0, 11.0, 9.0, 10.5),
        _bar(stamps[3], 10.5, 11.0, 10.0, 10.6),
    ]
    payload = compute_stock_personality("PLAB", bars=bars)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "bars_unreadable"
    raw = [
        {"date": stamps[0].isoformat(), "open": 10.0, "high": 10.0, "low": 10.0, "close": 0.0},
        {"date": stamps[1].isoformat(), "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5},
        {"date": stamps[2].isoformat(), "open": 10.5, "high": 11.0, "low": 10.0, "close": 10.6},
    ]
    gaps = _gap_behavior(raw, 20)
    assert gaps["status"] == "ok"
    assert gaps["sample_bars"] == 1
    assert gaps["avg_abs_gap_pct"] == pytest.approx(0.0)


def test_future_bars_after_as_of_do_not_change_personality(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = tmp_path / "compact"
    bars = _flat_clv_bars(22)
    future = dict(bars[-1])
    future["date"] = "2027-06-01"
    future["close"] = 105.0
    future["high"] = 110.0
    future["low"] = 90.0
    future["open"] = 100.0
    _write_csv(compact / "eod" / "PLAB.csv", bars + [future])
    monkeypatch.setenv("STOCK_PERSONALITY_COMPACT_DIR", str(compact))
    monkeypatch.setenv("STOCK_PERSONALITY_PRICE_CACHE_DIR", str(tmp_path / "none"))
    loaded, _source, reason = load_daily_ohlcv("PLAB", as_of="2026-12-30")
    assert reason is None
    assert loaded is not None
    assert loaded[-1]["date"] <= "2026-12-30"
    payload = compute_stock_personality("PLAB", as_of="2026-12-30")
    assert payload["status"] == "ok"
    assert payload["as_of"] <= "2026-12-30"
    assert payload["bar_count"] == 22
    leaked = compute_stock_personality("PLAB", bars=bars + [future], as_of="2026-12-30")
    assert leaked["as_of"] <= "2026-12-30"
    assert leaked["bar_count"] == 22
    control = compute_stock_personality("PLAB", bars=bars)
    assert payload["close_location"]["20d"]["mean_clv"] == pytest.approx(control["close_location"]["20d"]["mean_clv"])


def test_close_outside_high_low_is_unreadable() -> None:
    stamps = _weekdays(date(2026, 12, 30), 4)
    bars = [_bar(stamp, 10.0, 11.0, 9.0, 10.0) for stamp in stamps]
    bars[1]["close"] = 12.0
    payload = compute_stock_personality("PLAB", bars=bars)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "bars_unreadable"


def test_unfinished_breakout_is_not_scored_as_a_failed_hold() -> None:
    stamps = _weekdays(date(2026, 12, 30), 16)
    bars: list[dict] = []
    for idx, stamp in enumerate(stamps):
        bars.append(_bar(stamp, 100.0, 101.0, 99.0, 100.0))
        if idx == 6:
            bars[-1] = _bar(stamp, 100.0, 110.0, 99.5, 101.0)
    bars[-1] = _bar(stamps[-1], 109.0, 112.0, 108.5, 111.0)
    payload = compute_stock_personality("PEGA", bars=bars)
    levels = payload["level_behavior"]["20d"]
    assert levels["breakout_count"] == 1
    assert levels["breakout_follow_through_rate"] is None


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_route_returns_personality_payload(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = tmp_path / "compact"
    _write_csv(compact / "eod" / "PLAB.csv", _flat_clv_bars(22))
    monkeypatch.setenv("STOCK_PERSONALITY_COMPACT_DIR", str(compact))
    client = _client()
    got = client.get("/api/stock-personality/PLAB")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    data = body["data"]
    assert data["ticker"] == "PLAB"
    assert data["display_only"] is True
    assert data["intraday_todo"] == INTRADAY_TODO
    assert data["close_location"]["20d"]["mean_clv"] == pytest.approx(0.75)
    assert client.post("/api/stock-personality/PLAB").status_code == 405


def test_route_rejects_invalid_ticker() -> None:
    client = _client()
    bad = client.get("/api/stock-personality/BAD_TICKER")
    assert bad.status_code == 422
    too_long = client.get("/api/stock-personality/ABCDEFGHIJK")
    assert too_long.status_code == 422


def test_route_missing_cache_fail_soft(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = tmp_path / "compact"
    (compact / "eod").mkdir(parents=True)
    monkeypatch.setenv("STOCK_PERSONALITY_COMPACT_DIR", str(compact))
    monkeypatch.setenv("STOCK_PERSONALITY_PRICE_CACHE_DIR", str(tmp_path / "nope"))
    client = _client()
    got = client.get("/api/stock-personality/USLM")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    assert body["data"]["status"] == "unavailable"
    assert body["data"]["intraday_todo"] == INTRADAY_TODO


@pytest.mark.raw_auth
def test_route_enforces_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = tmp_path / "compact"
    _write_csv(compact / "eod" / "PLAB.csv", _flat_clv_bars(22))
    monkeypatch.setenv("STOCK_PERSONALITY_COMPACT_DIR", str(compact))
    monkeypatch.setenv("WEB_API_KEY", "personality-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    client = _client()
    denied = client.get("/api/stock-personality/PLAB")
    assert denied.status_code == 401
    wrong = client.get("/api/stock-personality/PLAB", headers={"X-API-Key": "wrong-key"})
    assert wrong.status_code == 401
    allowed = client.get("/api/stock-personality/PLAB", headers={"X-API-Key": "personality-operator-key"})
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True
    assert allowed.json()["data"]["display_only"] is True
