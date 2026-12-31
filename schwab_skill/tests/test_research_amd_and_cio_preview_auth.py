"""Verify AMD tagged cash-scopes webapp routes and cio_preview operator auth & path hygiene."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp.routes.research_amd_tagged_cash_scopes import (
    ROUTE,
    TENANT_ROUTE,
    operator_router,
    tenant_router,
)

SKILL_DIR = Path(__file__).resolve().parents[1]
PREVIEW_DIR = SKILL_DIR / "cio_preview"

RUNTIME_PREVIEW_MODULES = (
    "preview_app.py",
    "guards.py",
    "alpha_disposition_loader.py",
    "alpha_disposition_evidence_route.py",
    "cat_avgo_net_income_dispatch.py",
    "wmt_reconciled_dispatch.py",
    "company_financing.py",
    "driver_coverage_gaps.py",
    "earnings_calendar.py",
    "prospective_count_integrity.py",
    "rate_driver.py",
    "screener_leadership.py",
    "semicap_history_route.py",
    "reconciled_net_income_operating_history_route.py",
    "reconciled_wmt_operating_history_route.py",
)


@pytest.mark.raw_auth
def test_amd_operator_route_requires_api_key_when_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RENDER", "1")
    monkeypatch.setenv("WEB_API_KEY", "test-operator-secret")
    app = FastAPI()
    app.include_router(operator_router)
    client = TestClient(app)

    unauth = client.get(ROUTE, params={"ticker": "AMD", "as_of": "2026-12-29"})
    assert unauth.status_code in {401, 403}

    authed = client.get(
        ROUTE,
        params={"ticker": "AMD", "as_of": "2026-12-29"},
        headers={"X-API-Key": "test-operator-secret"},
    )
    assert authed.status_code == 200
    body = authed.json()
    assert body["ok"] is True
    assert body["data"]["schema_id"] == "amd_tagged_cash_scopes_v1"
    assert body["data"]["ticker"] == "AMD"
    assert body["data"]["status"] == "descriptive"


def test_amd_operator_route_rejects_unexpected_query_and_unreviewed_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RENDER", "1")
    monkeypatch.setenv("WEB_API_KEY", "test-operator-secret")
    app = FastAPI()
    app.include_router(operator_router)
    client = TestClient(app)

    bad_scope = client.get(ROUTE, params={"ticker": "NVDA", "as_of": "2026-12-29"}, headers={"X-API-Key": "test-operator-secret"})
    assert bad_scope.status_code == 200
    assert bad_scope.json()["data"]["status"] == "unavailable"
    assert bad_scope.json()["data"]["reason"] == "scope_not_reviewed"

    extra = client.get(ROUTE, params={"ticker": "AMD", "as_of": "2026-12-29", "path": "C:/bad"}, headers={"X-API-Key": "test-operator-secret"})
    assert extra.status_code == 200
    assert extra.json()["data"]["reason"] == "unexpected_query_parameter"


def test_amd_tenant_route_fails_closed() -> None:
    from webapp.security import get_current_user

    app = FastAPI()
    app.include_router(tenant_router)
    app.dependency_overrides[get_current_user] = lambda: object()
    client = TestClient(app)
    res = client.get(TENANT_ROUTE, params={"ticker": "AMD", "as_of": "2026-12-29"})
    assert res.status_code == 200
    assert res.json()["data"]["status"] == "unavailable"
    assert res.json()["data"]["reason"] == "tenant_local_reads_forbidden"


def test_cio_preview_runtime_has_no_hardcoded_d_drive_paths_and_enforces_operator_auth() -> None:
    for fname in RUNTIME_PREVIEW_MODULES:
        src = (PREVIEW_DIR / fname).read_text(encoding="utf-8")
        assert "D:/TradingBot" not in src, f"Hardcoded D:/TradingBot in {fname}"
        assert "D:\\TradingBot" not in src, f"Hardcoded D:\\TradingBot in {fname}"
    preview_src = (PREVIEW_DIR / "preview_app.py").read_text(encoding="utf-8")
    assert "_require_api_key_if_set" in preview_src
