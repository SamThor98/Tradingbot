"""Omega II Position Intel: cache isolation, background research, hydration."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.position_intel import IntelCancelled, build_position_intel
from webapp import position_intel_service as svc
from webapp.routes import position_intel as pi

HEADERS = {"X-API-Key": "omega2-key"}


def _ctx(**over: str) -> svc.IntelContext:
    base = svc.IntelContext("op-a", "acct-a", "read", "cfg-1", "model-1")
    return replace(base, **over)


def _payload(tag: str = "A") -> dict[str, Any]:
    return {
        "conviction": [{"ticker": tag, "composite": 1.0, "signal": "BUY"}],
        "volatility": [],
        "options_setup": [],
        "covered_calls": [],
        "summary": {"positions": 1},
        "garch_params": {},
        "data_quality": [],
        "meta": {"computed_at": svc.iso(time.time()), "cache_ttl_sec": 300, "tag": tag},
    }


def _frame(seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    closes = 100 * np.exp(np.cumsum(rng.normal(0.001, 0.015, 260)))
    return pd.DataFrame(
        {"open": closes, "high": closes * 1.01, "low": closes * 0.99, "close": closes, "volume": 1e6},
        index=pd.date_range("2025-01-02", periods=len(closes), freq="B"),
    )


def _chain(spot: float) -> dict[str, Any]:
    def c(delta: float, bid: float) -> dict[str, Any]:
        return {
            "bid": bid,
            "ask": bid + 0.1,
            "delta": delta,
            "volatility": 30.0,
            "daysToExpiration": 14,
            "openInterest": 900,
            "quoteTimeInLong": 1_767_000_000_000,
        }

    return {
        "callExpDateMap": {
            "2026-01-16:14": {
                str(round(spot * 1.02, 2)): [c(0.41, 2.0)],
                str(round(spot * 1.08, 2)): [c(0.25, 1.0)],
            }
        }
    }


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> Iterator[svc.IntelService]:
    s = svc.IntelService(job_workers=2, max_jobs=4, provider_workers=3)
    monkeypatch.setattr(svc, "_SERVICE", s)
    yield s
    s.reset()


@pytest.fixture
def client(service: svc.IntelService, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> TestClient:
    monkeypatch.setenv("WEB_API_KEY", "omega2-key")
    monkeypatch.setenv("SCHWAB_TOKEN_DIR", str(tmp_path))
    monkeypatch.setattr(pi, "SKILL_DIR", tmp_path)
    (tmp_path / "tokens_account.enc").write_bytes(b"account-one")
    app = FastAPI()
    app.include_router(pi.router)
    return TestClient(app)


def _wait(job: svc.IntelJob) -> None:
    assert job.done_event.wait(10)


# --------------------------------------------------------------------------- #
# Isolation
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("field", ["operator", "account", "permission_scope", "research_config", "model_version"])
def test_payload_cache_isolated_on_every_context_dimension(service: svc.IntelService, field: str) -> None:
    a = _ctx()
    b = _ctx(**{field: "other"})
    out = pi.serve_intel(a, pi.PORTFOLIO, lambda: _payload("A"))
    assert out["meta"]["tag"] == "A"
    assert service.cached(b, pi.PORTFOLIO) == (None, "miss")
    other = pi.serve_intel(b, pi.PORTFOLIO, lambda: _payload("B"))
    assert other["meta"]["tag"] == "B"
    assert other["meta"]["cache_hit"] is False
    assert pi.serve_intel(a, pi.PORTFOLIO, lambda: _payload("X"))["meta"]["tag"] == "A"


def test_cache_key_includes_security_and_data_timestamp(service: svc.IntelService) -> None:
    ctx = _ctx()
    pi.serve_intel(ctx, "AAPL", lambda: _payload("AAPL"))
    assert service.cached(ctx, "MSFT")[0] is None
    entry, _ = service.cached(ctx, "AAPL")
    assert entry is not None
    assert service.store.get(entry.key) is entry
    assert service.store.get(replace(entry.key, data_timestamp="1999-01-01")) is None


def test_context_requires_every_dimension() -> None:
    with pytest.raises(ValueError):
        _ctx(operator="")


def test_route_isolates_actors_and_relinked_accounts(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[int] = []

    def compute() -> dict[str, Any]:
        calls.append(1)
        return _payload(f"T{len(calls)}")

    monkeypatch.setattr(pi, "_compute_payload", compute)
    first = client.get("/api/position-intel", headers={**HEADERS, "X-User": "alice"}).json()["data"]
    again = client.get("/api/position-intel", headers={**HEADERS, "X-User": "alice"}).json()["data"]
    assert again["meta"]["cache_hit"] is True
    bob = client.get("/api/position-intel", headers={**HEADERS, "X-User": "bob"}).json()["data"]
    assert bob["meta"]["cache_hit"] is False
    assert bob["meta"]["tag"] != first["meta"]["tag"]

    (tmp_path / "tokens_account.enc").write_bytes(b"account-two-relinked")
    relinked = client.get("/api/position-intel", headers={**HEADERS, "X-User": "alice"}).json()["data"]
    assert relinked["meta"]["cache_hit"] is False
    assert len(calls) == 3


def test_route_isolates_research_config(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pi, "_compute_payload", lambda: _payload())
    monkeypatch.setenv("OPTIONS_INTEL_MODE", "live")
    client.get("/api/position-intel", headers=HEADERS)
    monkeypatch.setenv("OPTIONS_INTEL_MODE", "off")
    out = client.get("/api/position-intel", headers=HEADERS).json()["data"]
    assert out["meta"]["cache_hit"] is False


def test_jobs_cannot_be_read_or_cancelled_across_contexts(service: svc.IntelService) -> None:
    gate = threading.Event()
    a, b = _ctx(), _ctx(operator="op-b")
    job, _ = service.submit(a, pi.PORTFOLIO, lambda: (gate.wait(5), _payload())[1], subscriber="s1")
    try:
        assert service.find_job(b, pi.PORTFOLIO, job.job_id) is None
        assert service.cancel(b, job.request_id, job.job_id, "s1") == "not_found"
        with pytest.raises(LookupError):
            pi.serve_intel(b, pi.PORTFOLIO, lambda: _payload(), hydrate=True, job_id=job.job_id)
        assert not job.cancelled()
    finally:
        gate.set()
    _wait(job)


def test_feature_cache_is_scoped_and_content_addressed(service: svc.IntelService) -> None:
    df = _frame()
    calls: list[int] = []

    def compute() -> dict[str, Any]:
        calls.append(1)
        return {"v": [1]}

    a = _ctx()
    first = service.features.feature(a, "conviction", "AAA", df, compute)
    first["v"].append(2)
    assert service.features.feature(a, "conviction", "AAA", df, compute) == {"v": [1]}
    assert len(calls) == 1
    service.features.feature(_ctx(operator="op-b"), "conviction", "AAA", df, compute)
    assert len(calls) == 2
    changed = df.copy()
    changed.iloc[-1, changed.columns.get_loc("close")] += 1.0
    service.features.feature(a, "conviction", "AAA", changed, compute)
    assert len(calls) == 3


def test_served_payload_is_a_copy(service: svc.IntelService) -> None:
    ctx = _ctx()
    out = pi.serve_intel(ctx, pi.PORTFOLIO, lambda: _payload())
    out["conviction"].clear()
    assert pi.serve_intel(ctx, pi.PORTFOLIO, lambda: _payload())["conviction"]


def test_caches_are_bounded() -> None:
    cache = svc.BoundedCache(3, max_bytes=100)
    for i in range(10):
        cache.put(i, i, 10)
    assert len(cache) == 3 and cache.get(0) is None and cache.get(9) == 9
    assert cache.put("huge", 1, 1000) is False
    cache.put("big", 1, 95)
    assert cache.stats()["bytes"] <= 100

    store = svc.PayloadStore(max_entries=2)
    for i in range(5):
        key = svc.IntelCacheKey(_ctx(operator=f"op{i}"), pi.PORTFOLIO, "t")
        store.put(svc.PayloadEntry(key, _payload(), time.time(), i))
    assert store.stats()["entries"] == 2


# --------------------------------------------------------------------------- #
# Jobs
# --------------------------------------------------------------------------- #
def test_concurrent_requests_share_one_job(service: svc.IntelService) -> None:
    gate = threading.Event()
    calls: list[int] = []

    def compute() -> dict[str, Any]:
        calls.append(1)
        gate.wait(5)
        return _payload()

    ctx = _ctx()
    one = pi.serve_intel(ctx, pi.PORTFOLIO, compute, hydrate=True, subscriber="a")
    two = pi.serve_intel(ctx, pi.PORTFOLIO, compute, hydrate=True, subscriber="b")
    assert one["research"]["job_id"] == two["research"]["job_id"]
    assert one["research"]["request_id"] == svc.request_identity(ctx, pi.PORTFOLIO)
    gate.set()
    job = service.find_job(ctx, pi.PORTFOLIO, one["research"]["job_id"])
    assert job is not None
    _wait(job)
    assert len(calls) == 1


def test_job_queue_and_workers_are_bounded(service: svc.IntelService) -> None:
    gate = threading.Event()
    running = {"now": 0, "peak": 0}
    lock = threading.Lock()

    def compute() -> dict[str, Any]:
        with lock:
            running["now"] += 1
            running["peak"] = max(running["peak"], running["now"])
        gate.wait(5)
        with lock:
            running["now"] -= 1
        return _payload()

    jobs = [service.submit(_ctx(), f"T{i}", compute)[0] for i in range(4)]
    with pytest.raises(svc.IntelBusy):
        service.submit(_ctx(), "T9", compute)
    time.sleep(0.1)
    gate.set()
    for job in jobs:
        _wait(job)
    assert running["peak"] <= 2
    assert service.stats()["active_jobs"] == 0


def test_cancel_only_when_last_subscriber_leaves(service: svc.IntelService) -> None:
    gate = threading.Event()
    ctx = _ctx()
    job, _ = service.submit(ctx, "AAA", lambda: (gate.wait(5), _payload())[1], subscriber="a")
    service.submit(ctx, "AAA", lambda: _payload(), subscriber="b")
    assert service.cancel(ctx, job.request_id, job.job_id, "a") == "detached"
    assert not job.cancelled()
    assert service.cancel(ctx, job.request_id, job.job_id, "b") == "cancelled"
    gate.set()
    _wait(job)
    assert job.status == "cancelled"
    assert service.cached(ctx, "AAA")[0] is None


def test_job_follows_its_own_token_refresh(service: svc.IntelService) -> None:
    gate = threading.Event()
    ctx = _ctx()
    job, _ = service.submit(ctx, pi.PORTFOLIO, lambda: (gate.wait(5), _payload())[1])
    service.follow_account_refresh(job, "acct-a", "acct-refreshed")
    moved = _ctx(account="acct-refreshed")
    assert service.find_job(moved, pi.PORTFOLIO, job.job_id) is job
    assert service.find_job(_ctx(operator="op-b", account="acct-refreshed"), pi.PORTFOLIO, job.job_id) is None
    gate.set()
    _wait(job)
    assert service.cached(moved, pi.PORTFOLIO)[1] == "hit"


# --------------------------------------------------------------------------- #
# Hydration and freshness
# --------------------------------------------------------------------------- #
def test_hydrate_returns_before_research_completes(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    gate = threading.Event()

    def compute() -> dict[str, Any]:
        gate.wait(5)
        return _payload()

    monkeypatch.setattr(pi, "_compute_payload", compute)
    first = client.get("/api/position-intel?hydrate=1&subscriber=ui", headers=HEADERS).json()["data"]
    assert first["research"]["status"] in ("queued", "running")
    assert first["meta"]["freshness"] == "pending"
    assert first["meta"]["computed_at"] is None
    assert first["research"]["sections"]["conviction"]["status"] == "pending"
    for key in ("conviction", "volatility", "options_setup", "covered_calls", "summary", "data_quality", "meta"):
        assert key in first
    job_id = first["research"]["job_id"]
    gate.set()
    deadline = time.time() + 10
    while True:
        out = client.get(f"/api/position-intel?hydrate=1&job_id={job_id}&subscriber=ui", headers=HEADERS).json()
        data = out["data"]
        if data["research"]["status"] == "complete" or time.time() > deadline:
            break
        time.sleep(0.02)
    assert data["research"]["status"] == "complete"
    assert data["meta"]["freshness"] == "fresh"
    assert data["meta"]["cache"]["status"] == "miss"
    assert "sources" in data["meta"]
    assert data["meta"]["timings_ms"]["research_ms"] >= 0


def test_stale_research_is_labelled_and_refreshed(service: svc.IntelService) -> None:
    ctx = _ctx()
    original = pi.serve_intel(ctx, pi.PORTFOLIO, lambda: _payload("OLD"))
    entry, _ = service.cached(ctx, pi.PORTFOLIO)
    assert entry is not None
    entry.stored_at -= service.ttl_sec + 10
    gate = threading.Event()
    out = pi.serve_intel(ctx, pi.PORTFOLIO, lambda: (gate.wait(5), _payload("NEW"))[1], hydrate=True)
    assert out["meta"]["tag"] == "OLD"
    assert out["meta"]["freshness"] == "stale"
    assert out["meta"]["cache"]["status"] == "stale"
    assert out["meta"]["computed_at"] == original["meta"]["computed_at"]
    assert out["provenance"]["kind"] == "cached" and out["provenance"]["stale"] is True
    assert out["research"]["showing_previous"] is True
    gate.set()
    job = service.find_job(ctx, pi.PORTFOLIO, out["research"]["job_id"])
    assert job is not None
    _wait(job)
    assert pi.serve_intel(ctx, pi.PORTFOLIO, lambda: _payload())["meta"]["tag"] == "NEW"


def test_cancel_route(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    gate = threading.Event()
    monkeypatch.setattr(pi, "_compute_lookup_payload", lambda t: (gate.wait(5), _payload(t))[1])
    data = client.get("/api/position-intel/lookup?ticker=AAPL&hydrate=1&subscriber=ui", headers=HEADERS).json()["data"]
    r = data["research"]
    out = client.post(
        "/api/position-intel/cancel",
        params={"request_id": r["request_id"], "job_id": r["job_id"], "subscriber": "ui"},
        headers=HEADERS,
    ).json()
    gate.set()
    assert out["data"]["outcome"] == "cancelled"


@pytest.mark.raw_auth
def test_cancel_route_requires_auth(client: TestClient) -> None:
    resp = client.post("/api/position-intel/cancel", params={"request_id": "a", "job_id": "b"})
    assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# Pipeline
# --------------------------------------------------------------------------- #
def test_concurrent_pipeline_matches_sequential() -> None:
    frames = {t: _frame(i) for i, t in enumerate(("AAA", "BBB", "CCC"))}
    positions: list[dict[str, Any]] = [
        {"symbol": t, "qty": 100, "last": float(f["close"].iloc[-1])} for t, f in frames.items()
    ]
    chains = {p["symbol"]: _chain(p["last"]) for p in positions}
    seq = build_position_intel(positions, history_fetcher=frames.get, chain_fetcher=chains.get)
    seen: list[dict[str, Any]] = []
    with ThreadPoolExecutor(4) as pool:
        par = build_position_intel(
            positions,
            history_fetcher=frames.get,
            chain_fetcher=chains.get,
            executor=pool,
            on_progress=lambda _p, s: seen.append(s),
        )
    assert par == seq
    assert seen[0]["conviction"]["status"] == "pending"
    assert any(s["conviction"]["status"] == "partial" for s in seen)
    assert seen[-1]["options_setup"]["status"] == "ready"


def test_pipeline_honours_cancellation() -> None:
    with ThreadPoolExecutor(2) as pool, pytest.raises(IntelCancelled):
        build_position_intel(
            [{"symbol": "AAA", "qty": 1, "last": 10.0}],
            history_fetcher=lambda t: _frame(),
            chain_fetcher=lambda t: None,
            executor=pool,
            cancelled=lambda: True,
        )


@pytest.fixture
def providers(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[str]]:
    import execution
    import market_data

    calls: dict[str, list[str]] = {"history": [], "chain": [], "account": []}
    frames = {"AAA": _frame(1), "BBB": _frame(2)}

    def status(auth: Any = None, skill_dir: Any = None) -> dict[str, Any]:
        calls["account"].append("x")
        last = float(frames["AAA"]["close"].iloc[-1])
        pos = {"instrument": {"symbol": "AAA", "assetType": "EQUITY"}, "longQuantity": 100, "marketValue": last * 100}
        return {"accounts": [{"securitiesAccount": {"positions": [pos]}}], "account_ids": ["1"]}

    def history(ticker: str, **_k: Any) -> tuple[pd.DataFrame, dict[str, Any]]:
        calls["history"].append(ticker)
        return frames[ticker], {"provider": "schwab"}

    def chain(ticker: str, **_k: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        calls["chain"].append(ticker)
        return _chain(float(frames[ticker]["close"].iloc[-1])), {"provider": "schwab"}

    monkeypatch.setattr(execution, "get_account_status", status)
    monkeypatch.setattr(market_data, "get_daily_history_with_meta", history)
    monkeypatch.setattr(market_data, "get_options_chain_with_status", chain)
    return calls


def test_lookup_reuses_portfolio_inputs_within_context(
    service: svc.IntelService, providers: dict[str, list[str]], tmp_path: Path
) -> None:
    ctx = _ctx()
    out = pi.serve_intel(ctx, pi.PORTFOLIO, lambda: pi.compute_position_intel_payload(tmp_path, object()))
    sources = out["meta"]["sources"]
    assert sources["account_fetched_at"] and sources["history_as_of"] and sources["chain_as_of"]
    assert sources["providers"] == ["schwab"]
    assert out["overview"] == [{"ticker": "AAA", "shares": 100}]

    look = pi.serve_intel(ctx, "AAA", lambda: pi.compute_position_intel_lookup_payload("AAA", tmp_path, object()))
    assert providers["history"] == ["AAA"] and providers["chain"] == ["AAA"]
    assert look["meta"]["sources"]["reused_inputs"] == 2

    other = _ctx(operator="op-b")
    pi.serve_intel(other, "AAA", lambda: pi.compute_position_intel_lookup_payload("AAA", tmp_path, object()))
    assert providers["history"] == ["AAA", "AAA"]

    pi.serve_intel(
        ctx, "AAA", lambda: pi.compute_position_intel_lookup_payload("AAA", tmp_path, object()), refresh=True
    )
    assert providers["history"] == ["AAA", "AAA", "AAA"]


def test_unheld_lookup_fetches_history_once(
    service: svc.IntelService, providers: dict[str, list[str]], tmp_path: Path
) -> None:
    out = pi.compute_position_intel_lookup_payload("BBB", tmp_path, object())
    assert out["meta"]["held"] is False
    assert providers["history"] == ["BBB"]
    # Direct callers without a context never populate shared caches.
    assert len(service.features.inputs) == 0 and len(service.features.features) == 0


def test_frontend_uses_hydration_contract() -> None:
    src = (Path(__file__).resolve().parent.parent / "webapp/static/panels/positionIntel.js").read_text("utf-8")
    assert "hydrate: 1" in src
    assert "/api/position-intel/cancel" in src
    assert "showing_previous" in src
    assert "localStorage.setItem" not in src
