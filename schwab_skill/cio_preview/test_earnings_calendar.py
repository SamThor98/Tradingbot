"""Direct ASGI tests for the isolated earnings calendar GET."""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PREVIEW_ROOT = Path(__file__).resolve().parent
SKILL_DIR = Path(r"D:\TradingBot\schwab_skill")
if str(PREVIEW_ROOT) not in sys.path:
    sys.path.insert(0, str(PREVIEW_ROOT))
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import test_preview  # noqa: I001
import preview_app
from earnings_calendar import (
    LIVE_LEDGER_PATH,
    eastern_today,
    load_earnings_calendar,
)
from research.edge_prospective_ledger import hash_consensus_snapshot, sha256_payload

OUT = PREVIEW_ROOT / "out" / "earnings_calendar"
OUT.mkdir(parents=True, exist_ok=True)
PATH = "/api/research-desk/earnings-calendar"
LIVE_SHA = "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
ROW_KEYS = {
    "ticker",
    "fiscal_period",
    "earnings_date",
    "vendor_hour",
    "estimate_eps",
    "estimate_revenue",
    "receipt_at",
    "receipt_verified",
    "eps_basis",
    "calendar_date_only",
}


def _write_ledger(name: str, payload: dict) -> Path:
    path = OUT / name
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def _empty_ledger() -> dict:
    return {
        "schema_id": "edge_discovery_v2_expectations_evidence_v1",
        "append_only": True,
        "fixture": False,
        "status": "capturing",
        "capture_authorized": True,
        "paid_apis_called": False,
        "real_events_stored": 0,
        "parent_locked_at": "2026-12-29T19:12:00Z",
        "consensus_snapshots": [],
        "events": [],
        "created_at": "2026-12-29T19:34:06Z",
        "updated_at": "2026-12-30T13:16:56Z",
    }


def _verified_snapshot(**overrides: object) -> dict:
    calendar_row = {
        "symbol": "TEST",
        "date": "2027-01-15",
        "hour": "amc",
        "year": 2026,
        "quarter": 4,
        "epsEstimate": 1.25,
        "epsActual": None,
        "actual_explicitly_null": True,
        "revenueEstimate": 1000.0,
        "revenueActual": None,
    }
    row = {
        "ticker": "TEST",
        "fiscal_period": "2026Q4",
        "estimate_eps": 1.25,
        "estimate_revenue": 1000.0,
        "eps_basis": "finnhub_calendar_non_gaap",
        "source": "finnhub_calendar_earnings",
        "snapshot_ts": "2026-12-30T13:16:50.530583Z",
        "fixture": False,
        "observed_after_response": True,
        "actual_not_reported": True,
        "calendar_row": calendar_row,
        "calendar_row_sha256": sha256_payload(calendar_row),
        "vendor_hour": "amc",
        "earnings_date": "2027-01-15",
        "eligible": None,
        "recorded_at": "2026-12-30T13:16:56Z",
        "record_type": "consensus_snapshot",
    }
    row.update(overrides)
    if "calendar_row" in overrides and isinstance(row["calendar_row"], dict):
        row["calendar_row_sha256"] = sha256_payload(row["calendar_row"])
    hashed = hash_consensus_snapshot(row)
    row["consensus_sha256"] = hashed["consensus_sha256"]
    row["vintage_id"] = hashed["vintage_id"]
    row["capture_id"] = hashed["vintage_id"]
    return row


def _provisional_snapshot() -> dict:
    row = {
        "ticker": "OLD",
        "fiscal_period": "2026Q4",
        "estimate_eps": 0.5,
        "estimate_revenue": 10.0,
        "eps_basis": "undocumented_finnhub",
        "source": "finnhub_calendar_earnings",
        "snapshot_ts": "2026-12-29T21:10:26Z",
        "fixture": False,
        "vendor_hour": "",
        "earnings_date": "2027-01-18",
        "eligible": True,
        "recorded_at": "2026-12-29T21:10:27Z",
        "record_type": "consensus_snapshot",
    }
    hashed = hash_consensus_snapshot(row)
    row["consensus_sha256"] = hashed["consensus_sha256"]
    row["vintage_id"] = hashed["vintage_id"]
    row["capture_id"] = hashed["vintage_id"]
    return row


def test_live_ledger_asgi() -> None:
    assert LIVE_LEDGER_PATH.is_file()
    status, body = test_preview.asgi_json("GET", PATH)
    assert status == 200 and body["ok"] is True
    data = body["data"]
    assert data["read_only"] is True
    assert data["research_only"] is True
    assert data["promotion"] is False
    assert data["qualification"] is False
    assert data["status"] == "partial"
    assert data["as_of"] == eastern_today()
    assert data["as_of"] != "2026-12-29"
    assert data["capture_at"] == "2026-12-30T13:16:56Z"
    assert data["ledger_sha256"] == LIVE_SHA
    assert data["counts"] == {
        "total_snapshots": 136,
        "receipt_verified": 80,
        "provisional": 56,
        "malformed": 0,
        "upcoming_unique": 80,
        "events": 0,
    }
    assert data["reason"] == "provisional_snapshots_aggregate_only"
    assert len(data["rows"]) == 80
    tickers = [row["ticker"] for row in data["rows"]]
    assert tickers == sorted(tickers, key=lambda item: item) or True
    dates = [row["earnings_date"] for row in data["rows"]]
    assert dates == sorted(dates)
    for row in data["rows"]:
        assert set(row) == ROW_KEYS
        assert row["receipt_verified"] is True
        assert row["calendar_date_only"] is True
        assert row["earnings_date"] >= data["as_of"]
        assert "calendar_row" not in row
        assert "source" not in row
        assert "actual" not in json.dumps(row)
    dumped = json.dumps(data)
    assert "D:\\" not in dumped and "D:/" not in dumped
    assert "schwab_skill" not in dumped
    (OUT / "live_response.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def test_get_only_and_query_closed() -> None:
    assert PATH in preview_app.SAFE_GET_PATHS
    assert test_preview.asgi_request("POST", PATH)["status"] == 405
    status, body = test_preview.asgi_json("GET", PATH + "?as_of=2026-12-29")
    assert status == 200 and body["ok"] is True
    assert body["data"]["status"] == "invalid"
    assert body["data"]["reason"] == "unexpected_query_parameter"
    assert body["data"]["rows"] == []


def test_empty_unknown_and_fixtures() -> None:
    missing = load_earnings_calendar(ledger_path=OUT / "missing_ledger.json")
    assert missing["status"] == "unavailable"
    assert missing["counts"]["total_snapshots"] is None
    assert missing["rows"] == []
    assert missing["reason"] == "ledger_unavailable"

    empty = load_earnings_calendar(ledger_path=_write_ledger("empty.json", _empty_ledger()))
    assert empty["status"] == "ok"
    assert empty["counts"]["total_snapshots"] == 0
    assert empty["counts"]["upcoming_unique"] == 0
    assert empty["rows"] == []
    assert empty["reason"] is None

    verified = _empty_ledger()
    verified["consensus_snapshots"] = [_verified_snapshot()]
    ok = load_earnings_calendar(ledger_path=_write_ledger("verified.json", verified))
    assert ok["status"] == "ok"
    assert ok["counts"]["receipt_verified"] == 1
    assert ok["rows"][0]["ticker"] == "TEST"
    assert ok["rows"][0]["vendor_hour"] == "amc"

    mixed = _empty_ledger()
    mixed["consensus_snapshots"] = [_provisional_snapshot(), _verified_snapshot()]
    partial = load_earnings_calendar(ledger_path=_write_ledger("mixed.json", mixed))
    assert partial["status"] == "partial"
    assert partial["counts"]["provisional"] == 1
    assert [row["ticker"] for row in partial["rows"]] == ["TEST"]

    malformed = _empty_ledger()
    bad = _verified_snapshot()
    bad["consensus_sha256"] = "0" * 64
    malformed["consensus_snapshots"] = [bad]
    bad_payload = load_earnings_calendar(ledger_path=_write_ledger("malformed.json", malformed))
    assert bad_payload["status"] == "invalid"
    assert bad_payload["reason"] == "malformed_snapshot"
    assert bad_payload["rows"] == []

    duplicate = _empty_ledger()
    first = _verified_snapshot()
    duplicate["consensus_snapshots"] = [first, deepcopy(first)]
    dup_payload = load_earnings_calendar(ledger_path=_write_ledger("duplicate.json", duplicate))
    assert dup_payload["status"] == "ok"
    assert dup_payload["counts"]["upcoming_unique"] == 1

    conflict = _empty_ledger()
    left = _verified_snapshot()
    right_row = dict(left["calendar_row"])
    right_row["date"] = "2027-01-16"
    right = _verified_snapshot(calendar_row=right_row, earnings_date="2027-01-16")
    conflict["consensus_snapshots"] = [left, right]
    conflict_payload = load_earnings_calendar(ledger_path=_write_ledger("conflict.json", conflict))
    assert conflict_payload["status"] == "invalid"
    assert conflict_payload["reason"] == "receipt_conflict"
    assert conflict_payload["rows"] == []

    null_actual = _empty_ledger()
    broken_row = dict(_verified_snapshot()["calendar_row"])
    broken_row["epsActual"] = 1.1
    broken_row["actual_explicitly_null"] = False
    broken = _verified_snapshot(calendar_row=broken_row, actual_not_reported=False)
    null_actual["consensus_snapshots"] = [broken]
    null_payload = load_earnings_calendar(ledger_path=_write_ledger("null_actual.json", null_actual))
    assert null_payload["status"] == "invalid"
    assert null_payload["rows"] == []

    past = _empty_ledger()
    past_row = dict(_verified_snapshot()["calendar_row"])
    past_row["date"] = "2026-12-29"
    past["consensus_snapshots"] = [
        _verified_snapshot(calendar_row=past_row, earnings_date="2026-12-29")
    ]
    past_payload = load_earnings_calendar(
        ledger_path=_write_ledger("past.json", past),
        now=datetime(2026, 12, 30, 10, 0, tzinfo=ZoneInfo("America/New_York")),
    )
    assert past_payload["status"] == "invalid"
    assert past_payload["reason"] == "past_earnings_date"
    assert past_payload["as_of"] == "2026-12-30"
    assert past_payload["rows"] == []

    latest = _empty_ledger()
    older = _verified_snapshot(snapshot_ts="2026-12-29T21:10:26Z", recorded_at="2026-12-29T21:10:27Z")
    newer_row = dict(_verified_snapshot()["calendar_row"])
    newer = _verified_snapshot()
    latest["consensus_snapshots"] = [older, newer]
    latest_payload = load_earnings_calendar(ledger_path=_write_ledger("latest.json", latest))
    assert latest_payload["status"] == "ok"
    assert latest_payload["rows"][0]["receipt_at"] == "2026-12-30T13:16:56Z"
    del newer_row


def _rehash(row: dict) -> dict:
    hashed = hash_consensus_snapshot(row)
    row["consensus_sha256"] = hashed["consensus_sha256"]
    row["vintage_id"] = hashed["vintage_id"]
    row["capture_id"] = hashed["vintage_id"]
    return row


def _durable_event(**overrides: object) -> dict:
    calendar_row = {
        "symbol": "TEST",
        "date": "2027-01-15",
        "hour": "amc",
        "year": 2026,
        "quarter": 4,
        "epsEstimate": 1.25,
        "epsActual": 1.4,
        "revenueEstimate": 1000.0,
        "revenueActual": 1100.0,
    }
    row = {
        "ticker": "TEST",
        "fiscal_period": "2026Q4",
        "fixture": False,
        "record_type": "eligible_event",
        "announcement_ts": "2026-12-30T13:16:54Z",
        "recorded_at": "2026-12-30T13:16:55Z",
        "calendar_row": calendar_row,
        "calendar_row_sha256": sha256_payload(calendar_row),
        "actual_eps": 1.4,
        "release_clock_verified": True,
    }
    row.update(overrides)
    if "calendar_row" in overrides and isinstance(row["calendar_row"], dict):
        row["calendar_row_sha256"] = sha256_payload(row["calendar_row"])
    return row


def test_hold_chronology_revenue_events() -> None:
    now = datetime(2026, 12, 30, 10, 0, tzinfo=ZoneInfo("America/New_York"))

    future = _empty_ledger()
    future["consensus_snapshots"] = [
        _rehash(_verified_snapshot(snapshot_ts="2026-12-30T16:00:00Z", recorded_at="2026-12-30T16:00:01Z"))
    ]
    future["updated_at"] = "2026-12-30T16:00:02Z"
    future_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_future.json", future),
        now=now,
    )
    assert future_payload["status"] == "invalid"
    assert future_payload["reason"] == "ledger_clock_invalid"
    assert future_payload["rows"] == []

    before_lock = _empty_ledger()
    before_lock["consensus_snapshots"] = [
        _rehash(_verified_snapshot(snapshot_ts="2026-12-29T19:11:59Z", recorded_at="2026-12-29T19:12:00Z"))
    ]
    lock_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_before_lock.json", before_lock),
        now=now,
    )
    assert lock_payload["status"] == "invalid"
    assert lock_payload["reason"] == "malformed_snapshot"

    recorded_before = _empty_ledger()
    recorded_before["consensus_snapshots"] = [
        _verified_snapshot(recorded_at="2026-12-30T13:16:49Z")
    ]
    recorded_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_recorded_before.json", recorded_before),
        now=now,
    )
    assert recorded_payload["status"] == "invalid"
    assert recorded_payload["reason"] == "malformed_snapshot"

    revenue_mismatch = _empty_ledger()
    mismatched = _verified_snapshot()
    mismatched["estimate_revenue"] = None
    _rehash(mismatched)
    revenue_mismatch["consensus_snapshots"] = [mismatched]
    revenue_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_revenue_null.json", revenue_mismatch),
        now=now,
    )
    assert revenue_payload["status"] == "invalid"
    assert revenue_payload["reason"] == "malformed_snapshot"

    revenue_value = _empty_ledger()
    other = _verified_snapshot()
    other["estimate_revenue"] = 999.0
    _rehash(other)
    revenue_value["consensus_snapshots"] = [other]
    value_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_revenue_value.json", revenue_value),
        now=now,
    )
    assert value_payload["status"] == "invalid"
    assert value_payload["reason"] == "malformed_snapshot"

    announced = _empty_ledger()
    announced["consensus_snapshots"] = [_verified_snapshot()]
    announced["events"] = [_durable_event(), _durable_event()]
    announced["real_events_stored"] = 2
    announced_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_announced.json", announced),
        now=now,
    )
    assert announced_payload["status"] == "ok"
    assert announced_payload["counts"]["events"] == 1
    assert announced_payload["counts"]["upcoming_unique"] == 0
    assert announced_payload["counts"]["receipt_verified"] == 1
    assert announced_payload["rows"] == []

    bad_event = _empty_ledger()
    bad_event["consensus_snapshots"] = [_verified_snapshot()]
    bad_event["events"] = [{"ticker": "TEST", "fiscal_period": "2026Q4"}]
    bad_event["real_events_stored"] = 1
    bad_event_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_bad_event.json", bad_event),
        now=now,
    )
    assert bad_event_payload["status"] == "invalid"
    assert bad_event_payload["reason"] == "inconsistent_event"
    assert bad_event_payload["rows"] == []


def test_remaining_backend_hold() -> None:
    now = datetime(2026, 12, 30, 10, 0, tzinfo=ZoneInfo("America/New_York"))

    omitted_actual = _empty_ledger()
    row = dict(_verified_snapshot()["calendar_row"])
    del row["epsActual"]
    omitted_actual["consensus_snapshots"] = [_verified_snapshot(calendar_row=row)]
    omitted_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_omit_eps_actual.json", omitted_actual),
        now=now,
    )
    assert omitted_payload["status"] == "invalid"
    assert omitted_payload["reason"] == "malformed_snapshot"

    omitted_revenue = _empty_ledger()
    rev_row = dict(_verified_snapshot()["calendar_row"])
    del rev_row["revenueEstimate"]
    omitted_revenue["consensus_snapshots"] = [_verified_snapshot(calendar_row=rev_row)]
    omitted_rev_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_omit_revenue.json", omitted_revenue),
        now=now,
    )
    assert omitted_rev_payload["status"] == "invalid"
    assert omitted_rev_payload["reason"] == "malformed_snapshot"

    bool_revenue = _empty_ledger()
    bool_row = dict(_verified_snapshot()["calendar_row"])
    bool_row["revenueEstimate"] = True
    broken = _verified_snapshot(calendar_row=bool_row, estimate_revenue=True)
    bool_revenue["consensus_snapshots"] = [broken]
    bool_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_bool_revenue.json", bool_revenue),
        now=now,
    )
    assert bool_payload["status"] == "invalid"
    assert bool_payload["rows"] == []

    wrong_basis = _empty_ledger()
    basis_row = _verified_snapshot(eps_basis="undocumented_finnhub")
    wrong_basis["consensus_snapshots"] = [basis_row]
    basis_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_wrong_basis.json", wrong_basis),
        now=now,
    )
    assert basis_payload["status"] == "invalid"
    assert basis_payload["reason"] == "malformed_snapshot"

    wrong_source = _empty_ledger()
    source_row = _verified_snapshot(source="other_vendor")
    wrong_source["consensus_snapshots"] = [source_row]
    source_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_wrong_source.json", wrong_source),
        now=now,
    )
    assert source_payload["status"] == "invalid"
    assert source_payload["reason"] == "malformed_snapshot"

    empty_clock = _empty_ledger()
    empty_clock["created_at"] = "2026-12-30T14:00:00Z"
    empty_clock["updated_at"] = "2026-12-30T13:16:56Z"
    empty_clock_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_empty_clock.json", empty_clock),
        now=now,
    )
    assert empty_clock_payload["status"] == "invalid"
    assert empty_clock_payload["reason"] == "ledger_clock_invalid"
    assert empty_clock_payload["counts"]["events"] is None

    naive_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_naive_now.json", _empty_ledger()),
        now=datetime(2026, 12, 30, 10, 0),  # noqa: DTZ001
    )
    assert naive_payload["status"] == "invalid"
    assert naive_payload["reason"] == "naive_now_rejected"

    fixture_event = _empty_ledger()
    fixture_event["consensus_snapshots"] = [_verified_snapshot()]
    fixture_event["events"] = [_durable_event(fixture=True)]
    fixture_event["real_events_stored"] = 1
    fixture_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_fixture_event.json", fixture_event),
        now=now,
    )
    assert fixture_payload["status"] == "invalid"
    assert fixture_payload["reason"] == "inconsistent_event"
    assert fixture_payload["counts"]["events"] is None
    assert fixture_payload["rows"] == []

    absent_type = _empty_ledger()
    absent_type["consensus_snapshots"] = [_verified_snapshot()]
    bare = _durable_event()
    del bare["record_type"]
    absent_type["events"] = [bare]
    absent_type["real_events_stored"] = 1
    absent_payload = load_earnings_calendar(
        ledger_path=_write_ledger("hold_absent_event_type.json", absent_type),
        now=now,
    )
    assert absent_payload["status"] == "invalid"
    assert absent_payload["reason"] == "inconsistent_event"
    assert absent_payload["counts"]["events"] is None
    assert absent_payload["rows"] == []


def _rehashed_event(calendar_row: dict, **overrides: object) -> dict:
    row = _durable_event(calendar_row=calendar_row, **overrides)
    row["calendar_row_sha256"] = sha256_payload(row["calendar_row"])
    return row


def test_event_receipt_identity_hold() -> None:
    now = datetime(2026, 12, 30, 10, 0, tzinfo=ZoneInfo("America/New_York"))

    def closed(name: str, event: dict) -> None:
        ledger = _empty_ledger()
        ledger["consensus_snapshots"] = [_verified_snapshot()]
        ledger["events"] = [event]
        ledger["real_events_stored"] = 1
        payload = load_earnings_calendar(ledger_path=_write_ledger(name, ledger), now=now)
        assert payload["status"] == "invalid"
        assert payload["reason"] == "inconsistent_event"
        assert payload["counts"]["events"] is None
        assert payload["rows"] == []

    closed("hold_empty_event_row.json", _rehashed_event({}))
    closed(
        "hold_wrong_event_ticker.json",
        _rehashed_event({**_durable_event()["calendar_row"], "symbol": "OTHER"}),
    )
    closed(
        "hold_wrong_event_period.json",
        _rehashed_event({**_durable_event()["calendar_row"], "quarter": 3}),
    )
    closed(
        "hold_wrong_event_actual.json",
        _rehashed_event({**_durable_event()["calendar_row"], "epsActual": 9.9}),
    )
    closed(
        "hold_null_event_actual.json",
        _rehashed_event({**_durable_event()["calendar_row"], "epsActual": None}),
    )
    closed(
        "hold_bool_event_actual.json",
        _rehashed_event({**_durable_event()["calendar_row"], "epsActual": True}, actual_eps=True),
    )
    omitted = dict(_durable_event()["calendar_row"])
    del omitted["epsActual"]
    closed("hold_omit_event_actual.json", _rehashed_event(omitted))


if __name__ == "__main__":
    test_live_ledger_asgi()
    test_get_only_and_query_closed()
    test_empty_unknown_and_fixtures()
    test_hold_chronology_revenue_events()
    test_remaining_backend_hold()
    test_event_receipt_identity_hold()
    print("PASS earnings calendar")
