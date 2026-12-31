"""Filing Intelligence API shape, auth, and blackout."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_status_and_watchlist_shapes() -> None:
    from webapp.main import app

    client = TestClient(app)
    status = client.get("/api/filing-intel/status")
    assert status.status_code == 200
    body = status.json()
    assert body["ok"] is True
    assert "regime" in body["data"]
    assert "counts" in body["data"]
    assert "enabled" in body["data"]
    assert "next_nightly_ct" in body["data"]
    assert "next_brief_ct" in body["data"]
    assert "last_brief_posted" in body["data"]
    recovery = body["data"]["summary_recovery"]
    assert isinstance(recovery["fallback_count"], int)
    assert isinstance(recovery["ai_event_count"], int)
    assert "last_retry" in recovery
    assert body["data"]["counts"]["fallback_events"] == recovery["fallback_count"]
    assert body["data"]["counts"]["ai_summary_events"] == recovery["ai_event_count"]
    assert isinstance(body["data"]["llm_budget"], dict)
    watch = client.get("/api/filing-intel/watchlist")
    assert watch.json()["ok"] is True
    assert any(row["ticker"] == "PLAB" for row in watch.json()["data"]["bench"])


def test_unknown_ticker() -> None:
    from webapp.main import app

    client = TestClient(app)
    response = client.get("/api/filing-intel/ticker/ZZZZ")
    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert response.json()["error"] == "filing_intel: unknown ticker"


def test_run_defaults_dry_and_blackout(monkeypatch) -> None:
    from core.filing_intel import jobs
    from webapp.main import app
    from webapp.routes import filing_intel as routes

    client = TestClient(app)
    monkeypatch.setattr(routes, "in_blackout", lambda now: True)
    monkeypatch.setattr(jobs, "in_blackout", lambda now: True)
    blocked = client.post("/api/filing-intel/run", json={"job": "screen", "dry_run": True})
    assert blocked.json()["ok"] is False
    assert blocked.json()["error"] == "blocked_window"
    monkeypatch.setattr(routes, "in_blackout", lambda now: False)
    monkeypatch.setattr(jobs, "in_blackout", lambda now: False)
    dry = client.post("/api/filing-intel/run", json={"job": "screen", "dry_run": True})
    assert dry.json()["ok"] is True
    assert dry.json()["data"]["dry_run"] is True
    live = client.post("/api/filing-intel/run", json={"job": "screen", "dry_run": False})
    assert live.json()["ok"] is True
    assert live.json()["data"].get("dry_run") is not True


@pytest.mark.raw_auth
def test_filing_intel_requires_auth(monkeypatch) -> None:
    monkeypatch.delenv("WEB_API_KEY", raising=False)
    monkeypatch.setenv("WEB_API_KEY", "wave3-operator-key")
    from webapp.main import app

    client = TestClient(app)
    denied = client.get("/api/filing-intel/status")
    assert denied.status_code in {401, 503}
    allowed = client.get("/api/filing-intel/status", headers={"X-API-Key": "wave3-operator-key"})
    assert allowed.status_code == 200
