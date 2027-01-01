"""Market-data auth leak: repeated calls must not grow threads or sessions."""

from __future__ import annotations

import threading

import pytest

import market_data


class _FakeSession:
    def __init__(self) -> None:
        self.thread: threading.Thread | None = None
        self.stop = threading.Event()

    def start(self) -> None:
        if self.thread is None:
            self.thread = threading.Thread(target=self.stop.wait, daemon=True)
            self.thread.start()

    def stop_refresh(self) -> None:
        self.stop.set()


class _FakeAuth:
    created = 0

    def __init__(self, skill_dir=None, auto_refresh=None) -> None:
        type(self).created += 1
        self.skill_dir = skill_dir
        self.market_session = _FakeSession()
        self.account_session = _FakeSession()

    def get_market_token(self) -> str:
        # Mirrors SchwabSession.get_access_token starting the refresh thread.
        self.market_session.start()
        return "token"

    def close(self) -> None:
        self.market_session.stop_refresh()
        self.account_session.stop_refresh()


class _Resp:
    status_code = 200

    def __init__(self) -> None:
        self.closed = 0

    def raise_for_status(self) -> None:
        return None

    def json(self):
        return {"candles": [], "AAPL": {"quote": {"lastPrice": 1.0}}}

    def close(self) -> None:
        self.closed += 1


@pytest.fixture(autouse=True)
def _reset_shared():
    market_data.reset_shared_market_auth()
    _FakeAuth.created = 0
    yield
    market_data.reset_shared_market_auth()


def _refresh_threads() -> int:
    return sum(1 for t in threading.enumerate() if t.daemon and t.is_alive() and t.name.startswith("Thread"))


def test_repeated_market_data_calls_share_one_auth(monkeypatch) -> None:
    monkeypatch.setattr(market_data, "DualSchwabAuth", _FakeAuth)
    monkeypatch.setattr(market_data, "_request_with_backoff", lambda *a, **k: _Resp())
    monkeypatch.setattr(market_data, "_maybe_polygon_quote_fallback", lambda ticker: (None, {}))

    before_threads = threading.active_count()
    seen_ids = set()
    for _ in range(25):
        auth = market_data.shared_market_auth()
        seen_ids.add(id(auth))
        auth.get_market_token()
        market_data.get_daily_history_with_meta("AAPL", days=30)
        market_data.get_current_quote_with_status("AAPL")
        market_data.get_intraday_history_with_meta("AAPL")
    after_threads = threading.active_count()

    assert _FakeAuth.created == 1
    assert len(seen_ids) == 1
    # One shared auth starts at most one refresh thread, however many calls run.
    assert after_threads - before_threads <= 1


def test_shared_auth_is_thread_safe(monkeypatch) -> None:
    monkeypatch.setattr(market_data, "DualSchwabAuth", _FakeAuth)
    ids: list[int] = []
    lock = threading.Lock()

    def worker() -> None:
        auth = market_data.shared_market_auth()
        with lock:
            ids.append(id(auth))

    threads = [threading.Thread(target=worker) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert _FakeAuth.created == 1
    assert len(set(ids)) == 1


def test_shared_http_session_is_reused_and_responses_closed(monkeypatch) -> None:
    monkeypatch.setattr(market_data, "DualSchwabAuth", _FakeAuth)
    monkeypatch.setattr(market_data, "_MARKET_RATE_LIMITER", None)
    responses: list[_Resp] = []
    sessions_used: list[int] = []

    class _Session:
        def request(self, method, url, **kwargs):
            sessions_used.append(id(self))
            resp = _Resp()
            responses.append(resp)
            return resp

    shared = _Session()
    monkeypatch.setattr(market_data, "_HTTP_SESSION", shared)
    monkeypatch.setattr(market_data, "_maybe_polygon_quote_fallback", lambda ticker: (None, {}))

    for _ in range(10):
        market_data.get_daily_history_with_meta("AAPL", days=30)
        market_data.get_current_quote_with_status("AAPL")

    assert len(responses) == 20
    assert set(sessions_used) == {id(shared)}
    assert all(resp.closed >= 1 for resp in responses)
    assert _FakeAuth.created == 1


def test_explicit_auth_is_still_honored(monkeypatch) -> None:
    monkeypatch.setattr(market_data, "DualSchwabAuth", _FakeAuth)
    monkeypatch.setattr(market_data, "_request_with_backoff", lambda *a, **k: _Resp())
    explicit = _FakeAuth()
    market_data.get_daily_history_with_meta("AAPL", days=30, auth=explicit)
    assert _FakeAuth.created == 1
    assert market_data._SHARED_MARKET_AUTH == {}
