"""Decision inbox stays fixture-driven and never places an order."""

from __future__ import annotations

from pathlib import Path

from core.decision_inbox import build_decision_inbox, load_decision_records, save_decision_record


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
    assert payload["scan_at"] == "2026-12-29T14:47:00Z"
    jakk = next(item for item in payload["items"] if item["ticker"] == "JAKK")
    assert "Buyback" in jakk["evidence"]
    assert jakk["review_due"] is True
    assert "company" in jakk["company_href"]


def test_inbox_empty_inputs_keep_null_clocks() -> None:
    payload = build_decision_inbox()
    assert payload["items"] == []
    assert payload["scan_at"] is None
    assert payload["review_due_count"] == 0
    assert "Unknown" in payload["items"] or payload["headline"]


def test_decision_record_round_trip_and_review_trigger(tmp_path: Path) -> None:
    stored = save_decision_record(
        tmp_path,
        {"ticker": "ufpt", "action": "challenge", "note": "Need the filing excerpt.", "scan_at": "2026-12-29T14:47:00Z"},
    )
    assert stored["ticker"] == "UFPT"
    assert stored["places_order"] is False
    rows = load_decision_records(tmp_path)
    assert rows[0]["action"] == "challenge"
    current = build_decision_inbox(
        last_scan={"at": "2026-12-29T14:47:00Z", "signals": [{"ticker": "UFPT"}]},
        records=rows,
    )
    item = next(row for row in current["items"] if row["ticker"] == "UFPT")
    assert item["last_decision"]["action"] == "challenge"
    later = build_decision_inbox(
        last_scan={"at": "2099-01-01T00:00:00Z", "signals": [{"ticker": "UFPT"}]},
        records=rows,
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
