from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp.api_ttl_cache import API_RESPONSE_CACHE, ApiTTLCacheMiddleware, ttl_for_path
from webapp.routes.verdict import router as verdict_router


def test_api_ttl_cache_hits_and_bypasses() -> None:
    API_RESPONSE_CACHE.clear()
    calls = {"n": 0}
    app = FastAPI()
    app.add_middleware(ApiTTLCacheMiddleware, force_enable=True)

    @app.get("/api/iwm-gate")
    def iwm_gate() -> dict[str, int]:
        calls["n"] += 1
        return {"count": calls["n"]}

    client = TestClient(app)
    r1 = client.get("/api/iwm-gate")
    assert r1.status_code == 200
    assert r1.headers.get("x-cache") == "MISS"
    assert r1.json() == {"count": 1}

    r2 = client.get("/api/iwm-gate")
    assert r2.status_code == 200
    assert r2.headers.get("x-cache") == "HIT"
    assert r2.json() == {"count": 1}

    r3 = client.get("/api/iwm-gate?refresh=1")
    assert r3.status_code == 200
    assert r3.json() == {"count": 2}
    assert ttl_for_path("/api/data/health") == 60.0
    assert ttl_for_path("/api/orders/place") is None


def test_verdict_endpoint_returns_clean_fallback(monkeypatch) -> None:
    app = FastAPI()
    app.include_router(verdict_router)
    monkeypatch.setenv("TB_DATALAYER_DUCKDB", "/nonexistent/tb.duckdb")
    monkeypatch.setattr(
        "webapp.routes.verdict.build_ready_bench",
        lambda: {
            "as_of": "2026-12-31",
            "items": [
                {
                    "ticker": "ETON",
                    "zone_state": "above_buy",
                    "buy_low": 59.30,
                    "buy_high": 62.50,
                }
            ],
        },
    )
    client = TestClient(app)
    r = client.get("/api/verdict/ETON")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["data"]["verdict"] in ("BUY-ELIGIBLE", "WATCH", "NO-TRADE")
    assert body["data"]["source"] == "conviction_fallback"
    assert body["data"]["places_order"] is False
