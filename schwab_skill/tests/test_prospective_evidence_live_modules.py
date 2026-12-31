"""Verify the published prospective-evidence modules run live on fixtures while audit stays fail-closed."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import prospective_readiness_adapter as adapter
from core.prospective_evidence import load_prospective_evidence
from webapp.routes import research_desk as desk


def test_prospective_readiness_adapter_imports_live_modules() -> None:
    contract = adapter.integration_contract()
    assert isinstance(contract, dict)
    assert contract.get("reason") != "prospective_edge_modules_unavailable"


def test_prospective_evidence_route_runs_live_on_fixture_ledger(tmp_path: Path, monkeypatch) -> None:
    prospective_dir = tmp_path / "research" / "out" / "prospective"
    prospective_dir.mkdir(parents=True)
    ledger_path = prospective_dir / "evidence_ledger.json"
    ledger_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "updated_at": "2026-12-29T20:00:00Z",
                "events": [],
                "consensus_snapshots": [],
            }
        ),
        encoding="utf-8",
    )
    payload = load_prospective_evidence(tmp_path, as_of='2026-12-29')
    blob = json.dumps(payload)
    assert "prospective_edge_modules_unavailable" not in blob
    monkeypatch.setattr(desk, 'SKILL_DIR', tmp_path)
    app = FastAPI()
    app.include_router(desk.router)
    app.dependency_overrides[desk._require_api_key_if_set] = lambda: {"actor": "synth-operator"}
    resp = TestClient(app).get('/api/research-desk/prospective-evidence')
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert "prospective_edge_modules_unavailable" not in json.dumps(body["data"])


def test_prospective_readiness_audit_stays_fail_closed(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(desk, 'SKILL_DIR', tmp_path)
    app = FastAPI()
    app.include_router(desk.router)
    app.dependency_overrides[desk._require_api_key_if_set] = lambda: {"actor": "synth-operator"}
    resp = TestClient(app).get('/api/research-desk/prospective-readiness-audit')
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    data = body["data"]
    assert data.get("status") in ("unavailable", "fail_closed", "closed") or data.get("reason") == "prospective_audit_module_unavailable"
