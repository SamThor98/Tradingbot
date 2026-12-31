"""Pure read-only prospective ledger inspection helpers.

Extracted verbatim from the local prospective research ledger
(research/edge_prospective_ledger.py) so core CIO views do not import local
edge-discovery modules. Only hashing, receipt-integrity, and event-identity
helpers are copied; no capture, scoring, or strategy logic. Read-only; never
scores returns or places orders.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Mapping


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def canonical_dumps(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def sha256_payload(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_dumps(payload).encode("utf-8")).hexdigest()


def hash_consensus_snapshot(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    body = {
        "ticker": str(snapshot.get("ticker") or "").upper(),
        "fiscal_period": snapshot.get("fiscal_period"),
        "estimate_eps": snapshot.get("estimate_eps"),
        "estimate_revenue": snapshot.get("estimate_revenue"),
        "eps_basis": snapshot.get("eps_basis"),
        "source": snapshot.get("source"),
        "snapshot_ts": snapshot.get("snapshot_ts"),
        "fixture": bool(snapshot.get("fixture")),
    }
    # Bind new receipt fields while keeping legacy snapshot digests stable.
    for key in (
        "observed_after_response",
        "actual_not_reported",
        "calendar_row_sha256",
        "calendar_row",
        "provider_basis_documentation",
    ):
        if key in snapshot:
            body[key] = snapshot[key]
    digest = sha256_payload(body)
    out = dict(body)
    out["consensus_sha256"] = digest
    out["vintage_id"] = digest[:16]
    return out


def snapshot_receipt_verified(row: Mapping[str, Any]) -> bool:
    # Verify the stored normalized authorized calendar fields themselves.
    # This is integrity/clock evidence, not a vendor accounting-basis attestation.
    payload = row.get("calendar_row")
    return (
        isinstance(payload, dict)
        and payload.get("actual_explicitly_null") is True
        and payload.get("epsActual") is None
        and payload.get("epsEstimate") == row.get("estimate_eps")
        and str(payload.get("symbol") or "").upper() == str(row.get("ticker") or "").upper()
        and f"{payload.get('year')}Q{payload.get('quarter')}" == row.get("fiscal_period")
        and row.get("observed_after_response") is True
        and row.get("actual_not_reported") is True
        and _valid_digest(row.get("calendar_row_sha256"))
        and sha256_payload(payload) == row["calendar_row_sha256"]
        and hash_consensus_snapshot(row)["consensus_sha256"] == row.get("consensus_sha256")
    )


def event_identity(row: Mapping[str, Any]) -> tuple[str, str]:
    return (
        str(row.get("ticker") or "").upper(),
        str(row.get("fiscal_period") or row.get("capture_id") or ""),
    )


def latest_events(ledger: Mapping[str, Any]) -> list[dict[str, Any]]:
    # The original events remain immutable. Subsequent observations count once.
    by_key = {event_identity(row): dict(row) for row in ledger.get("events") or [] if isinstance(row, dict)}
    for row in ledger.get("event_observations") or []:
        if isinstance(row, dict) and event_identity(row) in by_key:
            by_key[event_identity(row)] = dict(row)
    return list(by_key.values())
