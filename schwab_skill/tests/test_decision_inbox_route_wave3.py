"""Local decision-inbox GET uses one aware as-of and never invents filing clocks."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp.routes import research_desk as desk

AS_OF = datetime(2026, 12, 29, 21, 0, tzinfo=timezone.utc)
AS_OF_ISO = "2026-12-29T21:00:00Z"
ROUTE = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "research_desk.py"
TENANT = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "tenant_research_desk.py"


class _DummySession:
    def close(self) -> None:
        return None


def _fresh_health() -> dict[str, Any]:
    return {
        "quote_ok": True,
        "freshness": "fresh",
        "connection_state": "connected",
        "quote_health": {"as_of": "2026-12-29T20:55:00Z"},
        "provenance": {"stale": True, "stale_after_sec": 600, "fallback": "health_deep_stale"},
    }


def _verified_event(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "ticker": "JAKK",
        "event_date": "2026-12-28",
        "summary": "Buyback",
        "source": "8-K",
        "accession": "0000000000-26-000010",
        "availability_verified": True,
        "source_available_at": "2026-12-28T21:05:00Z",
        "created_at": "2026-12-30T12:00:00Z",
    }
    row.update(overrides)
    return row


def _client(monkeypatch: Any, **feeds: Any) -> TestClient:
    captured: dict[str, Any] = {}

    def boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("inbox route tests must not call live market, broker, or health probes")

    monkeypatch.setattr(desk, "_inbox_request_as_of", lambda: feeds.get("as_of", AS_OF))
    monkeypatch.setattr(desk, "_db", lambda: _DummySession())
    monkeypatch.setattr(desk, "_heatmap", lambda: (feeds.get("heatmap", {"rows": []}), {"stale": False}))
    monkeypatch.setattr(desk, "_portfolio", lambda: (feeds.get("portfolio", {"positions": []}), False))
    monkeypatch.setattr(desk, "_last_scan", lambda _db: feeds.get("last_scan", {}))
    monkeypatch.setattr(desk, "_pending_rows", lambda _db: feeds.get("pending", []))
    monkeypatch.setattr(desk, "_events", lambda limit=80: list(feeds.get("events", [])))
    monkeypatch.setattr(desk, "_cached_health_deep", lambda: feeds.get("health", _fresh_health()))
    monkeypatch.setattr(desk, "_fetch_heatmap", boom)
    monkeypatch.setattr(
        "core.decision_inbox.load_decision_records",
        lambda _skill_dir: list(feeds.get("records", [])),
    )

    real_build = __import__("core.decision_inbox", fromlist=["build_decision_inbox"]).build_decision_inbox

    def _wrapped_build(**kwargs: Any) -> dict[str, Any]:
        captured["kwargs"] = kwargs
        return real_build(**kwargs)

    monkeypatch.setattr("core.decision_inbox.build_decision_inbox", _wrapped_build)

    app = FastAPI()
    app.include_router(desk.router)
    app.dependency_overrides[desk._require_api_key_if_set] = lambda: {"actor": "synth-operator"}
    client = TestClient(app)
    client.captured = captured
    return client


def test_local_inbox_get_keeps_router_auth_and_has_no_tenant_jwt() -> None:
    source = ROUTE.read_text(encoding="utf-8")
    assert 'router = APIRouter(tags=["research-desk"], dependencies=[Depends(_require_api_key_if_set)])' in source
    start = source.index('@router.get("/api/decision-inbox"')
    end = source.index('@router.post("/api/decision-inbox"')
    get_window = source[start:end]
    post_window = source[end : end + 500]
    assert "def decision_inbox() -> ApiResponse:" in get_window
    assert "as_of=as_of" in get_window
    assert "get_current_user" not in get_window
    assert "Depends(" not in get_window
    assert "save_decision_record(SKILL_DIR, body.model_dump())" in post_window
    tenant = TENANT.read_text(encoding="utf-8")
    tenant_start = tenant.index('@router.get("/api/decision-inbox"')
    tenant_window = tenant[tenant_start : tenant_start + 450]
    assert "Depends(get_current_user)" in tenant_window


def test_inbox_get_passes_one_aware_as_of_and_keeps_public_shape(monkeypatch: Any) -> None:
    client = _client(
        monkeypatch,
        last_scan={"at": "2026-12-29T14:47:00Z", "signals": [{"ticker": "UFPT", "signal_score": 81}]},
        portfolio={"positions": [{"ticker": "JAKK"}]},
        pending=[{"ticker": "UFPT", "status": "pending"}],
        events=[{"ticker": "JAKK", "event_date": "2026-12-28", "summary": "Buyback", "source": "8-K"}],
        heatmap={"rows": [{"etf": "XLK", "name": "Technology", "vs_spy": 1.5}]},
    )
    response = client.get("/api/decision-inbox")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    data = body["data"]
    assert data["places_order"] is False
    assert data["sends_decision"] is False
    assert isinstance(data["items"], list)
    assert "cache" in data
    assert data["scan_at"] == "2026-12-29T14:47:00Z"
    assert data["quote_clock_stale"] is False
    assert data["provenance"]["as_of"] == AS_OF_ISO
    assert data["evidence_assessment"]["as_of"] == AS_OF_ISO
    assert data["evidence_assessment"]["as_of_valid"] is True
    kwargs = client.captured["kwargs"]
    assert kwargs["as_of"] == AS_OF
    assert kwargs["as_of"].tzinfo is not None
    jakk = next(item for item in data["items"] if item["ticker"] == "JAKK")
    assert "Buyback" not in jakk["evidence"]
    assert "Filing availability is Unknown" in jakk["evidence"]
    assert jakk["event_date"] is None
    assert jakk["filing_available_at"] is None
    assert any("Date-only filing dates are not release timestamps" in item for item in data["limitations"])


def test_date_only_and_created_at_are_not_verified_availability(monkeypatch: Any) -> None:
    client = _client(
        monkeypatch,
        portfolio={"positions": [{"ticker": "JAKK"}]},
        last_scan={"at": "2026-12-29T14:47:00Z"},
        events=[
            {
                "ticker": "JAKK",
                "event_date": "2026-12-28",
                "created_at": "2026-12-28T21:05:00Z",
                "summary": "Buyback",
                "source": "8-K",
                "available_at": "2026-12-28",
                "availability_verified": True,
            }
        ],
    )
    data = client.get("/api/decision-inbox").json()["data"]
    jakk = next(item for item in data["items"] if item["ticker"] == "JAKK")
    assert "Buyback" not in jakk["evidence"]
    assert jakk["filing_available_at"] is None
    passed = client.captured["kwargs"]["events"]
    assert passed[0]["availability_verified"] is False
    assert passed[0]["event_date"] == "2026-12-28"
    assert passed[0]["created_at"] == "2026-12-28T21:05:00Z"


def test_verified_available_at_attaches_only_when_historical(monkeypatch: Any) -> None:
    attached_client = _client(
        monkeypatch,
        portfolio={"positions": [{"ticker": "JAKK"}]},
        last_scan={"at": "2026-12-29T14:47:00Z"},
        events=[_verified_event()],
    )
    attached = attached_client.get("/api/decision-inbox").json()["data"]
    jakk = next(item for item in attached["items"] if item["ticker"] == "JAKK")
    assert "Buyback" in jakk["evidence"]
    assert jakk["filing_available_at"] == "2026-12-28T21:05:00Z"
    assert not any("Date-only filing dates are not release timestamps" in item for item in attached["limitations"])

    future_client = _client(
        monkeypatch,
        portfolio={"positions": [{"ticker": "JAKK"}]},
        last_scan={"at": "2026-12-29T14:47:00Z"},
        events=[_verified_event(source_available_at="2026-12-30T00:00:00Z")],
    )
    blocked = future_client.get("/api/decision-inbox").json()["data"]
    blocked_jakk = next(item for item in blocked["items"] if item["ticker"] == "JAKK")
    assert "Buyback" not in blocked_jakk["evidence"]
    assert "Filing availability is Unknown" in blocked_jakk["evidence"]
    assert blocked_jakk["filing_available_at"] is None


def test_naive_availability_and_missing_verified_flag_fail_closed(monkeypatch: Any) -> None:
    naive_client = _client(
        monkeypatch,
        portfolio={"positions": [{"ticker": "JAKK"}]},
        last_scan={"at": "2026-12-29T14:47:00Z"},
        events=[_verified_event(source_available_at="2026-12-28T21:05:00")],
    )
    naive = naive_client.get("/api/decision-inbox").json()["data"]
    naive_jakk = next(item for item in naive["items"] if item["ticker"] == "JAKK")
    assert "Buyback" not in naive_jakk["evidence"]

    unverified_client = _client(
        monkeypatch,
        portfolio={"positions": [{"ticker": "JAKK"}]},
        last_scan={"at": "2026-12-29T14:47:00Z"},
        events=[
            {
                "ticker": "JAKK",
                "event_date": "2026-12-28",
                "summary": "Buyback",
                "source_available_at": "2026-12-28T21:05:00Z",
            }
        ],
    )
    unverified = unverified_client.get("/api/decision-inbox").json()["data"]
    unverified_jakk = next(item for item in unverified["items"] if item["ticker"] == "JAKK")
    assert "Buyback" not in unverified_jakk["evidence"]
    assert "Filing availability is Unknown" in unverified_jakk["evidence"]


def test_helper_does_not_invent_verified_clocks_from_date_only_rows() -> None:
    rows = desk._inbox_events_for_as_of(
        [
            {
                "ticker": "JAKK",
                "event_date": "2026-12-28",
                "created_at": "2026-12-28T21:05:00+00:00",
                "summary": "Buyback",
            }
        ],
        AS_OF,
    )
    assert "available_at" not in rows[0]
    assert "source_available_at" not in rows[0]
    assert rows[0].get("availability_verified") is not True
    assert desk._inbox_filing_available_at(rows[0]) is None
    aware = desk._inbox_request_as_of()
    assert aware.tzinfo is not None
    assert aware.utcoffset() is not None


def test_inbox_post_action_endpoint_stays_on_save_decision_record(monkeypatch: Any) -> None:
    saved: dict[str, Any] = {}

    def fake_save(skill_dir: Path, record: dict[str, Any]) -> dict[str, Any]:
        saved["skill_dir"] = skill_dir
        saved["record"] = record
        return {"ticker": record["ticker"], "action": record["action"], "places_order": False}

    monkeypatch.setattr("core.decision_inbox.save_decision_record", fake_save)
    app = FastAPI()
    app.include_router(desk.router)
    app.dependency_overrides[desk._require_api_key_if_set] = lambda: {"actor": "synth-operator"}
    client = TestClient(app)
    response = client.post(
        "/api/decision-inbox",
        json={"ticker": "UFPT", "action": "watch", "note": "Need the filing excerpt."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["data"]["places_order"] is False
    assert saved["record"]["ticker"] == "UFPT"
    assert saved["record"]["action"] == "watch"
