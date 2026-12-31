"""CIO decision-evidence completeness checker. Research only.

Assesses synthetic thesis claims for source identity, availability, time
horizon, measurable change, falsifier, contrasting interpretation, missing
inputs, and fact-versus-inference labeling. Duplicate and contradictory
claims are flagged. Missing fields are never inferred. This module does not
rank conviction or alpha, send decisions, place orders, call a broker, or
invoke an LLM.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

STATEMENT_KINDS = frozenset({"fact", "inference"})
SOURCE_AVAILABILITY = frozenset({"available", "missing", "unverified", "stale"})
PROVENANCE_STATUS = frozenset({"verified", "unverified", "stale"})
POLARITIES = frozenset({"bullish", "bearish", "neutral"})
REQUIRED_TEXT_FIELDS = (
    "claim_id",
    "ticker",
    "statement",
    "source_identity",
    "source_available_at",
    "time_horizon",
    "measurable_change",
    "falsifier",
    "contrasting_interpretation",
)
REQUIRED_ENUM_FIELDS = {
    "statement_kind": STATEMENT_KINDS,
    "source_availability": SOURCE_AVAILABILITY,
    "provenance_status": PROVENANCE_STATUS,
}
INBOX_RUNTIME_FIELDS = (
    "id",
    "ticker",
    "kind",
    "thesis",
    "evidence",
    "risk_challenge",
    "scan_at",
    "event_date",
)
FILING_RUNTIME_FIELDS = (
    "event_key",
    "ticker",
    "accession",
    "event_date",
    "source",
    "change_type",
    "direction",
    "severity",
    "summary",
    "evidence",
    "llm_used",
)


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _norm(value: Any) -> str:
    return re.sub(r"\s+", " ", _text(value)).casefold()


def parse_aware_timestamp(value: Any) -> datetime | None:
    """Parse a timezone-aware ISO timestamp. Naive or date-only values fail closed."""
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw or "T" not in raw:
        return None
    try:
        stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        return None
    return stamp.astimezone(timezone.utc)


def _copy_mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _explicit_list(value: Any) -> list[Any] | None:
    if isinstance(value, list):
        return list(value)
    return None


def _claim_fingerprint(claim: Mapping[str, Any]) -> str:
    payload = {
        "ticker": _norm(claim.get("ticker")),
        "statement": _norm(claim.get("statement")),
        "source_identity": _norm(claim.get("source_identity")),
        "measurable_change": _norm(claim.get("measurable_change")),
        "polarity": _norm(claim.get("polarity")),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def inspect_claim(claim: Any, *, as_of: datetime) -> dict[str, Any]:
    """Return completeness flags for one claim. Missing fields stay missing."""
    row = _copy_mapping(claim)
    missing: list[str] = []
    defects: list[str] = []

    for field in REQUIRED_TEXT_FIELDS:
        if field not in row or not _text(row.get(field)):
            missing.append(field)

    for field, allowed in REQUIRED_ENUM_FIELDS.items():
        raw = row.get(field) if field in row else None
        if field not in row or _text(raw) not in allowed:
            missing.append(field)

    facts = _explicit_list(row.get("facts")) if "facts" in row else None
    if facts is None:
        missing.append("facts")
    missing_inputs = _explicit_list(row.get("missing_inputs")) if "missing_inputs" in row else None
    if missing_inputs is None:
        missing.append("missing_inputs")

    kind = _text(row.get("statement_kind"))
    inference = row.get("inference") if "inference" in row else None
    if kind == "fact":
        if "inference" not in row:
            missing.append("inference")
        elif _text(inference):
            defects.append("fact_claim_carries_inference_text")
        if facts is not None and not any(_text(item) for item in facts):
            defects.append("fact_claim_missing_fact_text")
    elif kind == "inference":
        if "inference" not in row or not _text(inference):
            missing.append("inference")
        if facts is not None and not any(_text(item) for item in facts):
            defects.append("inference_without_cited_facts")

    source_at = parse_aware_timestamp(row.get("source_available_at")) if "source_available_at" in row else None
    if "source_available_at" in row and _text(row.get("source_available_at")) and source_at is None:
        defects.append("source_available_at_not_timezone_aware")
    lookahead = bool(source_at is not None and source_at > as_of)
    if lookahead:
        defects.append("source_available_after_as_of")

    availability = _text(row.get("source_availability"))
    provenance = _text(row.get("provenance_status"))
    stale = availability == "stale" or provenance == "stale"
    unverified = availability in {"missing", "unverified"} or provenance == "unverified"
    if "stale_after_sec" in row:
        budget: Any = row.get("stale_after_sec")
        try:
            budget_sec = int(budget)
        except (TypeError, ValueError):
            budget_sec = 0
            defects.append("stale_after_sec_invalid")
        if budget_sec <= 0:
            defects.append("stale_after_sec_invalid")
        elif source_at is not None:
            age = (as_of - source_at).total_seconds()
            if age > budget_sec:
                stale = True
                defects.append("source_older_than_declared_stale_after_sec")
    if "evidence_verified" in row and row.get("evidence_verified") is False:
        unverified = True
        defects.append("evidence_unverified")
    if availability == "missing":
        defects.append("source_missing")
    if availability == "unverified" or provenance == "unverified":
        defects.append("provenance_unverified")
    if stale:
        defects.append("provenance_stale")

    polarity = _text(row.get("polarity")) if "polarity" in row else ""
    if "polarity" in row and polarity and polarity not in POLARITIES:
        defects.append("polarity_unrecognized")

    complete = not missing and not any(
        item
        in {
            "fact_claim_carries_inference_text",
            "fact_claim_missing_fact_text",
            "inference_without_cited_facts",
            "source_available_at_not_timezone_aware",
        }
        for item in defects
    )
    ready = complete and not lookahead and not stale and not unverified and "source_missing" not in defects
    return {
        "claim_id": _text(row.get("claim_id")) or None,
        "ticker": _text(row.get("ticker")).upper() or None,
        "complete": complete,
        "ready": ready,
        "missing_fields": missing,
        "defects": defects,
        "lookahead": lookahead,
        "stale": stale,
        "unverified": unverified,
        "fingerprint": _claim_fingerprint(row) if row else None,
        "polarity": polarity or None,
        "measurable_change": _text(row.get("measurable_change")) or None,
        "statement": _text(row.get("statement")) or None,
        "falsifier": _text(row.get("falsifier")) or None,
        "source_identity": _text(row.get("source_identity")) or None,
    }


def _duplicate_groups(reports: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[str]] = {}
    by_id: dict[str, list[str]] = {}
    by_statement: dict[str, list[str]] = {}
    by_source_change: dict[str, list[str]] = {}
    for report in reports:
        claim_id = _text(report.get("claim_id")) or "(missing-id)"
        fingerprint = _text(report.get("fingerprint"))
        if fingerprint:
            groups.setdefault(fingerprint, []).append(claim_id)
        if report.get("claim_id"):
            by_id.setdefault(_text(report.get("claim_id")), []).append(claim_id)
        statement_key = "|".join([_norm(report.get("ticker")), _norm(report.get("statement"))])
        if _norm(report.get("ticker")) and _norm(report.get("statement")):
            by_statement.setdefault(statement_key, []).append(claim_id)
        source_key = "|".join(
            [
                _norm(report.get("ticker")),
                _norm(report.get("source_identity")),
                _norm(report.get("measurable_change")),
            ]
        )
        if _norm(report.get("source_identity")) and _norm(report.get("measurable_change")):
            by_source_change.setdefault(source_key, []).append(claim_id)

    flagged: list[dict[str, Any]] = []
    seen: set[tuple[str, tuple[str, ...]]] = set()

    def _add(kind: str, ids: list[str]) -> None:
        unique = tuple(sorted(set(ids)))
        if len(unique) < 2:
            return
        key = (kind, unique)
        if key in seen:
            return
        seen.add(key)
        flagged.append({"kind": kind, "claim_ids": list(unique)})

    for ids in groups.values():
        _add("duplicate_fingerprint", ids)
    for ids in by_id.values():
        _add("duplicate_claim_id", ids)
    for ids in by_statement.values():
        _add("duplicate_statement", ids)
    for ids in by_source_change.values():
        _add("duplicate_source_change", ids)
    flagged.sort(key=lambda row: (row["kind"], row["claim_ids"]))
    return flagged


def _contradiction_groups(reports: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    flagged: list[dict[str, Any]] = []
    rows = [dict(report) for report in reports]
    for i, left in enumerate(rows):
        for right in rows[i + 1 :]:
            if _norm(left.get("ticker")) != _norm(right.get("ticker")):
                continue
            if not _norm(left.get("ticker")):
                continue
            left_id = _text(left.get("claim_id")) or "(missing-id)"
            right_id = _text(right.get("claim_id")) or "(missing-id)"
            pair = sorted([left_id, right_id])
            left_polarity = _text(left.get("polarity"))
            right_polarity = _text(right.get("polarity"))
            same_change = _norm(left.get("measurable_change")) and _norm(left.get("measurable_change")) == _norm(
                right.get("measurable_change")
            )
            if (
                same_change
                and left_polarity in {"bullish", "bearish"}
                and right_polarity in {"bullish", "bearish"}
                and left_polarity != right_polarity
            ):
                flagged.append(
                    {
                        "kind": "opposing_polarity_same_change",
                        "claim_ids": pair,
                        "ticker": _text(left.get("ticker")).upper(),
                    }
                )
            left_statement = _norm(left.get("statement"))
            right_statement = _norm(right.get("statement"))
            left_falsifier = _norm(left.get("falsifier"))
            right_falsifier = _norm(right.get("falsifier"))
            if left_statement and left_statement == right_falsifier:
                flagged.append(
                    {
                        "kind": "statement_equals_other_falsifier",
                        "claim_ids": pair,
                        "ticker": _text(left.get("ticker")).upper(),
                    }
                )
            elif right_statement and right_statement == left_falsifier:
                flagged.append(
                    {
                        "kind": "statement_equals_other_falsifier",
                        "claim_ids": pair,
                        "ticker": _text(left.get("ticker")).upper(),
                    }
                )
    flagged.sort(key=lambda row: (row["kind"], row["claim_ids"]))
    return flagged


def project_inbox_item(item: Any) -> dict[str, Any]:
    """Copy present inbox fields only. Do not invent thesis-claim requirements."""
    row = _copy_mapping(item)
    projected: dict[str, Any] = {"runtime_shape": "decision_inbox_item"}
    for field in INBOX_RUNTIME_FIELDS:
        if field in row:
            projected[field] = row.get(field)
    if "thesis" in row:
        projected["statement"] = row.get("thesis")
    if "id" in row:
        projected["claim_id"] = row.get("id")
    return projected


def project_filing_event(event: Any) -> dict[str, Any]:
    """Copy present filing-event fields only. Do not invent epistemic fields."""
    row = _copy_mapping(event)
    projected: dict[str, Any] = {"runtime_shape": "filing_intel_event"}
    for field in FILING_RUNTIME_FIELDS:
        if field in row:
            projected[field] = row.get(field)
    if "event_key" in row:
        projected["claim_id"] = row.get("event_key")
    if "summary" in row:
        projected["statement"] = row.get("summary")
    if "accession" in row:
        projected["source_identity"] = row.get("accession")
    if "change_type" in row:
        projected["measurable_change"] = row.get("change_type")
    if "direction" in row and _text(row.get("direction")) in POLARITIES:
        projected["polarity"] = row.get("direction")
    return projected


def assess_decision_evidence(
    claims: Sequence[Any] | None,
    *,
    as_of: Any,
    inbox_items: Sequence[Any] | None = None,
    filing_events: Sequence[Any] | None = None,
) -> dict[str, Any]:
    """Assess synthetic claims. Never infers missing fields or sends a decision."""
    as_of_stamp = parse_aware_timestamp(as_of)
    payload: dict[str, Any] = {
        "as_of": as_of if isinstance(as_of, str) else None,
        "as_of_valid": as_of_stamp is not None,
        "claim_reports": [],
        "duplicates": [],
        "contradictions": [],
        "projected_inbox": [],
        "projected_filings": [],
        "ready": False,
        "status": "not_ready",
        "sends_decision": False,
        "places_order": False,
        "conviction": None,
        "alpha_rank": None,
        "promotion": False,
        "limitations": [
            "Synthetic completeness check only.",
            "Missing fields are not inferred.",
            "Duplicate and contradictory claims are flagged, not ranked.",
            "This module does not send decisions or place orders.",
        ],
    }
    if as_of_stamp is None:
        payload["status"] = "as_of_invalid"
        payload["defects"] = ["as_of_missing_or_not_timezone_aware"]
        return payload

    reports = [inspect_claim(claim, as_of=as_of_stamp) for claim in (claims or [])]
    reports.sort(key=lambda row: (_text(row.get("claim_id")), _text(row.get("ticker"))))
    duplicates = _duplicate_groups(reports)
    contradictions = _contradiction_groups(reports)
    payload["claim_reports"] = reports
    payload["duplicates"] = duplicates
    payload["contradictions"] = contradictions

    projected_inbox = []
    for item in inbox_items or []:
        projected = project_inbox_item(item)
        inspection = inspect_claim(projected, as_of=as_of_stamp)
        projected_inbox.append({"projected": projected, "inspection": inspection})
    projected_filings = []
    for event in filing_events or []:
        projected = project_filing_event(event)
        inspection = inspect_claim(projected, as_of=as_of_stamp)
        projected_filings.append({"projected": projected, "inspection": inspection})
    payload["projected_inbox"] = projected_inbox
    payload["projected_filings"] = projected_filings

    claims_ready = bool(reports) and all(report.get("ready") for report in reports)
    projections_block = any(not row["inspection"].get("ready") for row in projected_inbox + projected_filings)
    ready = claims_ready and not duplicates and not contradictions and not projections_block
    if not reports and not projected_inbox and not projected_filings:
        ready = False
        payload["status"] = "no_claims"
    elif ready:
        payload["status"] = "ready"
    else:
        payload["status"] = "not_ready"
    payload["ready"] = ready
    payload["defects"] = []
    return payload


def refuse_decision_send(assessment: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Always refuse to send a decision from this checker."""
    payload = _copy_mapping(assessment)
    return {
        "sent": False,
        "sends_decision": False,
        "places_order": False,
        "reason": "decision_evidence_swarm_does_not_send_decisions",
        "assessment_status": payload.get("status"),
        "conviction": None,
        "alpha_rank": None,
    }
