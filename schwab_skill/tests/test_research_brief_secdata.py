
"""Research briefs fill Pillar 3/4 from the local SEC data store when Filing Intel is empty."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from core.research_brief_secdata import (
    annual_history_from_facts,
    enrich_from_secdata,
    events_from_submissions,
    quarterly_history_from_secdata,
)
from core.research_brief_pillars import build_pillar_catalyst, build_pillar_inflection


def _quarters(n: int = 6) -> list[dict]:
    rows = []
    rev = 10_000_000.0
    for i in range(n):
        rev *= 1.05 + 0.02 * i
        rows.append(
            {
                "period_end": f"2025-{3 * ((i % 4) + 1):02d}-28" if i < 4 else f"2026-{3 * (i - 3):02d}-28",
                "revenue": rev,
                "gross_profit": rev * 0.6,
                "operating_income": rev * 0.1,
                "net_income": rev * 0.05,
                "gross_margin": 0.6,
                "operating_margin": 0.1 + 0.01 * i,
                "form": "10-Q",
            }
        )
    return rows


def _submissions() -> dict:
    return {
        "filings": {
            "recent": {
                "form": ["8-K", "10-Q", "8-K", "8-K", "4", "8-K"],
                "filingDate": ["2026-11-05", "2026-11-05", "2026-10-14", "2026-08-04", "2026-08-01", "2024-01-05"],
                "items": ["2.02,9.01", "", "2.01,9.01", "5.02", "", "2.02"],
                "accessionNumber": ["a1", "a2", "a3", "a4", "a5", "a6"],
            }
        }
    }


@pytest.fixture()
def secdata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "secdata"
    for sub in ("fundamentals", "submissions", "facts", "profile"):
        (root / sub).mkdir(parents=True)
    monkeypatch.setenv("SECDATA_CACHE_DIR", str(root))
    return root


def test_quarterly_history_converts_margin_ratios_to_pct() -> None:
    history = quarterly_history_from_secdata({"quarters": _quarters()})
    assert history is not None and history["available"]
    assert history["source"] == "secdata_xbrl_quarterly"
    assert history["quarters"][-1]["gross_margin_pct"] == pytest.approx(60.0)


def test_events_from_submissions_map_items_and_drop_old_and_form4() -> None:
    events = events_from_submissions(_submissions(), today=date(2027, 1, 1))
    kinds = [(e["event_date"], e["change_type"]) for e in events]
    assert ("2026-11-05", "earnings_release") in kinds
    assert ("2026-11-05", "periodic_report") in kinds
    assert ("2026-08-04", "management_change") in kinds
    assert all(e["form"] != "4" for e in events)
    assert all(e["event_date"] >= "2025-07-01" for e in events)
    txn = next(e for e in events if e["event_date"] == "2026-10-14")
    assert "acquisition" not in (txn["summary"] + txn["change_type"]).lower()


def test_enrich_fills_missing_events_and_history(secdata: Path) -> None:
    (secdata / "fundamentals" / "ETON.json").write_text(
        json.dumps({"status": "ok", "symbol": "ETON", "cik": "0001710340", "quarters": _quarters()}), encoding="utf-8"
    )
    (secdata / "submissions" / "CIK0001710340.json").write_text(json.dumps(_submissions()), encoding="utf-8")
    filing = {"available": False, "events": [], "filings": []}
    fundamentals = {"quarterly_history": {"available": False, "reason": "quarterly_history_unavailable", "quarters": []}}
    filing, fundamentals = enrich_from_secdata("ETON", filing, fundamentals, today=date(2027, 1, 1))
    assert filing["events"] and filing["events_source"] == "sec_edgar_submissions"
    p3 = build_pillar_catalyst(filing)
    p4 = build_pillar_inflection(fundamentals, filing)
    assert p3["score"] is not None
    assert p3["catalyst_tier"] == 2
    assert p4["score"] is not None
    assert p4["evidence"]["source"] == "secdata_xbrl_quarterly"


def test_enrich_keeps_filing_intel_rows(secdata: Path) -> None:
    (secdata / "fundamentals" / "NTCT.json").write_text(
        json.dumps({"status": "ok", "cik": "0001078075", "quarters": _quarters()}), encoding="utf-8"
    )
    (secdata / "submissions" / "CIK0001078075.json").write_text(json.dumps(_submissions()), encoding="utf-8")
    fi_events = [{"event_date": "2026-11-05", "change_type": "earnings_release", "summary": "8-K Item 2.02"}]
    fi_history = {"available": True, "source": "cached_companyfacts", "quarters": [{"period_end": "a", "revenue": 1.0}, {"period_end": "b", "revenue": 2.0}, {"period_end": "c", "revenue": 3.0}]}
    filing, fundamentals = enrich_from_secdata(
        "NTCT", {"events": fi_events}, {"quarterly_history": fi_history}, today=date(2027, 1, 1)
    )
    assert filing["events"] == fi_events
    assert fundamentals["quarterly_history"] is fi_history


def test_annual_history_for_foreign_issuer(secdata: Path) -> None:
    def annual(vals: list[float]) -> dict:
        return {
            "units": {
                "USD": [
                    {"start": f"{y}-10-01", "end": f"{y + 1}-09-30", "val": v, "form": "20-F", "filed": f"{y + 2}-02-17"}
                    for y, v in zip((2022, 2023, 2024), vals)
                ]
            }
        }

    facts = {
        "facts": {
            "us-gaap": {
                "RevenueFromContractWithCustomerExcludingAssessedTax": annual([100.0, 90.0, 101.0]),
                "GrossProfit": annual([50.0, 44.0, 51.0]),
                "OperatingIncomeLoss": annual([10.0, 5.0, 8.0]),
                "NetIncomeLoss": annual([8.0, 4.0, 6.0]),
            }
        }
    }
    history = annual_history_from_facts(facts)
    assert history is not None and history["period_type"] == "annual"
    assert len(history["quarters"]) == 3
    (secdata / "fundamentals" / "EGG.json").write_text(
        json.dumps({"status": "no_data_yet", "cik": "0001982961", "quarters": []}), encoding="utf-8"
    )
    (secdata / "facts" / "CIK0001982961.json").write_text(json.dumps(facts), encoding="utf-8")
    sub = {
        "filings": {
            "recent": {
                "form": ["6-K", "20-F"],
                "filingDate": ["2026-12-22", "2026-02-17"],
                "items": ["", ""],
                "accessionNumber": ["b1", "b2"],
            }
        }
    }
    (secdata / "submissions" / "CIK0001982961.json").write_text(json.dumps(sub), encoding="utf-8")
    filing, fundamentals = enrich_from_secdata("EGG", {"events": []}, {"quarterly_history": {}}, today=date(2027, 1, 1))
    assert fundamentals["quarterly_history"]["source"] == "secdata_xbrl_annual"
    p3 = build_pillar_catalyst(filing)
    p4 = build_pillar_inflection(fundamentals, filing)
    assert p3["score"] is not None and p3["catalyst_tier"] == 2
    assert p4["score"] is not None


def test_unknown_ticker_stays_unmeasured(secdata: Path) -> None:
    filing, fundamentals = enrich_from_secdata("HACK", {"events": []}, {"quarterly_history": {}}, today=date(2027, 1, 1))
    assert not filing["events"]
    assert build_pillar_catalyst(filing)["score"] is None
    assert build_pillar_inflection(fundamentals, filing)["score"] is None
