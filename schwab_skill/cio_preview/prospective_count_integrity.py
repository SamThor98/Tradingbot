"""Isolated prospective count adapter.

Classifies stored ledger rows with the durable receipt contract. Counts stay
mutually exclusive. Audit and ledger identity must match. Missing or conflicting
fields fail closed to Unknown. Does not capture, score, or mutate evidence.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
LEDGER_PATH = SKILL_DIR / "research" / "out" / "prospective" / "evidence_ledger.json"
LEDGER_SCHEMA_ID = "edge_discovery_v2_expectations_evidence_v1"
RECEIPT_KEYS = (
    "calendar_row",
    "calendar_row_sha256",
    "observed_after_response",
    "actual_not_reported",
)
CANONICAL_COUNT_KEYS = (
    "n_consensus_snapshots",
    "n_malformed_snapshots",
    "n_receipt_verified_snapshots",
    "n_events",
)
ALIAS_COUNT_KEYS = (
    "n_verified_snapshots",
    "n_legacy_snapshots",
    "n_provisional_snapshots",
    "real_events_stored",
)
CORRECTED_COUNT_KEYS = CANONICAL_COUNT_KEYS + ALIAS_COUNT_KEYS

if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))


def strict_nonneg_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    if value < 0:
        return None
    return value


def _unknown_receipt() -> dict[str, Any]:
    return {
        "readable": False,
        "ledger_sha256": None,
        "ledger_updated_at": None,
        "n_consensus_snapshots": None,
        "n_malformed_snapshots": None,
        "n_receipt_verified_snapshots": None,
        "n_provisional_snapshots": None,
        "n_legacy_snapshots": None,
        "n_events": None,
    }


def _explicit_legacy(row: dict[str, Any]) -> bool:
    return row.get("legacy") is True or row.get("record_class") == "legacy"


def _receipt_fields_present(row: dict[str, Any]) -> bool:
    return any(key in row for key in RECEIPT_KEYS)


def classify_snapshot_row(row: Any) -> str:
    """Return exactly one of malformed, legacy, verified, provisional."""
    if not isinstance(row, dict):
        return "malformed"

    from research.edge_prospective_ledger import (
        _valid_digest,
        hash_consensus_snapshot,
        parse_utc_timestamp,
        snapshot_receipt_verified,
    )

    ticker = str(row.get("ticker") or "").strip().upper()
    period = row.get("fiscal_period")
    digest = row.get("consensus_sha256")
    if (
        not ticker
        or not isinstance(period, str)
        or not period
        or parse_utc_timestamp(row.get("snapshot_ts")) is None
        or not _valid_digest(digest)
    ):
        return "malformed"
    if hash_consensus_snapshot(row).get("consensus_sha256") != digest:
        return "malformed"
    vintage = row.get("vintage_id")
    if vintage is not None and vintage != str(digest)[:16]:
        return "malformed"
    record_type = row.get("record_type")
    if record_type is not None and record_type != "consensus_snapshot":
        return "malformed"
    if _receipt_fields_present(row) and not snapshot_receipt_verified(row):
        return "malformed"
    if _explicit_legacy(row):
        return "legacy"
    if snapshot_receipt_verified(row):
        return "verified"
    return "provisional"


def count_ledger_receipts(
    ledger: Any,
    *,
    ledger_sha256: str | None = None,
) -> dict[str, Any]:
    """Count exclusive receipt classes. Missing stays missing."""
    if not isinstance(ledger, dict):
        return _unknown_receipt()
    if ledger.get("schema_id") != LEDGER_SCHEMA_ID:
        return _unknown_receipt()
    rows = ledger.get("consensus_snapshots") if "consensus_snapshots" in ledger else None
    events = ledger.get("events") if "events" in ledger else None
    updated_at = ledger.get("updated_at") if isinstance(ledger.get("updated_at"), str) else None
    if rows is None:
        out = _unknown_receipt()
        out["readable"] = True
        out["ledger_sha256"] = ledger_sha256
        out["ledger_updated_at"] = updated_at
        if isinstance(events, list):
            out["n_events"] = len(events)
        return out
    if not isinstance(rows, list):
        return _unknown_receipt()

    counts = {"malformed": 0, "legacy": 0, "verified": 0, "provisional": 0}
    for row in rows:
        counts[classify_snapshot_row(row)] += 1
    n_events = len(events) if isinstance(events, list) else None
    return {
        "readable": True,
        "ledger_sha256": ledger_sha256,
        "ledger_updated_at": updated_at,
        "n_consensus_snapshots": len(rows),
        "n_malformed_snapshots": counts["malformed"],
        "n_receipt_verified_snapshots": counts["verified"],
        "n_provisional_snapshots": counts["provisional"],
        "n_legacy_snapshots": counts["legacy"],
        "n_events": n_events,
    }


def load_ledger_receipts(path: Path | None = None) -> dict[str, Any]:
    target = path or LEDGER_PATH
    try:
        raw = target.read_bytes()
        payload = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return _unknown_receipt()
    return count_ledger_receipts(payload, ledger_sha256=hashlib.sha256(raw).hexdigest())


def _fail_closed(payload: dict[str, Any], reason: str) -> dict[str, Any]:
    out = dict(payload)
    for key in CORRECTED_COUNT_KEYS:
        out[key] = None
    out["legacy_unverified"] = None
    out["status"] = "invalid"
    out["reason"] = reason
    out["promotion"] = False
    if "qualification" in out:
        out["qualification"] = False
    return out


def _present_invalid_count(payload: dict[str, Any], key: str) -> bool:
    if key not in payload:
        return False
    value = payload.get(key)
    if value is None:
        return False
    return strict_nonneg_int(value) is None


def correct_prospective_counts(
    payload: dict[str, Any],
    receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Keep canonical totals only when audit and ledger identity agree."""
    out = dict(payload)
    counts = receipt if isinstance(receipt, dict) else load_ledger_receipts()

    for key in CORRECTED_COUNT_KEYS:
        if _present_invalid_count(payload, key):
            return _fail_closed(out, "invalid_count")

    verified_alias = payload.get("n_verified_snapshots") if "n_verified_snapshots" in payload else None
    verified_canonical = (
        payload.get("n_receipt_verified_snapshots") if "n_receipt_verified_snapshots" in payload else None
    )
    if (
        "n_verified_snapshots" in payload
        and "n_receipt_verified_snapshots" in payload
        and verified_alias is not None
        and verified_canonical is not None
        and strict_nonneg_int(verified_alias) != strict_nonneg_int(verified_canonical)
    ):
        return _fail_closed(out, "alias_conflict")

    events_alias = payload.get("real_events_stored") if "real_events_stored" in payload else None
    events_canonical = payload.get("n_events") if "n_events" in payload else None
    if (
        "real_events_stored" in payload
        and "n_events" in payload
        and events_alias is not None
        and events_canonical is not None
        and strict_nonneg_int(events_alias) != strict_nonneg_int(events_canonical)
    ):
        return _fail_closed(out, "event_count_mismatch")

    if not counts.get("readable"):
        return _fail_closed(out, "ledger_unreadable")

    from research.edge_prospective_ledger import _valid_digest, parse_utc_timestamp

    audit_sha = payload.get("evidence_ledger_sha256") if "evidence_ledger_sha256" in payload else None
    ledger_sha = counts.get("ledger_sha256")
    if not _valid_digest(audit_sha) or not _valid_digest(ledger_sha) or audit_sha != ledger_sha:
        return _fail_closed(out, "ledger_sha_mismatch")

    audit_clock = payload.get("ledger_updated_at") if "ledger_updated_at" in payload else None
    ledger_clock = counts.get("ledger_updated_at")
    if (
        parse_utc_timestamp(audit_clock) is None
        or parse_utc_timestamp(ledger_clock) is None
        or audit_clock != ledger_clock
    ):
        return _fail_closed(out, "ledger_clock_mismatch")

    required = {
        "n_consensus_snapshots": counts.get("n_consensus_snapshots"),
        "n_malformed_snapshots": counts.get("n_malformed_snapshots"),
        "n_receipt_verified_snapshots": counts.get("n_receipt_verified_snapshots"),
        "n_events": counts.get("n_events"),
    }
    for key, ledger_value in required.items():
        if key not in payload or payload.get(key) is None:
            return _fail_closed(out, "canonical_count_missing")
        canonical = strict_nonneg_int(payload.get(key))
        measured = strict_nonneg_int(ledger_value)
        if canonical is None or measured is None or canonical != measured:
            return _fail_closed(out, "count_receipt_mismatch")

    ledger_verified = strict_nonneg_int(counts.get("n_receipt_verified_snapshots"))
    ledger_provisional = strict_nonneg_int(counts.get("n_provisional_snapshots"))
    ledger_legacy = strict_nonneg_int(counts.get("n_legacy_snapshots"))
    ledger_malformed = strict_nonneg_int(counts.get("n_malformed_snapshots"))
    ledger_total = strict_nonneg_int(counts.get("n_consensus_snapshots"))
    if None in (ledger_verified, ledger_provisional, ledger_legacy, ledger_malformed, ledger_total):
        return _fail_closed(out, "ledger_count_unknown")
    if ledger_verified + ledger_provisional + ledger_legacy + ledger_malformed != ledger_total:
        return _fail_closed(out, "class_count_inconsistent")

    if (
        "n_provisional_snapshots" in payload
        and payload.get("n_provisional_snapshots") is not None
        and strict_nonneg_int(payload.get("n_provisional_snapshots")) != ledger_provisional
    ):
        return _fail_closed(out, "alias_conflict")
    if "n_legacy_snapshots" in payload and payload.get("n_legacy_snapshots") is not None:
        supplied_legacy = strict_nonneg_int(payload.get("n_legacy_snapshots"))
        # The compact operator route aliases legacy to the consensus total.
        # That alias is corrected from the exclusive recount. Any other
        # supplied legacy count must already match the recount.
        if supplied_legacy != ledger_legacy and supplied_legacy != ledger_total:
            return _fail_closed(out, "alias_conflict")

    out["n_consensus_snapshots"] = ledger_total
    out["n_malformed_snapshots"] = ledger_malformed
    out["n_receipt_verified_snapshots"] = ledger_verified
    out["n_verified_snapshots"] = ledger_verified
    out["n_provisional_snapshots"] = ledger_provisional
    out["n_legacy_snapshots"] = ledger_legacy
    out["n_events"] = strict_nonneg_int(counts.get("n_events"))
    if "real_events_stored" in payload and payload.get("real_events_stored") is not None:
        out["real_events_stored"] = strict_nonneg_int(payload.get("real_events_stored"))
    out["legacy_unverified"] = ledger_legacy > 0
    return out


def correct_preview_prospective_response(response: Any) -> Any:
    data = getattr(response, "data", None)
    if not isinstance(data, dict):
        return response
    corrected = correct_prospective_counts(data)
    return response.model_copy(update={"data": corrected})
