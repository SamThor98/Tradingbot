"""Catalyst tier classifier, Pillar 3 gate, config override, and Filing Intel enrichment."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.catalyst_tiers import (
    classify_catalyst_tier,
    clear_catalyst_tiers_cache,
    enforce_pillar3_tier_gate,
    enrich_filing_intel_event,
    load_catalyst_tiers_config,
    pillar4_inflection_config,
    stop_and_size_for_tier,
)
from core.filing_intel.store import make_session
from webapp.models import FiCompany, FiEvent, FiFiling


@pytest.fixture(autouse=True)
def _reset_tier_cache() -> Iterator[None]:
    clear_catalyst_tiers_cache()
    yield
    clear_catalyst_tiers_cache()


def test_default_config_loads_four_sam_tiers() -> None:
    config = load_catalyst_tiers_config()
    tiers = {int(row["tier"]): row for row in config["tiers"]}
    assert set(tiers) == {1, 2, 3, 4}
    assert tiers[1]["name"] == "Binary / Transformational"
    assert tiers[1]["pillar3_eligible"] is True
    assert tiers[2]["name"] == "Major Scheduled"
    assert tiers[3]["pillar3_eligible"] is False
    assert tiers[3]["counts_as_catalyst"] is True
    assert tiers[4]["counts_as_catalyst"] is False
    assert tiers[4]["dip_buy_banned"] is True
    assert tiers[1]["hard_stop_pct"] == -25.0
    assert tiers[1]["size_scale_vs_normal"] == 0.48
    assert tiers[2]["hard_stop_pct"] == -12.0
    assert tiers[2]["size_scale_vs_normal"] == 1.0
    pillar4 = pillar4_inflection_config(config)
    assert pillar4["name"] == "Business about to inflect"
    assert pillar4["key"] == "business_about_to_inflect"
    assert [row["id"] for row in pillar4["criteria"]] == [
        "revenue_growth_accelerating_qoq",
        "margin_inflecting_up",
        "losses_narrowing_to_profitability",
        "hard_catalyst_trajectory_change",
    ]


def test_stop_and_size_for_tier_preserves_two_percent_risk_rule() -> None:
    tier1 = stop_and_size_for_tier(1)
    assert tier1["hard_stop_pct"] == -25.0
    assert tier1["size_scale_vs_normal"] == 0.48
    assert tier1["risk_rule_pct"] == 2.0
    assert tier1["starter_fraction_adjusted"] == 0.24
    assert tier1["add_fraction_adjusted"] == 0.12
    assert tier1["execution_enabled"] is False
    tier2 = stop_and_size_for_tier(2)
    assert tier2["hard_stop_pct"] == -12.0
    assert tier2["size_scale_vs_normal"] == 1.0
    default = stop_and_size_for_tier(None)
    assert default["hard_stop_pct"] == -12.0
    assert default["size_scale_vs_normal"] == 1.0
    for tier in (3, 4):
        plan = stop_and_size_for_tier(tier)
        assert plan["hard_stop_pct"] == -12.0
        assert plan["size_scale_vs_normal"] == 1.0
        assert plan["places_order"] is False


def test_stop_and_size_reads_edited_catalyst_tiers_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = load_catalyst_tiers_config()
    edited = json.loads(json.dumps(config))
    for row in edited["tiers"]:
        if int(row["tier"]) == 1:
            row["hard_stop_pct"] = -30.0
            row["size_scale_vs_normal"] = 0.40
        elif int(row["tier"]) in (2, 3, 4):
            row["hard_stop_pct"] = -10.0
            row["size_scale_vs_normal"] = 1.0
    edited["default_hard_stop_pct"] = -10.0
    path = tmp_path / "edited_catalyst_tiers.json"
    path.write_text(json.dumps(edited), encoding="utf-8")
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(path))
    clear_catalyst_tiers_cache()
    tier1 = stop_and_size_for_tier(1)
    assert tier1["hard_stop_pct"] == -30.0
    assert tier1["size_scale_vs_normal"] == 0.40
    assert tier1["starter_fraction_adjusted"] == pytest.approx(0.20)
    tier2 = stop_and_size_for_tier(2)
    assert tier2["hard_stop_pct"] == -10.0
    assert tier2["size_scale_vs_normal"] == 1.0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Phase 3 readout due this quarter", 1),
        ("FDA decision on the NDA", 1),
        ("PDUFA date set for March", 1),
        ("Acquisition of the company announced", 1),
        ("Company reports earnings and raises guidance", 2),
        ("Cuts guidance after the quarter", 2),
        ("Phase 2 data readout", 2),
        ("Investor day next month", 3),
        ("Presents at a healthcare conference", 3),
        ("Product launch without numbers", 3),
        ("Analyst price-target change to $40", 4),
        ("Analyst rating change: upgrade", 4),
        ("Soft news / press fluff around the brand", 4),
    ],
)
def test_classify_sam_examples(text: str, expected: int) -> None:
    result = classify_catalyst_tier(text=text)
    assert result["tier"] == expected
    assert result["pillar3_eligible"] is (expected in (1, 2))
    if expected == 4:
        assert result["counts_as_catalyst"] is False
        assert result["dip_buy_banned"] is True
        assert result["short_label"] == "T4 Noise — dip buy banned"
    else:
        assert result["counts_as_catalyst"] is True
        assert result["dip_buy_banned"] is False


def test_form_and_type_classification() -> None:
    earnings = classify_catalyst_tier(catalyst_type="earnings_release", form_type="8-K")
    assert earnings["tier"] == 2
    tenq = classify_catalyst_tier(form_type="10-Q")
    assert tenq["tier"] == 2
    merger = classify_catalyst_tier(catalyst_type="merger_or_termination")
    assert merger["tier"] == 1
    explicit = classify_catalyst_tier(text="investor day", explicit_tier=1)
    assert explicit["tier"] == 1
    assert explicit["matched_by"] == "explicit_tier"


def test_pillar3_gate_only_passes_tier_1_2() -> None:
    score, passed, note = enforce_pillar3_tier_gate(2, 1)
    assert (score, passed) == (2, True)
    assert "Tier 1-2" in note
    score, passed, _note = enforce_pillar3_tier_gate(2, 2)
    assert (score, passed) == (2, True)
    score, passed, note = enforce_pillar3_tier_gate(2, 3)
    assert passed is False
    assert score == 0
    assert "Tier 1-2" in note
    score, passed, _note = enforce_pillar3_tier_gate(2, 4)
    assert passed is False
    assert score == 0
    score, passed, _note = enforce_pillar3_tier_gate(2, None)
    assert passed is False


def test_custom_config_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    custom = {
        "version": 99,
        "tiers": [
            {
                "tier": 1,
                "name": "Binary / Transformational",
                "short_label": "T1 Binary",
                "pillar3_eligible": True,
                "counts_as_catalyst": True,
                "dip_buy_banned": False,
                "catalyst_types": [],
                "form_types": [],
                "keywords": ["widget unlock"],
            },
            {
                "tier": 2,
                "name": "Major Scheduled",
                "short_label": "T2 Major",
                "pillar3_eligible": True,
                "counts_as_catalyst": True,
                "dip_buy_banned": False,
                "catalyst_types": [],
                "form_types": [],
                "keywords": [],
            },
            {
                "tier": 3,
                "name": "Minor Scheduled",
                "short_label": "T3 Minor",
                "pillar3_eligible": False,
                "counts_as_catalyst": True,
                "dip_buy_banned": False,
                "catalyst_types": [],
                "form_types": [],
                "keywords": [],
            },
            {
                "tier": 4,
                "name": "Noise",
                "short_label": "T4 Noise — dip buy banned",
                "pillar3_eligible": False,
                "counts_as_catalyst": False,
                "dip_buy_banned": True,
                "catalyst_types": [],
                "form_types": [],
                "keywords": ["soft news"],
            },
        ],
    }
    path = tmp_path / "custom_catalyst_tiers.json"
    path.write_text(json.dumps(custom), encoding="utf-8")
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(path))
    clear_catalyst_tiers_cache()
    loaded = load_catalyst_tiers_config()
    assert loaded["version"] == 99
    result = classify_catalyst_tier(text="widget unlock tomorrow")
    assert result["tier"] == 1
    missed = classify_catalyst_tier(text="Phase 3 readout")
    assert missed["tier"] is None


def test_keyword_boundaries_and_combined_phase_labels() -> None:
    assert classify_catalyst_tier(text="phase 30 enrollment complete")["tier"] is None
    assert classify_catalyst_tier(text="Phase III data")["tier"] == 1
    assert classify_catalyst_tier(text="Phase IIb data readout")["tier"] == 2
    combined = classify_catalyst_tier(text="Phase 2/3 trial readout")
    assert combined["tier"] == 1
    assert combined["pillar3_eligible"] is True
    assert classify_catalyst_tier(text="Phase 2-3 study")["tier"] == 1
    earnings = classify_catalyst_tier(text="Company reports earnings; analyst raises price target")
    assert earnings["tier"] == 2
    assert classify_catalyst_tier(text="Investor day and earnings next month")["tier"] == 2
    assert classify_catalyst_tier(text="Management will host a conference call")["tier"] is None
    assert classify_catalyst_tier(text="upgrade cycle in semiconductors")["tier"] is None
    assert classify_catalyst_tier(text="Analyst rating change: upgrade")["tier"] == 4


def test_item_202_does_not_match_item_1202() -> None:
    false_hit = enrich_filing_intel_event(
        {"summary": "Other event", "change_type": "other"},
        form_type="8-K",
        items="12.02",
    )
    assert false_hit["catalyst_tier"] is None
    earnings = enrich_filing_intel_event(
        {"summary": "Results", "change_type": "other"},
        form_type="8-K",
        items="2.02,9.01",
    )
    assert earnings["catalyst_tier"] == 2


def test_config_cache_follows_env_mtime_and_corrupt_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    custom = tmp_path / "custom_catalyst_tiers.json"
    custom.write_text(
        json.dumps(
            {
                "version": 7,
                "tiers": [
                    {
                        "tier": 1,
                        "name": "Binary / Transformational",
                        "short_label": "T1 Binary",
                        "keywords": ["widget unlock"],
                        "catalyst_types": [],
                        "form_types": [],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(custom))
    loaded = load_catalyst_tiers_config()
    assert loaded["version"] == 7
    custom.write_text(
        json.dumps(
            {
                "version": 8,
                "tiers": [
                    {
                        "tier": 2,
                        "name": "Major Scheduled",
                        "short_label": "T2 Major",
                        "keywords": ["only two"],
                        "catalyst_types": [],
                        "form_types": [],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    reloaded = load_catalyst_tiers_config()
    assert reloaded["version"] == 8
    custom.write_text("{not json", encoding="utf-8")
    fallback = load_catalyst_tiers_config()
    assert fallback["version"] == 2
    assert fallback["pillar4_inflection"]["key"] == "business_about_to_inflect"
    assert classify_catalyst_tier(text="Phase 3 readout")["tier"] == 1
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(tmp_path / "missing.json"))
    missing = load_catalyst_tiers_config()
    assert missing["version"] == 2
    assert missing["pillar4_inflection"]["key"] == "business_about_to_inflect"
    monkeypatch.delenv("CATALYST_TIERS_CONFIG_PATH", raising=False)
    restored = load_catalyst_tiers_config()
    assert classify_catalyst_tier(text="Phase 3 readout")["tier"] == 1
    assert restored["version"] == 2
    assert restored["pillar4_inflection"]["name"] == "Business about to inflect"


def _seed_event_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "fi_tiers.db"
    session = make_session(f"sqlite:///{db_path}")
    session.add(FiCompany(cik="0000810136", ticker="PLAB", name="Photronics", in_universe=True))
    session.add(
        FiFiling(
            accession="0000810136-26-000101",
            cik="0000810136",
            ticker="PLAB",
            form="8-K",
            items="2.02,9.01",
            filing_date="2026-12-20",
            accepted_at="2026-12-20",
            parse_status="ok",
        )
    )
    session.add(
        FiFiling(
            accession="0000810136-26-000202",
            cik="0000810136",
            ticker="PLAB",
            form="8-K",
            items="8.01",
            filing_date="2026-12-21",
            accepted_at="2026-12-21",
            parse_status="ok",
        )
    )
    session.add(
        FiEvent(
            event_key="earn-1",
            ticker="PLAB",
            cik="0000810136",
            accession="0000810136-26-000101",
            event_date="2026-12-20",
            source="8k",
            change_type="earnings_release",
            direction="neutral",
            severity=2,
            summary="8-K Item 2.02",
            evidence="Item 2.02 Results of Operations and Financial Condition",
            tags_json=["earnings_release"],
        )
    )
    session.add(
        FiEvent(
            event_key="noise-1",
            ticker="PLAB",
            cik="0000810136",
            accession="0000810136-26-000202",
            event_date="2026-12-21",
            source="8k",
            change_type="other",
            direction="neutral",
            severity=1,
            summary="Analyst price-target change",
            evidence="Street raised the price target after a note.",
            tags_json=["other"],
        )
    )
    session.commit()
    session.close()
    return db_path


def test_filing_intel_route_enrichment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = _seed_event_db(tmp_path)

    def _fake_db() -> object:
        return make_session(f"sqlite:///{db_path}")

    monkeypatch.setattr("webapp.routes.filing_intel._db", _fake_db)
    from webapp.main import app

    client = TestClient(app)
    events = client.get("/api/filing-intel/events?ticker=PLAB")
    assert events.status_code == 200
    body = events.json()
    assert body["ok"] is True
    rows = body["data"]["events"]
    assert rows
    by_key = {row["event_key"]: row for row in rows}
    earnings = by_key["earn-1"]
    assert earnings["summary"] == "8-K Item 2.02"
    assert earnings["catalyst_tier"] == 2
    assert earnings["catalyst_tier_label"] == "T2 Major"
    assert earnings["pillar3_eligible"] is True
    assert earnings["counts_as_catalyst"] is True
    assert earnings["dip_buy_banned"] is False
    noise = by_key["noise-1"]
    assert noise["catalyst_tier"] == 4
    assert noise["counts_as_catalyst"] is False
    assert noise["dip_buy_banned"] is True
    ticker = client.get("/api/filing-intel/ticker/PLAB")
    assert ticker.json()["ok"] is True
    block_events = ticker.json()["data"]["filings_block"]["events"]
    assert block_events
    assert all("catalyst_tier" in row and "pillar3_eligible" in row for row in block_events)
    timeline_events = [event for item in ticker.json()["data"]["timeline"] for event in item["events"]]
    assert timeline_events
    assert all("dip_buy_banned" in row and "catalyst_tier_label" in row for row in timeline_events)
