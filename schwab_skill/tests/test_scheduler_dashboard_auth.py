"""Scheduled dashboard clients must authenticate with the dashboard's own secret."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import config
import operator_desk
from core import ops_automation
from core.dashboard_auth import dashboard_operator_key
from webapp import local_auth

SKILL = Path(__file__).resolve().parents[1]
BASE = "https://127.0.0.1:8182"
MOCK = "mock-local-operator-secret"


def _script(name: str):
    path = SKILL / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"test_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def local_secret(monkeypatch, tmp_path):
    for name in ("WEB_API_KEY", "WEB_LOCAL_OPERATOR_KEY", "ENV", "APP_ENV", "RENDER", "OPERATOR_DESK_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(config, "_load_env", lambda skill_dir=None: {})
    key = tmp_path / "local_operator_key"
    key.write_text(MOCK + "\n", encoding="utf-8")
    monkeypatch.setattr(local_auth, "LOCAL_OPERATOR_KEY_PATH", key)
    return key


@pytest.mark.raw_auth
def test_weekly_scan_uses_local_key_for_start_and_polling(local_secret, monkeypatch, tmp_path):
    app = FastAPI()
    app.add_middleware(local_auth.LocalOperatorAuthMiddleware)
    calls = []

    @app.get("/api/health")
    def health():
        return {"ok": True, "data": {}}

    @app.post("/api/scan")
    def start():
        return {"ok": True, "data": {"job_id": "job-1"}}

    @app.get("/api/scan/status")
    def status():
        return {"ok": True, "data": {"job_id": "job-1", "status": "completed", "signals": []}}

    with TestClient(app, base_url=BASE) as server:
        assert server.post("/api/scan").status_code == 401

        class Session:
            def request(self, method, url, params=None, json=None, timeout=None, verify=None, headers=None):
                calls.append((method, url.removeprefix(BASE), (headers or {}).get("X-API-Key")))
                return server.request(method, url, params=params, json=json, headers=headers)

            def close(self):
                pass

        monkeypatch.setattr(operator_desk.requests, "Session", Session)
        monkeypatch.setattr(config, "get_weekly_scan_desk_enabled", lambda skill_dir: True)
        monkeypatch.setattr(config, "get_scan_quality_artifact_enabled", lambda skill_dir: False)
        monkeypatch.setattr(config, "get_operator_desk_base_url", lambda skill_dir=None: BASE)
        result = ops_automation.run_weekly_scan_desk(
            tmp_path,
            notify=False,
            data_quality={"data_quality": "ok", "reasons": []},
            timeout_s=30,
        )

    assert result["ok"] is True, result
    assert result["job_id"] == "job-1"
    assert calls == [
        ("GET", "/api/health", MOCK),
        ("POST", "/api/scan", MOCK),
        ("GET", "/api/scan/status", MOCK),
    ]


@pytest.mark.raw_auth
def test_other_scheduled_clients_share_local_key(local_secret, monkeypatch, tmp_path):
    captured = []
    monkeypatch.setattr(config, "get_operator_desk_mode", lambda skill_dir: "shadow")
    monkeypatch.setattr(config, "get_operator_desk_base_url", lambda skill_dir=None: BASE)
    monkeypatch.setattr(operator_desk, "run_operator_desk", lambda tools, **kw: captured.append(tools) or {})
    operator_desk.run_scheduled_desk(tmp_path)
    assert captured[0].api_key == MOCK

    inspect = _script("inspect_effective_config")
    monkeypatch.setattr(inspect, "read_env_file", lambda path: {})
    assert inspect._operator_key(tmp_path) == MOCK

    weekend = _script("run_weekend_backtest_campaign")
    hypothesis = _script("run_hypothesis_cards")
    monkeypatch.setattr(hypothesis, "bootstrap_dotenv_into_environ", lambda skill_dir: [])
    monkeypatch.setattr(hypothesis, "_weekend_module", lambda: weekend)

    class Recorder:
        def __init__(self, base_url, api_key):
            captured.append(api_key)

        def list_runs(self, limit):
            raise RuntimeError("stop after constructing client")

    monkeypatch.setattr(weekend, "DashboardClient", Recorder)
    assert hypothesis._enqueue_ready(BASE) == 1
    assert captured[-1] == MOCK

    cli = _script("run_operator_desk")
    monkeypatch.setattr("sys.argv", ["run_operator_desk.py", "--no-scan"])
    monkeypatch.setattr(cli, "run_operator_desk", lambda tools, **kw: captured.append(tools) or {})
    cli.main()
    assert captured[-1].api_key == MOCK


@pytest.mark.raw_auth
def test_cookie_authenticated_dashboard_desk_uses_local_key(local_secret, monkeypatch, tmp_path):
    from webapp.routes import operator_desk as route

    app = FastAPI()
    app.add_middleware(local_auth.LocalOperatorAuthMiddleware)
    app.include_router(route.router)
    captured = []

    class ImmediateThread:
        def __init__(self, target, args, **kwargs):
            self.target, self.args = target, args

        def start(self):
            captured.append(self.args)

    monkeypatch.setattr(route.threading, "Thread", ImmediateThread)
    monkeypatch.setattr(config, "get_operator_desk_base_url", lambda skill_dir=None: BASE)
    token = local_auth.issue_session_token(MOCK)
    with TestClient(app, base_url=BASE) as client:
        assert client.post("/api/operator-desk/run", json={}).status_code == 401
        client.cookies.set(local_auth.SESSION_COOKIE, token)
        response = client.post("/api/operator-desk/run", json={})
    assert response.status_code == 200, response.text
    assert captured[0][3] == MOCK


@pytest.mark.raw_auth
def test_shared_key_precedence_rotation_and_missing_key(local_secret, monkeypatch, tmp_path):
    assert dashboard_operator_key(BASE, tmp_path) == MOCK
    local_secret.write_text("mock-rotated-secret\n", encoding="utf-8")
    assert ops_automation._dashboard_tools(tmp_path).api_key == "mock-rotated-secret"

    monkeypatch.setattr(config, "_load_env", lambda skill_dir=None: {"WEB_LOCAL_OPERATOR_KEY": "mock-file-override"})
    assert dashboard_operator_key(BASE, tmp_path) == "mock-file-override"
    monkeypatch.setattr(config, "_load_env", lambda skill_dir=None: {"WEB_API_KEY": "mock-dotenv-key"})
    assert dashboard_operator_key(BASE, tmp_path) == "mock-dotenv-key"
    monkeypatch.setattr(config, "_load_env", lambda skill_dir=None: {})

    monkeypatch.setenv("WEB_LOCAL_OPERATOR_KEY", "mock-env-override")
    assert dashboard_operator_key(BASE, tmp_path) == "mock-env-override"
    monkeypatch.setenv("WEB_API_KEY", "mock-explicit-key")
    assert dashboard_operator_key(BASE, tmp_path) == "mock-explicit-key"
    monkeypatch.delenv("WEB_API_KEY")
    monkeypatch.delenv("WEB_LOCAL_OPERATOR_KEY")

    assert dashboard_operator_key("https://example.com", tmp_path) == ""
    monkeypatch.setenv("ENV", "production")
    assert dashboard_operator_key(BASE, tmp_path) == ""
    monkeypatch.delenv("ENV")

    local_secret.unlink()
    assert dashboard_operator_key(BASE, tmp_path) == ""
    assert not local_secret.exists()
