"""Retest status uses the named 3% band and only a breakout level that is already known."""

from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.retest_status import (
    BOUNCE,
    FAILED,
    NONE,
    RETEST_BAND_PCT,
    UNKNOWN,
    build_retest_view,
    classify_retest,
    known_breakout_level,
    subjects_from,
)
from webapp.db import get_db
from webapp.routes.retest_status import router


def _bars(*pairs: tuple[float, float]) -> list[dict[str, float]]:
    return [{"low": low, "close": close} for low, close in pairs]


def test_band_is_three_percent_and_the_three_outcomes() -> None:
    assert RETEST_BAND_PCT == 0.03
    level = 100.0
    band = level * (1.0 + RETEST_BAND_PCT)
    # Within 3% and close back above.
    assert classify_retest(level, _bars((90, 90), (95, 110), (band - 1, 104))) == BOUNCE
    # Just outside the band is not yet a retest.
    assert classify_retest(level, _bars((95, 110), (band + 0.01, 108))) == NONE
    # Exactly on the 3% band counts.
    assert classify_retest(level, _bars((95, 110), (band, 104))) == BOUNCE
    # A close under the level is a failed retest.
    assert classify_retest(level, _bars((95, 110), (97, 99))) == FAILED
    # The breakout bar itself is not the retest.
    assert classify_retest(level, _bars((90, 110))) == NONE
    # No close has cleared the level.
    assert classify_retest(level, _bars((80, 90), (85, 95))) == NONE
    assert classify_retest(None, _bars((90, 110))) == UNKNOWN


def test_level_comes_from_known_fields_not_a_guess() -> None:
    assert known_breakout_level({"breakout_level": 42}) == 42
    assert known_breakout_level({"pivot": "18.5"}) == 18.5
    assert known_breakout_level({"price": 110, "entry_timing_shadow": {"breakout_buffer_pct": 0.1}}) == pytest.approx(
        100
    )
    assert known_breakout_level({"price": 50, "sma_50": 40}) is None
    assert known_breakout_level({"price": 50}) is None

    subjects = subjects_from(
        ["AAPL"],
        [
            {"ticker": "AAPL", "price": 110, "entry_timing_shadow": {"breakout_buffer_pct": 0.1}},
            {"ticker": "NVDA", "price": 80},
        ],
    )
    by_symbol = {row["symbol"]: row for row in subjects}
    assert by_symbol["AAPL"]["sources"] == ["holding", "scan"]
    assert by_symbol["AAPL"]["breakout_level"] == pytest.approx(100)
    assert by_symbol["NVDA"]["sources"] == ["scan"]
    assert by_symbol["NVDA"]["breakout_level"] is None


def test_view_fetches_history_only_when_a_level_is_known() -> None:
    calls: list[str] = []

    def history_for(symbol: str) -> pd.DataFrame:
        calls.append(symbol)
        index = pd.bdate_range("2026-01-05", periods=3)
        return pd.DataFrame(
            {
                "open": [90, 108, 104],
                "high": [92, 112, 106],
                "low": [88, 95, 102],
                "close": [90, 110, 104],
                "volume": [1, 1, 1],
            },
            index=index,
        )

    view = build_retest_view(
        subjects_from(["AAPL"], [{"ticker": "NVDA", "breakout_level": 100}]),
        history_for,
    )
    assert view["read_only"] is True
    assert view["band_pct"] == RETEST_BAND_PCT
    assert calls == ["NVDA"]
    by_symbol = {row["symbol"]: row for row in view["rows"]}
    assert by_symbol["AAPL"]["status"] == UNKNOWN
    assert by_symbol["AAPL"]["label"] == "Breakout level unknown"
    assert by_symbol["NVDA"]["status"] == BOUNCE
    assert by_symbol["NVDA"]["label"] == "Bounce (bullish)"


class _Row:
    user_id = "local"
    job_id = "job-1"
    ticker = "NVDA"
    created_at = datetime(2026, 12, 1, tzinfo=UTC)
    payload_json = {"ticker": "NVDA", "breakout_level": 100}


class _Query:
    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def first(self):
        return _Row()

    def all(self):
        return [_Row()]


class _Db:
    def query(self, model):
        return _Query()


def test_route_is_get_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    import execution
    import market_data
    import schwab_auth

    calls: list[str] = []

    def history(ticker, days=300, **kwargs):
        calls.append(ticker)
        index = pd.bdate_range("2026-01-05", periods=3)
        return pd.DataFrame(
            {
                "open": [90.0, 108.0, 104.0],
                "high": [92.0, 112.0, 106.0],
                "low": [88.0, 95.0, 102.0],
                "close": [90.0, 110.0, 104.0],
                "volume": [1.0, 1.0, 1.0],
            },
            index=index,
        )

    monkeypatch.setattr(market_data, "get_daily_history", history)
    monkeypatch.setattr(schwab_auth, "DualSchwabAuth", lambda **kwargs: object())
    monkeypatch.setattr(
        execution,
        "get_account_status",
        lambda **kwargs: {
            "accounts": [
                {
                    "securitiesAccount": {
                        "positions": [
                            {
                                "instrument": {"symbol": "AAPL", "assetType": "EQUITY"},
                                "longQuantity": 4,
                                "marketValue": 400,
                            }
                        ]
                    }
                }
            ]
        },
    )

    def _db():
        yield _Db()

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = _db
    client = TestClient(app)
    from webapp.routes import retest_status as retest_route

    monkeypatch.setattr(retest_route, "get_db", _db)
    retest_route._retest_cache.clear()
    retest_route._retest_refreshing.clear()
    retest_route._retest_disk_loaded.add("__portfolio__")
    pending = client.get("/api/retest-status")
    assert pending.status_code == 200
    assert pending.json()["data"]["freshness"] == "pending"
    deadline = __import__("time").time() + 5
    while retest_route._retest_refreshing and __import__("time").time() < deadline:
        __import__("time").sleep(0.02)
    got = client.get("/api/retest-status?wait=1")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    assert body["data"]["band_pct"] == 0.03
    by_symbol = {row["symbol"]: row for row in body["data"]["rows"]}
    assert by_symbol["AAPL"]["status"] == UNKNOWN
    assert by_symbol["NVDA"]["status"] == BOUNCE
    assert calls == ["NVDA"]
    assert client.post("/api/retest-status").status_code == 405
