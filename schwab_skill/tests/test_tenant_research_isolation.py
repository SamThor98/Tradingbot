"""Tenant research desk must not read unscoped local filing or watchlist stores."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp.routes.tenant_research_desk import router as tenant_research_router
from webapp.security import get_current_user

TENANT = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "tenant_research_desk.py"
TENANT_DASH = Path(__file__).resolve().parent.parent / "webapp" / "tenant_dashboard.py"
OPERATOR = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "research_desk.py"

_LEAK_MARKERS = (
    "research/out/prospective",
    "research\\out\\prospective",
    "evidence_ledger.json",
    "last_capture_run.json",
    "data_readiness_audit.json",
    "consensus_snapshots",
    "receipt_verified_snapshots",
    "D:\\\\TradingBot",
    "D:/TradingBot",
)


def test_tenant_research_desk_does_not_import_local_filing_loaders() -> None:
    source = TENANT.read_text(encoding="utf-8")
    assert re.search(r"\b_events\b", source) is None
    assert "_floor_rows" not in source
    assert re.search(r"\b_watchlist\b", source) is None
    assert "seed_watchlist" not in source
    assert "filing_scope" in source
    assert "decision-inbox" in source
    assert "get_current_user" in source
    assert '@router.get("/api/research-desk/edge"' in source
    assert "load_edge_dossier" not in source
    assert '@router.get("/api/research-desk/prospective-evidence"' in source
    assert "load_prospective_evidence" not in source
    assert "Depends(get_current_user)" in source
    dash = TENANT_DASH.read_text(encoding="utf-8")
    assert 'view: str = Query(default="full")' in dash
    assert "_tenant_scan_status_summary" in dash
    operator = OPERATOR.read_text(encoding="utf-8")
    assert "load_prospective_evidence(SKILL_DIR)" in operator
    assert "load_edge_dossier(SKILL_DIR)" in operator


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


def test_tenant_prospective_evidence_is_fail_closed_and_never_loads_operator_ledger(
    monkeypatch,
) -> None:
    calls: list[object] = []

    def _blocked_loader(*args: object, **kwargs: object) -> dict[str, object]:
        calls.append((args, kwargs))
        raise AssertionError("operator prospective loader must not be called")

    monkeypatch.setattr(
        "core.prospective_evidence.load_prospective_evidence",
        _blocked_loader,
    )

    first = _isolated_client("synth-tenant-a").get("/api/research-desk/prospective-evidence")
    second = _isolated_client("synth-tenant-b").get("/api/research-desk/prospective-evidence")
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
    assert data_a["capture_authorized"] is None
    assert data_a["ledger_available"] is False
    assert data_a["enrollment"] is None
    assert data_a["missing_fields"] is None
    assert data_a["required_fields"] is None
    assert data_a["operator_request"] is None
    assert data_a["fixture_protocol"] is None
    assert data_a["cycle4_diagnostic"] is None
    assert data_a["primary_endpoint"] is None
    assert data_a["confidence_score"] is None
    assert data_a["promotion"] is False
    assert data_a["plugin_live"] == "regime_v2_only"
    assert data_a["provenance"]["source"] is None
    assert data_a["provenance"]["ledger_updated_at"] is None
    assert data_a["provenance"]["last_capture_at"] is None
    assert data_a["provenance"]["audit_at"] is None
    gaps = data_a["source_gaps"]
    assert isinstance(gaps, list) and gaps
    assert gaps[0]["id"] == "prospective_scope"
    assert "not authorized" in gaps[0]["reason"]
    _assert_no_operator_leak(body_a)
    _assert_no_operator_leak(body_b)
    assert calls == []


def test_tenant_prospective_evidence_requires_principal() -> None:
    source = TENANT.read_text(encoding="utf-8")
    start = source.index('@router.get("/api/research-desk/prospective-evidence"')
    window = source[start : start + 400]
    assert "Depends(get_current_user)" in window
    assert "load_prospective_evidence" not in window


def test_tenant_screener_uses_only_principal_scoped_observations_and_no_floor_source(
    monkeypatch, tmp_path: Path
) -> None:
    from contextlib import contextmanager

    from webapp.routes import research_desk as operator
    from webapp.routes import tenant_research_desk as tenant

    db = object()
    seen = []

    def tenant_scan(session, user_id):
        assert session is db
        ticker = "AAA" if user_id == "synth-tenant-a" else "BBB"
        return {"signals": [{"ticker": ticker, "stage2": True, "signal_score": 0}], "at": "2026-01-03"}

    def tenant_bars(session, user_id, tickers):
        assert session is db
        seen.append((user_id, tickers))
        return {ticker: [10.0] * 21 for ticker in tickers}

    @contextmanager
    def skill_dir(session, user_id):
        assert session is db
        assert user_id in {"synth-tenant-a", "synth-tenant-b"}
        yield tmp_path / user_id

    def forbidden(*args, **kwargs):
        raise AssertionError("Unscoped operator source or provider must not be called")

    monkeypatch.setattr(tenant, "_tenant_last_scan", tenant_scan)
    monkeypatch.setattr(tenant, "_tenant_bars_map", tenant_bars)
    monkeypatch.setattr(tenant, "tenant_skill_dir", skill_dir)
    monkeypatch.setattr("config.get_sharadar_enabled", lambda *_: False)
    monkeypatch.setattr(operator, "_floor_rows", forbidden)
    monkeypatch.setattr(tenant, "_cached_sharadar", forbidden)

    results = []
    for user_id, ticker in (("synth-tenant-a", "AAA"), ("synth-tenant-b", "BBB")):
        app = FastAPI()
        app.include_router(tenant_research_router)
        app.dependency_overrides[get_current_user] = lambda: _synth_principal(user_id)
        app.dependency_overrides[tenant._db] = lambda: db
        response = TestClient(app).get("/api/research-desk/screener")
        assert response.status_code == 200
        body = response.json()
        assert body["ok"] is True
        payload = body["data"]
        assert [row["ticker"] for row in payload["rows"]] == [ticker]
        assert payload["rows"][0]["filing_ready"] is None
        assert payload["rows"][0]["ret_20"] == 0
        assert payload["source_counts"]["filing_ready"] == 0
        assert payload["source_counts"]["signal_score"] == 1
        floor = next(item for item in payload["screens"] if item["id"] == "filing_ready")
        assert floor["available"] is False and floor["count"] is None
        assert floor["unknown_count"] == 1
        assert any(gap["id"] == "filing_scope" for gap in payload["source_gaps"])
        _assert_no_operator_leak(body)
        results.append(body)
    assert results[0] != results[1]
    assert seen == [("synth-tenant-a", ["AAA"]), ("synth-tenant-b", ["BBB"])]
