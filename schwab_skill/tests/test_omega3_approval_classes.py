"""Approval refusals stay fail-closed and report a distinct blocked_by class."""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.scan_service import ScanRunResult
from env_overrides import active_env_overrides, research_env_scope
from webapp.main import _classify_execution_block


@pytest.fixture
def dashboard(monkeypatch: pytest.MonkeyPatch):
    from webapp import main as webapp_main
    from webapp.db import Base
    from webapp.models import User

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    db = factory()
    db.add(User(id=webapp_main.LOCAL_DASHBOARD_USER_ID, email=None, auth_provider="local_dashboard"))
    db.commit()
    db.close()

    def override_db():
        session = factory()
        try:
            yield session
        finally:
            session.close()

    monkeypatch.setenv("WEB_API_KEY", "omega3-approval-key")
    monkeypatch.delenv("LIVE_TRADING_KILL_SWITCH", raising=False)
    monkeypatch.setattr(webapp_main, "SessionLocal", factory)
    monkeypatch.setattr(webapp_main, "_record_scan_outcomes", lambda *_a, **_k: None)
    monkeypatch.setattr(webapp_main, "_audit_event", lambda *_a, **_k: None)
    monkeypatch.setattr(webapp_main, "get_shared_auth", lambda: object())
    monkeypatch.setattr(webapp_main, "get_current_quote", lambda *a, **k: {})
    monkeypatch.setattr(webapp_main, "extract_schwab_last_price", lambda *_a, **_k: 100.0)
    monkeypatch.setattr(webapp_main, "place_order", lambda **_k: "TEST_STUB: place_order blocked")
    webapp_main.app.dependency_overrides[webapp_main.get_db] = override_db
    client = TestClient(webapp_main.app)
    client.headers["X-API-Key"] = "omega3-approval-key"
    try:
        yield webapp_main, client
    finally:
        webapp_main.app.dependency_overrides.pop(webapp_main.get_db, None)


def _stage(client: TestClient) -> str:
    created = client.post("/api/pending-trades", json={"ticker": "AAPL", "qty": 1, "price": 100.0, "signal": {}}).json()
    assert created["ok"] is True
    return created["data"]["id"]


def test_classify_execution_block_distinguishes_stale_and_risk() -> None:
    assert _classify_execution_block("data_quality stale quote") == "stale_data"
    assert _classify_execution_block("guardrail daily loss halt") == "risk_policy"
    assert _classify_execution_block("broker rejected") == "execution_rejected"


def test_kill_switch_is_configuration(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    _webapp_main, client = dashboard
    monkeypatch.setenv("LIVE_TRADING_KILL_SWITCH", "true")
    trade_id = _stage(client)
    body = client.post(f"/api/trades/{trade_id}/approve?confirm_live=true", json={"typed_ticker": "AAPL"}).json()
    assert body["ok"] is False
    assert body["data"]["blocked_by"] == "configuration"


def test_typed_ticker_mismatch_is_pending_confirmation(dashboard) -> None:
    _webapp_main, client = dashboard
    trade_id = _stage(client)
    body = client.post(f"/api/trades/{trade_id}/approve?confirm_live=true", json={"typed_ticker": "MSFT"}).json()
    assert body["ok"] is False
    assert body["data"]["blocked_by"] == "pending_confirmation"


def test_missing_confirm_live_is_pending_confirmation(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    webapp_main, client = dashboard
    monkeypatch.setattr(webapp_main, "_load_ui_settings", lambda _db: {"automation_opt_in": False})
    trade_id = _stage(client)
    body = client.post(f"/api/trades/{trade_id}/approve", json={"typed_ticker": "AAPL"}).json()
    assert body["ok"] is False
    assert body["data"]["blocked_by"] == "pending_confirmation"


def test_scan_interlock_is_temporarily_unavailable(dashboard) -> None:
    _webapp_main, client = dashboard
    trade_id = _stage(client)
    with research_env_scope("dashboard_scan"):
        body = client.post(f"/api/trades/{trade_id}/approve?confirm_live=true", json={"typed_ticker": "AAPL"}).json()
    assert body["ok"] is False
    assert body["data"]["blocked_by"] == "env_override_interlock"
    assert body["data"]["refusal_class"] == "temporarily_unavailable"


def _wait_for_scan_idle(client: TestClient, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = client.get("/api/scan/status").json()
        if (status.get("data") or {}).get("status") != "running" and not active_env_overrides():
            return
        time.sleep(0.05)
    raise AssertionError("scan or env override still active")


def test_approve_during_async_scan_is_temporarily_unavailable(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    webapp_main, client = dashboard
    started = threading.Event()
    release = threading.Event()

    def _slow_scan(**_kwargs):
        started.set()
        assert release.wait(timeout=10)
        return ScanRunResult(signals=[], diagnostics={"watchlist_size": 0, "data_quality": "ok"})

    monkeypatch.setattr(webapp_main, "run_scan", _slow_scan)
    trade_id = _stage(client)
    scan = client.post("/api/scan?async_mode=true", json={}).json()
    assert scan["ok"] is True
    assert started.wait(timeout=5)
    body = client.post(f"/api/trades/{trade_id}/approve?confirm_live=true", json={"typed_ticker": "AAPL"}).json()
    assert body["ok"] is False
    assert body["data"]["blocked_by"] == "env_override_interlock"
    assert body["data"]["refusal_class"] == "temporarily_unavailable"
    release.set()
    _wait_for_scan_idle(client)
    pending = client.get("/api/pending-trades").json()["data"]
    matched = [row for row in pending if row["id"] == trade_id]
    assert matched[0]["status"] == "pending"


@pytest.mark.raw_auth
def test_missing_api_key_is_authorization(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp import main as webapp_main

    monkeypatch.setenv("WEB_API_KEY", "omega3-approval-key")
    monkeypatch.setattr(webapp_main, "place_order", lambda **_k: "TEST_STUB: place_order blocked")
    bare = TestClient(webapp_main.app)
    response = bare.post("/api/trades/missing/approve?confirm_live=true", json={"typed_ticker": "AAPL"})
    assert response.status_code in {401, 403}


def test_stale_execution_refusal_is_labeled(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    webapp_main, client = dashboard
    monkeypatch.setattr(webapp_main, "get_shared_auth", lambda: object())
    monkeypatch.setattr(webapp_main, "place_order", lambda **_k: "data_quality: stale quote")
    trade_id = _stage(client)
    body = client.post(f"/api/trades/{trade_id}/approve?confirm_live=true", json={"typed_ticker": "AAPL"}).json()
    assert body["ok"] is False
    assert body["data"]["blocked_by"] == "stale_data"
