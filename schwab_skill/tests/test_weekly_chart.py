"""Weekly chart bars are resampled from one daily fetch and carry a 10-week SMA."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from core.weekly_bars import WEEKLY_HISTORY_CALENDAR_DAYS, WEEKLY_SMA_WEEKS, with_sma


def _daily(days: int = 1200) -> pd.DataFrame:
    index = pd.bdate_range("2021-01-04", periods=days)
    close = pd.Series([100.0 + (offset % 17) for offset in range(days)], index=index, dtype=float)
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": [1_000.0 + offset for offset in range(days)],
        },
        index=index,
    )


def test_weekly_sma_needs_ten_closes_and_spans_three_years() -> None:
    weekly = with_sma(_daily())
    assert len(weekly) >= 52 * 3
    assert weekly["sma_10w"].iloc[: WEEKLY_SMA_WEEKS - 1].isna().all()
    expected = float(weekly["close"].iloc[:WEEKLY_SMA_WEEKS].mean())
    assert weekly["sma_10w"].iloc[WEEKLY_SMA_WEEKS - 1] == pytest.approx(expected)
    span_days = (weekly.index[-1] - weekly.index[0]).days
    assert span_days >= 3 * 365 - 14


def test_empty_daily_frame_stays_empty() -> None:
    weekly = with_sma(pd.DataFrame(columns=["open", "high", "low", "close", "volume"]))
    assert weekly.empty
    assert "sma_10w" in weekly.columns


@pytest.fixture
def chart_client(monkeypatch: pytest.MonkeyPatch):
    import market_data
    from webapp import main as webapp_main
    from webapp.routes import research

    calls: list[dict] = []
    frame = _daily()
    meta = {
        "provider": "schwab",
        "used_fallback": False,
        "fallback_reason": None,
        "history_price_basis": "schwab_vendor_daily",
    }

    def _history(ticker, days=300, **kwargs):
        calls.append({"ticker": ticker, "days": days, **kwargs})
        return frame, meta

    monkeypatch.setattr(market_data, "get_daily_history_with_meta", _history)
    monkeypatch.setattr(research, "DualSchwabAuth", lambda **kwargs: object())
    app = webapp_main.app
    with TestClient(app) as client:
        yield client, calls


def test_daily_chart_stays_capped_and_weekly_is_one_resample(chart_client) -> None:
    client, calls = chart_client
    daily = client.get("/api/chart/MSFT?days=900")
    assert daily.status_code == 200
    daily_body = daily.json()
    assert daily_body["ok"] is True
    assert daily_body["data"]["interval"] == "daily"
    assert "sma_10w" not in daily_body["data"]["candles"][0]
    assert calls[-1]["days"] == 365
    assert calls[-1].get("extended_history") is False

    weekly = client.get("/api/chart/MSFT?interval=weekly")
    assert weekly.status_code == 200
    body = weekly.json()
    assert body["ok"] is True
    data = body["data"]
    assert data["interval"] == "weekly"
    assert data["sma_window"] == WEEKLY_SMA_WEEKS
    assert data["history_days"] == WEEKLY_HISTORY_CALENDAR_DAYS
    assert len(calls) == 2
    assert calls[-1]["days"] == WEEKLY_HISTORY_CALENDAR_DAYS
    assert calls[-1]["extended_history"] is True
    candles = data["candles"]
    assert len(candles) >= 52 * 3
    assert all(candles[i].get("sma_10w") is None for i in range(WEEKLY_SMA_WEEKS - 1))
    first = candles[WEEKLY_SMA_WEEKS - 1]["sma_10w"]
    window = [candles[i]["close"] for i in range(WEEKLY_SMA_WEEKS)]
    assert first == pytest.approx(sum(window) / WEEKLY_SMA_WEEKS, abs=0.02)
    span = candles[-1]["time"] - candles[0]["time"]
    assert span >= int(3 * 365 * 24 * 3600 * 0.95)

    rejected = client.get("/api/chart/MSFT?interval=monthly")
    assert rejected.json()["ok"] is False
    assert len(calls) == 2
