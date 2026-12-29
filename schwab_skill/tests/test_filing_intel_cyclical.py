"""Cyclical FCF exception for the floor screen."""

from __future__ import annotations

from pathlib import Path

from filing_intel_support import FIXTURES, load_facts

from core.filing_intel.chart_floor import evaluate_chart_floor
from core.filing_intel.floor_screen import fcf_rule, screen_ticker
from core.filing_intel.fundamentals import compute_fundamentals, load_overrides, through_cycle_fcf
from core.filing_intel.pipeline import seed_from_fixtures
from core.filing_intel.prices import adv50_usd, last_completed_close, load_daily_bars
from core.filing_intel.store import make_session
from webapp.models import FiFloorScreen, FiFundamentals

SKILL = Path(__file__).resolve().parents[1]


def _annual_facts(values: list[tuple[str, float, float]]) -> dict:
    ocf = []
    capex = []
    for end, ocf_val, capex_val in values:
        year = int(end[:4])
        start = f"{year - 1}-10-01"
        ocf.append({"start": start, "end": end, "val": ocf_val, "form": "10-K", "filed": end})
        capex.append({"start": start, "end": end, "val": capex_val, "form": "10-K", "filed": end})
    return {
        "facts": {
            "us-gaap": {
                "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": ocf}},
                "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": capex}},
            }
        }
    }


def test_through_cycle_uses_five_years_then_three() -> None:
    five = _annual_facts(
        [
            ("2021-09-30", 10, 1),
            ("2022-09-30", 20, 1),
            ("2023-09-30", 30, 1),
            ("2024-09-30", 40, 1),
            ("2025-09-30", 50, 1),
        ]
    )
    result = through_cycle_fcf(five["facts"]["us-gaap"])
    assert result["years"] == 5
    assert result["value"] == 29.0
    three = _annual_facts(
        [
            ("2023-09-30", 30, 1),
            ("2024-09-30", 40, 1),
            ("2025-09-30", 50, 1),
        ]
    )
    fallback = through_cycle_fcf(three["facts"]["us-gaap"])
    assert fallback["years"] == 3
    assert fallback["value"] == 39.0


def test_cyclical_rule_uses_through_cycle_not_ttm() -> None:
    fund = {
        "override": {"cyclical": True},
        "ttm_fcf": -5_137_000,
        "through_cycle_fcf": 131_278_400,
        "through_cycle_fcf_years": 5,
    }
    rule = fcf_rule(fund)
    assert rule["status"] == "pass"
    assert "cyclical exception" in rule["reason"]
    assert "5y avg FCF" in rule["reason"]
    assert rule["value"]["ttm_fcf"] == -5_137_000
    assert rule["value"]["through_cycle_fcf"] == 131_278_400
    plain = fcf_rule({**fund, "override": {}})
    assert plain["status"] == "fail"
    assert plain["reason"] == "TTM FCF not positive"


def test_klic_override_is_cyclical_and_short_base_is_base_watch(tmp_path: Path) -> None:
    overrides = load_overrides(SKILL)
    assert overrides["KLIC"]["cyclical"] is True
    facts = load_facts("KLIC")
    bars = load_daily_bars("KLIC", skill_dir=SKILL, as_of="2026-12-28", fixture_dir=FIXTURES)
    price, price_date = last_completed_close(bars)
    fund = compute_fundamentals(
        facts,
        ticker="KLIC",
        price=price,
        price_date=price_date,
        adv50=adv50_usd(bars),
        filing_text="",
        cutoff="2026-12-28",
        overrides=overrides,
    )
    assert fund["ttm_fcf"] < 0
    assert fund["through_cycle_fcf"] > 0
    assert fund["through_cycle_fcf_years"] == 5
    chart = evaluate_chart_floor(bars, skill_dir=SKILL)
    assert chart["chart_floor_proved"] is False
    screen = screen_ticker(
        ticker="KLIC",
        fund=fund,
        chart=chart,
        earnings={},
        dilution_events=[],
        shelf=[],
        regime={"open": True},
        skill_dir=SKILL,
    )
    fcf = next(rule for rule in screen["rules_json"] if rule["rule"] == "fcf_positive")
    chart_rule = next(rule for rule in screen["rules_json"] if rule["rule"] == "chart_floor")
    assert fcf["status"] == "pass"
    assert "cyclical exception" in fcf["reason"]
    assert chart_rule["status"] == "fail"
    assert screen["tier"] == "base_watch"
    other_fails = [rule for rule in screen["rules_json"] if rule["status"] == "fail" and rule["rule"] != "chart_floor"]
    assert other_fails == []


def test_seeded_klic_row_shows_both_fcf_measures(tmp_path: Path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'eval.db'}")
    seed_from_fixtures(session, FIXTURES, skill_dir=SKILL, as_of="2026-12-28")
    fund = session.get(FiFundamentals, {"ticker": "KLIC", "as_of": "2026-12-28"})
    screen = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": "KLIC"})
    assert fund is not None and screen is not None
    assert fund.ttm_fcf is not None and fund.ttm_fcf < 0
    concepts = fund.concepts_used_json or {}
    assert concepts.get("cyclical") is True
    cycle_fcf = concepts.get("through_cycle_fcf")
    assert cycle_fcf is not None
    assert float(cycle_fcf) > 0
    assert screen.rules_json is not None
    fcf = next(rule for rule in screen.rules_json if rule["rule"] == "fcf_positive")
    assert fcf["value"]["ttm_fcf"] == fund.ttm_fcf
    assert fcf["value"]["through_cycle_fcf"] == cycle_fcf
    assert screen.tier == "base_watch"
