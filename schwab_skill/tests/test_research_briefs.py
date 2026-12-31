"""Hermetic one-page research brief builder and authenticated routes."""

from __future__ import annotations

import json
import os
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.research_briefs import (
    CRITERIA_ORDER,
    build_research_brief,
    build_research_brief_list,
)
from webapp.models import Base, FiCompany, FiEvent, FiFiling, FiFundamentals
from webapp.routes.research_briefs import router

AS_OF = date(2026, 12, 30)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("network used in a hermetic test")

    monkeypatch.setattr(urllib.request, "urlopen", blocked)


def _sessions(end: date, count: int) -> list[date]:
    stamps: list[date] = []
    cursor = end
    while len(stamps) < count:
        if cursor.weekday() < 5:
            stamps.append(cursor)
        cursor -= timedelta(days=1)
    stamps.reverse()
    return stamps


def _write_bars(path: Path, closes: list[float], *, volume: float = 1_000_000.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stamps = _sessions(AS_OF, len(closes))
    lines = ["date,open,high,low,close,volume"]
    for stamp, close in zip(stamps, closes, strict=True):
        lines.append(f"{stamp.isoformat()},{close},{close * 1.01},{close * 0.99},{close},{volume}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _flat(count: int, price: float) -> list[float]:
    return [price] * count


def _uptrend(count: int, start: float, step: float) -> list[float]:
    return [start + i * step for i in range(count)]


def _closes_for_extension(target_pct: float, *, window: int = 50, base: float = 100.0) -> list[float]:
    ratio = 1.0 + target_pct / 100.0
    last = ratio * (window - 1) * base / (window - ratio)
    return [base] * (window - 1) + [last]


def _seed_world(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    ticker: str = "NTCT",
    closes: list[float] | None = None,
    spy: list[float] | None = None,
    sector: list[float] | None = None,
    revenue_yoy_pct: float | None = 8.0,
    shares_yoy_pct: float | None = 1.0,
    sector_etf: str | None = "XLK",
    with_filing: bool = True,
    dilution_event: bool = False,
) -> Path:
    skill = tmp_path / "skill"
    compact = tmp_path / "compact"
    db_path = tmp_path / "briefs.db"
    skill.mkdir()
    n = 260
    name_closes = closes if closes is not None else _uptrend(n, 80.0, 0.15)
    spy_closes = spy if spy is not None else _uptrend(n, 100.0, 0.05)
    sector_closes = sector if sector is not None else _uptrend(n, 50.0, 0.08)
    _write_bars(compact / "eod" / f"{ticker}.csv", name_closes)
    _write_bars(compact / "eod_extra" / "SPY.csv", spy_closes)
    if sector_etf:
        _write_bars(compact / "eod_extra" / f"{sector_etf}.csv", sector_closes)
        cache = {"sector_etf_by_ticker": {ticker: sector_etf}, "unresolved": []}
        (skill / ".sector_map_cache.json").write_text(json.dumps(cache), encoding="utf-8")
    url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(url, future=True)
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    session = factory()
    try:
        if with_filing:
            session.add(FiCompany(cik="0001408356", ticker=ticker, name="Test Bench Co"))
            session.add(
                FiFiling(
                    accession="0001408356-26-000001",
                    cik="0001408356",
                    ticker=ticker,
                    form="10-Q",
                    filing_date="2026-11-05",
                    parse_status="ok",
                )
            )
            session.add(
                FiEvent(
                    event_key=f"{ticker}-moat",
                    ticker=ticker,
                    cik="0001408356",
                    accession="0001408356-26-000001",
                    event_date="2026-11-05",
                    source="10-Q",
                    change_type="product",
                    summary="Product cycle commentary stored locally.",
                    tags_json=["product"],
                )
            )
            if dilution_event:
                session.add(
                    FiEvent(
                        event_key=f"{ticker}-dilution",
                        ticker=ticker,
                        cik="0001408356",
                        accession="0001408356-26-000002",
                        event_date="2026-11-06",
                        source="8-K",
                        change_type="dilution_or_offering",
                        summary="Follow-on offering.",
                        tags_json=["dilution"],
                    )
                )
            session.add(
                FiFundamentals(
                    ticker=ticker,
                    as_of="2026-12-30",
                    price=name_closes[-1],
                    shares_diluted=50_000_000,
                    shares_yoy_pct=shares_yoy_pct,
                    market_cap=2_000_000_000,
                    ttm_revenue=400_000_000,
                    revenue_yoy_pct=revenue_yoy_pct,
                    gross_margin_pct=42.0,
                    operating_margin_pct=18.0,
                    ttm_eps_diluted=2.5,
                    net_cash=100_000_000,
                    debt_total=20_000_000,
                    fcf_yield_pct=4.0,
                )
            )
            session.add(
                FiFundamentals(
                    ticker="KLIC",
                    as_of="2026-12-30",
                    price=40.0,
                    market_cap=2_100_000_000,
                    revenue_yoy_pct=6.0,
                    gross_margin_pct=40.0,
                    operating_margin_pct=16.0,
                    shares_yoy_pct=0.5,
                )
            )
        session.commit()
    finally:
        session.close()
        engine.dispose()
    monkeypatch.setenv("RESEARCH_BRIEFS_COMPACT_DIR", str(compact))
    monkeypatch.setenv("RESEARCH_BRIEFS_SKILL_DIR", str(skill))
    monkeypatch.setenv("RESEARCH_BRIEFS_DATABASE_URL", url)
    monkeypatch.setenv("RESEARCH_BRIEFS_FUNDAMENTALS_DIR", str(tmp_path / "fundamentals"))
    monkeypatch.delenv("LLM_MODEL_NAME", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    return compact


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_criteria_stay_in_sams_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)
    brief = build_research_brief("NTCT")
    assert [row["id"] for row in brief["criteria"]] == list(CRITERIA_ORDER)
    assert [row["order"] for row in brief["criteria"]] == [1, 2, 3, 4, 5]
    assert brief["llm_spend_usd"] == 0.0
    assert brief["display_only"] is True
    assert brief["execution_enabled"] is False


def test_shrinking_revenue_is_instant_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch, revenue_yoy_pct=-3.25)
    brief = build_research_brief("NTCT")
    rule = next(row for row in brief["instant_pass_rules"] if row["id"] == "shrinking_revenue")
    assert rule["triggered"] is True
    assert rule["measured_value"] == pytest.approx(-3.25)
    assert brief["verdict"] == "INSTANT_PASS"
    assert "shrinking_revenue" in brief["instant_pass_reasons"]


def test_heavy_dilution_is_instant_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch, shares_yoy_pct=5.1)
    brief = build_research_brief("NTCT")
    rule = next(row for row in brief["instant_pass_rules"] if row["id"] == "heavy_dilution")
    assert rule["triggered"] is True
    assert brief["verdict"] == "INSTANT_PASS"


def test_weak_sector_is_instant_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    n = 260
    _seed_world(
        tmp_path,
        monkeypatch,
        spy=_uptrend(n, 100.0, 0.20),
        sector=_uptrend(n, 50.0, 0.01),
    )
    brief = build_research_brief("NTCT")
    rule = next(row for row in brief["instant_pass_rules"] if row["id"] == "weak_sector")
    assert rule["triggered"] is True
    assert brief["verdict"] == "INSTANT_PASS"


def test_extended_above_50d_boundary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    prefix = _flat(210, 100.0)
    mild = prefix + _closes_for_extension(14.9)
    hot = prefix + _closes_for_extension(15.1)
    _seed_world(tmp_path, monkeypatch, closes=mild)
    mild_brief = build_research_brief("NTCT")
    mild_rule = next(row for row in mild_brief["instant_pass_rules"] if row["id"] == "extended_above_50d")
    assert mild_rule["measured_value"] == pytest.approx(14.9, abs=0.05)
    assert mild_rule["triggered"] is False

    hot_dir = tmp_path / "hot"
    hot_dir.mkdir()
    _seed_world(hot_dir, monkeypatch, closes=hot)
    hot_brief = build_research_brief("NTCT")
    hot_rule = next(row for row in hot_brief["instant_pass_rules"] if row["id"] == "extended_above_50d")
    assert hot_rule["measured_value"] == pytest.approx(15.1, abs=0.05)
    assert hot_rule["triggered"] is True
    assert hot_brief["verdict"] == "INSTANT_PASS"


def test_missing_data_fails_soft_without_invented_numbers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    skill = tmp_path / "skill"
    skill.mkdir()
    compact = tmp_path / "compact"
    compact.mkdir()
    db_path = tmp_path / "empty.db"
    url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(url, future=True)
    Base.metadata.create_all(bind=engine)
    engine.dispose()
    monkeypatch.setenv("RESEARCH_BRIEFS_COMPACT_DIR", str(compact))
    monkeypatch.setenv("RESEARCH_BRIEFS_SKILL_DIR", str(skill))
    monkeypatch.setenv("RESEARCH_BRIEFS_DATABASE_URL", url)
    brief = build_research_brief("NTCT")
    assert brief["verdict"] == "INCOMPLETE_DATA"
    assert brief["llm_spend_usd"] == 0.0
    moat = next(row for row in brief["criteria"] if row["id"] == "tech_level_and_moat")
    assert moat["status"] == "unmeasured"
    assert moat["reason"] == "no filing intel yet"
    for rule in brief["instant_pass_rules"]:
        assert rule["status"] == "unmeasured"
        assert rule["measured_value"] is None


def test_default_path_does_not_spend_or_set_llm_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)
    before_model = os.environ.get("LLM_MODEL_NAME")
    before_url = os.environ.get("LLM_BASE_URL")
    brief = build_research_brief("NTCT")
    listing = build_research_brief_list()
    assert brief["llm_spend_usd"] == 0.0
    assert listing["llm_spend_usd"] == 0.0
    assert os.environ.get("LLM_MODEL_NAME") == before_model
    assert os.environ.get("LLM_BASE_URL") == before_url
    assert listing["count"] <= 12
    assert listing["rows"][0]["ticker"] == "NTCT"


def test_route_returns_brief_and_rejects_invalid_ticker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)
    client = _client()
    ok = client.get("/api/research-briefs/NTCT")
    assert ok.status_code == 200
    body = ok.json()
    assert body["ok"] is True
    assert body["data"]["ticker"] == "NTCT"
    assert [row["id"] for row in body["data"]["criteria"]] == list(CRITERIA_ORDER)
    listing = client.get("/api/research-briefs")
    assert listing.status_code == 200
    assert listing.json()["data"]["count"] <= 12
    bad = client.get("/api/research-briefs/ntct")
    assert bad.status_code in {400, 422}
    worse = client.get("/api/research-briefs/not_a_ticker")
    assert worse.status_code in {400, 422}


@pytest.mark.raw_auth
def test_routes_enforce_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)
    monkeypatch.setenv("WEB_API_KEY", "briefs-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    client = _client()
    assert client.get("/api/research-briefs").status_code in {401, 403, 503}
    assert client.get("/api/research-briefs/NTCT").status_code in {401, 403, 503}
    keyed = client.get("/api/research-briefs/NTCT", headers={"X-API-Key": "briefs-operator-key"})
    assert keyed.status_code == 200
    assert keyed.json()["ok"] is True
