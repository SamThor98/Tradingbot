"""Direct driver/industry delivery routes. No HTTPX, no live compute."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from cio_evidence_support import study_payload

from core.driver_study_delivery import payload_utf8_bytes


def _user() -> Any:
    return SimpleNamespace(id="tenant-a", email="tenant-a@example.test", auth_provider="supabase")


def test_operator_driver_default_summary_and_explicit_full(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import research_desk as operator

    daily = study_payload("daily")
    weekly = study_payload("weekly")

    def _build(*, frequency: str = "daily", as_of: Any = None, skill_dir: Any = None) -> dict[str, Any]:
        _ = (as_of, skill_dir)
        source = weekly if str(frequency).lower() == "weekly" else daily
        return copy.deepcopy(source)

    monkeypatch.setattr(operator, "build_driver_study_payload", _build)

    summary = operator.research_driver_studies(frequency="daily")
    assert summary.ok is True
    data = summary.data or {}
    assert data["delivery"]["view"] == "summary"
    assert data["exposures"][0]["coefficient"] == daily["exposures"][0]["coefficient"]
    assert data["exposures"][0]["rolling_full_count"] == len(daily["exposures"][0]["rolling"])
    assert data["exposures"][0]["rolling_display_count"] <= 320
    assert len(data["exposures"][0]["rolling"]) == data["exposures"][0]["rolling_display_count"]
    saved = 1.0 - (payload_utf8_bytes(data) / payload_utf8_bytes(daily))
    assert saved >= 0.85, f"daily route savings {saved:.4f} < 0.85"

    weekly_summary = operator.research_driver_studies(frequency="weekly", view="summary")
    assert weekly_summary.ok is True
    assert (weekly_summary.data or {})["frequency"] == "weekly"
    assert (weekly_summary.data or {})["delivery"]["view"] == "summary"

    full = operator.research_driver_studies(frequency="daily", view="full")
    assert full.ok is True
    full_data = full.data or {}
    assert "delivery" not in full_data
    assert full_data == daily
    assert len(full_data["exposures"][0]["rolling"]) == len(daily["exposures"][0]["rolling"])

    bad = operator.research_driver_studies(frequency="daily", view="raw")
    assert bad.ok is False
    assert "view must be summary or full" in str(bad.error)


def test_operator_industry_default_summary_and_explicit_full(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import research_desk as operator

    industry = study_payload("industry")

    def _build(**_kwargs: Any) -> dict[str, Any]:
        return copy.deepcopy(industry)

    monkeypatch.setattr(operator, "build_industry_study_payload", _build)

    summary = operator.research_industry_study()
    assert summary.ok is True
    data = summary.data or {}
    assert data["delivery"]["view"] == "summary"
    assert data["summary"]["ending_equity_net"] == industry["summary"]["ending_equity_net"]
    assert (
        data["summary"]["terminal_estimated_liquidation_cost"]
        == industry["summary"]["terminal_estimated_liquidation_cost"]
    )
    assert data["months"] == []
    assert data["result"]["months"] == []
    assert data["industry"]["months"] == []
    assert data["industry"]["result"]["months"] == []
    assert data["industry"]["result"]["series"][0]["equity_net"] == industry["result"]["series"][0]["equity_net"]
    saved = 1.0 - (payload_utf8_bytes(data) / payload_utf8_bytes(industry))
    assert saved >= 0.70, f"industry route savings {saved:.4f} < 0.70"

    full = operator.research_industry_study(view="full")
    assert full.ok is True
    full_data = full.data or {}
    assert full_data == industry
    assert full_data["months"][0]["weights"] == industry["months"][0]["weights"]

    bad = operator.research_industry_study(view="everything")
    assert bad.ok is False
    assert "view must be summary or full" in str(bad.error)


def test_tenant_view_full_stays_unavailable_without_operator_data() -> None:
    from webapp.routes import tenant_research_desk as tenant

    driver = tenant.tenant_research_driver_studies(frequency="daily", view="full", user=cast(Any, _user()))
    industry = tenant.tenant_research_industry_study(
        dataset="local_sector_etf_proxy", view="full", user=cast(Any, _user())
    )
    assert driver.ok is True
    assert industry.ok is True
    driver_data = driver.data or {}
    industry_data = industry.data or {}
    assert driver_data["status"] == "unavailable"
    assert driver_data["authorized"] is False
    assert driver_data["exposures"] == []
    assert industry_data["status"] == "unavailable"
    assert industry_data["authorized"] is False
    blob = json.dumps(driver_data) + json.dumps(industry_data)
    assert "CVX" not in blob
    assert "eodhd" not in blob
    assert "weights" not in blob
    source = Path(__file__).resolve().parents[1] / "webapp" / "routes" / "tenant_research_desk.py"
    text = source.read_text(encoding="utf-8")
    assert "build_driver_study_payload" not in text
    assert "build_industry_study_payload" not in text
