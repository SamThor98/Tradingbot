"""The onboarding shadow step must not invent a $100 price hint."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_missing_quote_refuses_and_never_calls_place_order(monkeypatch) -> None:
    from webapp import main as webapp_main

    called = {"n": 0}

    def refuse_order(*_args, **_kwargs):
        called["n"] += 1
        raise AssertionError("place_order must not run without a quote")

    monkeypatch.setattr(webapp_main, "get_shared_auth", lambda: object())
    monkeypatch.setattr(webapp_main, "get_current_quote", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(webapp_main, "place_order", refuse_order)

    with TestClient(webapp_main.app) as client:
        response = client.post("/api/onboarding/step/test_paper_order")

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    step = body["data"]["steps"]["test_paper_order"]
    assert step["ok"] is False
    assert step["details"]["error"] == "Quote unavailable, can't size a shadow order right now"
    assert called["n"] == 0


def test_usable_quote_is_the_only_price_hint(monkeypatch) -> None:
    from webapp import main as webapp_main

    seen: dict[str, object] = {}

    def record_order(**kwargs):
        seen.update(kwargs)
        return {"shadow_mode": True}

    monkeypatch.setattr(webapp_main, "get_shared_auth", lambda: object())
    monkeypatch.setattr(webapp_main, "get_current_quote", lambda *_args, **_kwargs: {"lastPrice": 123.45})
    monkeypatch.setattr(webapp_main, "place_order", record_order)

    with TestClient(webapp_main.app) as client:
        response = client.post("/api/onboarding/step/test_paper_order")

    assert response.status_code == 200
    step = response.json()["data"]["steps"]["test_paper_order"]
    assert step["ok"] is True
    assert seen["price_hint"] == 123.45
    assert seen["price_hint"] != 100.0
