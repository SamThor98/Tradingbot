"""10-week holdings monitor flags a close under the average and stays display-only."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.weekly_bars import WEEKLY_HISTORY_CALENDAR_DAYS
from core.weekly_holdings import (
    build_weekly_holdings_monitor,
    equity_symbols_from_summary,
    parse_symbol_query,
    reading_from_weekly,
)
from webapp.routes.weekly_holdings import router


def _weekly(closes: list[float], volumes: list[float], highs: list[float]) -> pd.DataFrame:
    index = pd.date_range("2024-01-05", periods=len(closes), freq="W-FRI")
    close = pd.Series(closes, index=index, dtype=float)
    frame = pd.DataFrame(
        {
            "open": close,
            "high": highs,
            "low": close - 1.0,
            "close": close,
            "volume": volumes,
        },
        index=index,
    )
    frame["sma_10w"] = close.rolling(10, min_periods=10).mean()
    return frame


def test_flag_and_both_low_volume_parts() -> None:
    closes = [20.0] * 14 + [10.0]
    volumes = [200.0 - index * 10 for index in range(15)]
    highs = [20.0] * 15
    highs[2] = 80.0
    reading = reading_from_weekly("aapl", _weekly(closes, volumes, highs))
    assert reading["symbol"] == "AAPL"
    assert reading["below_sma"] is True
    assert reading["flag"] == "Weekly close below the 10-week SMA"
    assert reading["weekly_close"] < reading["sma_10w"]
    assert reading["break_week_volume_below_average"] is True
    assert reading["volume_slope_negative"] is True

    loud = volumes[:-1] + [10_000.0]
    assert reading_from_weekly("AAPL", _weekly(closes, loud, highs))["break_week_volume_below_average"] is False

    rising_volume = [50.0 + index * 10 for index in range(15)]
    assert reading_from_weekly("AAPL", _weekly(closes, rising_volume, highs))["volume_slope_negative"] is False

    above = [20.0] * 14 + [40.0]
    held = reading_from_weekly("AAPL", _weekly(above, volumes, highs))
    assert held["below_sma"] is False
    assert held["flag"] is None
    assert held["status"] == "above"
    assert held["break_week_volume_below_average"] is True

    short = reading_from_weekly("AAPL", _weekly([20.0] * 5, [100.0] * 5, [21.0] * 5))
    assert short["status"] == "insufficient"
    assert short["below_sma"] is False
    assert short["flag"] is None


def test_account_symbols_skip_options_and_query_is_capped() -> None:
    summary = {
        "positions": [
            {"symbol": "msft", "asset_type": "EQUITY"},
            {"symbol": "MSFT", "asset_type": "EQUITY"},
            {"symbol": "AAPL240621C00100000", "asset_type": "OPTION"},
            {"symbol": "?", "asset_type": "EQUITY"},
        ]
    }
    assert equity_symbols_from_summary(summary) == ["MSFT"]
    assert parse_symbol_query(None) is None
    assert parse_symbol_query("aapl, 1BAD, msft, aapl") == ["AAPL", "MSFT"]
    many = ",".join(f"T{index:02d}" for index in range(40))
    assert len(parse_symbol_query(many) or []) == 25


def test_monitor_fetches_each_symbol_once() -> None:
    calls: list[str] = []

    def history_for(symbol: str):
        calls.append(symbol)
        if symbol == "MSFT":
            raise RuntimeError("down")
        return None

    payload = build_weekly_holdings_monitor(["AAPL", "MSFT"], history_for)
    assert payload["read_only"] is True
    assert calls == ["AAPL", "MSFT"]
    assert payload["holdings"][0]["status"] == "insufficient"
    assert payload["holdings"][1]["status"] == "insufficient"


def test_route_reads_account_equities_and_never_posts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    import execution
    import market_data
    import schwab_auth

    calls: list[dict] = []

    def history(ticker, days=300, **kwargs):
        calls.append({"ticker": ticker, "days": days, **kwargs})
        return pd.DataFrame()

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
                                "instrument": {"symbol": "NVDA", "assetType": "EQUITY"},
                                "longQuantity": 5,
                                "marketValue": 500,
                            },
                            {
                                "instrument": {"symbol": "NVDA  260116C00100000", "assetType": "OPTION"},
                                "longQuantity": 1,
                                "marketValue": 20,
                            },
                        ]
                    }
                }
            ]
        },
    )
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    got = client.get("/api/weekly-holdings")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    assert body["data"]["read_only"] is True
    assert [row["symbol"] for row in body["data"]["holdings"]] == ["NVDA"]
    assert calls[0]["days"] == WEEKLY_HISTORY_CALENDAR_DAYS
    assert calls[0]["extended_history"] is True
    assert len(calls) == 1

    manual = client.get("/api/weekly-holdings?symbols=AMD")
    assert [row["symbol"] for row in manual.json()["data"]["holdings"]] == ["AMD"]
    assert client.post("/api/weekly-holdings").status_code == 405
