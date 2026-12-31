"""Read-only earnings calendar from the stored prospective evidence ledger.

Research only. Does not capture, score, or invent rows. Vendor date/hour and
estimate basis are not issuer-confirmed event time or reconciliation.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import sys
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.edge_prospective_ledger import (
    SCHEMA_ID,
    event_identity,
    hash_consensus_snapshot,
    parse_utc_timestamp,
    sha256_payload,
    snapshot_receipt_verified,
)

LOG = logging.getLogger(__name__)

LIVE_LEDGER_PATH = (
    SKILL_DIR / "research" / "out" / "prospective" / "evidence_ledger.json"
)
EASTERN = ZoneInfo("America/New_York")
PARENT_LOCK = "2026-12-29T19:12:00Z"
VERIFIED_SOURCE = "finnhub_calendar_earnings"
VERIFIED_EPS_BASIS = "finnhub_calendar_non_gaap"
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9]{0,9}$")
FISCAL_RE = re.compile(r"^[0-9]{4}Q[1-4]$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
ALLOWED_HOURS = frozenset({"", "bmo", "amc", "dmh"})
RECEIPT_KEYS = (
    "calendar_row",
    "calendar_row_sha256",
    "observed_after_response",
    "actual_not_reported",
)
ABS_PATH_MARKERS = ("D:\\", "D:/", "C:\\", "C:/", "/Users/", "/home/", "/tmp/", "/var/")


def _aware_now(now: datetime | None) -> datetime | None:
    if now is None:
        return datetime.now(EASTERN)
    if now.tzinfo is None or now.utcoffset() is None:
        return None
    return now


def eastern_today(now: datetime | None = None) -> str:
    clock = _aware_now(now)
    if clock is None:
        raise ValueError("naive_now_rejected")
    return clock.astimezone(EASTERN).date().isoformat()


def _null_counts() -> dict[str, int | None]:
    return {
        "total_snapshots": None,
        "receipt_verified": None,
        "provisional": None,
        "malformed": None,
        "upcoming_unique": None,
        "events": None,
    }


def closed_payload(
    *,
    status: str,
    reason: str | None,
    as_of: str | None = None,
    capture_at: str | None = None,
    ledger_sha256: str | None = None,
    counts: dict[str, int | None] | None = None,
    rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "read_only": True,
        "research_only": True,
        "promotion": False,
        "qualification": False,
        "status": status,
        "as_of": as_of,
        "capture_at": capture_at,
        "ledger_sha256": ledger_sha256,
        "counts": counts if counts is not None else _null_counts(),
        "rows": rows if rows is not None else [],
        "reason": reason,
    }


def _contains_abs_path(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_contains_abs_path(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_abs_path(item) for item in value)
    if isinstance(value, str):
        return any(marker in value for marker in ABS_PATH_MARKERS)
    return False


def _finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _exact_date(value: Any) -> date | None:
    if not isinstance(value, str) or DATE_RE.fullmatch(value) is None:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    if parsed.isoformat() != value:
        return None
    return parsed


def _vendor_hour(value: Any) -> str | None | object:
    if value is None:
        return None
    if not isinstance(value, str) or value not in ALLOWED_HOURS:
        return _INVALID
    return None if value == "" else value


_INVALID = object()


def _has_receipt_fields(row: Mapping[str, Any]) -> bool:
    return any(key in row for key in RECEIPT_KEYS)


def _identity_ok(row: Mapping[str, Any]) -> bool:
    ticker = row.get("ticker")
    period = row.get("fiscal_period")
    return (
        isinstance(ticker, str)
        and TICKER_RE.fullmatch(ticker) is not None
        and ticker == ticker.upper()
        and isinstance(period, str)
        and FISCAL_RE.fullmatch(period) is not None
    )


def _clock_now(now: datetime | None) -> datetime | None:
    return _aware_now(now)


def _ledger_chronology_ok(
    *,
    created_at: Any,
    updated_at: Any,
    now: datetime,
    lock: datetime,
) -> bool:
    created = parse_utc_timestamp(created_at)
    updated = parse_utc_timestamp(updated_at)
    current = now.astimezone(lock.tzinfo) if now.tzinfo is not None else None
    if created is None or updated is None or current is None:
        return False
    return lock <= created <= updated <= current


def _chronology_ok(
    *,
    snapshot_ts: Any,
    recorded_at: Any,
    updated_at: Any,
    now: datetime,
    lock: datetime,
) -> bool:
    snapshot = parse_utc_timestamp(snapshot_ts)
    recorded = parse_utc_timestamp(recorded_at)
    updated = parse_utc_timestamp(updated_at)
    current = now.astimezone(lock.tzinfo) if now.tzinfo is not None else None
    if snapshot is None or recorded is None or updated is None or current is None:
        return False
    return lock <= snapshot <= recorded <= updated <= current


def _vintage_ok(row: Mapping[str, Any]) -> bool:
    hashed = hash_consensus_snapshot(row)
    vintage = row.get("vintage_id")
    capture = row.get("capture_id")
    return (
        hashed.get("consensus_sha256") == row.get("consensus_sha256")
        and isinstance(vintage, str)
        and vintage == hashed.get("vintage_id")
        and isinstance(capture, str)
        and capture == vintage
        and parse_utc_timestamp(row.get("snapshot_ts")) is not None
        and parse_utc_timestamp(row.get("recorded_at")) is not None
        and row.get("record_type") == "consensus_snapshot"
        and row.get("fixture") is False
        and _finite_number(row.get("estimate_eps"))
    )


def _verified_calendar_fields_ok(row: Mapping[str, Any]) -> bool:
    payload = row.get("calendar_row")
    if not isinstance(payload, dict):
        return False
    hour = _vendor_hour(row.get("vendor_hour"))
    row_hour = payload.get("hour")
    earn = _exact_date(row.get("earnings_date"))
    row_date = _exact_date(payload.get("date"))
    revenue = row.get("estimate_revenue")
    if "revenueEstimate" not in payload:
        return False
    row_revenue = payload.get("revenueEstimate")
    if revenue is None:
        revenue_ok = row_revenue is None
    else:
        revenue_ok = _finite_number(revenue) and _finite_number(row_revenue) and row_revenue == revenue
    return (
        hour is not _INVALID
        and isinstance(row_hour, str)
        and row_hour in ALLOWED_HOURS
        and ((hour is None and row_hour == "") or hour == row_hour)
        and earn is not None
        and row_date is not None
        and earn == row_date
        and "epsActual" in payload
        and payload.get("epsActual") is None
        and payload.get("actual_explicitly_null") is True
        and revenue_ok
        and row.get("source") == VERIFIED_SOURCE
        and row.get("eps_basis") == VERIFIED_EPS_BASIS
        and sha256_payload(payload) == row.get("calendar_row_sha256")
    )


def _classify_snapshot(
    row: Any,
    *,
    updated_at: Any,
    now: datetime,
    lock: datetime,
) -> str:
    if not isinstance(row, dict):
        return "malformed"
    if not _identity_ok(row) or not _vintage_ok(row):
        return "malformed"
    if not _chronology_ok(
        snapshot_ts=row.get("snapshot_ts"),
        recorded_at=row.get("recorded_at"),
        updated_at=updated_at,
        now=now,
        lock=lock,
    ):
        return "malformed"
    if _exact_date(row.get("earnings_date")) is None:
        return "malformed"
    if _vendor_hour(row.get("vendor_hour")) is _INVALID:
        return "malformed"
    if snapshot_receipt_verified(row):
        if not _verified_calendar_fields_ok(row):
            return "malformed"
        return "verified"
    if _has_receipt_fields(row):
        return "malformed"
    return "provisional"


def _event_receipt_ok(row: Mapping[str, Any]) -> bool:
    payload = row.get("calendar_row")
    digest = row.get("calendar_row_sha256")
    if not isinstance(payload, dict) or not isinstance(digest, str):
        return False
    if sha256_payload(payload) != digest:
        return False
    if any(key not in payload for key in ("symbol", "year", "quarter", "epsActual")):
        return False
    symbol = payload.get("symbol")
    year = payload.get("year")
    quarter = payload.get("quarter")
    actual = payload.get("epsActual")
    event_actual = row.get("actual_eps")
    ticker = row.get("ticker")
    period = row.get("fiscal_period")
    if not isinstance(symbol, str) or not symbol or not isinstance(ticker, str) or symbol != ticker:
        return False
    if isinstance(year, bool) or isinstance(quarter, bool):
        return False
    if not isinstance(year, int) or not isinstance(quarter, int):
        return False
    if not isinstance(period, str) or f"{year}Q{quarter}" != period:
        return False
    if not _finite_number(actual) or not _finite_number(event_actual):
        return False
    return actual == event_actual


def _event_record_ok(
    row: Any,
    *,
    updated_at: Any,
    now: datetime,
    lock: datetime,
    record_type: str,
) -> bool:
    if not isinstance(row, dict):
        return False
    if row.get("fixture") is not False:
        return False
    if row.get("record_type") != record_type:
        return False
    if not _event_receipt_ok(row):
        return False
    ticker, period = event_identity(row)
    if TICKER_RE.fullmatch(ticker) is None or FISCAL_RE.fullmatch(period) is None:
        return False
    announcement = parse_utc_timestamp(row.get("announcement_ts"))
    updated = parse_utc_timestamp(updated_at)
    current = now.astimezone(lock.tzinfo) if now.tzinfo is not None else None
    if announcement is None or updated is None or current is None:
        return False
    if not (lock <= announcement <= updated <= current):
        return False
    recorded = row.get("recorded_at")
    if recorded is None or not _chronology_ok(
        snapshot_ts=row.get("announcement_ts"),
        recorded_at=recorded,
        updated_at=updated_at,
        now=now,
        lock=lock,
    ):
        return False
    observed = row.get("actual_observed_at")
    if observed is not None:
        observed_clock = parse_utc_timestamp(observed)
        if observed_clock is None or not (announcement <= observed_clock <= updated):
            return False
    return True


def _announced_identities(
    events: list[Any],
    observations: Any,
    *,
    updated_at: Any,
    now: datetime,
    lock: datetime,
) -> tuple[set[tuple[str, str]] | None, str | None]:
    identities: dict[tuple[str, str], str] = {}
    for row in events:
        if not _event_record_ok(
            row,
            updated_at=updated_at,
            now=now,
            lock=lock,
            record_type="eligible_event",
        ):
            return None, "inconsistent_event"
        key = event_identity(row)
        stamp = str(row.get("announcement_ts"))
        prior = identities.get(key)
        if prior is not None and prior != stamp:
            return None, "inconsistent_event"
        identities[key] = stamp
    if observations is None:
        return set(identities), None
    if not isinstance(observations, list):
        return None, "inconsistent_event"
    for row in observations:
        if not _event_record_ok(
            row,
            updated_at=updated_at,
            now=now,
            lock=lock,
            record_type="eligible_event_observation",
        ):
            return None, "inconsistent_event"
        key = event_identity(row)
        if key not in identities:
            return None, "inconsistent_event"
        if identities[key] != str(row.get("announcement_ts")):
            return None, "inconsistent_event"
    return set(identities), None


def _row_payload(row: Mapping[str, Any]) -> dict[str, Any]:
    hour = _vendor_hour(row.get("vendor_hour"))
    revenue = row.get("estimate_revenue")
    return {
        "ticker": str(row["ticker"]),
        "fiscal_period": str(row["fiscal_period"]),
        "earnings_date": str(row["earnings_date"]),
        "vendor_hour": None if hour is None or hour is _INVALID else hour,
        "estimate_eps": float(row["estimate_eps"]),
        "estimate_revenue": None if revenue is None else float(revenue),
        "receipt_at": str(row["recorded_at"]),
        "receipt_verified": True,
        "eps_basis": str(row["eps_basis"]),
        "calendar_date_only": True,
    }


def _ledger_schema_ok(ledger: Mapping[str, Any]) -> str | None:
    if ledger.get("schema_id") != SCHEMA_ID:
        return "ledger_schema_mismatch"
    if ledger.get("append_only") is not True:
        return "ledger_not_append_only"
    if ledger.get("fixture") is not False:
        return "ledger_fixture_flag"
    if ledger.get("capture_authorized") is not True:
        return "ledger_not_authorized"
    if ledger.get("parent_locked_at") != PARENT_LOCK:
        return "parent_lock_mismatch"
    if not isinstance(ledger.get("consensus_snapshots"), list):
        return "snapshots_missing"
    if not isinstance(ledger.get("events"), list):
        return "events_missing"
    events = ledger.get("events") or []
    observations = ledger.get("event_observations")
    if observations is not None and not isinstance(observations, list):
        return "event_observations_invalid"
    stored = ledger.get("real_events_stored")
    if not isinstance(stored, int) or isinstance(stored, bool) or stored < 0:
        return "real_events_stored_invalid"
    if stored != len(events):
        return "real_events_stored_mismatch"
    if parse_utc_timestamp(ledger.get("updated_at")) is None:
        return "updated_at_invalid"
    if parse_utc_timestamp(ledger.get("created_at")) is None:
        return "created_at_invalid"
    return None


def load_earnings_calendar(
    *,
    ledger_path: Path | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    clock = _clock_now(now)
    if clock is None:
        return closed_payload(
            status="invalid",
            reason="naive_now_rejected",
        )
    as_of = eastern_today(clock)
    path = Path(ledger_path) if ledger_path is not None else LIVE_LEDGER_PATH
    if not path.is_file():
        return closed_payload(
            status="unavailable",
            reason="ledger_unavailable",
            as_of=as_of,
        )
    try:
        raw = path.read_bytes()
        ledger_sha256 = hashlib.sha256(raw).hexdigest()
        payload = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        LOG.warning("earnings calendar ledger unreadable: %s", exc)
        return closed_payload(
            status="invalid",
            reason="ledger_unreadable",
            as_of=as_of,
        )
    if not isinstance(payload, dict):
        return closed_payload(
            status="invalid",
            reason="ledger_not_object",
            as_of=as_of,
            ledger_sha256=ledger_sha256,
        )

    schema_error = _ledger_schema_ok(payload)
    capture_at = payload.get("updated_at") if isinstance(payload.get("updated_at"), str) else None
    if schema_error:
        return closed_payload(
            status="invalid",
            reason=schema_error,
            as_of=as_of,
            capture_at=capture_at,
            ledger_sha256=ledger_sha256,
        )

    snapshots = list(payload.get("consensus_snapshots") or [])
    events = list(payload.get("events") or [])
    observations = payload.get("event_observations")
    lock = parse_utc_timestamp(payload.get("parent_locked_at"))
    updated_at = payload.get("updated_at")
    created_at = payload.get("created_at")
    if lock is None or not _ledger_chronology_ok(
        created_at=created_at,
        updated_at=updated_at,
        now=clock,
        lock=lock,
    ):
        return closed_payload(
            status="invalid",
            reason="ledger_clock_invalid",
            as_of=as_of,
            capture_at=capture_at,
            ledger_sha256=ledger_sha256,
        )
    announced, event_error = _announced_identities(
        events,
        observations,
        updated_at=updated_at,
        now=clock,
        lock=lock,
    )
    if event_error or announced is None:
        return closed_payload(
            status="invalid",
            reason=event_error or "inconsistent_event",
            as_of=as_of,
            capture_at=capture_at,
            ledger_sha256=ledger_sha256,
        )
    event_count = len(announced)

    verified_rows: list[dict[str, Any]] = []
    provisional = 0
    malformed = 0
    for row in snapshots:
        kind = _classify_snapshot(row, updated_at=updated_at, now=clock, lock=lock)
        if kind == "verified":
            verified_rows.append(row)
        elif kind == "provisional":
            provisional += 1
        else:
            malformed += 1

    counts = {
        "total_snapshots": len(snapshots),
        "receipt_verified": len(verified_rows),
        "provisional": provisional,
        "malformed": malformed,
        "upcoming_unique": None,
        "events": event_count,
    }
    if malformed:
        return closed_payload(
            status="invalid",
            reason="malformed_snapshot",
            as_of=as_of,
            capture_at=capture_at,
            ledger_sha256=ledger_sha256,
            counts=counts,
        )

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in verified_rows:
        key = (str(row["ticker"]), str(row["fiscal_period"]))
        grouped.setdefault(key, []).append(row)

    chosen: list[dict[str, Any]] = []
    today = date.fromisoformat(as_of)
    for key, group in grouped.items():
        ranked = sorted(
            group,
            key=lambda item: (
                parse_utc_timestamp(item.get("snapshot_ts")),
                parse_utc_timestamp(item.get("recorded_at")),
            ),
        )
        latest_ts = parse_utc_timestamp(ranked[-1].get("snapshot_ts"))
        latest = [
            item
            for item in ranked
            if parse_utc_timestamp(item.get("snapshot_ts")) == latest_ts
        ]
        signatures = {
            (
                item.get("earnings_date"),
                item.get("vendor_hour"),
                item.get("estimate_eps"),
                item.get("estimate_revenue"),
                item.get("consensus_sha256"),
            )
            for item in latest
        }
        if len(signatures) > 1:
            counts["upcoming_unique"] = None
            return closed_payload(
                status="invalid",
                reason="receipt_conflict",
                as_of=as_of,
                capture_at=capture_at,
                ledger_sha256=ledger_sha256,
                counts=counts,
            )
        winner = latest[-1]
        if key in announced:
            continue
        earn = _exact_date(winner.get("earnings_date"))
        if earn is None:
            counts["upcoming_unique"] = None
            return closed_payload(
                status="invalid",
                reason="earnings_date_invalid",
                as_of=as_of,
                capture_at=capture_at,
                ledger_sha256=ledger_sha256,
                counts=counts,
            )
        if earn < today:
            counts["upcoming_unique"] = None
            return closed_payload(
                status="invalid",
                reason="past_earnings_date",
                as_of=as_of,
                capture_at=capture_at,
                ledger_sha256=ledger_sha256,
                counts=counts,
            )
        chosen.append(winner)

    chosen.sort(key=lambda item: (item["earnings_date"], item["ticker"], item["fiscal_period"]))
    rows = [_row_payload(item) for item in chosen]
    counts["upcoming_unique"] = len(rows)
    status = "partial" if provisional else "ok"
    reason = "provisional_snapshots_aggregate_only" if provisional else None
    result = closed_payload(
        status=status,
        reason=reason,
        as_of=as_of,
        capture_at=capture_at,
        ledger_sha256=ledger_sha256,
        counts=counts,
        rows=rows,
    )
    if _contains_abs_path(result):
        return closed_payload(
            status="unavailable",
            reason="path_leak_blocked",
            as_of=as_of,
        )
    return result
