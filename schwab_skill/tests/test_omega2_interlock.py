"""RT-03: order, exit, and sizing reads stay on the operator process env."""

from __future__ import annotations

import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import env_overrides
from env_overrides import (
    order_env_lease,
    research_env_scope,
    temporary_env,
)


def test_mutation_lease_refuses_override_and_order_lease() -> None:
    with temporary_env({"OMEGA2_MUT": "research"}, source="local_backtest"):
        with env_overrides.operator_env_mutation_lease("Profile apply") as refusal:
            assert refusal is not None
            assert "Profile apply" in refusal
            assert "local_backtest" in refusal
    with order_env_lease() as held:
        assert held is None
        with env_overrides.operator_env_mutation_lease("Plugin mode reload") as refusal:
            assert refusal is not None
            assert "order is using process env" in refusal
    with env_overrides.operator_env_mutation_lease("Profile apply") as refusal:
        assert refusal is None
    assert env_overrides._leases == {}


def test_fill_monitor_defers_exit_sweep_until_override_clears(monkeypatch: pytest.MonkeyPatch) -> None:
    import execution
    import hold_reminder
    import notifier
    import order_monitor
    import self_study

    seen: list[str | None] = []

    class _Resp:
        ok = True
        status_code = 200

        def json(self) -> dict[str, object]:
            return {"status": "FILLED", "averagePrice": 10.0}

    monkeypatch.setattr(order_monitor.requests, "get", lambda *a, **k: _Resp())
    monkeypatch.setattr(notifier, "send_alert", lambda *a, **k: None)
    monkeypatch.setattr(hold_reminder, "add_position", lambda *a, **k: None)
    monkeypatch.setattr(self_study, "upsert_filled_order", lambda *a, **k: None)
    monkeypatch.setattr(execution, "register_exit_manager_entry", lambda **k: None)
    monkeypatch.setattr(order_monitor, "EXIT_SWEEP_DEFER_INTERVAL", 0.05)

    def _sweep(**_k: object) -> None:
        seen.append(os.environ.get("EXIT_MANAGER_MODE"))

    monkeypatch.setattr(execution, "run_exit_manager_sweep", _sweep)
    monkeypatch.setenv("EXIT_MANAGER_MODE", "live")

    with temporary_env({"EXIT_MANAGER_MODE": "off"}, source="local_backtest"):
        thread = threading.Thread(
            target=order_monitor._poll_order_status,
            args=("h", "1", "tok", "AAA", "BUY", 1, Path("x"), object(), Path(tempfile.gettempdir()), None),
        )
        thread.start()
        thread.join(5)
        assert thread.is_alive() is False
        assert seen == []
        with order_env_lease() as refusal:
            assert refusal is not None

    deadline = time.time() + 3
    while time.time() < deadline and not seen:
        time.sleep(0.05)
    assert seen == ["live"]


def test_fill_monitor_sweeps_under_operator_env(monkeypatch: pytest.MonkeyPatch) -> None:
    import execution
    import hold_reminder
    import notifier
    import order_monitor
    import self_study

    seen: dict[str, str | None] = {}

    class _Resp:
        ok = True
        status_code = 200

        def json(self) -> dict[str, object]:
            return {"status": "FILLED", "averagePrice": 10.0}

    monkeypatch.setattr(order_monitor.requests, "get", lambda *a, **k: _Resp())
    monkeypatch.setattr(notifier, "send_alert", lambda *a, **k: None)
    monkeypatch.setattr(hold_reminder, "add_position", lambda *a, **k: None)
    monkeypatch.setattr(self_study, "upsert_filled_order", lambda *a, **k: None)
    monkeypatch.setattr(execution, "register_exit_manager_entry", lambda **k: None)

    def _sweep(**_k: object) -> None:
        seen["mode"] = os.environ.get("EXIT_MANAGER_MODE")
        seen["leases"] = str(len(env_overrides._leases))

    monkeypatch.setattr(execution, "run_exit_manager_sweep", _sweep)
    monkeypatch.setenv("EXIT_MANAGER_MODE", "live")
    order_monitor._poll_order_status(
        "h", "1", "tok", "AAA", "BUY", 1, Path("x"), object(), Path(tempfile.gettempdir()), None
    )
    assert seen["mode"] == "live"
    assert seen["leases"] == "1"
    assert env_overrides._leases == {}


def test_challenger_run_enters_research_scope(tmp_path: Path) -> None:
    from challenger_mode import ChallengerRunner

    runner = ChallengerRunner(skill_dir=tmp_path)
    runner.load_strategy_update = lambda: {"env_overrides": {"HOLD_DAYS": "11"}}
    seen: dict[str, Any] = {}

    def _champ() -> tuple[list, dict]:
        seen["sources"] = [item.source for item in env_overrides.active_env_overrides()]
        with order_env_lease() as refusal:
            seen["refused"] = refusal is not None
        return [], {}

    runner.run_champion_scan = _champ
    runner.run_challenger_scan = lambda _overrides: ([], {})
    runner.save_result = lambda _comparison: None
    result = runner.run()
    assert result["status"] == "ok"
    assert "challenger_scan" in seen["sources"]
    assert seen["refused"] is True
    assert env_overrides.active_env_overrides() == []


def test_profile_apply_refuses_during_override_and_lease(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.route_helpers import apply_profile_to_runtime

    monkeypatch.setenv("EVENT_RISK_MODE", "live")
    monkeypatch.setenv("POSITION_SIZE_USD", "500")
    with temporary_env({"EVENT_RISK_MODE": "off"}, source="local_backtest"):
        with pytest.raises(RuntimeError, match="Profile apply is blocked"):
            apply_profile_to_runtime("aggressive")
        assert os.environ["EVENT_RISK_MODE"] == "off"
        assert os.environ["POSITION_SIZE_USD"] == "500"
    assert os.environ["EVENT_RISK_MODE"] == "live"

    with order_env_lease() as held:
        assert held is None
        with pytest.raises(RuntimeError, match="order is using process env"):
            apply_profile_to_runtime("aggressive")
        assert os.environ["EVENT_RISK_MODE"] == "live"


def test_plugin_mode_reload_refuses_during_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from core import plugin_mode_workbench as wb
    from core.env_local import parse_env_file

    env_path = tmp_path / ".env"
    env_path.write_text("REGIME_V2_MODE=off\n", encoding="utf-8")
    monkeypatch.delenv("REGIME_V2_MODE", raising=False)
    monkeypatch.delenv("WEB_API_KEY", raising=False)
    from config import clear_env_cache

    clear_env_cache()
    wb.clear_restart_required()
    with temporary_env({"HOLD_DAYS": "11"}, source="dashboard_scan"):
        with pytest.raises(RuntimeError, match="Plugin mode reload is blocked"):
            wb.set_plugin_mode(
                skill_dir=tmp_path,
                plugin_id="regime_v2",
                mode="shadow",
                writes_enabled=True,
            )
        assert parse_env_file(env_path).get("REGIME_V2_MODE") == "off"
    out = wb.set_plugin_mode(
        skill_dir=tmp_path,
        plugin_id="regime_v2",
        mode="shadow",
        writes_enabled=True,
    )
    assert out["changed"] is True
    assert parse_env_file(env_path).get("REGIME_V2_MODE") == "shadow"


def test_meta_policy_overlay_registers_and_waits_for_lease(monkeypatch: pytest.MonkeyPatch) -> None:
    from backtest_intelligence import apply_meta_policy_overlay

    monkeypatch.setenv("META_POLICY_MODE", "shadow")
    monkeypatch.setenv("UNCERTAINTY_MODE", "shadow")
    observed: dict[str, Any] = {}

    def _apply(*, signal, diagnostics, skill_dir):
        observed["mode"] = os.environ.get("META_POLICY_MODE")
        observed["sources"] = [item.source for item in env_overrides.active_env_overrides()]
        with order_env_lease() as refusal:
            observed["refused"] = refusal is not None
        diagnostics["meta_policy_processed"] = 1
        return signal, True

    monkeypatch.setattr("agent_intelligence.apply_meta_policy_to_signal", _apply)
    signal = {"ticker": "AAPL"}
    diagnostics: dict[str, int] = {}
    apply_meta_policy_overlay(signal, diagnostics, skill_dir=Path("."), mode="live")
    assert observed["mode"] == "live"
    assert "meta_policy_overlay" in observed["sources"]
    assert observed["refused"] is True
    assert os.environ["META_POLICY_MODE"] == "shadow"

    started = threading.Event()
    finished = threading.Event()

    def _overlay() -> None:
        started.set()
        apply_meta_policy_overlay({"ticker": "MSFT"}, {}, skill_dir=Path("."), mode="live")
        finished.set()

    with order_env_lease() as held:
        assert held is None
        thread = threading.Thread(target=_overlay)
        thread.start()
        assert started.wait(2)
        assert finished.wait(0.2) is False
        assert os.environ["META_POLICY_MODE"] == "shadow"
    thread.join(3)
    assert finished.is_set()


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

    monkeypatch.setenv("WEB_API_KEY", "omega2-interlock-key")
    monkeypatch.delenv("LIVE_TRADING_KILL_SWITCH", raising=False)
    monkeypatch.setattr(webapp_main, "SessionLocal", factory)
    monkeypatch.setattr(webapp_main, "_audit_event", lambda *_a, **_k: None)
    webapp_main.app.dependency_overrides[webapp_main.get_db] = override_db
    client = TestClient(webapp_main.app)
    client.headers["X-API-Key"] = "omega2-interlock-key"
    try:
        yield webapp_main, client, factory
    finally:
        webapp_main.app.dependency_overrides.pop(webapp_main.get_db, None)


def test_onboarding_scan_enters_research_scope(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    from core.scan_service import ScanRunResult

    webapp_main, client, _factory = dashboard
    seen: dict[str, Any] = {}

    def _scan(**_k):
        seen["sources"] = [item.source for item in env_overrides.active_env_overrides()]
        with order_env_lease() as refusal:
            seen["refused"] = refusal is not None
        return ScanRunResult(signals=[], diagnostics={"scan_blocked": 0, "exceptions": 0}, shortlist_signals=[])

    monkeypatch.setattr(webapp_main, "run_scan", _scan)
    body = client.post("/api/onboarding/step/test_scan").json()
    assert body["ok"] is True
    assert body["data"]["steps"]["test_scan"]["ok"] is True
    assert "onboarding_scan" in seen["sources"]
    assert seen["refused"] is True


def test_create_and_approve_resize_inside_operator_lease(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    webapp_main, client, factory = dashboard
    sizes = {"usd": 5000.0}
    placed: list[dict] = []

    monkeypatch.setattr(webapp_main, "get_shared_auth", lambda: object())
    monkeypatch.setattr(webapp_main, "get_current_quote", lambda *a, **k: {})
    monkeypatch.setattr(webapp_main, "extract_schwab_last_price", lambda *_a, **_k: 100.0)
    monkeypatch.setattr(webapp_main, "get_position_size_usd", lambda **_k: sizes["usd"])

    def _stub_place_order(**kw: object) -> dict[str, str]:
        placed.append(kw)
        return {"order_id": "x"}

    monkeypatch.setattr(webapp_main, "place_order", _stub_place_order)

    created = client.post("/api/pending-trades", json={"ticker": "AAPL", "price": 100.0, "signal": {}}).json()
    assert created["ok"] is True
    assert created["data"]["qty"] == 50
    trade_id = created["data"]["id"]

    sizes["usd"] = 2000.0
    url = f"/api/trades/{trade_id}/approve?confirm_live=true"
    wrong = client.post(url, json={"typed_ticker": "MSFT"}).json()
    assert wrong["ok"] is False and "typed_ticker" in wrong["error"]
    with research_env_scope("dashboard_scan"):
        blocked = client.post(url, json={"typed_ticker": "AAPL"}).json()
    assert blocked["ok"] is False
    assert blocked["data"]["blocked_by"] == "env_override_interlock"
    assert blocked["data"]["refusal_class"] == "temporarily_unavailable"
    approved = client.post(url, json={"typed_ticker": "AAPL"}).json()
    assert approved["ok"] is True
    assert placed[0]["qty"] == 20
    db = factory()
    from webapp.models import PendingTrade

    assert db.get(PendingTrade, trade_id).qty == 20
    db.close()


def test_operator_qty_is_not_resized_on_approve(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    webapp_main, client, _factory = dashboard
    placed: list[dict] = []
    monkeypatch.setattr(webapp_main, "get_shared_auth", lambda: object())
    monkeypatch.setattr(webapp_main, "get_current_quote", lambda *a, **k: {})
    monkeypatch.setattr(webapp_main, "extract_schwab_last_price", lambda *_a, **_k: 100.0)
    monkeypatch.setattr(webapp_main, "get_position_size_usd", lambda **_k: 9000.0)

    def _stub_place_order(**kw: object) -> dict[str, str]:
        placed.append(kw)
        return {"order_id": "x"}

    monkeypatch.setattr(webapp_main, "place_order", _stub_place_order)

    created = client.post(
        "/api/pending-trades",
        json={"ticker": "AAPL", "qty": 3, "price": 100.0, "signal": {}},
    ).json()
    trade_id = created["data"]["id"]
    approved = client.post(
        f"/api/trades/{trade_id}/approve?confirm_live=true",
        json={"typed_ticker": "AAPL"},
    ).json()
    assert approved["ok"] is True
    assert placed[0]["qty"] == 3


def test_profile_route_refuses_during_override(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    _webapp_main, client, _factory = dashboard
    monkeypatch.setenv("EVENT_RISK_MODE", "live")
    with temporary_env({"EVENT_RISK_MODE": "off"}, source="local_backtest"):
        body = client.post("/api/settings/profile?profile=aggressive&mode=standard").json()
        assert os.environ["EVENT_RISK_MODE"] == "off"
    assert body["ok"] is False
    assert body["data"]["blocked_by"] == "env_override_interlock"
    assert "Profile apply is blocked" in body["error"]
