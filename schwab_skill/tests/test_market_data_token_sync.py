"""Shared market-data auth follows external token writes and serializes refreshes."""

from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet

import market_data
import schwab_auth as sa


def _store(path, access, refresh="refresh-1", age_seconds=0):
    key = sa._get_encryption_key("market-secret")
    payload = {
        "access_token": access,
        "refresh_token": refresh,
        "_last_refresh_at": (datetime.now(timezone.utc) - timedelta(seconds=age_seconds)).isoformat(),
    }
    path.write_bytes(Fernet(key).encrypt(json.dumps(payload).encode()))


@pytest.fixture
def shared(tmp_path, monkeypatch):
    monkeypatch.setenv(sa.KEY_ENV_VAR, Fernet.generate_key().decode())
    monkeypatch.setenv("SCHWAB_AUTO_REFRESH", "0")
    monkeypatch.setenv("SCHWAB_TOKEN_DIR", str(tmp_path))
    monkeypatch.setenv("SCHWAB_MARKET_APP_KEY", "market-key")
    monkeypatch.setenv("SCHWAB_MARKET_APP_SECRET", "market-secret")
    monkeypatch.setattr(sa, "refresh_tokens", lambda *a, **k: pytest.fail("unexpected token refresh"))
    market_data.reset_shared_market_auth()
    path = tmp_path / "tokens_market.enc"
    _store(path, "access-1")
    auth = market_data.shared_market_auth(tmp_path)
    yield auth, path
    market_data.reset_shared_market_auth()


def test_shared_auth_reloads_external_token_writes(shared):
    auth, path = shared
    assert auth.get_market_token() == "access-1"
    _store(path, "access-2", "refresh-2")
    assert auth.get_market_token() == "access-2"

    # A partial write keeps the current token and is retried later.
    path.write_bytes(b"partial")
    assert auth.get_market_token() == "access-2"
    _store(path, "access-3", "refresh-3")
    assert auth.get_market_token() == "access-3"
    assert not auth.account_session._token_sync_enabled


def test_concurrent_401_refreshes_once(shared, monkeypatch):
    auth, path = shared
    assert auth.get_market_token() == "access-1"
    calls = []
    lock = threading.Lock()

    def fake_refresh(client_id, client_secret, refresh_token):
        with lock:
            calls.append(refresh_token)
        time.sleep(0.05)
        return {"access_token": "access-2", "refresh_token": "refresh-2"}

    monkeypatch.setattr(sa, "refresh_tokens", fake_refresh)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: auth.market_session._refresh_synced("access-1"), range(8)))
    assert all(results)
    assert calls == ["refresh-1"]
    assert auth.get_market_token() == "access-2"


def test_401_uses_newer_saved_token_without_refresh(shared, monkeypatch):
    auth, path = shared
    requests_seen = []

    class Resp:
        def __init__(self, status):
            self.status_code = status

        def close(self):
            pass

    def fake_http(method, url, **kwargs):
        header = kwargs["headers"]["Authorization"]
        requests_seen.append(header)
        if len(requests_seen) == 1:
            _store(path, "access-2", "refresh-2")
            return Resp(401)
        return Resp(200)

    monkeypatch.setattr(market_data, "_http_request", fake_http)
    monkeypatch.setattr(market_data, "_MARKET_RATE_LIMITER", None)
    monkeypatch.setattr(
        type(market_data.schwab_circuit), "connection_stable", property(lambda self: True), raising=False
    )
    monkeypatch.setattr(market_data.schwab_circuit, "record_success", lambda *a, **k: None)
    monkeypatch.setattr(market_data, "_emit_obs", lambda *a, **k: None)

    resp = market_data._request_with_backoff(auth, "GET", "https://example.invalid/quotes")
    assert resp.status_code == 200
    assert requests_seen == ["Bearer access-1", "Bearer access-2"]


def test_background_refresh_adopts_or_uses_latest_saved_token(shared, monkeypatch):
    auth, path = shared
    auth.get_market_token()
    _store(path, "access-2", "refresh-2", age_seconds=120)
    wait = auth.market_session._synced_background_refresh()
    assert 0 < wait <= sa.REFRESH_INTERVAL_SEC - 120 + 5
    assert auth.get_market_token() == "access-2"

    _store(path, "access-2", "refresh-2", age_seconds=sa.REFRESH_INTERVAL_SEC + 1)
    calls = []

    def fake_refresh(client_id, client_secret, refresh_token):
        calls.append(refresh_token)
        return {"access_token": "access-3", "refresh_token": "refresh-3"}

    monkeypatch.setattr(sa, "refresh_tokens", fake_refresh)
    assert auth.market_session._synced_background_refresh() == sa.REFRESH_INTERVAL_SEC
    assert calls == ["refresh-2"]
    assert auth.get_market_token() == "access-3"


def test_concurrent_first_access_starts_one_refresh_thread(shared, monkeypatch):
    auth, path = shared
    started = []
    monkeypatch.setattr(auth.market_session, "_start_refresh", lambda: started.append(1))
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: auth.get_market_token(), range(16)))
    assert results == ["access-1"] * 16
    assert started == [1]
