"""Read-only prospective evidence view. Incomplete observations stay unlabeled."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from core.point_in_time import knowable_day, market_today
from core.prospective_ledger_helpers import latest_events, snapshot_receipt_verified
from core.prospective_readiness_adapter import summarize_persisted_readiness

LOG = logging.getLogger(__name__)

PROSPECTIVE_DIR = Path("research") / "out" / "prospective"
CYCLE4_VERDICT_REL = Path("research") / "out" / "cycle4" / "cycle4_cio_verdict.md"
CYCLE4_LEDGER_REL = Path("research") / "out" / "cycle4" / "cycle4_experiment_ledger.json"
CYCLE2_DOSSIER_REL = Path("research") / "out" / "edge_discovery_dossier.json"


_EVENT_CLOCKS = ("available_at", "observed_at", "captured_at", "event_date", "as_of")


def _event_after(row: dict[str, Any], cutoff: str) -> bool:
    days = [knowable_day(row.get(key)) for key in _EVENT_CLOCKS if row.get(key) not in (None, "")]
    known = [day for day in days if day is not None]
    return bool(known) and max(known) > cutoff


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("prospective artifact unreadable %s: %s", path, exc)
        return None
    return payload if isinstance(payload, dict) else None


def load_prospective_evidence(skill_dir: Path, as_of: str | None = None) -> dict[str, Any]:
    """Read stored prospective artifacts. Never invent a verdict or confidence."""
    root = Path(skill_dir)
    out = root / PROSPECTIVE_DIR
    audit = _read_json(out / "data_readiness_audit.json")
    ledger_path = out / "evidence_ledger.json"
    live = _read_json(ledger_path)
    ledger_malformed = ledger_path.is_file() and live is None
    capture = _read_json(out / "last_capture_run.json")
    fixtures = _read_json(out / "fixture_protocol_results.json")
    amendment = _read_json(root / "research" / "edge_amendment_e1_m1_prospective.json")
    cycle4 = _read_json(root / CYCLE4_LEDGER_REL)
    cycle2_exists = (root / CYCLE2_DOSSIER_REL).is_file()

    cutoff = (as_of or market_today())[:10]
    events = [
        event
        for event in latest_events(live or {})
        if not _event_after(event, cutoff)
    ]
    snapshots = [
        row
        for row in (live or {}).get("consensus_snapshots") or []
        if isinstance(row, dict) and not _event_after(row, cutoff)
    ]
    observations = [
        row
        for row in (live or {}).get("event_observations") or []
        if isinstance(row, dict) and not _event_after(row, cutoff)
    ]
    visible_live = None if live is None else {**live, "events": events, "consensus_snapshots": snapshots, "event_observations": observations}
    receipt_verified = sum(snapshot_receipt_verified(row) for row in snapshots if isinstance(row, dict))
    missing_counts: dict[str, int] = {}
    pending = 0
    completed = 0
    unmeasured = 0
    for event in events:
        if event.get("fixture"):
            continue
        for field in event.get("missing_fields") or []:
            missing_counts[str(field)] = missing_counts.get(str(field), 0) + 1
        outcomes = event.get("outcomes")
        if event.get("status") == "UNMEASURED" or (event.get("surprise") or {}).get("status") == "UNMEASURED":
            unmeasured += 1
        if not outcomes:
            pending += 1
        else:
            completed += 1

    genuine = None if audit is None else audit.get("genuine_surprise_observable")
    status = "missing"
    if audit is not None or live is not None:
        status = "loaded"
    authorized = bool((live or {}).get("capture_authorized"))
    headline = "Prospective evidence is not stored yet."
    if status == "loaded" and not authorized:
        headline = (
            "Prospective E1/M1 capture is waiting for operator data authorization. "
            "Incomplete observations are not a verdict."
        )
    elif status == "loaded":
        headline = (
            "Prospective E1/M1 capture is authorized under the signed $0 plan. "
            "Incomplete observations are not a verdict."
        )

    return {
        "read_only": True,
        "status": status,
        "headline": headline,
        "promotion": False,
        "promotion_verdict": None,
        "confidence_score": None,
        "plugin_live": "regime_v2_only",
        "parent_locked_at": "2026-12-29T19:12:00Z",
        "cycle2_dossier_preserved": cycle2_exists,
        "cycle2_endpoint": "/api/research-desk/edge",
        "cycle4_diagnostic": {
            "verdict": None if cycle4 is None else cycle4.get("verdict"),
            "generated_at": None if cycle4 is None else cycle4.get("generated_at"),
            "historical_status": None if cycle4 is None else ((cycle4.get("phase3") or {}).get("historical_status")),
            "note": "Cycle 4 is diagnostic. It does not replace the frozen cycle-2 dossier.",
        },
        "amendment_id": None if amendment is None else amendment.get("amendment_id"),
        "amendment_locked_at": None if amendment is None else amendment.get("locked_at"),
        "capture_status": None if live is None else live.get("status"),
        "capture_authorized": authorized,
        "ledger_available": live is not None,
        "capture_report_available": capture is not None,
        "genuine_surprise_observable": genuine,
        "genuine_surprise_status": None if audit is None else audit.get("genuine_surprise_status"),
        "enrollment": None
        if live is None
        else {
            "consensus_snapshots": len(snapshots),
            "receipt_verified_snapshots": receipt_verified,
            "provisional_snapshots": len(snapshots) - receipt_verified,
            "event_observations": len(observations),
            "eligible_events": len([row for row in events if not row.get("fixture") and row.get("eligible") is True]),
            "candidate_events": len([row for row in events if not row.get("fixture")]),
            "eligibility_unverified_events": len(
                [row for row in events if not row.get("fixture") and row.get("eligible") is not True]
            ),
            "unmeasured_events": unmeasured,
            "pending_outcomes": pending,
            "completed_evidence": completed,
        },
        "missing_fields": missing_counts,
        "required_fields": None if audit is None else audit.get("required_fields"),
        "operator_request": None if audit is None else (audit.get("operator_request") or {}).get("request"),
        "fixture_protocol": None
        if fixtures is None
        else {
            "fixture": True,
            "n_input_events": fixtures.get("n_input_events"),
            "n_measured": fixtures.get("n_measured"),
            "status": fixtures.get("status"),
            "note": fixtures.get("note"),
            "promotion_verdict": None,
            "confidence_score": None,
        },
        "primary_endpoint": None,
        "holdout_note": (
            "Holdout events need availability timestamps strictly after 2026-12-29T19:12:00Z. UNMEASURED is not a pass."
        ),
        "provenance": {
            "kind": "stored",
            "source": str(PROSPECTIVE_DIR).replace("\\", "/"),
            "ledger_updated_at": None if live is None else live.get("updated_at"),
            "last_capture_at": None if capture is None else capture.get("captured_at"),
            "audit_at": None if audit is None else audit.get("audited_at"),
            "note": "The desk reads stored prospective artifacts. It does not collect data or score a live verdict.",
        },
        "readiness": summarize_persisted_readiness(
            visible_live,
            as_of=as_of if as_of is not None else (None if live is None else live.get("updated_at")),
            ledger_available=live is not None,
            ledger_malformed=ledger_malformed,
        ),
    }
