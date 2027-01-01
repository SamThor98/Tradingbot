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
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from core.catalyst_tiers import clear_catalyst_tiers_cache
from core.four_pillars_config import clear_four_pillars_config_cache, pillar_4_label
from core.research_brief_pillars import (
    DEFAULT_CAPITAL_FLOW_PROVIDER_ID,
    PILLAR_ORDER,
    build_pillar_catalyst,
    build_pillar_inflection,
    extract_quarterly_operating_history,
    measure_key_levels_eaten,
    register_capital_flow_provider,
    reset_capital_flow_providers,
)
from core.research_briefs import (
    CRITERIA_ORDER,
    build_research_brief,
    build_research_brief_list,
    evaluate_instant_pass,
    parse_sam_confidence,
)
from webapp.models import Base, FiCompany, FiEvent, FiFiling, FiFundamentals, FiInsiderTrade
from webapp.routes.research_briefs import router

AS_OF = date(2026, 12, 30)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("network used in a hermetic test")

    monkeypatch.setattr(urllib.request, "urlopen", blocked)


@pytest.fixture(autouse=True)
def _reset_flow_providers() -> Any:
    reset_capital_flow_providers()
    clear_catalyst_tiers_cache()
    yield
    reset_capital_flow_providers()
    clear_catalyst_tiers_cache()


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


def _write_ohlcv(path: Path, rows: list[dict[str, float]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stamps = _sessions(AS_OF, len(rows))
    lines = ["date,open,high,low,close,volume"]
    for stamp, row in zip(stamps, rows, strict=True):
        lines.append(f"{stamp.isoformat()},{row['open']},{row['high']},{row['low']},{row['close']},{row['volume']}")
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
    catalyst: bool = False,
    form4_buy: bool = False,
    ohlcv: list[dict[str, float]] | None = None,
    tier1_catalyst: bool = False,
    quarterly_history: bool = False,
) -> Path:
    skill = tmp_path / "skill"
    compact = tmp_path / "compact"
    db_path = tmp_path / "briefs.db"
    skill.mkdir()
    n = 260
    name_closes = closes if closes is not None else _uptrend(n, 80.0, 0.15)
    spy_closes = spy if spy is not None else _uptrend(n, 100.0, 0.05)
    sector_closes = sector if sector is not None else _uptrend(n, 50.0, 0.08)
    if ohlcv is not None:
        _write_ohlcv(compact / "eod" / f"{ticker}.csv", ohlcv)
        name_closes = [float(row["close"]) for row in ohlcv]
    else:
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
            if catalyst:
                session.add(
                    FiEvent(
                        event_key=f"{ticker}-earnings",
                        ticker=ticker,
                        cik="0001408356",
                        accession="0001408356-26-000003",
                        event_date="2026-11-07",
                        source="8-K",
                        change_type="other",
                        summary="Earnings and revenue guidance raised after quarterly results.",
                        direction="bullish",
                        severity=4,
                        tags_json=["earnings", "revenue", "guidance"],
                    )
                )
            if tier1_catalyst:
                session.add(
                    FiEvent(
                        event_key=f"{ticker}-fda",
                        ticker=ticker,
                        cik="0001408356",
                        accession="0001408356-26-000005",
                        event_date="2026-11-09",
                        source="8-K",
                        change_type="fda",
                        summary="Phase 3 readout and FDA decision pending.",
                        direction="bullish",
                        severity=5,
                        tags_json=["phase_3", "fda"],
                    )
                )
            if form4_buy:
                session.add(
                    FiInsiderTrade(
                        accession="0001408356-26-000004",
                        ticker=ticker,
                        owner_name="Test Insider",
                        owner_cik="0001111111",
                        is_officer=True,
                        officer_title="CEO",
                        transaction_date="2026-11-08",
                        code="P",
                        shares=10000,
                        price=40.0,
                        value_usd=400_000,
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
    monkeypatch.setenv("SECDATA_CACHE_DIR", str(tmp_path / "seed_secdata"))
    monkeypatch.delenv("LLM_MODEL_NAME", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    if quarterly_history:
        _write_quarterly_facts(skill)
    return compact


def _usd_duration(val: float, start: str, end: str) -> dict[str, Any]:
    return {"val": val, "start": start, "end": end, "form": "10-Q", "filed": end, "fy": 2026, "fp": "Q3"}


def _write_quarterly_facts(skill: Path) -> None:
    facts_dir = skill / ".companyfacts" / "facts"
    facts_dir.mkdir(parents=True, exist_ok=True)
    quarters = [
        ("2026-01-01", "2026-03-31", 80.0, 28.0, 6.0, -5.0),
        ("2026-04-01", "2026-06-30", 90.0, 34.0, 10.0, -2.0),
        ("2026-07-01", "2026-09-30", 112.0, 48.0, 18.0, 2.0),
    ]
    payload = {
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {"USD": [_usd_duration(rev, start, end) for start, end, rev, _gp, _op, _ni in quarters]}
                },
                "GrossProfit": {
                    "units": {"USD": [_usd_duration(gp, start, end) for start, end, _rev, gp, _op, _ni in quarters]}
                },
                "OperatingIncomeLoss": {
                    "units": {"USD": [_usd_duration(op, start, end) for start, end, _rev, _gp, op, _ni in quarters]}
                },
                "NetIncomeLoss": {
                    "units": {"USD": [_usd_duration(ni, start, end) for start, end, _rev, _gp, _op, ni in quarters]}
                },
            }
        }
    }
    (facts_dir / "CIK0001408356.json").write_text(json.dumps(payload), encoding="utf-8")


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

    flat_dir = tmp_path / "flat_revenue"
    flat_dir.mkdir()
    _seed_world(flat_dir, monkeypatch, revenue_yoy_pct=0.0)
    flat = build_research_brief("NTCT")
    flat_rule = next(row for row in flat["instant_pass_rules"] if row["id"] == "shrinking_revenue")
    assert flat_rule["triggered"] is False
    assert flat_rule["measured_value"] == pytest.approx(0.0)


def test_heavy_dilution_is_instant_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch, shares_yoy_pct=5.1)
    brief = build_research_brief("NTCT")
    rule = next(row for row in brief["instant_pass_rules"] if row["id"] == "heavy_dilution")
    assert rule["triggered"] is True
    assert brief["verdict"] == "INSTANT_PASS"

    boundary_dir = tmp_path / "dilution_boundary"
    boundary_dir.mkdir()
    _seed_world(boundary_dir, monkeypatch, shares_yoy_pct=5.0)
    boundary = build_research_brief("NTCT")
    boundary_rule = next(row for row in boundary["instant_pass_rules"] if row["id"] == "heavy_dilution")
    assert boundary_rule["triggered"] is False

    flag_dir = tmp_path / "dilution_flag"
    flag_dir.mkdir()
    _seed_world(flag_dir, monkeypatch, shares_yoy_pct=1.0, dilution_event=True)
    flagged = build_research_brief("NTCT")
    flag_rule = next(row for row in flagged["instant_pass_rules"] if row["id"] == "heavy_dilution")
    assert flag_rule["triggered"] is True
    assert flagged["verdict"] == "INSTANT_PASS"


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

    exact_dir = tmp_path / "exact"
    exact_dir.mkdir()
    _seed_world(exact_dir, monkeypatch, closes=prefix + _closes_for_extension(15.0))
    exact_brief = build_research_brief("NTCT")
    exact_rule = next(row for row in exact_brief["instant_pass_rules"] if row["id"] == "extended_above_50d")
    assert exact_rule["measured_value"] == pytest.approx(15.0, abs=0.05)
    assert exact_rule["triggered"] is False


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
    monkeypatch.setenv("SECDATA_CACHE_DIR", str(tmp_path / "empty_secdata"))
    brief = build_research_brief("NTCT")
    assert brief["verdict"] == "NOT_ALL_FOUR_HIGH"
    assert "unmeasured" in str(brief.get("verdict_reason") or "").lower()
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


def _bar(
    close: float, prev: float, volume: float, *, high_pad: float = 0.003, low_pad: float = 0.006
) -> dict[str, float]:
    high = max(close, prev) * (1.0 + high_pad)
    low = min(close, prev) * (1.0 - low_pad)
    open_px = prev
    # Keep the close in the top quartile of the daily range.
    low = min(low, close - (high - close) * 0.2)
    return {"open": open_px, "high": high, "low": low, "close": close, "volume": volume}


def _four_pillar_ohlcv() -> list[dict[str, float]]:
    rows: list[dict[str, float]] = []
    price = 40.0
    for i in range(220):
        prev = price
        price = 40.0 + i * 0.16
        volume = 1_000_000.0 + (i % 3) * 10_000.0
        rows.append(_bar(price, prev, volume))
    # Base with a confirmed pivot high, then a shallow-hold breakout.
    pivot_path = [75.4, 75.8, 76.3, 76.9, 77.6, 78.4, 77.9, 77.4, 77.1, 77.3, 77.6]
    for close in pivot_path:
        prev = rows[-1]["close"]
        rows.append(_bar(close, prev, 900_000.0, high_pad=0.002, low_pad=0.004))
    # Force the pivot bar high to stand out.
    pivot_idx = 220 + 5
    rows[pivot_idx]["high"] = 79.2
    rows[pivot_idx]["close"] = 78.4
    breakout_prev = rows[-1]["close"]
    rows.append(_bar(79.8, breakout_prev, 2_600_000.0, high_pad=0.002, low_pad=0.003))
    for close in (79.7, 79.9, 80.0, 80.1, 80.2, 80.15, 80.3, 80.4):
        prev = rows[-1]["close"]
        rows.append(_bar(close, prev, 1_800_000.0, high_pad=0.002, low_pad=0.003))
    # Heavy up-volume finish: mostly up days on expanding volume, few light down days.
    for i in range(21):
        prev = rows[-1]["close"]
        if i % 6 == 5:
            close = prev - 0.08
            volume = 700_000.0
        else:
            close = prev + 0.18
            volume = 2_200_000.0 + i * 15_000.0
        rows.append(_bar(close, prev, volume, high_pad=0.002, low_pad=0.004))
    return rows


def _pillar(brief: dict[str, Any], pillar_id: str) -> dict[str, Any]:
    return next(row for row in brief["pillars"] if row["id"] == pillar_id)


def test_four_pillars_and_pillar1_subitems_are_scored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(
        tmp_path,
        monkeypatch,
        ohlcv=_four_pillar_ohlcv(),
        spy=_uptrend(260, 100.0, 0.04),
        sector=_uptrend(260, 50.0, 0.09),
        revenue_yoy_pct=12.0,
        catalyst=True,
        form4_buy=True,
        quarterly_history=True,
    )
    brief = build_research_brief("NTCT")
    assert [row["id"] for row in brief["pillars"]] == list(PILLAR_ORDER)
    assert [row["id"] for row in brief["criteria"]] == list(CRITERIA_ORDER)
    capital = _pillar(brief, "capital_flows")
    assert capital["provider_id"] == DEFAULT_CAPITAL_FLOW_PROVIDER_ID
    sub = capital["sub_items"]
    heavy = sub["heavy_up_volume"]["evidence"]
    assert heavy["up_down_vol_ratio_20d"] is not None
    assert heavy["up_down_vol_ratio_50d"] is not None
    assert heavy["up_vol_vs_50d_avg"] is not None
    assert "accumulation_days_20d" in heavy
    assert "distribution_days_50d" in heavy
    levels = sub["key_levels_eaten"]["evidence"]
    assert "absorbed_levels" in levels
    form4 = sub["insider_form4"]
    assert form4["weight"] == "low"
    assert form4["caveat"] == "usually noise"
    personality = sub["stock_personality"]
    assert personality["intraday_source"] == "daily_fallback"
    assert personality["intraday_todo"] == "TODO: wire read-only intraday/minute bar history when available"
    assert personality["evidence"]["clv_mean_20d"] is not None
    for pillar in brief["pillars"]:
        assert "score" in pillar and "passed" in pillar and "label" in pillar and "evidence" in pillar
        if pillar["score"] is not None:
            allowed = {0, 1, 2, 3, 4, 5} if pillar["id"] == "catalyst_significance" else {1, 2, 3, 4, 5}
            assert pillar["score"] in allowed
            if pillar["id"] == "catalyst_significance":
                assert "catalyst_tier" in pillar
                assert "catalyst_tier_label" in pillar
                assert "pillar3_eligible" in pillar
                assert "counts_as_catalyst" in pillar
                assert "dip_buy_banned" in pillar
                if not pillar["pillar3_eligible"]:
                    assert pillar["passed"] is False
            assert pillar["passed"] is (
                pillar["score"] >= 4 and (pillar["id"] != "catalyst_significance" or pillar["pillar3_eligible"])
            )


def test_form4_fail_soft_still_labels_usually_noise(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)
    brief = build_research_brief("NTCT")
    form4 = _pillar(brief, "capital_flows")["sub_items"]["insider_form4"]
    assert form4["weight"] == "low"
    assert form4["caveat"] == "usually noise"
    assert form4["score"] is None
    assert form4["evidence"]["reason"] == "no_form4_in_local_store"


def test_pluggable_capital_flow_provider_hook(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)

    class StubProvider:
        provider_id = "stub_flow_v1"

        def measure_heavy_up_volume(self, bars: list[dict[str, Any]]) -> dict[str, Any]:
            return {
                "id": "heavy_up_volume",
                "label": "Heavy up-day volume",
                "score": 5,
                "passed": True,
                "evidence": {"up_down_vol_ratio_20d": 2.0, "stub": True, "bars": len(bars)},
                "weight": "primary",
            }

        def measure_key_levels_eaten(self, bars: list[dict[str, Any]]) -> dict[str, Any]:
            return {
                "id": "key_levels_eaten",
                "label": "Key levels eaten with ease",
                "score": 5,
                "passed": True,
                "evidence": {"absorbed_levels": [{"level": 10.0, "ease_label": "eaten with ease"}], "bars": len(bars)},
            }

        def measure_insider_form4(self, ticker: str, filing: dict[str, Any]) -> dict[str, Any]:
            return {
                "id": "insider_form4",
                "label": "Form 4 insider buying",
                "score": 3,
                "passed": False,
                "evidence": {"ticker": ticker, "available": bool(filing)},
            }

        def measure_stock_personality(
            self,
            ticker: str,
            bars: list[dict[str, Any]],
            *,
            compact_dir: Path | None = None,
            skill_dir: Path | None = None,
        ) -> dict[str, Any]:
            return {
                "id": "stock_personality",
                "label": "Stock personality",
                "score": 4,
                "passed": True,
                "evidence": {"ticker": ticker, "bars": len(bars), "compact": str(compact_dir), "skill": str(skill_dir)},
                "intraday_source": "daily_fallback",
                "intraday_todo": "TODO: wire read-only intraday/minute bar history when available",
            }

    register_capital_flow_provider(StubProvider())
    brief = build_research_brief("NTCT", capital_flow_provider_id="stub_flow_v1")
    capital = _pillar(brief, "capital_flows")
    assert brief["capital_flow_provider_id"] == "stub_flow_v1"
    assert capital["provider_id"] == "stub_flow_v1"
    assert capital["sub_items"]["heavy_up_volume"]["evidence"]["stub"] is True
    assert capital["sub_items"]["insider_form4"]["caveat"] == "usually noise"
    assert capital["score"] is not None


def test_sam_confidence_and_verdict_transitions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch, revenue_yoy_pct=-2.0)
    instant = build_research_brief("NTCT", sam_confidence=5)
    assert instant["verdict"] == "INSTANT_PASS"
    assert instant["sam_confidence"] == 5

    strong = tmp_path / "strong"
    strong.mkdir()
    _seed_world(
        strong,
        monkeypatch,
        ohlcv=_four_pillar_ohlcv(),
        spy=_uptrend(260, 100.0, 0.04),
        sector=_uptrend(260, 50.0, 0.09),
        revenue_yoy_pct=12.0,
        catalyst=True,
        form4_buy=True,
        quarterly_history=True,
    )
    unset = build_research_brief("NTCT")
    assert unset["sam_confidence"] is None
    assert unset["high_confidence"] is False
    high = build_research_brief("NTCT", sam_confidence="high")
    assert high["sam_confidence"] == "high"
    assert high["high_confidence"] is True
    if high["all_four_pillars_pass"]:
        assert high["verdict"] == "ALL_FOUR_PASS_HIGH_CONFIDENCE"
        assert unset["verdict"] == "NOT_ALL_FOUR_HIGH"
        low = build_research_brief("NTCT", sam_confidence=2)
        assert low["verdict"] == "NOT_ALL_FOUR_HIGH"
        assert "Sam confidence" in low["verdict_reason"]
    else:
        assert high["verdict"] == "NOT_ALL_FOUR_HIGH"
        assert high["verdict_reason"]
        pytest.fail(
            "four-pillar fixture did not clear all pillars: "
            + ", ".join(f"{row['id']}={row['score']}" for row in high["pillars"])
        )

    client = _client()
    routed = client.get("/api/research-briefs/NTCT", params={"sam_confidence": "4"})
    assert routed.status_code == 200
    assert routed.json()["data"]["sam_confidence"] == 4
    bad = client.get("/api/research-briefs/NTCT", params={"sam_confidence": "nope"})
    assert bad.status_code == 400
    raw, numeric = parse_sam_confidence("medium")
    assert raw == "medium" and numeric == 3


def test_local_intraday_cache_is_used_when_present(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _seed_world(tmp_path, monkeypatch, ohlcv=_four_pillar_ohlcv())
    intra = compact / "intraday"
    intra.mkdir(parents=True)
    (intra / "NTCT.csv").write_text(
        "open,high,low,close,volume\n10,10.2,9.9,10.1,1000\n10.1,10.3,10.0,10.25,1100\n",
        encoding="utf-8",
    )
    brief = build_research_brief("NTCT")
    personality = _pillar(brief, "capital_flows")["sub_items"]["stock_personality"]
    assert personality["intraday_source"] == "daily_fallback"
    assert personality["intraday_todo"] == "TODO: wire read-only intraday/minute bar history when available"

    rows = ["open,high,low,close,volume"]
    price = 10.0
    for _ in range(24):
        rows.append(f"{price},{price + 0.2},{price - 0.05},{price + 0.15},1000")
        price += 0.05
    (intra / "NTCT.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    cached = build_research_brief("NTCT")
    cached_personality = _pillar(cached, "capital_flows")["sub_items"]["stock_personality"]
    assert cached_personality["intraday_source"] == "local_minute_cache"
    assert "intraday_todo" not in cached_personality


def _dated_ohlcv(rows: list[dict[str, float]]) -> list[dict[str, Any]]:
    stamps = _sessions(AS_OF, len(rows))
    return [{"date": stamp.isoformat(), **row} for stamp, row in zip(stamps, rows, strict=True)]


def test_key_level_hold_fails_when_close_returns_under_level() -> None:
    rows = _four_pillar_ohlcv()
    breakout_idx = next(i for i, row in enumerate(rows) if row["volume"] == 2_600_000.0)
    rows[breakout_idx + 2]["close"] = 78.5
    rows[breakout_idx + 2]["low"] = 78.2
    rows[breakout_idx + 2]["high"] = 79.0
    measured = measure_key_levels_eaten(_dated_ohlcv(rows))
    assert measured["evidence"]["absorbed_levels"] == []
    failed = measured["evidence"]["failed_levels"]
    assert failed
    assert failed[0]["ease_label"] == "failed"
    assert measured["score"] == 2


def test_key_level_hold_fails_closed_when_hold_close_missing() -> None:
    bars = _dated_ohlcv(_four_pillar_ohlcv())
    baseline = measure_key_levels_eaten(bars)
    assert baseline["evidence"]["absorbed_levels"]
    breakout_date = baseline["evidence"]["absorbed_levels"][0]["breakout_date"]
    breakout_idx = next(i for i, row in enumerate(bars) if row["date"] == breakout_date)
    bars[breakout_idx + 2]["close"] = None
    measured = measure_key_levels_eaten(bars)
    assert measured["evidence"]["absorbed_levels"] == []
    failed = measured["evidence"]["failed_levels"]
    assert failed
    assert failed[0]["reason"] == "hold_window_incomplete"


def test_key_level_breakout_uses_asof_volume_not_later_spike() -> None:
    bars = _dated_ohlcv(_four_pillar_ohlcv())
    baseline = measure_key_levels_eaten(bars)
    absorbed = baseline["evidence"]["absorbed_levels"]
    assert absorbed
    original_date = absorbed[0]["breakout_date"]
    breakout_idx = next(i for i, row in enumerate(bars) if row["date"] == original_date)
    for row in bars[breakout_idx + 6 :]:
        row["volume"] = 20_000_000.0
    measured = measure_key_levels_eaten(bars)
    later = measured["evidence"]["absorbed_levels"]
    assert later
    assert later[0]["breakout_date"] == original_date
    assert later[0]["ease_label"] == "eaten with ease"


def test_pillar4_unmeasured_without_quarterly_history(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)
    monkeypatch.setenv("SECDATA_CACHE_DIR", str(tmp_path / "empty_secdata"))
    engine = create_engine(os.environ["RESEARCH_BRIEFS_DATABASE_URL"], future=True)
    try:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM fi_events"))
    finally:
        engine.dispose()
    brief = build_research_brief("NTCT")
    inflection = _pillar(brief, "business_about_to_inflect")
    assert inflection["label"] == "Business about to inflect"
    assert inflection["score"] is None
    assert inflection["status"] == "unmeasured"
    catalyst = _pillar(brief, "catalyst_significance")
    assert catalyst["score"] is None
    assert catalyst["status"] == "unmeasured"
    assert catalyst["pillar3_eligible"] is False
    assert catalyst["passed"] is False


def test_pillar3_passes_only_on_tier_1_or_2() -> None:
    tier2 = build_pillar_catalyst(
        {
            "events": [
                {
                    "change_type": "earnings",
                    "summary": "Earnings beat and guidance raised after quarterly results.",
                    "direction": "bullish",
                    "severity": 4,
                    "source": "8-K",
                    "tags": ["earnings", "guidance"],
                }
            ]
        }
    )
    assert tier2["catalyst_tier"] == 2
    assert tier2["pillar3_eligible"] is True
    assert tier2["counts_as_catalyst"] is True
    assert tier2["dip_buy_banned"] is False
    assert tier2["score"] >= 4
    assert tier2["passed"] is True
    assert "Tier 2" in str(tier2["rule_note"])

    tier1 = build_pillar_catalyst(
        {
            "events": [
                {
                    "change_type": "fda",
                    "summary": "FDA decision on the NDA with a direct revenue impact.",
                    "direction": "bullish",
                    "severity": 5,
                    "source": "8-K",
                    "tags": ["revenue"],
                }
            ]
        }
    )
    assert tier1["catalyst_tier"] == 1
    assert tier1["pillar3_eligible"] is True
    assert tier1["passed"] is True


def test_pillar3_tier3_cannot_pass_and_tier4_never_counts() -> None:
    tier3 = build_pillar_catalyst(
        {
            "events": [
                {
                    "change_type": "investor_day",
                    "summary": "Investor day next month.",
                    "direction": "bullish",
                    "severity": 5,
                    "source": "news",
                }
            ]
        }
    )
    assert tier3["catalyst_tier"] == 3
    assert tier3["pillar3_eligible"] is False
    assert tier3["counts_as_catalyst"] is True
    assert tier3["score"] == 0
    assert tier3["passed"] is False

    tier4 = build_pillar_catalyst(
        {
            "events": [
                {
                    "change_type": "upgrade",
                    "summary": "Analyst rating change: upgrade.",
                    "direction": "bullish",
                    "severity": 5,
                    "source": "news",
                }
            ]
        }
    )
    assert tier4["catalyst_tier"] == 4
    assert tier4["counts_as_catalyst"] is False
    assert tier4["dip_buy_banned"] is True
    assert tier4["pillar3_eligible"] is False
    assert tier4["score"] == 0
    assert tier4["passed"] is False
    assert "dip buy" in str(tier4["catalyst_tier_label"]).lower() or tier4["dip_buy_banned"] is True


def test_pillar4_scores_inflection_from_quarterly_history(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch, quarterly_history=True, catalyst=True)
    brief = build_research_brief("NTCT")
    inflection = _pillar(brief, "business_about_to_inflect")
    assert inflection["label"] == "Business about to inflect"
    assert inflection["status"] == "measured"
    assert isinstance(inflection["score"], int)
    assert inflection["score"] >= 4
    assert inflection["evidence"]["quarter_count"] >= 3
    signals = inflection["sub_items"]
    assert signals["revenue_growth_accelerating_qoq"]["score"] >= 4
    assert signals["margin_inflecting_up"]["score"] >= 4
    assert signals["losses_narrowing_to_profitability"]["score"] >= 4
    plan = brief["stop_and_sizing_plan"]
    assert plan["hard_stop_pct"] == -12.0
    assert plan["size_scale_vs_normal"] == 1.0
    assert "Display & planning only" in plan["label"]
    assert brief["execution_enabled"] is False
    assert brief["places_order"] is False


def test_direct_inflection_builder_fail_soft_without_history() -> None:
    pillar = build_pillar_inflection({"source": None}, {"events": []})
    assert pillar["id"] == "business_about_to_inflect"
    assert pillar["score"] is None
    assert pillar["status"] == "unmeasured"


def test_shrinking_revenue_exempted_when_tier1_catalyst_pending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_world(tmp_path, monkeypatch, revenue_yoy_pct=-4.5, tier1_catalyst=True)
    brief = build_research_brief("NTCT")
    rule = next(row for row in brief["instant_pass_rules"] if row["id"] == "shrinking_revenue")
    assert rule["exempted"] is True
    assert rule["triggered"] is False
    assert rule["detail"] == "Exempted: Tier 1 catalyst pending"
    assert "shrinking_revenue" not in brief["instant_pass_reasons"]
    assert brief["verdict"] != "INSTANT_PASS"
    assert brief["catalyst_tier"] == 1
    plan = brief["stop_and_sizing_plan"]
    assert plan["hard_stop_pct"] == -25.0
    assert plan["size_scale_vs_normal"] == 0.48
    assert plan["starter_fraction_adjusted"] == pytest.approx(0.24)


def _usd_ytd(val: float, start: str, end: str, form: str = "10-Q") -> dict[str, Any]:
    return {"val": val, "start": start, "end": end, "form": form, "filed": end, "fy": 2026, "fp": "Q3"}


def test_extract_reconstructs_quarters_from_ytd_companyfacts() -> None:
    facts = {
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            _usd_ytd(80, "2026-01-01", "2026-03-31"),
                            _usd_ytd(170, "2026-01-01", "2026-06-30"),
                            _usd_ytd(282, "2026-01-01", "2026-09-30"),
                            _usd_ytd(400, "2026-01-01", "2026-12-31", "10-K"),
                        ]
                    }
                },
                "GrossProfit": {
                    "units": {
                        "USD": [
                            _usd_ytd(28, "2026-01-01", "2026-03-31"),
                            _usd_ytd(62, "2026-01-01", "2026-06-30"),
                            _usd_ytd(110, "2026-01-01", "2026-09-30"),
                            _usd_ytd(160, "2026-01-01", "2026-12-31", "10-K"),
                        ]
                    }
                },
                "OperatingIncomeLoss": {
                    "units": {
                        "USD": [
                            _usd_ytd(6, "2026-01-01", "2026-03-31"),
                            _usd_ytd(16, "2026-01-01", "2026-06-30"),
                            _usd_ytd(34, "2026-01-01", "2026-09-30"),
                            _usd_ytd(54, "2026-01-01", "2026-12-31", "10-K"),
                        ]
                    }
                },
                "NetIncomeLoss": {
                    "units": {
                        "USD": [
                            _usd_ytd(-5, "2026-01-01", "2026-03-31"),
                            _usd_ytd(-7, "2026-01-01", "2026-06-30"),
                            _usd_ytd(-5, "2026-01-01", "2026-09-30"),
                            _usd_ytd(-1, "2026-01-01", "2026-12-31", "10-K"),
                        ]
                    }
                },
            }
        }
    }
    history = extract_quarterly_operating_history(facts)
    assert history["available"] is True
    revenues = [row["revenue"] for row in history["quarters"]]
    assert revenues == [80.0, 90.0, 112.0, 118.0]


def test_extract_fail_soft_with_two_revenue_quarters() -> None:
    facts = {
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            _usd_duration(80, "2026-01-01", "2026-03-31"),
                            _usd_duration(90, "2026-04-01", "2026-06-30"),
                        ]
                    }
                }
            }
        }
    }
    history = extract_quarterly_operating_history(facts)
    assert history["available"] is False
    assert history["reason"] == "insufficient_quarterly_revenue_history"
    pillar = build_pillar_inflection({"quarterly_history": history}, {"events": []})
    assert pillar["score"] is None
    assert pillar["status"] == "unmeasured"


def test_pillar4_sorts_unsorted_quarters_before_qoq_math() -> None:
    pillar = build_pillar_inflection(
        {
            "quarterly_history": {
                "available": True,
                "source": "injected",
                "quarters": [
                    {
                        "period_end": "2026-09-30",
                        "revenue": 112.0,
                        "gross_margin_pct": 42.8,
                        "operating_margin_pct": 16.1,
                        "net_income": 2.0,
                    },
                    {
                        "period_end": "2026-03-31",
                        "revenue": 80.0,
                        "gross_margin_pct": 35.0,
                        "operating_margin_pct": 7.5,
                        "net_income": -5.0,
                    },
                    {
                        "period_end": "2026-06-30",
                        "revenue": 90.0,
                        "gross_margin_pct": 37.8,
                        "operating_margin_pct": 11.1,
                        "net_income": -2.0,
                    },
                ],
            }
        },
        {"events": []},
    )
    assert pillar["status"] == "measured"
    assert pillar["evidence"]["latest_period_end"] == "2026-09-30"
    assert pillar["evidence"]["latest_qoq_pct"] == pytest.approx(24.4444, abs=0.01)
    assert pillar["evidence"]["prior_qoq_pct"] == pytest.approx(12.5, abs=0.01)


def test_pillar4_unmeasured_when_latest_revenue_missing() -> None:
    pillar = build_pillar_inflection(
        {
            "quarterly_history": {
                "available": True,
                "quarters": [
                    {"period_end": "2026-03-31", "revenue": 80.0, "gross_margin_pct": 35.0, "net_income": -5.0},
                    {"period_end": "2026-06-30", "revenue": 90.0, "gross_margin_pct": 38.0, "net_income": -2.0},
                    {"period_end": "2026-09-30", "revenue": None, "gross_margin_pct": 43.0, "net_income": 2.0},
                ],
            }
        },
        {"events": []},
    )
    assert pillar["score"] is None
    assert pillar["status"] == "unmeasured"
    assert pillar["evidence"]["reason"] == "insufficient_quarterly_revenue_history"


@pytest.mark.parametrize("tier", [2, 3, 4, None, "2"])
def test_shrinking_revenue_exemption_only_for_tier1(tier: int | str | None) -> None:
    rules = evaluate_instant_pass(
        fundamentals={"revenue_yoy_pct": -4.5, "shares_yoy_pct": 1.0},
        sector={"status": "measured", "lagging_spy": False},
        technical={"pct_above_sma50": 2.0, "close": 10.0, "sma50": 9.8},
        filing={"events": []},
        catalyst_tier=tier,
    )
    rule = next(row for row in rules if row["id"] == "shrinking_revenue")
    assert rule["triggered"] is True
    assert rule["exempted"] is False
    assert rule["status"] == "instant_pass"


def test_string_tier1_still_exempts_shrinking_revenue() -> None:
    rules = evaluate_instant_pass(
        fundamentals={"revenue_yoy_pct": -4.5, "shares_yoy_pct": 1.0},
        sector={"status": "measured", "lagging_spy": False},
        technical={"pct_above_sma50": 2.0, "close": 10.0, "sma50": 9.8},
        filing={"events": []},
        catalyst_tier="1",
    )
    rule = next(row for row in rules if row["id"] == "shrinking_revenue")
    assert rule["exempted"] is True
    assert rule["triggered"] is False


def test_tier1_does_not_exempt_dilution_sector_or_extension() -> None:
    rules = evaluate_instant_pass(
        fundamentals={"revenue_yoy_pct": -4.5, "shares_yoy_pct": 8.0},
        sector={"status": "measured", "lagging_spy": True},
        technical={"pct_above_sma50": 16.0, "close": 11.6, "sma50": 10.0},
        filing={"events": []},
        catalyst_tier=1,
    )
    by_id = {row["id"]: row for row in rules}
    assert by_id["shrinking_revenue"]["exempted"] is True
    assert by_id["heavy_dilution"]["triggered"] is True
    assert by_id["weak_sector"]["triggered"] is True
    assert by_id["extended_above_50d"]["triggered"] is True


def test_tier2_shrinking_revenue_still_instant_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch, revenue_yoy_pct=-4.5, catalyst=True)
    brief = build_research_brief("NTCT")
    rule = next(row for row in brief["instant_pass_rules"] if row["id"] == "shrinking_revenue")
    assert brief["catalyst_tier"] == 2
    assert rule["exempted"] is False
    assert rule["triggered"] is True
    assert brief["verdict"] == "INSTANT_PASS"
    assert brief["stop_and_sizing_plan"]["hard_stop_pct"] == -12.0
    assert brief["stop_and_sizing_plan"]["size_scale_vs_normal"] == 1.0


def test_unclassified_shrinking_revenue_still_instant_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch, revenue_yoy_pct=-4.5)
    engine = create_engine(os.environ["RESEARCH_BRIEFS_DATABASE_URL"], future=True)
    try:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM fi_events"))
    finally:
        engine.dispose()
    brief = build_research_brief("NTCT")
    rule = next(row for row in brief["instant_pass_rules"] if row["id"] == "shrinking_revenue")
    assert brief["catalyst_tier"] is None
    assert rule["triggered"] is True
    assert brief["verdict"] == "INSTANT_PASS"
    assert brief["stop_and_sizing_plan"]["hard_stop_pct"] == -12.0


def test_tier1_heavy_dilution_still_instant_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(
        tmp_path,
        monkeypatch,
        revenue_yoy_pct=-4.5,
        shares_yoy_pct=8.0,
        tier1_catalyst=True,
    )
    brief = build_research_brief("NTCT")
    shrink = next(row for row in brief["instant_pass_rules"] if row["id"] == "shrinking_revenue")
    dilution = next(row for row in brief["instant_pass_rules"] if row["id"] == "heavy_dilution")
    assert brief["catalyst_tier"] == 1
    assert shrink["exempted"] is True
    assert dilution["triggered"] is True
    assert brief["verdict"] == "INSTANT_PASS"
    assert "heavy_dilution" in brief["instant_pass_reasons"]


def test_tier1_weak_sector_still_instant_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    n = 260
    _seed_world(
        tmp_path,
        monkeypatch,
        revenue_yoy_pct=-4.5,
        spy=_uptrend(n, 100.0, 0.20),
        sector=_uptrend(n, 50.0, 0.01),
        tier1_catalyst=True,
    )
    brief = build_research_brief("NTCT")
    rule = next(row for row in brief["instant_pass_rules"] if row["id"] == "weak_sector")
    assert brief["catalyst_tier"] == 1
    assert rule["triggered"] is True
    assert brief["verdict"] == "INSTANT_PASS"


def test_tier1_extended_above_50d_still_instant_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    prefix = _flat(210, 100.0)
    _seed_world(
        tmp_path,
        monkeypatch,
        revenue_yoy_pct=-4.5,
        closes=prefix + _closes_for_extension(15.1),
        tier1_catalyst=True,
    )
    brief = build_research_brief("NTCT")
    rule = next(row for row in brief["instant_pass_rules"] if row["id"] == "extended_above_50d")
    assert brief["catalyst_tier"] == 1
    assert rule["triggered"] is True
    assert brief["verdict"] == "INSTANT_PASS"


def test_pillar4_label_reads_canonical_catalyst_tiers_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = Path(__file__).resolve().parents[1] / "config" / "catalyst_tiers.json"
    custom = tmp_path / "catalyst_tiers.json"
    payload = json.loads(source.read_text(encoding="utf-8"))
    payload["pillar4_inflection"]["name"] = "Inflection watch"
    custom.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(custom))
    clear_catalyst_tiers_cache()
    clear_four_pillars_config_cache()
    assert pillar_4_label() == "Inflection watch"
    world = tmp_path / "brief_world"
    world.mkdir()
    _seed_world(world, monkeypatch, quarterly_history=True, catalyst=True)
    brief = build_research_brief("NTCT")
    assert brief["pillar_4_label"] == "Inflection watch"
    assert brief["pillar_labels"]["pillar_4"] == "Inflection watch"
    inflection = _pillar(brief, "business_about_to_inflect")
    assert inflection["label"] == "Inflection watch"
    assert "Quality growth" not in inflection["label"]
    client = _client()
    api = client.get("/api/research-briefs/NTCT")
    assert api.status_code == 200
    data = api.json()["data"]
    assert data["pillar_4_label"] == "Inflection watch"
    assert data["pillar_labels"]["pillar_4"] == "Inflection watch"
    assert data["pillar_labels"]["business_about_to_inflect"] == "Inflection watch"
    assert "Quality growth" not in json.dumps(data["pillar_labels"])
    clear_catalyst_tiers_cache()
    clear_four_pillars_config_cache()
