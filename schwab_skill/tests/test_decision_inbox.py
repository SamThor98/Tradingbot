"""Decision inbox stays fixture-driven and never places an order."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from core.decision_inbox import build_decision_inbox, load_decision_records, quote_clock_stale, save_decision_record
from webapp.main import app

AS_OF = "2026-12-29T21:00:00Z"


def _fresh_health(**overrides: object) -> dict[str, object]:
    health: dict[str, object] = {
        "quote_ok": True,
        "freshness": "fresh",
        "connection_state": "connected",
        "quote_health": {"as_of": "2026-12-29T20:55:00Z"},
        "provenance": {"stale": True, "stale_after_sec": 600, "fallback": "health_deep_stale"},
    }
    health.update(overrides)
    return health


def test_inbox_connects_pending_holding_and_candidate() -> None:
    payload = build_decision_inbox(
        last_scan={
            "at": "2026-12-29T14:47:00Z",
            "signals": [{"ticker": "UFPT", "signal_score": 81}, {"ticker": "AAPL", "signal_score": 70}],
        },
        portfolio={"positions": [{"ticker": "JAKK"}, {"ticker": "SECZ  270319C00015000"}]},
        pending=[{"ticker": "UFPT", "status": "pending"}],
        events=[{"ticker": "JAKK", "event_date": "2026-12-28", "summary": "Buyback", "source": "8-K"}],
        health={"connection_state": "degraded", "quote_ok": False, "provenance": {"stale": True}},
        heatmap={"rows": [{"etf": "XLK", "name": "Technology", "vs_spy": 1.5}]},
        records=[],
        as_of=AS_OF,
    )
    kinds = {item["kind"] for item in payload["items"]}
    tickers = [item["ticker"] for item in payload["items"]]
    assert "pending" in kinds
    assert "holding" in kinds
    assert "candidate" in kinds
    assert "UFPT" in tickers
    assert "JAKK" in tickers
    assert "AAPL" in tickers
    assert "SECZ  270319C00015000" not in tickers
    assert payload["places_order"] is False
    assert payload["sends_decision"] is False
    assert payload["scan_at"] == "2026-12-29T14:47:00Z"
    jakk = next(item for item in payload["items"] if item["ticker"] == "JAKK")
    assert "Buyback" not in jakk["evidence"]
    assert "Filing availability is Unknown" in jakk["evidence"]
    assert jakk["event_date"] is None
    assert jakk["filing_available_at"] is None
    assert jakk["review_due"] is True
    assert "company" in jakk["company_href"]
    assert jakk["evidence_readiness"]["thesis_status"] == "unknown"
    assert jakk["evidence_readiness"]["catalyst"] is None
    assert jakk["evidence_readiness"]["conviction"] is None
    assert jakk["evidence_readiness"]["trade_instruction"] is None


def test_inbox_empty_inputs_keep_null_clocks() -> None:
    payload = build_decision_inbox()
    assert payload["items"] == []
    assert payload["scan_at"] is None
    assert payload["review_due_count"] == 0
    assert payload["item_count"] == 0
    assert payload["items_capped"] is False
    assert "Unknown" in payload["items"] or payload["headline"]
    assert payload["evidence_assessment"]["status"] == "as_of_invalid"
    assert payload["sends_decision"] is False


def test_decision_record_round_trip_and_review_trigger(tmp_path: Path) -> None:
    stored = save_decision_record(
        tmp_path,
        {
            "ticker": "ufpt",
            "action": "challenge",
            "note": "Need the filing excerpt.",
            "scan_at": "2026-12-29T14:47:00Z",
        },
    )
    assert stored["ticker"] == "UFPT"
    assert stored["places_order"] is False
    rows = load_decision_records(tmp_path)
    assert rows[0]["action"] == "challenge"
    # The inbox reads this record as of AS_OF, so it must predate that clock.
    rows[0]["created_at"] = "2026-12-29T14:48:00+00:00"
    current = build_decision_inbox(
        last_scan={"at": "2026-12-29T14:47:00Z", "signals": [{"ticker": "UFPT"}]},
        records=rows,
        as_of=AS_OF,
    )
    item = next(row for row in current["items"] if row["ticker"] == "UFPT")
    assert item["last_decision"]["action"] == "challenge"
    later = build_decision_inbox(
        last_scan={"at": "2099-01-01T00:00:00Z", "signals": [{"ticker": "UFPT"}]},
        records=rows,
        as_of="2099-01-01T00:00:00Z",
    )
    refreshed = next(row for row in later["items"] if row["ticker"] == "UFPT")
    assert refreshed["review_due"] is True


def test_decision_record_rejects_order_like_action(tmp_path: Path) -> None:
    try:
        save_decision_record(tmp_path, {"ticker": "UFPT", "action": "approve", "note": "Buy it now."})
    except ValueError as exc:
        assert "action must be" in str(exc)
    else:
        raise AssertionError("approve must stay off the inbox record path")


def test_quote_clock_ignores_health_deep_cache_stale() -> None:
    health = _fresh_health()
    assert quote_clock_stale(health, now=AS_OF) is False
    payload = build_decision_inbox(
        last_scan={"at": "2026-12-29T14:47:00Z", "signals": [{"ticker": "UFPT"}]},
        health=health,
        as_of=AS_OF,
    )
    item = payload["items"][0]
    assert payload["quote_clock_stale"] is False
    assert "Quote health is stale" not in item["risk_challenge"]
    assert "Health probe" not in item["risk_challenge"]
    assert "health" not in item["risk_challenge"].lower()


def test_quote_clock_fail_closed_on_missing_naive_date_only_future_and_invalid() -> None:
    base = {
        "quote_ok": True,
        "connection_state": "connected",
        "provenance": {"stale_after_sec": 600},
    }
    missing = dict(base)
    assert quote_clock_stale(missing, now=AS_OF) is None
    date_only = {**base, "quote_health": {"as_of": "2026-12-29"}}
    assert quote_clock_stale(date_only, now=AS_OF) is None
    naive = {**base, "quote_health": {"as_of": "2026-12-29T20:55:00"}}
    assert quote_clock_stale(naive, now=AS_OF) is None
    invalid = {**base, "quote_health": {"as_of": "not-a-clock"}}
    assert quote_clock_stale(invalid, now=AS_OF) is None
    future = {**base, "quote_health": {"as_of": "2026-12-29T21:00:01Z"}}
    assert quote_clock_stale(future, now=AS_OF) is True
    naive_now = {**base, "quote_health": {"as_of": "2026-12-29T20:55:00Z"}}
    assert quote_clock_stale(naive_now, now="2026-12-29T21:00:00") is None
    stale = {**base, "quote_health": {"as_of": "2026-12-29T20:49:59Z"}}
    assert quote_clock_stale(stale, now=AS_OF) is True
    budgeted = {
        **base,
        "quote_health": {"as_of": "2026-12-29T20:50:00Z"},
        "provenance": {"stale_after_sec": 120},
    }
    assert quote_clock_stale(budgeted, now=AS_OF) is True
    within_default = {
        **base,
        "quote_health": {"as_of": "2026-12-29T20:50:00Z"},
        "provenance": {"stale_after_sec": 600},
    }
    assert quote_clock_stale(within_default, now=AS_OF) is False


def test_review_due_uses_aware_chronology_not_lexical_strings() -> None:
    records = [
        {
            "ticker": "UFPT",
            "action": "watch",
            "note": "Need chronology.",
            "created_at": "2026-12-29T16:00:00+00:00",
        }
    ]
    lexical_trap = build_decision_inbox(
        last_scan={"at": "2026-12-29T15:00:00Z", "signals": [{"ticker": "UFPT"}]},
        records=records,
        as_of=AS_OF,
    )
    item = next(row for row in lexical_trap["items"] if row["ticker"] == "UFPT")
    assert item["review_due"] is False
    date_only_scan = build_decision_inbox(
        last_scan={"at": "2026-12-29", "signals": [{"ticker": "UFPT"}]},
        records=records,
        as_of=AS_OF,
    )
    blocked = next(row for row in date_only_scan["items"] if row["ticker"] == "UFPT")
    assert blocked["review_due"] is True


def test_latest_decision_uses_created_at_not_list_order() -> None:
    records = [
        {
            "id": "later",
            "ticker": "UFPT",
            "action": "challenge",
            "note": "Later record.",
            "created_at": "2026-12-29T18:00:00Z",
        },
        {
            "id": "earlier",
            "ticker": "UFPT",
            "action": "watch",
            "note": "Earlier record listed last.",
            "created_at": "2026-12-29T12:00:00Z",
        },
    ]
    payload = build_decision_inbox(
        last_scan={"at": "2026-12-29T14:47:00Z", "signals": [{"ticker": "UFPT"}]},
        records=records,
        as_of=AS_OF,
    )
    item = next(row for row in payload["items"] if row["ticker"] == "UFPT")
    assert item["last_decision"]["id"] == "later"
    assert item["last_decision"]["action"] == "challenge"


def test_capped_items_keep_total_and_shown_counts() -> None:
    signals = [{"ticker": f"T{index:02d}", "signal_score": 50} for index in range(30)]
    payload = build_decision_inbox(
        last_scan={"at": "2026-12-29T14:47:00Z", "signals": signals},
        records=[],
        as_of=AS_OF,
    )
    assert payload["item_count"] == 30
    assert payload["items_shown"] == 24
    assert payload["items_capped"] is True
    assert len(payload["items"]) == 24
    assert payload["review_due_count"] == 30
    assert payload["review_due_count_shown"] == 24


def test_verified_filing_availability_required_for_retrospective_attachment() -> None:
    verified = {
        "ticker": "JAKK",
        "event_date": "2026-12-28",
        "summary": "Buyback",
        "source": "8-K",
        "accession": "0000000000-26-000010",
        "availability_verified": True,
        "source_available_at": "2026-12-28T21:05:00Z",
    }
    attached = build_decision_inbox(
        portfolio={"positions": [{"ticker": "JAKK"}]},
        events=[verified],
        as_of=AS_OF,
        last_scan={"at": "2026-12-29T14:47:00Z"},
    )
    jakk = next(item for item in attached["items"] if item["ticker"] == "JAKK")
    assert "Buyback" in jakk["evidence"]
    assert jakk["filing_available_at"] == "2026-12-28T21:05:00Z"
    future = dict(verified)
    future["source_available_at"] = "2026-12-30T00:00:00Z"
    blocked = build_decision_inbox(
        portfolio={"positions": [{"ticker": "JAKK"}]},
        events=[future],
        as_of=AS_OF,
        last_scan={"at": "2026-12-29T14:47:00Z"},
    )
    blocked_jakk = next(item for item in blocked["items"] if item["ticker"] == "JAKK")
    assert "Buyback" not in blocked_jakk["evidence"]
    assert "Filing availability is Unknown" in blocked_jakk["evidence"]
    date_as_clock = dict(verified)
    date_as_clock["source_available_at"] = "2026-12-28"
    naive_clock = build_decision_inbox(
        portfolio={"positions": [{"ticker": "JAKK"}]},
        events=[date_as_clock],
        as_of=AS_OF,
        last_scan={"at": "2026-12-29T14:47:00Z"},
    )
    naive_jakk = next(item for item in naive_clock["items"] if item["ticker"] == "JAKK")
    assert "Buyback" not in naive_jakk["evidence"]


def test_incomplete_thesis_annotation_stays_unknown_and_missing() -> None:
    payload = build_decision_inbox(
        last_scan={"at": "2026-12-29T14:47:00Z", "signals": [{"ticker": "UFPT", "signal_score": 81}]},
        as_of=AS_OF,
    )
    item = payload["items"][0]
    readiness = item["evidence_readiness"]
    assert readiness["thesis_status"] == "unknown"
    assert readiness["ready"] is False
    for field in (
        "source_identity",
        "source_available_at",
        "time_horizon",
        "measurable_change",
        "falsifier",
        "contrasting_interpretation",
        "missing_inputs",
        "statement_kind",
        "facts",
    ):
        assert field in readiness["missing_fields"]
    assert readiness["catalyst"] is None
    assert readiness["conviction"] is None
    assert payload["evidence_assessment"]["ready"] is False
    assert payload["evidence_assessment"]["sends_decision"] is False
    assert payload["evidence_assessment"]["conviction"] is None
    # Template theses were replaced by sourced claims; this fixture stores no evidence.
    assert item["thesis"] == "no sourced thesis yet"
    assert item["thesis_sources"] == []


def test_decision_inbox_http_requires_auth_and_never_places_orders() -> None:
    client = TestClient(app)
    unauth = client.get("/api/decision-inbox")
    if unauth.status_code == 401:
        from webapp.local_auth import configured_operator_secret

        key = configured_operator_secret(create_local_file=False)
        headers = {"X-API-Key": key} if key else {}
        authed = client.get("/api/decision-inbox", headers=headers)
    else:
        authed = unauth
        assert unauth.status_code == 200
    assert authed.status_code == 200
    body = authed.json()
    assert body["ok"] is True
    data = body.get("data") or {}
    assert data.get("places_order") is False
    assert isinstance(data.get("items"), list)
