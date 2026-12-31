"""Tenant decision-inbox GET uses one aware as-of and stays tenant-scoped."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp.routes import tenant_research_desk as tenant
from webapp.security import get_current_user

AS_OF = datetime(2026, 12, 29, 21, 0, tzinfo=timezone.utc)
AS_OF_ISO = "2026-12-29T21:00:00Z"
TENANT = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "tenant_research_desk.py"
OPERATOR = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "research_desk.py"

_LEAK_MARKERS = (
    "research/out/prospective",
    "research\\out\\prospective",
    "evidence_ledger.json",
    "D:\\\\TradingBot",
    "D:/TradingBot",
)


class _DummySession:
    def close(self) -> None:
        return None


def _synth_principal(user_id: str) -> SimpleNamespace:
    return SimpleNamespace(id=user_id, email=f"{user_id}@example.test", auth_provider="supabase")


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


def _assert_no_operator_leak(payload: object) -> None:
    blob = json.dumps(payload, default=str)
    for marker in _LEAK_MARKERS:
        assert marker not in blob


def _client(monkeypatch: Any, user_id: str, **feeds: Any) -> TestClient:
    captured: dict[str, Any] = {"record_users": [], "heatmap_users": [], "scan_users": []}

    def boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("tenant inbox tests must not call operator, broker, or live loaders")

    def _scan(_db: object, scoped_user: str) -> tuple[dict[str, Any], bool]:
        captured["scan_users"].append(scoped_user)
        scans = feeds.get("scans") or {}
        known = feeds.get("scan_known", True)
        payload = scans.get(scoped_user, feeds.get("last_scan", {}))
        return (payload if isinstance(payload, dict) else {}), bool(known)

    def _book(_db: object, scoped_user: str) -> tuple[dict[str, Any], bool]:
        books = feeds.get("books") or {}
        known = feeds.get("book_known", True)
        payload = books.get(scoped_user, feeds.get("portfolio", {"positions": []}))
        return (payload if isinstance(payload, dict) else {}), bool(known)

    def _pending(_db: object, scoped_user: str) -> tuple[list[dict[str, Any]], bool]:
        pending_map = feeds.get("pending_map") or {}
        known = feeds.get("pending_known", True)
        rows = pending_map.get(scoped_user, feeds.get("pending", []))
        return (list(rows) if isinstance(rows, list) else []), bool(known)

    def _records(scoped_user: str) -> tuple[list[dict[str, Any]], bool]:
        captured["record_users"].append(scoped_user)
        records_map = feeds.get("records_map") or {}
        known = feeds.get("records_known", True)
        rows = records_map.get(scoped_user, feeds.get("records", []))
        return (list(rows) if isinstance(rows, list) else []), bool(known)

    def _heatmap(_db: object, scoped_user: str) -> tuple[dict[str, Any], dict[str, Any]]:
        captured["heatmap_users"].append(scoped_user)
        return feeds.get("heatmap", {"rows": []}), {"stale": False}

    monkeypatch.setattr(tenant, "_tenant_inbox_request_as_of", lambda: feeds.get("as_of", AS_OF))
    monkeypatch.setattr(tenant, "_db", lambda: _DummySession())
    monkeypatch.setattr(tenant, "_tenant_heatmap", _heatmap)
    monkeypatch.setattr(tenant, "_tenant_inbox_scan", _scan)
    monkeypatch.setattr(tenant, "_tenant_inbox_book", _book)
    monkeypatch.setattr(tenant, "_tenant_inbox_pending", _pending)
    monkeypatch.setattr(tenant, "_tenant_inbox_records", _records)
    monkeypatch.setattr(tenant, "_cached_tenant_health", lambda scoped_user: feeds.get("health", _fresh_health()))
    monkeypatch.setattr(tenant, "_tenant_inbox_filing_rows", lambda: list(feeds.get("events", [])))
    monkeypatch.setattr(tenant, "_fetch_tenant_heatmap", boom)
    monkeypatch.setattr(tenant, "_tenant_portfolio", boom)
    monkeypatch.setattr("webapp.routes.research_desk._events", boom)
    monkeypatch.setattr("webapp.routes.research_desk._last_scan", boom)
    monkeypatch.setattr("webapp.routes.research_desk._portfolio", boom)
    monkeypatch.setattr("core.prospective_evidence.load_prospective_evidence", boom)
    monkeypatch.setattr("core.decision_inbox.load_decision_records", boom)

    real_build = __import__("core.decision_inbox", fromlist=["build_decision_inbox"]).build_decision_inbox

    def _wrapped_build(**kwargs: Any) -> dict[str, Any]:
        captured["kwargs"] = kwargs
        return real_build(**kwargs)

    monkeypatch.setattr("core.decision_inbox.build_decision_inbox", _wrapped_build)

    app = FastAPI()
    app.include_router(tenant.router)
    app.dependency_overrides[get_current_user] = lambda: _synth_principal(user_id)
    client = TestClient(app)
    client.captured = captured
    return client


def test_tenant_inbox_get_keeps_jwt_and_does_not_import_operator_loaders() -> None:
    source = TENANT.read_text(encoding="utf-8")
    start = source.index('@router.get("/api/decision-inbox"')
    end = source.index('@router.post("/api/decision-inbox"')
    get_window = source[start:end]
    post_window = source[end : end + 500]
    assert "Depends(get_current_user)" in get_window
    assert "as_of=as_of" in get_window
    assert "_require_api_key_if_set" not in get_window
    assert "save_decision_record(_desk_dir(user.id), body.model_dump())" in post_window
    assert "Depends(get_current_user)" in post_window
    assert re.search(r"\b_events\b", source) is None
    assert "load_prospective_evidence" not in source
    assert "load_decision_records(SKILL_DIR)" not in source
    operator = OPERATOR.read_text(encoding="utf-8")
    assert "load_prospective_evidence(SKILL_DIR)" in operator
    prospective_start = source.index('@router.get("/api/research-desk/prospective-evidence"')
    prospective_window = source[prospective_start : prospective_start + 400]
    assert "Depends(get_current_user)" in prospective_window
    assert "load_prospective_evidence" not in prospective_window


def test_two_tenants_get_scoped_inbox_with_one_aware_as_of(monkeypatch: Any) -> None:
    feeds = {
        "scans": {
            "synth-tenant-a": {"at": "2026-12-29T14:47:00Z", "signals": [{"ticker": "UFPT", "signal_score": 81}]},
            "synth-tenant-b": {"at": "2026-12-29T15:01:00Z", "signals": [{"ticker": "AAPL", "signal_score": 70}]},
        },
        "books": {
            "synth-tenant-a": {"positions": [{"ticker": "JAKK"}]},
            "synth-tenant-b": {"positions": [{"ticker": "MSFT"}]},
        },
        "pending_map": {
            "synth-tenant-a": [{"ticker": "UFPT", "status": "pending", "side": "buy"}],
            "synth-tenant-b": [],
        },
        "records_map": {
            "synth-tenant-a": [],
            "synth-tenant-b": [],
        },
        "heatmap": {"rows": [{"etf": "XLK", "name": "Technology", "vs_spy": 1.5}]},
    }
    client_a = _client(monkeypatch, "synth-tenant-a", **feeds)
    response_a = client_a.get("/api/decision-inbox")
    client_b = _client(monkeypatch, "synth-tenant-b", **feeds)
    response_b = client_b.get("/api/decision-inbox")
    assert response_a.status_code == 200
    assert response_b.status_code == 200
    body_a = response_a.json()
    body_b = response_b.json()
    assert body_a["ok"] is True
    assert body_b["ok"] is True
    data_a = body_a["data"]
    data_b = body_b["data"]
    assert data_a["places_order"] is False
    assert data_a["sends_decision"] is False
    assert data_a["scan_at"] == "2026-12-29T14:47:00Z"
    assert data_b["scan_at"] == "2026-12-29T15:01:00Z"
    tickers_a = {item["ticker"] for item in data_a["items"]}
    tickers_b = {item["ticker"] for item in data_b["items"]}
    assert tickers_a == {"UFPT", "JAKK"}
    assert tickers_b == {"AAPL", "MSFT"}
    assert "MSFT" not in tickers_a
    assert "JAKK" not in tickers_b
    assert data_a["item_count"] == 2
    assert data_b["item_count"] == 2
    assert data_a["provenance"]["as_of"] == AS_OF_ISO
    assert data_b["provenance"]["as_of"] == AS_OF_ISO
    assert data_a["evidence_assessment"]["as_of"] == AS_OF_ISO
    assert data_a["evidence_assessment"]["as_of_valid"] is True
    assert data_a["quote_clock_stale"] is False
    assert "filing intel" not in str(data_a["provenance"]["source"]).lower()
    assert data_a["source_gaps"][0]["id"] == "filing_scope"
    kwargs_a = client_a.captured["kwargs"]
    kwargs_b = client_b.captured["kwargs"]
    assert kwargs_a["as_of"] == AS_OF
    assert kwargs_b["as_of"] == AS_OF
    assert kwargs_a["as_of"].tzinfo is not None
    assert kwargs_a["events"] == []
    assert client_a.captured["scan_users"] == ["synth-tenant-a"]
    assert client_b.captured["scan_users"] == ["synth-tenant-b"]
    assert client_a.captured["record_users"] == ["synth-tenant-a"]
    assert client_b.captured["record_users"] == ["synth-tenant-b"]
    _assert_no_operator_leak(body_a)
    _assert_no_operator_leak(body_b)


def test_date_only_and_created_at_are_not_verified_availability(monkeypatch: Any) -> None:
    client = _client(
        monkeypatch,
        "synth-tenant-a",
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
    assert "Filing availability is Unknown" in jakk["evidence"]
    assert jakk["filing_available_at"] is None
    passed = client.captured["kwargs"]["events"]
    assert passed[0]["availability_verified"] is False
    assert passed[0]["event_date"] == "2026-12-28"
    assert passed[0]["created_at"] == "2026-12-28T21:05:00Z"
    assert any("Date-only filing dates are not release timestamps" in item for item in data["limitations"])


def test_verified_available_at_attaches_only_when_historical(monkeypatch: Any) -> None:
    attached_client = _client(
        monkeypatch,
        "synth-tenant-a",
        portfolio={"positions": [{"ticker": "JAKK"}]},
        last_scan={"at": "2026-12-29T14:47:00Z"},
        events=[_verified_event()],
    )
    attached = attached_client.get("/api/decision-inbox").json()["data"]
    jakk = next(item for item in attached["items"] if item["ticker"] == "JAKK")
    assert "Buyback" in jakk["evidence"]
    assert jakk["filing_available_at"] == "2026-12-28T21:05:00Z"

    future_client = _client(
        monkeypatch,
        "synth-tenant-a",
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
        "synth-tenant-a",
        portfolio={"positions": [{"ticker": "JAKK"}]},
        last_scan={"at": "2026-12-29T14:47:00Z"},
        events=[_verified_event(source_available_at="2026-12-28T21:05:00")],
    )
    naive = naive_client.get("/api/decision-inbox").json()["data"]
    naive_jakk = next(item for item in naive["items"] if item["ticker"] == "JAKK")
    assert "Buyback" not in naive_jakk["evidence"]

    unverified_client = _client(
        monkeypatch,
        "synth-tenant-a",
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


def test_unknown_tenant_sources_keep_null_counts(monkeypatch: Any) -> None:
    client = _client(
        monkeypatch,
        "synth-tenant-a",
        last_scan={"at": "2026-12-29T14:47:00Z", "signals": [{"ticker": "UFPT", "signal_score": 81}]},
        portfolio={"positions": []},
        pending=[],
        book_known=False,
        pending_known=False,
    )
    data = client.get("/api/decision-inbox").json()["data"]
    assert data["item_count"] is None
    assert data["review_due_count"] is None
    assert data["review_due_count_shown"] is None
    assert data["items_capped"] is None
    assert data["headline"] == "Inbox counts are Unknown because a tenant source is unavailable."
    assert data["places_order"] is False


def test_known_empty_tenant_sources_keep_zero_counts(monkeypatch: Any) -> None:
    client = _client(
        monkeypatch,
        "synth-tenant-a",
        last_scan={},
        portfolio={"positions": []},
        pending=[],
        records=[],
    )
    data = client.get("/api/decision-inbox").json()["data"]
    assert data["item_count"] == 0
    assert data["review_due_count"] == 0
    assert data["items"] == []
    assert data["scan_at"] is None


def test_helper_does_not_invent_verified_clocks_from_date_only_rows() -> None:
    rows = tenant._tenant_inbox_filings_for_as_of(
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
    assert tenant._tenant_inbox_filing_available_at(rows[0]) is None
    assert tenant._tenant_inbox_filing_rows() == []
    aware = tenant._tenant_inbox_request_as_of()
    assert aware.tzinfo is not None
    assert aware.utcoffset() is not None


def test_inbox_post_still_writes_tenant_decision_record(monkeypatch: Any, tmp_path: Path) -> None:
    saved: dict[str, Any] = {}

    def fake_desk_dir(user_id: str) -> Path:
        path = tmp_path / str(user_id)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def fake_save(skill_dir: Path, record: dict[str, Any]) -> dict[str, Any]:
        saved["skill_dir"] = skill_dir
        saved["record"] = record
        return {"ticker": record["ticker"], "action": record["action"], "places_order": False}

    monkeypatch.setattr(tenant, "_desk_dir", fake_desk_dir)
    monkeypatch.setattr("core.decision_inbox.save_decision_record", fake_save)
    app = FastAPI()
    app.include_router(tenant.router)
    app.dependency_overrides[get_current_user] = lambda: _synth_principal("synth-tenant-a")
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
    assert saved["skill_dir"] == tmp_path / "synth-tenant-a"


def test_tenant_prospective_route_stays_fail_closed(monkeypatch: Any) -> None:
    calls: list[object] = []

    def _blocked_loader(*args: object, **kwargs: object) -> dict[str, object]:
        calls.append((args, kwargs))
        raise AssertionError("operator prospective loader must not be called")

    monkeypatch.setattr("core.prospective_evidence.load_prospective_evidence", _blocked_loader)
    app = FastAPI()
    app.include_router(tenant.router)
    app.dependency_overrides[get_current_user] = lambda: _synth_principal("synth-tenant-a")
    client = TestClient(app)
    response = client.get("/api/research-desk/prospective-evidence")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "unavailable"
    assert data["authorized"] is False
    assert data["enrollment"] is None
    assert data["plugin_live"] == "regime_v2_only"
    _assert_no_operator_leak(response.json())
    assert calls == []
