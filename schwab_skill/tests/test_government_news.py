"""Government-news tagging, theme ETF lookup, and Stage 2 display."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from core.government_news import (
    FinnhubGeneralNewsProvider,
    build_government_news,
    keyword_hits,
    load_theme_etfs,
)
from stage_analysis import is_stage_2
from webapp import main

SKILL_DIR = Path(__file__).resolve().parent.parent


def _bars(closes: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "open": closes,
            "high": [price + 0.2 for price in closes],
            "low": [price - 0.2 for price in closes],
            "close": closes,
            "volume": [1_000_000] * len(closes),
        }
    )


def _rising(n: int = 320) -> pd.DataFrame:
    return _bars([50 + i * 0.8 for i in range(n)])


def _falling(n: int = 320) -> pd.DataFrame:
    return _bars([400 - i * 0.4 for i in range(n)])


def test_keyword_hits_are_word_boundaries() -> None:
    assert keyword_hits("New tariff schedule", ["tariff"]) == ["tariff"]
    assert keyword_hits("TARIFFS on steel", ["tariff"]) == ["tariff"]
    assert keyword_hits("federal spending bill", ["federal reserve"]) == []
    assert keyword_hits("The Federal Reserve held rates", ["federal reserve"]) == ["federal reserve"]
    assert keyword_hits("farmers market opens", ["tariff", "fomc"]) == []


def test_rising_series_is_stage_2_and_falling_is_not() -> None:
    assert is_stage_2(_rising(), skill_dir=SKILL_DIR) is True
    assert is_stage_2(_falling(), skill_dir=SKILL_DIR) is False


def test_fixture_tags_subjects_and_drops_untagged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOVERNMENT_NEWS_PROVIDER", "fixture")

    def _history(symbol: str) -> pd.DataFrame:
        if symbol == "XLI":
            return _rising()
        if symbol == "SMH":
            raise RuntimeError("quote feed down")
        return _falling()

    payload = build_government_news(SKILL_DIR, history_loader=_history)
    assert payload["source"] == "fixture"
    assert payload["tagging"] == "keyword"
    assert "keyword" in payload["disclaimer"].lower()
    assert "themes.json" in payload["themes_note"] or "TODO" in payload["themes_note"]
    headlines = [item["headline"] for item in payload["items"]]
    assert any("tariff" in line.lower() for line in headlines)
    assert all("farmers market" not in line.lower() for line in headlines)
    tariff = next(item for item in payload["items"] if "tariff" in item["headline"].lower())
    assert tariff["subjects"][0]["id"] == "tariffs_trade"
    assert "tariff" in tariff["subjects"][0]["matched_keywords"]
    by_etf = {row["etf"]: row for row in tariff["sectors"]}
    assert by_etf["XLI"]["stage2"] is True
    assert by_etf["XLI"]["etf_source"] == "default"
    assert by_etf["XLY"]["stage2"] is False
    chips = next(item for item in payload["items"] if "CHIPS" in item["headline"])
    smh = next(row for row in chips["sectors"] if row["etf"] == "SMH")
    assert smh["stage2"] is None
    assert "quote feed down" in str(smh["stage2_error"])
    assert payload["data_quality"] == "degraded"
    assert any("SMH:" in line and "quote feed down" in line for line in payload["stage2_errors"])


def test_short_history_is_unavailable_not_a_failed_stage2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOVERNMENT_NEWS_PROVIDER", "fixture")
    payload = build_government_news(SKILL_DIR, history_loader=lambda _symbol: _bars([10.0, 11.0, 12.0]))
    sector = payload["items"][0]["sectors"][0]
    assert sector["stage2"] is None
    assert "200-day" in str(sector["stage2_error"])


def test_themes_file_replaces_matching_sector_etf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOVERNMENT_NEWS_PROVIDER", "fixture")
    data = tmp_path / "data"
    data.mkdir()
    shutil.copy(SKILL_DIR / "data" / "government_news_subjects.json", data / "government_news_subjects.json")
    shutil.copy(SKILL_DIR / "data" / "government_news_fixtures.json", data / "government_news_fixtures.json")
    config = tmp_path / "config"
    config.mkdir()
    (config / "themes.json").write_text(
        json.dumps({"themes": [{"id": "semiconductors", "name": "Semiconductors", "etfs": ["SOXX"]}]}),
        encoding="utf-8",
    )
    index, path, note = load_theme_etfs(tmp_path)
    assert index["semiconductors"] == ["SOXX"]
    assert path.endswith("themes.json")
    assert "read from" in note
    payload = build_government_news(tmp_path, history_loader=lambda _symbol: _rising())
    chips = next(item for item in payload["items"] if "CHIPS" in item["headline"])
    etfs = {row["etf"]: row for row in chips["sectors"]}
    assert any(row["etf"] == "SOXX" and row["etf_source"] == "themes" for row in chips["sectors"])
    assert etfs["SOXX"]["stage2"] is True
    assert "SMH" not in etfs
    assert etfs["XLK"]["etf_source"] == "default"


def test_repo_themes_supply_reference_etfs_and_members(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOVERNMENT_NEWS_PROVIDER", "fixture")
    index, path, note = load_theme_etfs(SKILL_DIR)
    assert path.replace("\\", "/").endswith("data/themes.json")
    assert index["semicap_equipment"] == ["SMH"]
    assert index["chips"] == ["SOXX"]
    assert "COIN" in index["tokenization"]
    assert "government_news" not in index
    assert "data/themes.json" in note
    payload = build_government_news(SKILL_DIR, history_loader=lambda _symbol: _rising())
    chips = next(item for item in payload["items"] if "CHIPS" in item["headline"])
    etfs = {row["etf"]: row for row in chips["sectors"]}
    assert etfs["SMH"]["etf_source"] == "themes"
    assert etfs["SOXX"]["etf_source"] == "themes"
    assert etfs["XLK"]["etf_source"] == "default"
    crypto = next(item for item in payload["items"] if "crypto" in item["headline"].lower())
    crypto_etfs = {row["etf"] for row in crypto["sectors"]}
    assert "COIN" in crypto_etfs
    assert "BITQ" not in crypto_etfs


def test_missing_themes_file_keeps_the_todo(tmp_path: Path) -> None:
    _index, path, note = load_theme_etfs(tmp_path)
    assert path == ""
    assert note.startswith("TODO:")


def test_finnhub_error_redacts_the_key_and_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "super-secret-finnhub"
    monkeypatch.setenv("GOVERNMENT_NEWS_PROVIDER", "auto")
    monkeypatch.setattr("config.get_finnhub_api_key", lambda skill_dir=None: secret)

    def _boom(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError(f"https://finnhub.io/api/v1/news?token={secret} failed")

    monkeypatch.setattr("requests.get", _boom)
    payload = build_government_news(SKILL_DIR, history_loader=lambda _symbol: _rising())
    blob = json.dumps(payload)
    assert secret not in blob
    assert payload["source"] == "fixture"
    assert "Live fetch failed" in payload["source_detail"]
    assert payload["needs"]


def test_finnhub_provider_parses_general_news(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Response:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> list[dict[str, object]]:
            return [
                {
                    "id": 9,
                    "headline": "Senate bill adds a tariff",
                    "summary": "Section 301 update",
                    "source": "Wire",
                    "url": "https://example.test/tariff",
                    "datetime": 1765742400,
                },
                {"headline": ""},
            ]

    monkeypatch.setattr("requests.get", lambda *_args, **_kwargs: _Response())
    rows = FinnhubGeneralNewsProvider("not-logged", timeout_sec=1).fetch()
    assert len(rows) == 1
    assert rows[0]["headline"] == "Senate bill adds a tariff"
    assert rows[0]["outlet"] == "Wire"
    assert rows[0]["published_at"].endswith("+00:00")


def test_government_news_route_is_read_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import government_news as news_route

    monkeypatch.setenv("GOVERNMENT_NEWS_PROVIDER", "fixture")
    monkeypatch.setenv("WEB_API_KEY", "test-key-123")
    monkeypatch.setattr(
        "core.government_news._default_history",
        lambda _symbol, _skill_dir: _rising(),
    )
    news_route._news_cache["payload"] = None
    news_route._news_cache["at"] = 0.0
    news_route._news_cache["refreshing"] = False
    news_route._news_cache["loaded_disk"] = True
    with TestClient(main.app) as client:
        first = client.get("/api/government-news", headers={"X-API-Key": "test-key-123"})
        assert first.status_code == 200
        assert first.json()["ok"] is True
        assert first.json()["data"]["freshness"] in {"pending", "stale", "cached", "fresh"}
        body = client.get("/api/government-news?wait=1", headers={"X-API-Key": "test-key-123"}).json()
    assert body["ok"] is True
    assert body["data"]["source"] == "fixture"
    assert body["data"]["items"]
    assert body["data"]["items"][0]["sectors"][0]["stage2"] is True
    assert body["data"]["freshness"] != "pending"
