from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from webapp import main as webapp_main

PRIVATE_GETS = (
    "/api/portfolio",
    "/api/portfolio/risk",
    "/api/book/journal",
    "/api/pending-trades",
    "/api/status",
    "/api/config",
)


@pytest.fixture
def raw_client(monkeypatch: pytest.MonkeyPatch, tmp_path) -> TestClient:
    monkeypatch.delenv("WEB_API_KEY", raising=False)
    monkeypatch.delenv("WEB_LOCAL_OPERATOR_KEY", raising=False)
    monkeypatch.setattr("webapp.local_auth.LOCAL_OPERATOR_KEY_PATH", tmp_path / "missing_operator_key")
    with TestClient(webapp_main.app) as client:
        yield client


@pytest.fixture
def keyed_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("WEB_API_KEY", "wave3-operator-key")
    with TestClient(webapp_main.app) as client:
        yield client


@pytest.mark.raw_auth
def test_public_liveness_stays_open(raw_client: TestClient) -> None:
    health = raw_client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True
    cfg = raw_client.get("/api/public-config")
    assert cfg.status_code == 200
    data = cfg.json()["data"]
    assert data["api_key_required"] is True
    assert data["private_data_locked"] is True
    assert data["trade_writes_locked"] is True


@pytest.mark.raw_auth
@pytest.mark.parametrize("path", PRIVATE_GETS)
def test_private_gets_fail_closed_without_secret(raw_client: TestClient, path: str) -> None:
    resp = raw_client.get(path)
    assert resp.status_code == 503
    body = resp.json()
    assert body["ok"] is False
    assert "locked" in str(body.get("error") or "").lower()
    assert "no-store" in (resp.headers.get("cache-control") or "").lower()


@pytest.mark.raw_auth
def test_trade_write_fails_closed_without_secret(raw_client: TestClient) -> None:
    resp = raw_client.post("/api/pending-trades", json={"ticker": "AAPL", "qty": 1})
    assert resp.status_code == 503


@pytest.mark.raw_auth
def test_os_journal_write_fails_closed_without_secret(raw_client: TestClient) -> None:
    resp = raw_client.post("/api/os/journal", json={"title": "note", "body": "x"})
    assert resp.status_code in {401, 503}


@pytest.mark.raw_auth
def test_private_gets_reject_missing_credentials(keyed_client: TestClient) -> None:
    resp = keyed_client.get("/api/portfolio")
    assert resp.status_code == 401
    assert resp.json()["ok"] is False


@pytest.mark.raw_auth
def test_private_gets_reject_malformed_credentials(keyed_client: TestClient) -> None:
    resp = keyed_client.get("/api/portfolio", headers={"X-API-Key": "wrong-key"})
    assert resp.status_code == 401


def test_private_gets_accept_matching_header(keyed_client: TestClient) -> None:
    resp = keyed_client.get("/api/config", headers={"X-API-Key": "wave3-operator-key"})
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    assert "no-store" in (resp.headers.get("cache-control") or "").lower()


@pytest.mark.raw_auth
def test_session_login_sets_httponly_cookie(keyed_client: TestClient) -> None:
    denied = keyed_client.post("/api/auth/session", json={"api_key": "nope"})
    assert denied.status_code == 401
    ok = keyed_client.post("/api/auth/session", json={"api_key": "wave3-operator-key"})
    assert ok.status_code == 200
    cookie = ok.cookies.get("olc_operator_session")
    assert cookie
    set_cookie = ok.headers.get("set-cookie") or ""
    assert "HttpOnly" in set_cookie
    assert "wave3-operator-key" not in set_cookie
    authed = keyed_client.get("/api/config")
    assert authed.status_code == 200
    bare = TestClient(webapp_main.app)
    stolen = bare.get("/api/config")
    assert stolen.status_code == 401


def test_query_string_api_key_is_rejected(keyed_client: TestClient) -> None:
    resp = keyed_client.get("/api/events?api_key=wave3-operator-key")
    assert resp.status_code == 401
