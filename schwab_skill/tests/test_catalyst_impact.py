"""Hermetic catalyst impact estimator: extraction, TTM math, Pillar 4, API."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.catalyst_impact import (
    PILLAR4_LABEL_FALLBACK,
    build_catalyst_impact_report,
    estimate_event_impact,
    extract_filing_figures,
    load_pillar4_label,
    load_ttm_revenue,
    materiality_band,
    ttm_from_companyfacts,
)
from core.catalyst_tiers import clear_catalyst_tiers_cache
from webapp.routes.catalyst_impact import router

SKILL_DIR = Path(__file__).resolve().parents[1]
TIERS_CONFIG = SKILL_DIR / "config" / "catalyst_tiers.json"


def _facts(*, revenue: float, end: str = "2026-09-30", form: str = "10-Q", accn: str = "0000000001-26-000001") -> dict[str, Any]:
    return {
        "cik": "1234",
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            {
                                "start": "2025-10-01",
                                "end": end,
                                "val": revenue,
                                "accn": accn,
                                "fy": 2026,
                                "fp": "FY",
                                "form": form,
                                "filed": "2026-11-15",
                            }
                        ]
                    }
                }
            }
        },
    }


def _ttm(revenue: float = 100_000_000.0) -> dict[str, Any]:
    parsed = ttm_from_companyfacts(_facts(revenue=revenue), ticker="PLAB")
    assert parsed is not None
    return parsed


def _event(**overrides: Any) -> dict[str, Any]:
    row = {
        "ticker": "PLAB",
        "event_date": "2027-01-15",
        "tier": 2,
        "event_type": "major_contract",
        "title": "Major contract award",
        "text": "The company won a contract valued at $12 million.",
        "source": "sec_edgar",
        "source_url": "https://www.sec.gov/Archives/edgar/data/810136/000081013626000099/plab-8k.htm",
        "form_type": "8-K",
        "accession_number": "0000810136-26-000099",
        "filing_date": "2026-12-20",
        "as_of": "2026-12-31T16:00:00Z",
    }
    row.update(overrides)
    return row


def test_contract_extraction_annualizes_multi_year_deal() -> None:
    figures = extract_filing_figures(
        "Awarded a $120 million contract over 3 years with a leading customer.",
        citation_base={
            "source_type": "sec_filing",
            "form_type": "8-K",
            "filing_date": "2026-12-20",
            "accession_number": "0000810136-26-000099",
            "url": "https://www.sec.gov/Archives/edgar/data/810136/000081013626000099/plab-8k.htm",
            "as_of": "2026-12-31T16:00:00Z",
        },
    )
    assert figures["contract_usd"] == 120_000_000
    assert figures["contract_term_years"] == 3
    assert figures["contract_annualized_usd"] == 40_000_000
    assert "annualized" in figures["annualization_note"]
    citation = figures["citations"][0]
    assert citation["accession_number"] == "0000810136-26-000099"
    assert citation["form_type"] == "8-K"
    assert citation["url"].startswith("https://www.sec.gov/")
    assert "120" in citation["excerpt"]


def test_phase3_tam_extraction() -> None:
    figures = extract_filing_figures(
        "Management believes the addressable market for the Phase 3 asset is $2.4 billion in peak sales."
    )
    assert figures["tam_usd"] == 2_400_000_000


def test_guidance_range_extraction() -> None:
    figures = extract_filing_figures("Full-year revenue guidance of $80 million to $90 million.")
    assert figures["guidance_low_usd"] == 80_000_000
    assert figures["guidance_high_usd"] == 90_000_000
    assert figures["guidance_mid_usd"] == 85_000_000


def test_pct_of_ttm_and_materiality_bands() -> None:
    assert materiality_band(25.0, impact_basis="contract_vs_ttm", tier=2) == "transformative"
    assert materiality_band(10.0, impact_basis="contract_vs_ttm", tier=2) == "material"
    assert materiality_band(3.0, impact_basis="contract_vs_ttm", tier=2) == "moderate"
    assert materiality_band(2.9, impact_basis="contract_vs_ttm", tier=2) == "minor"
    assert materiality_band(None, impact_basis="unmeasured", tier=1) == "unmeasured"
    assert (
        materiality_band(
            150.0,
            impact_basis="phase3_tam_vs_ttm",
            tier=1,
            tam_usd=200_000_000,
            ttm_usd=100_000_000,
        )
        == "transformative"
    )
    impact = estimate_event_impact(
        _event(text="The company won a contract valued at $12 million."),
        ttm=_ttm(100_000_000),
        filing_text="The company won a contract valued at $12 million.",
    )
    assert impact["impact_basis"] == "contract_vs_ttm"
    assert impact["estimated_annual_revenue_impact_usd"] == 12_000_000
    assert impact["pct_of_ttm_revenue"] == 12.0
    assert impact["materiality_band"] == "material"
    assert impact["pillar4_trajectory_inflection"] is True


def test_unmeasured_fallback_never_fabricates() -> None:
    impact = estimate_event_impact(
        _event(text="The company announced a customer win with no dollar amount.", title="Customer win"),
        ttm=_ttm(100_000_000),
        filing_text="The company announced a customer win with no dollar amount.",
    )
    assert impact["impact_basis"] == "unmeasured"
    assert impact["estimated_annual_revenue_impact_usd"] is None
    assert impact["estimated_tam_usd"] is None
    assert impact["pct_of_ttm_revenue"] is None
    assert impact["materiality_band"] == "unmeasured"
    assert impact["confidence"] == "unmeasured"
    missing_ttm = load_ttm_revenue("ZZZZ", revenue_loader=lambda _ticker: None)
    assert missing_ttm["ttm_revenue_usd"] is None
    assert "not available" in missing_ttm["unmeasured_reason"]


def test_guidance_delta_vs_ttm() -> None:
    impact = estimate_event_impact(
        _event(
            tier=2,
            event_type="guidance",
            title="Raises guidance",
            text="Full-year revenue guidance of $130 million to $140 million.",
        ),
        ttm=_ttm(100_000_000),
        filing_text="Full-year revenue guidance of $130 million to $140 million.",
    )
    assert impact["impact_basis"] == "guidance_vs_ttm"
    assert impact["estimated_annual_revenue_impact_usd"] == 35_000_000
    assert impact["pct_of_ttm_revenue"] == 35.0
    assert impact["materiality_band"] == "transformative"


def test_phase3_tam_vs_ttm_is_transformative_for_tier1() -> None:
    impact = estimate_event_impact(
        _event(
            ticker="KLIC",
            tier=1,
            event_type="phase_3",
            title="Phase 3 readout",
            text="Peak sales for the Phase 3 asset are estimated at $250 million. Addressable market $250 million.",
        ),
        ttm=_ttm(100_000_000),
        filing_text="Peak sales for the Phase 3 asset are estimated at $250 million. Addressable market $250 million.",
    )
    assert impact["impact_basis"] == "phase3_tam_vs_ttm"
    assert impact["estimated_tam_usd"] == 250_000_000
    assert impact["materiality_band"] == "transformative"
    assert impact["pillar4_trajectory_inflection"] is True
    assert impact["allows_shrinking_revenue_exception"] is True


def _write_tiers_config(path: Path, *, name: str) -> Path:
    payload = json.loads(TIERS_CONFIG.read_text(encoding="utf-8"))
    payload["pillar4_inflection"]["name"] = name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_pillar4_label_override_and_tier1_shrinking_exception(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    custom = _write_tiers_config(tmp_path / "catalyst_tiers.json", name="Inflection watch")
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(custom))
    from config import clear_env_cache

    clear_env_cache()
    clear_catalyst_tiers_cache()
    assert load_pillar4_label(config_path=custom) == "Inflection watch"
    t1 = estimate_event_impact(_event(tier=1, event_type="phase_3", title="PDUFA date"), ttm=_ttm(), pillar4_label="Inflection watch")
    t2 = estimate_event_impact(_event(tier=2), ttm=_ttm(), pillar4_label="Inflection watch")
    assert t1["pillar_4_label"] == "Inflection watch"
    assert t1["allows_shrinking_revenue_exception"] is True
    assert t2["allows_shrinking_revenue_exception"] is False
    monkeypatch.delenv("CATALYST_TIERS_CONFIG_PATH", raising=False)
    clear_env_cache()
    clear_catalyst_tiers_cache()
    assert load_pillar4_label(skill_dir=tmp_path) == PILLAR4_LABEL_FALLBACK


def test_citation_provenance_on_measured_impact() -> None:
    impact = estimate_event_impact(
        _event(),
        ttm=_ttm(100_000_000),
        filing_text="The company won a contract valued at $12 million.",
        filing_meta={
            "source_type": "sec_filing",
            "form_type": "8-K",
            "filing_date": "2026-12-20",
            "accession_number": "0000810136-26-000099",
            "url": "https://www.sec.gov/Archives/edgar/data/810136/000081013626000099/plab-8k.htm",
        },
    )
    sources = {(row["source_type"], row.get("accession_number")) for row in impact["citations"]}
    assert ("sec_filing", "0000810136-26-000099") in sources
    assert any(row["source_type"] == "companyfacts" for row in impact["citations"])
    assert impact["ttm_source"]["accession_number"] == "0000000001-26-000001"
    assert impact["confidence"] == "high"


def test_build_report_filters_and_counts() -> None:
    snapshot = {
        "as_of": "2026-12-31T16:00:00Z",
        "cache_hit": True,
        "events": [
            _event(),
            _event(
                ticker="KLIC",
                tier=1,
                event_type="phase_3",
                title="Phase 3 readout",
                text="No numeric TAM is disclosed.",
            ),
        ],
    }

    def revenue(ticker: str) -> dict[str, Any]:
        return _ttm(100_000_000) | {"ticker": ticker}

    def filing(event: dict[str, Any]) -> dict[str, Any]:
        return {"text": event.get("text") or "", "form_type": "8-K", "accession_number": event.get("accession_number")}

    report = build_catalyst_impact_report(
        snapshot,
        revenue_loader=revenue,
        filing_loader=filing,
        persist=False,
    )
    assert report["summary"]["total"] == 2
    assert report["summary"]["measured"] == 1
    assert report["summary"]["unmeasured"] == 1
    measured = build_catalyst_impact_report(
        snapshot,
        revenue_loader=revenue,
        filing_loader=filing,
        only_measured=True,
    )
    assert [row["ticker"] for row in measured["items"]] == ["PLAB"]
    klic = build_catalyst_impact_report(
        snapshot,
        revenue_loader=revenue,
        filing_loader=filing,
        ticker="KLIC",
        tier=1,
    )
    assert [row["ticker"] for row in klic["items"]] == ["KLIC"]
    assert klic["items"][0]["materiality_band"] == "unmeasured"


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_api_filters(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "calendar.json"
    cache.write_text(
        json.dumps(
            {
                "as_of": "2026-12-31T16:00:00Z",
                "events": [
                    _event(),
                    _event(ticker="KLIC", tier=1, event_type="phase_3", title="Phase 3 readout", text="No TAM figure."),
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("CATALYST_CALENDAR_CACHE_PATH", str(cache))
    monkeypatch.setenv("CATALYST_IMPACT_CACHE_PATH", str(tmp_path / "impact.json"))
    from config import clear_env_cache

    clear_env_cache()

    def fake_report(snapshot: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        def revenue(_ticker: str) -> dict[str, Any]:
            return _ttm(100_000_000)

        def filing(event: dict[str, Any]) -> dict[str, Any]:
            return {"text": event.get("text") or event.get("title") or ""}

        return build_catalyst_impact_report(
            snapshot,
            revenue_loader=revenue,
            filing_loader=filing,
            persist=False,
            ticker=kwargs.get("ticker"),
            tier=kwargs.get("tier"),
            materiality=kwargs.get("materiality"),
            only_measured=bool(kwargs.get("only_measured")),
        )

    monkeypatch.setattr("webapp.routes.catalyst_impact.build_catalyst_impact_report", fake_report)
    client = _client()
    got = client.get("/api/catalyst-impact", params={"ticker": "PLAB", "tier": 2, "only_measured": True})
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    data = body["data"]
    assert data["pillar_4_label"]
    assert data["read_only"] is True
    assert data["spend_usd"] == 0
    assert all(item["ticker"] == "PLAB" and item["tier"] == 2 for item in data["items"])
    assert "caveats" in data and "as_of" in data and "summary" in data


def test_canonical_config_label_flows_to_api_and_ui_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    custom = _write_tiers_config(tmp_path / "catalyst_tiers.json", name="Canonical inflection label")
    cache = tmp_path / "calendar.json"
    cache.write_text(
        json.dumps({"as_of": "2026-12-31T16:00:00Z", "events": [_event()]}),
        encoding="utf-8",
    )
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(custom))
    monkeypatch.setenv("CATALYST_CALENDAR_CACHE_PATH", str(cache))
    monkeypatch.setenv("CATALYST_IMPACT_CACHE_PATH", str(tmp_path / "impact.json"))
    from config import clear_env_cache

    clear_env_cache()
    clear_catalyst_tiers_cache()

    def fake_report(snapshot: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        def revenue(_ticker: str) -> dict[str, Any]:
            return _ttm(100_000_000)

        def filing(event: dict[str, Any]) -> dict[str, Any]:
            return {"text": event.get("text") or event.get("title") or ""}

        return build_catalyst_impact_report(
            snapshot,
            revenue_loader=revenue,
            filing_loader=filing,
            persist=False,
            ticker=kwargs.get("ticker"),
            tier=kwargs.get("tier"),
            materiality=kwargs.get("materiality"),
            only_measured=bool(kwargs.get("only_measured")),
        )

    monkeypatch.setattr("webapp.routes.catalyst_impact.build_catalyst_impact_report", fake_report)
    client = _client()
    got = client.get("/api/catalyst-impact")
    assert got.status_code == 200
    data = got.json()["data"]
    assert data["pillar_4_label"] == "Canonical inflection label"
    assert data["items"]
    assert data["items"][0]["pillar_4_label"] == "Canonical inflection label"
    ui_src = (SKILL_DIR / "webapp" / "static" / "modules" / "catalystImpact.js").read_text(encoding="utf-8")
    assert "data.pillar_4_label" in ui_src
    main_src = (SKILL_DIR / "webapp" / "main.py").read_text(encoding="utf-8")
    assert "from .routes.catalyst_impact import router as catalyst_impact_router" in main_src
    assert "app.include_router(catalyst_impact_router)" in main_src
    assert "app.include_router(catalyst_calendar_router)" in main_src
    assert "app.include_router(capital_flow_scanner_router)" in main_src
    assert "app.include_router(ready_bench_router)" in main_src
    assert "<<<<<<<" not in main_src


@pytest.mark.raw_auth
def test_api_requires_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "calendar.json"
    cache.write_text(json.dumps({"events": [], "as_of": "2026-12-31T00:00:00Z"}), encoding="utf-8")
    monkeypatch.setenv("CATALYST_CALENDAR_CACHE_PATH", str(cache))
    monkeypatch.setenv("CATALYST_IMPACT_CACHE_PATH", str(tmp_path / "impact.json"))
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    from config import clear_env_cache

    clear_env_cache()
    client = _client()
    denied = client.get("/api/catalyst-impact")
    assert denied.status_code in {401, 503}
    allowed = client.get("/api/catalyst-impact", headers={"X-API-Key": "pytest-operator-key"})
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True
