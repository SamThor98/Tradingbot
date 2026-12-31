"""Tenant historical Edge GET is fail-closed and never loads the operator dossier."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp.routes.tenant_research_desk import router as tenant_research_router
from webapp.security import get_current_user

TENANT = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "tenant_research_desk.py"
OPERATOR = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "research_desk.py"

_LEAK_MARKERS = (
    "research/out/edge_discovery_dossier.json",
    "research\\out\\edge_discovery_dossier.json",
    "edge_discovery_dossier.json",
    "research/out/prospective",
    "research\\out\\prospective",
    "evidence_ledger.json",
    'hypothesis_rows": [{"',
    "no_survivor",
    "no_credible_alpha",
    "D:\\\\TradingBot",
    "D:/TradingBot",
    "D:\\TradingBot",
)


def _synth_principal(user_id: str) -> SimpleNamespace:
    return SimpleNamespace(id=user_id, email=f"{user_id}@example.test", auth_provider="supabase")


def _isolated_client(user_id: str) -> TestClient:
    app = FastAPI()
    app.include_router(tenant_research_router)
    app.dependency_overrides[get_current_user] = lambda: _synth_principal(user_id)
    return TestClient(app)


def _assert_no_operator_leak(payload: object) -> None:
    blob = json.dumps(payload, default=str)
    for marker in _LEAK_MARKERS:
        assert marker not in blob


def _blocked_dossier_loader(*args: object, **kwargs: object) -> dict[str, object]:
    raise AssertionError("operator historical dossier loader must not be called")


def test_tenant_historical_edge_is_fail_closed_and_never_loads_operator_dossier(
    monkeypatch,
) -> None:
    monkeypatch.setattr("core.research_desk.load_edge_dossier", _blocked_dossier_loader)
    tenant_mod = __import__("webapp.routes.tenant_research_desk", fromlist=["*"])
    if hasattr(tenant_mod, "load_edge_dossier"):
        monkeypatch.setattr(tenant_mod, "load_edge_dossier", _blocked_dossier_loader)

    first = _isolated_client("synth-tenant-a").get("/api/research-desk/edge")
    second = _isolated_client("synth-tenant-b").get("/api/research-desk/edge")
    assert first.status_code == 200
    assert second.status_code == 200
    body_a = first.json()
    body_b = second.json()
    assert body_a["ok"] is True
    assert body_b["ok"] is True
    data_a = body_a["data"]
    data_b = body_b["data"]
    assert isinstance(data_a, dict)
    assert data_a == data_b
    assert data_a["status"] == "unavailable"
    assert data_a["authorized"] is False
    assert data_a["authorization"] == "not_authorized"
    assert data_a["promotion"] is False
    assert data_a["plugin_live"] == "regime_v2_only"
    assert data_a["verdict"] is None
    assert data_a["strongest_candidate"] is None
    assert data_a["candidate_evidence"] is None
    assert data_a["book_diagnosis"] is None
    assert data_a["coverage"] is None
    assert data_a["floors"] is None
    assert data_a["experiment_ledger"] is None
    assert data_a["hypothesis_rows"] == []
    assert data_a["study_id"] is None
    assert data_a["generated_at"] is None
    assert data_a["universe_classification"] is None
    assert data_a["preregistration_sha256"] is None
    assert data_a["provenance"]["source"] is None
    assert data_a["provenance"]["as_of"] is None
    assert data_a["provenance"]["kind"] == "unavailable"
    gaps = data_a["source_gaps"]
    assert isinstance(gaps, list) and gaps
    assert gaps[0]["id"] == "historical_scope"
    assert "not authorized" in gaps[0]["reason"]
    _assert_no_operator_leak(body_a)
    _assert_no_operator_leak(body_b)


def test_tenant_historical_edge_requires_principal() -> None:
    source = TENANT.read_text(encoding="utf-8")
    start = source.index('@router.get("/api/research-desk/edge"')
    window = source[start : start + 400]
    assert "Depends(get_current_user)" in window
    assert "load_edge_dossier" not in window
    assert "_tenant_historical_unavailable_payload" in window


def test_local_operator_historical_edge_route_still_loads_dossier() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    start = operator.index('@router.get("/api/research-desk/edge"')
    window = operator[start : start + 300]
    assert "load_edge_dossier(SKILL_DIR)" in window
    tenant = TENANT.read_text(encoding="utf-8")
    assert "load_edge_dossier" not in tenant


def test_tenant_prospective_and_inbox_contracts_remain_untouched() -> None:
    source = TENANT.read_text(encoding="utf-8")
    prospective_start = source.index('@router.get("/api/research-desk/prospective-evidence"')
    prospective_window = source[prospective_start : prospective_start + 400]
    assert "Depends(get_current_user)" in prospective_window
    assert "_tenant_prospective_unavailable_payload" in prospective_window
    assert "load_prospective_evidence" not in source
    inbox_start = source.index('@router.get("/api/decision-inbox"')
    inbox_window = source[inbox_start : inbox_start + 500]
    assert "Depends(get_current_user)" in inbox_window
    assert "_tenant_inbox_request_as_of" in source
    assert "filing_scope" in source

    first = _isolated_client("synth-tenant-a").get("/api/research-desk/prospective-evidence")
    second = _isolated_client("synth-tenant-b").get("/api/research-desk/prospective-evidence")
    assert first.status_code == 200
    assert second.status_code == 200
    data_a = first.json()["data"]
    data_b = second.json()["data"]
    assert data_a == data_b
    assert data_a["status"] == "unavailable"
    assert data_a["authorization"] == "not_authorized"
    assert data_a["source_gaps"][0]["id"] == "prospective_scope"
    assert data_a["enrollment"] is None
    assert data_a["provenance"]["source"] is None
