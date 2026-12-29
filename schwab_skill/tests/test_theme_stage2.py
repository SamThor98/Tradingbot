"""Theme and sector Stage 2 view uses is_stage_2 and does not invent a pass."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.theme_stage2 import build_theme_stage2_view, equal_weight_ohlcv
from sector_strength import SECTOR_ETFS
from stage_analysis import is_stage_2
from webapp.routes.theme_stage2 import router


def _ohlcv(closes: list[float]) -> pd.DataFrame:
    index = pd.bdate_range("2024-01-02", periods=len(closes))
    close = pd.Series(closes, index=index, dtype=float)
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": [1_000_000.0] * len(closes),
        },
        index=index,
    )


def _rising() -> pd.DataFrame:
    return _ohlcv([100.0 + index for index in range(260)])


def _falling() -> pd.DataFrame:
    return _ohlcv([400.0 - index for index in range(260)])


def test_equal_weight_matches_a_single_series_and_a_shared_mean() -> None:
    left = _rising()
    assert equal_weight_ohlcv([left]).equals(left)
    right = left.copy()
    right["close"] = left["close"] + 10
    right["open"] = right["close"]
    right["high"] = right["close"] + 0.5
    right["low"] = right["close"] - 0.5
    blended = equal_weight_ohlcv([left, right])
    assert len(blended) == len(left)
    assert blended["close"].iloc[-1] == pytest.approx((left["close"].iloc[-1] + right["close"].iloc[-1]) / 2)


def test_view_uses_existing_stage2_and_skips_the_placeholder(monkeypatch: pytest.MonkeyPatch) -> None:
    rising = _rising()
    falling = _falling()
    assert is_stage_2(rising) is True
    assert is_stage_2(falling) is False
    books = {"SMH": rising, "SOXX": rising, "CIBR": rising, "HACK": falling, "QTUM": falling, "XLK": rising}

    def history_for(symbol: str) -> pd.DataFrame | None:
        return books.get(symbol)

    catalog = {
        "themes": [
            {
                "id": "semicap_equipment",
                "name": "Semicap equipment",
                "kind": "basket",
                "reference_etfs": ["SMH"],
                "members": [{"symbol": "SMH", "unresolved": False}],
                "note": "etf only",
            },
            {
                "id": "cybersecurity",
                "name": "Cybersecurity",
                "kind": "basket",
                "reference_etfs": ["CIBR", "HACK"],
                "members": [
                    {"symbol": "CIBR", "unresolved": False},
                    {"symbol": "HACK", "unresolved": False},
                ],
                "note": "",
            },
            {
                "id": "tokenization",
                "name": "Tokenization",
                "kind": "basket",
                "reference_etfs": [],
                "members": [
                    {"symbol": "ICE", "unresolved": False},
                    {"symbol": "SECZ", "unresolved": True},
                ],
                "note": "No clean reference ETF.",
            },
            {
                "id": "government_news",
                "name": "Government news",
                "kind": "placeholder",
                "reference_etfs": [],
                "members": [],
                "note": "headline-to-sector tracker, not a ticker basket",
            },
        ]
    }
    view = build_theme_stage2_view(history_for, catalog=catalog, sector_etfs=["XLK", "XLF"])
    by_id = {row["id"]: row for row in view["themes"]}
    assert by_id["semicap_equipment"]["basis"] == "reference_etf"
    assert by_id["semicap_equipment"]["stage2"] is True
    assert by_id["semicap_equipment"]["stage2"] is is_stage_2(rising)
    assert by_id["cybersecurity"]["basis"] == "equal_weight"
    assert by_id["cybersecurity"]["stage2"] is is_stage_2(equal_weight_ohlcv([books["CIBR"], books["HACK"]]))
    assert by_id["tokenization"]["symbols"] == ["ICE"]
    assert by_id["tokenization"]["unresolved"] == ["SECZ"]
    assert by_id["tokenization"]["status"] == "unavailable"
    assert by_id["tokenization"]["stage2"] is None
    assert by_id["government_news"]["status"] == "placeholder"
    assert by_id["government_news"]["stage2"] is None
    assert [row["symbol"] for row in view["sectors"]] == ["XLF", "XLK"]
    assert view["sectors"][1]["stage2"] is True
    assert view["read_only"] is True

    called: list[str] = []

    def guarded(symbol: str) -> pd.DataFrame:
        called.append(symbol)
        if symbol == "XLF":
            raise RuntimeError("feed down")
        return books[symbol]

    failed = build_theme_stage2_view(guarded, catalog=catalog, sector_etfs=["XLF"])
    assert failed["sectors"][0]["status"] == "unavailable"
    assert failed["sectors"][0]["stage2"] is None
    assert "XLF" in called


def test_default_sector_list_is_the_existing_sector_etf_set() -> None:
    view = build_theme_stage2_view(lambda _symbol: None, sector_etfs=None, catalog={"themes": []})
    assert [row["symbol"] for row in view["sectors"]] == sorted(set(SECTOR_ETFS))
    assert all(row["status"] == "unavailable" for row in view["sectors"])


def test_route_is_get_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    import market_data
    import schwab_auth

    frame = _falling()
    monkeypatch.setattr(market_data, "get_daily_history", lambda *args, **kwargs: frame)
    monkeypatch.setattr(schwab_auth, "DualSchwabAuth", lambda **kwargs: object())
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    got = client.get("/api/theme-stage2")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    assert body["data"]["read_only"] is True
    semicap = next(row for row in body["data"]["themes"] if row["id"] == "semicap_equipment")
    assert semicap["symbols"] == ["SMH"]
    assert semicap["stage2"] is is_stage_2(frame)
    news = next(row for row in body["data"]["themes"] if row["id"] == "government_news")
    assert news["status"] == "placeholder"
    assert client.post("/api/theme-stage2").status_code == 405
