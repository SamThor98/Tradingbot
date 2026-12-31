"""Hermetic catalyst journal prefill, append, sanitization, and authenticated routes."""

from __future__ import annotations

import csv
import json
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.catalyst_journal_entry import (
    JournalEntryError,
    append_journal_entry,
    list_recent_entries,
    prefill_journal_entry,
    resolve_safe_journal_path,
    sanitize_csv_text,
)
from core.four_pillars_config import clear_four_pillars_cache, pillar_4_label
from core.research_brief_pillars import build_pillar_quality
from webapp.models import Base, FiCompany, FiEvent, FiFiling, FiFundamentals
from webapp.routes.catalyst_journal_entry import router

AS_OF = date(2026, 12, 30)
SKILL_DIR = Path(__file__).resolve().parents[1]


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


def _seed_world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, ticker: str = "NTCT") -> Path:
    skill = tmp_path / "skill"
    compact = tmp_path / "compact"
    db_path = tmp_path / "briefs.db"
    skill.mkdir()
    closes = [80.0 + i * 0.15 for i in range(260)]
    spy = [100.0 + i * 0.05 for i in range(260)]
    sector = [50.0 + i * 0.08 for i in range(260)]
    _write_bars(compact / "eod" / f"{ticker}.csv", closes)
    _write_bars(compact / "eod_extra" / "SPY.csv", spy)
    _write_bars(compact / "eod_extra" / "XLK.csv", sector)
    cache = {"sector_etf_by_ticker": {ticker: "XLK"}, "unresolved": []}
    (skill / ".sector_map_cache.json").write_text(json.dumps(cache), encoding="utf-8")
    url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(url, future=True)
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    session = factory()
    try:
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
        session.add(
            FiFundamentals(
                ticker=ticker,
                as_of="2026-09-30",
                price=closes[-1],
                shares_diluted=49_500_000,
                shares_yoy_pct=1.0,
                market_cap=1_900_000_000,
                ttm_revenue=370_000_000,
                revenue_yoy_pct=5.0,
                gross_margin_pct=40.0,
                operating_margin_pct=16.0,
                ttm_eps_diluted=2.0,
                ttm_operating_income=60_000_000,
                ttm_net_income=50_000_000,
                net_cash=90_000_000,
                debt_total=20_000_000,
                fcf_yield_pct=3.5,
            )
        )
        session.add(
            FiFundamentals(
                ticker=ticker,
                as_of="2026-12-30",
                price=closes[-1],
                shares_diluted=50_000_000,
                shares_yoy_pct=1.0,
                market_cap=2_000_000_000,
                ttm_revenue=400_000_000,
                revenue_yoy_pct=8.0,
                gross_margin_pct=42.0,
                operating_margin_pct=18.0,
                ttm_eps_diluted=2.5,
                ttm_operating_income=72_000_000,
                ttm_net_income=60_000_000,
                net_cash=100_000_000,
                debt_total=20_000_000,
                fcf_yield_pct=4.0,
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


def _journal_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "catalyst_journal.csv"
    monkeypatch.setenv("CATALYST_JOURNAL_PATH", str(path))
    return path


def _payload(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "ticker": "NTCT",
        "catalyst": "Earnings beat and guidance raise",
        "catalyst_tier": 2,
        "pillars": [
            {"id": "capital_flows", "score": 4, "passed": True, "evidence": "up volume"},
            {"id": "price_action_confirms", "score": 4, "passed": True, "evidence": "holds 50d"},
            {"id": "catalyst_significance", "score": 5, "passed": True, "evidence": "earnings"},
            {"id": "quality_growth_business", "score": 4, "passed": True, "evidence": "growth"},
        ],
        "sam_confidence": "high",
        "entry_price": 50.0,
        "stop_price": 44.0,
        "target_price": 62.0,
        "trim_date": "2027-01-15",
        "notes": "watch the open",
        "row_type": "call",
    }
    body.update(overrides)
    return body


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_prefill_from_brief_and_tier_classification(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)
    _journal_path(tmp_path, monkeypatch)
    prefill = prefill_journal_entry("NTCT")
    assert prefill["ticker"] == "NTCT"
    assert len(prefill["pillars"]) == 4
    assert [row["id"] for row in prefill["pillars"]] == [
        "capital_flows",
        "price_action_confirms",
        "catalyst_significance",
        "quality_growth_business",
    ]
    assert prefill["places_order"] is False
    assert prefill["llm_spend_usd"] == 0.0
    assert prefill["reference_close"] is not None
    assert prefill["suggested_stop"] == round(float(prefill["reference_close"]) * 0.88, 2)
    classified = prefill_journal_entry("NTCT", catalyst_text="FDA PDUFA decision tomorrow")
    assert classified["catalyst_tier"] == 1
    assert classified["pillar3_passes"] is True
    noise = prefill_journal_entry("NTCT", catalyst_text="CEO interview on a podcast")
    assert noise["catalyst_tier"] in {3, 4, None} or noise["catalyst"] == "CEO interview on a podcast"


def test_prefill_rejects_invalid_ticker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)
    with pytest.raises(JournalEntryError, match="invalid_ticker"):
        prefill_journal_entry("ntct")
    with pytest.raises(JournalEntryError, match="invalid_ticker"):
        prefill_journal_entry("not a ticker")


def test_append_creates_csv_and_lists_newest_first(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _journal_path(tmp_path, monkeypatch)
    first = append_journal_entry(_payload(catalyst="first call"))
    second = append_journal_entry(_payload(catalyst="second call", sam_confidence="medium"))
    assert path.is_file()
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2
    assert first["all_four_high_confidence"] is True
    assert first["pillars_passed"] == 4
    assert first["places_order"] is False
    recent = list_recent_entries(limit=20)
    assert [row["catalyst"] for row in recent] == ["second call", "first call"]
    assert recent[0]["entry_id"] == second["entry_id"]
    assert list_recent_entries(path=tmp_path / "missing.csv") == []


def test_validation_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _journal_path(tmp_path, monkeypatch)
    with pytest.raises(JournalEntryError, match="catalyst_required"):
        append_journal_entry(_payload(catalyst="  "))
    with pytest.raises(JournalEntryError, match="catalyst_tier_must_be_1_to_4"):
        append_journal_entry(_payload(catalyst_tier=9))
    with pytest.raises(JournalEntryError, match="sam_confidence_must_be_high_medium_or_low"):
        append_journal_entry(_payload(sam_confidence="sure"))
    with pytest.raises(JournalEntryError, match="invalid_ticker"):
        append_journal_entry(_payload(ticker="bad ticker"))
    with pytest.raises(JournalEntryError, match="trim_date_must_be_yyyy_mm_dd"):
        append_journal_entry(_payload(trim_date="15-01-2027"))


def test_formula_injection_is_sanitized(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _journal_path(tmp_path, monkeypatch)
    saved = append_journal_entry(
        _payload(
            catalyst="=CMD|'/c calc'!A0",
            notes="+SUM(1,1)",
            pillars=[
                {"id": "capital_flows", "score": 4, "passed": True, "evidence": "@hidden"},
                {"id": "price_action_confirms", "score": 4, "passed": True, "evidence": "-2+3"},
                {"id": "catalyst_significance", "score": 5, "passed": True, "evidence": "earnings"},
                {"id": "quality_growth_business", "score": 4, "passed": True, "evidence": "growth"},
            ],
        )
    )
    raw = path.read_text(encoding="utf-8")
    assert "'=CMD" in raw
    assert "'+SUM" in raw
    assert "'@hidden" in raw
    assert "'-2+3" in raw
    assert saved["catalyst"] == "=CMD|'/c calc'!A0"
    listed = list_recent_entries()
    assert listed[0]["catalyst"] == "=CMD|'/c calc'!A0"
    assert sanitize_csv_text("=1+1") == "'=1+1"


def test_forbidden_and_traversal_paths_are_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _journal_path(tmp_path, monkeypatch)
    with pytest.raises(JournalEntryError, match="journal_path_traversal"):
        resolve_safe_journal_path(tmp_path / ".." / "escape.csv")
    with pytest.raises(JournalEntryError, match="journal_path_forbidden"):
        append_journal_entry(_payload(), path=SKILL_DIR / "tests" / "should_not_write.csv")
    with pytest.raises(JournalEntryError, match="journal_path_forbidden"):
        append_journal_entry(_payload(), path=SKILL_DIR / "core" / "should_not_write.csv")
    assert not (SKILL_DIR / "tests" / "should_not_write.csv").exists()
    assert not (SKILL_DIR / "core" / "should_not_write.csv").exists()


def test_theme_watch_row_type_and_partial_pillars(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _journal_path(tmp_path, monkeypatch)
    saved = append_journal_entry(
        _payload(
            row_type="theme_watch",
            sam_confidence="low",
            catalyst_tier=3,
            pillars=[
                {"id": "capital_flows", "score": 3, "passed": False, "evidence": "mixed"},
                {"id": "price_action_confirms", "score": 4, "passed": True, "evidence": "ok"},
                {"id": "catalyst_significance", "score": 2, "passed": False, "evidence": "minor"},
                {"id": "quality_growth_business", "score": 4, "passed": True, "evidence": "ok"},
            ],
        )
    )
    assert saved["row_type"] == "theme_watch"
    assert saved["pillars_passed"] == 2
    assert saved["all_four_high_confidence"] is False
    assert saved["pillar3_passes"] is False


def test_api_prefill_append_list_and_201(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)
    path = _journal_path(tmp_path, monkeypatch)
    client = _client()
    prefill = client.get("/api/catalyst-journal/prefill/NTCT", params={"catalyst": "earnings guidance"})
    assert prefill.status_code == 200
    body = prefill.json()
    assert body["ok"] is True
    assert body["data"]["ticker"] == "NTCT"
    assert body["data"]["places_order"] is False
    assert body["data"]["pillar_4_label"]
    assert body["data"]["pillar_labels"]["pillar_4"] == body["data"]["pillar_4_label"]
    assert "Quality" not in str(body["data"]["pillar_4_label"])
    created = client.post("/api/catalyst-journal/entries", json=_payload())
    assert created.status_code == 201
    saved = created.json()
    assert saved["ok"] is True
    assert saved["data"]["ticker"] == "NTCT"
    assert saved["data"]["places_order"] is False
    assert path.is_file()
    listed = client.get("/api/catalyst-journal/entries", params={"limit": 20})
    assert listed.status_code == 200
    assert listed.json()["data"]["count"] == 1
    assert listed.json()["data"]["pillar_labels"]["pillar_4"]
    assert listed.json()["data"]["pillar_4_label"] == listed.json()["data"]["pillar_labels"]["pillar_4"]
    bad = client.post("/api/catalyst-journal/entries", json=_payload(catalyst=""))
    assert bad.status_code == 400
    lower = client.get("/api/catalyst-journal/prefill/ntct")
    assert lower.status_code in {400, 422}


@pytest.mark.raw_auth
def test_api_auth_required(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_world(tmp_path, monkeypatch)
    _journal_path(tmp_path, monkeypatch)
    monkeypatch.setenv("WEB_API_KEY", "journal-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    client = _client()
    assert client.get("/api/catalyst-journal/prefill/NTCT").status_code in {401, 403, 503}
    assert client.get("/api/catalyst-journal/entries").status_code in {401, 403, 503}
    assert client.post("/api/catalyst-journal/entries", json=_payload()).status_code in {401, 403, 503}
    headers = {"X-API-Key": "journal-operator-key"}
    keyed = client.get("/api/catalyst-journal/prefill/NTCT", headers=headers)
    assert keyed.status_code == 200
    created = client.post("/api/catalyst-journal/entries", json=_payload(), headers=headers)
    assert created.status_code == 201


def _inflection_fundamentals(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "revenue_yoy_pct": 12.0,
        "revenue_yoy_pct_prior": 7.0,
        "gross_margin_pct": 44.0,
        "gross_margin_pct_prior": 40.0,
        "operating_margin_pct": 18.0,
        "operating_margin_pct_prior": 14.0,
        "shares_yoy_pct": 1.0,
        "ttm_eps_diluted": 1.2,
        "ttm_eps_diluted_prior": 0.4,
        "ttm_operating_income": 20_000_000,
        "ttm_operating_income_prior": 8_000_000,
        "source": "test",
    }
    payload.update(overrides)
    return payload


def test_pillar4_label_reads_temp_config_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_four_pillars_cache()
    cfg = tmp_path / "four_pillars.json"
    cfg.write_text(json.dumps({"pillars": {"pillar_4": {"label": "Custom inflection label"}}}), encoding="utf-8")
    monkeypatch.setenv("FOUR_PILLARS_CONFIG_PATH", str(cfg))
    clear_four_pillars_cache()
    assert pillar_4_label() == "Custom inflection label"
    alt = tmp_path / "alt_pillars.json"
    alt.write_text(json.dumps({"pillar_labels": {"pillar_4": "Alt config label"}}), encoding="utf-8")
    monkeypatch.setenv("FOUR_PILLARS_CONFIG_PATH", str(alt))
    clear_four_pillars_cache()
    assert pillar_4_label() == "Alt config label"
    listed = tmp_path / "list_pillars.json"
    listed.write_text(json.dumps({"pillars": [{"id": "pillar_4", "number": 4, "label": "List config label"}]}), encoding="utf-8")
    monkeypatch.setenv("FOUR_PILLARS_CONFIG_PATH", str(listed))
    clear_four_pillars_cache()
    assert pillar_4_label() == "List config label"


def test_prefill_uses_config_driven_pillar4_label_and_inflection_score(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_world(tmp_path, monkeypatch)
    _journal_path(tmp_path, monkeypatch)
    cfg = tmp_path / "override_pillars.json"
    cfg.write_text(json.dumps({"pillar_4": {"label": "Inflection override"}}), encoding="utf-8")
    monkeypatch.setenv("FOUR_PILLARS_CONFIG_PATH", str(cfg))
    clear_four_pillars_cache()
    prefill = prefill_journal_entry("NTCT", catalyst_text="Earnings and revenue guidance raised")
    assert prefill["pillar_4_label"] == "Inflection override"
    assert prefill["pillar_labels"]["pillar_4"] == "Inflection override"
    pillar4 = next(row for row in prefill["pillars"] if row["id"] == "quality_growth_business")
    assert pillar4["label"] == "Inflection override"
    assert pillar4["score"] is not None
    assert "Inflection checks" in str(pillar4["evidence"])
    assert prefill["pillar4_inflection"]["checks"]["accelerating_revenue_growth"] is True
    assert prefill["pillar4_inflection"]["checks"]["margins_inflecting_up"] is True
    assert "Quality growth" not in json.dumps(prefill)


def test_pillar4_inflection_scoring_heavy_dilution_and_shrinking_revenue() -> None:
    filing: dict[str, Any] = {"events": [], "filings": []}
    scored = build_pillar_quality(_inflection_fundamentals(), filing, pending_catalyst_tier=2)
    assert scored["score"] is not None and scored["score"] >= 4
    assert scored["passed"] is True
    assert scored["evidence"]["checks"]["accelerating_revenue_growth"] is True
    diluted = build_pillar_quality(
        _inflection_fundamentals(shares_yoy_pct=8.5),
        filing,
        pending_catalyst_tier=1,
    )
    assert diluted["score"] == 1
    assert diluted["passed"] is False
    assert diluted["evidence"]["fail_reason"] == "heavy_dilution"
    shrinking = build_pillar_quality(
        _inflection_fundamentals(revenue_yoy_pct=-2.0, revenue_yoy_pct_prior=-6.0),
        filing,
        pending_catalyst_tier=2,
    )
    assert shrinking["score"] == 1
    assert shrinking["evidence"]["fail_reason"] == "shrinking_revenue"
    allowed = build_pillar_quality(
        _inflection_fundamentals(revenue_yoy_pct=-2.0, revenue_yoy_pct_prior=-6.0),
        filing,
        pending_catalyst_tier=1,
    )
    assert allowed["evidence"]["fail_reason"] is None
    assert allowed["evidence"]["tier1_shrinking_revenue_exception"] is True
    assert allowed["score"] is not None and allowed["score"] > 1
