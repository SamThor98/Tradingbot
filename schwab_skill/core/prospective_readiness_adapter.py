"""Pure prospective readiness adapter. Diagnostics only; never scores alpha."""

from __future__ import annotations

import json
import logging
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

try:
    from research.edge_issuer_receipt_swarm import (
        PARENT_LOCK_TS,
        STATUS_FIXTURE_VERIFIED_ACTUAL,
        integration_contract,
        parse_aware_timestamp,
        validate_receipt_collection,
    )
    from research.edge_prospective_outcome_readiness import (
        AMENDMENT_PATH as LOCKED_AMENDMENT_PATH,
    )
    from research.edge_prospective_outcome_readiness import (
        LOCKED_AMENDMENT_SHA256,
        LOCKED_PREREG_SHA256,
        assert_locks_unchanged,
        assess_outcome_readiness,
        refuse_live_or_historical_scoring,
        sha256_file,
    )
    from research.edge_prospective_outcome_readiness import (
        PREREG_PATH as LOCKED_PREREG_PATH,
    )
    EDGE_PROSPECTIVE_AVAILABLE = True
except ImportError:
    EDGE_PROSPECTIVE_AVAILABLE = False
    PARENT_LOCK_TS = ""
    STATUS_FIXTURE_VERIFIED_ACTUAL = "FIXTURE_VERIFIED_ACTUAL"
    LOCKED_AMENDMENT_PATH = None
    LOCKED_PREREG_PATH = None
    LOCKED_AMENDMENT_SHA256 = ""
    LOCKED_PREREG_SHA256 = ""

    def integration_contract() -> dict[str, Any]:
        return {"status": "unavailable", "reason": "prospective_edge_modules_unavailable"}

    def parse_aware_timestamp(value: Any) -> datetime | None:
        if isinstance(value, datetime):
            return value if value.tzinfo is not None else None
        if not isinstance(value, str) or not value.strip():
            return None
        try:
            dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            return dt if dt.tzinfo is not None else None
        except ValueError:
            return None

    validate_receipt_collection = None
    assert_locks_unchanged = None
    assess_outcome_readiness = None
    def refuse_live_or_historical_scoring(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        # Mirrors the local module's refusal payload: readiness never scores returns.
        return {
            "computed": False,
            "returns": None,
            "status": UNMEASURED,
            "reason": "prospective_edge_modules_unavailable",
            "promotion_verdict": None,
            "confidence_score": None,
            "primary_endpoint": None,
            "holdout_2020_2026": False,
        }
    sha256_file = None

LOG = logging.getLogger(__name__)

SCHEMA_ID = "prospective_readiness_adapter_wave2_v1"
PLUGIN_LIVE = "regime_v2_only"
UNMEASURED = "UNMEASURED"
MAX_EVENT_DIAGNOSTICS = 8
MAX_GAP_SAMPLES = 8
UNDOCUMENTED_BASIS_PREFIXES = ("undocumented", "unknown", "unverified", "endpoint")
OUTCOME_INPUT_KEYS = ("cash_calendar", "ticker_bars", "spy_bars", "sector_bars", "peers")
CLOCK_POLICY_VERIFIED = "verified_session_clocks"


def _iso(stamp: datetime | None) -> str | None:
    if stamp is None:
        return None
    return stamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _as_mapping(value: Any) -> dict[str, Any] | None:
    if isinstance(value, Mapping):
        return dict(value)
    return None


def _basis_undocumented(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return True
    return value.strip().lower().startswith(UNDOCUMENTED_BASIS_PREFIXES)


def inspect_locked_digests() -> dict[str, Any]:
    """Read locked preregistration and amendment digests. Never writes."""
    if not EDGE_PROSPECTIVE_AVAILABLE:
        return {
            "ok": False,
            "available": False,
            "status": "unavailable",
            "prereg_sha256": None,
            "prereg_locked_sha256": None,
            "amendment_sha256": None,
            "amendment_locked_sha256": None,
            "parent_locked_at": None,
            "reasons": ["prospective_edge_modules_unavailable"],
        }
    reasons: list[str] = []
    prereg_sha: str | None = None
    amendment_sha: str | None = None
    parent_locked_at: str | None = None
    try:
        if not LOCKED_PREREG_PATH.is_file():
            reasons.append("preregistration_missing")
        else:
            prereg_sha = sha256_file(LOCKED_PREREG_PATH)
            if prereg_sha != LOCKED_PREREG_SHA256:
                reasons.append("preregistration_digest_mismatch")
        if not LOCKED_AMENDMENT_PATH.is_file():
            reasons.append("amendment_missing")
        else:
            amendment_sha = sha256_file(LOCKED_AMENDMENT_PATH)
            if amendment_sha != LOCKED_AMENDMENT_SHA256:
                reasons.append("amendment_digest_mismatch")
            payload = json.loads(LOCKED_AMENDMENT_PATH.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                parent_locked_at = payload.get("parent_locked_at")
                if parent_locked_at != PARENT_LOCK_TS:
                    reasons.append("parent_lock_clock_mismatch")
        if not reasons:
            assert_locks_unchanged()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        LOG.warning("prospective readiness lock check failed: %s", exc)
        reasons.append("lock_verification_failed")
    return {
        "ok": not reasons,
        "prereg_sha256": prereg_sha,
        "prereg_locked_sha256": LOCKED_PREREG_SHA256,
        "amendment_sha256": amendment_sha,
        "amendment_locked_sha256": LOCKED_AMENDMENT_SHA256,
        "parent_locked_at": parent_locked_at or PARENT_LOCK_TS,
        "reasons": list(dict.fromkeys(reasons)),
    }


def _empty_counts() -> dict[str, Any]:
    return {
        "consensus_snapshots": None,
        "real_events": None,
        "fixture_events": None,
        "malformed_fixture_flag_events": None,
        "issuer_receipts_fixture_verified": None,
        "issuer_receipts_genuine_verified": None,
        "measurable_events": None,
        "matured_events": None,
        "real_measurable_events": None,
        "real_matured_events": None,
        "fixture_measurable_events": None,
        "fixture_matured_events": None,
        "real_peer_assessed_events": None,
        "real_peer_feasible_events": None,
        "fixture_peer_assessed_events": None,
        "fixture_peer_feasible_events": None,
    }


def fixture_flag_kind(row: Mapping[str, Any]) -> str:
    """Only explicit boolean fixture flags classify a stored event."""
    if "fixture" not in row:
        return "malformed"
    value = row.get("fixture")
    if value is True:
        return "fixture"
    if value is False:
        return "real"
    return "malformed"


def event_partition_label(
    *,
    real_n: int | None,
    fixture_n: int | None,
    malformed_n: int | None,
) -> str:
    if real_n is None or fixture_n is None or malformed_n is None:
        return "unknown"
    if malformed_n:
        return "malformed"
    if real_n and fixture_n:
        return "mixed"
    if fixture_n:
        return "fixture_only"
    if real_n:
        return "real_only"
    return "empty"


def _partition_event_rows(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    real_rows: list[Mapping[str, Any]] = []
    fixture_rows: list[Mapping[str, Any]] = []
    malformed_rows: list[Mapping[str, Any]] = []
    for row in rows:
        kind = fixture_flag_kind(row)
        if kind == "fixture":
            fixture_rows.append(row)
        elif kind == "malformed":
            malformed_rows.append(row)
        else:
            real_rows.append(row)
    return {
        "real": real_rows,
        "fixture": fixture_rows,
        "malformed": malformed_rows,
        "real_n": len(real_rows),
        "fixture_n": len(fixture_rows),
        "malformed_n": len(malformed_rows),
        "label": event_partition_label(
            real_n=len(real_rows),
            fixture_n=len(fixture_rows),
            malformed_n=len(malformed_rows),
        ),
    }


def _publish_real_only_aliases(counts: dict[str, Any]) -> None:
    counts["real_measurable_events"] = counts.get("measurable_events")
    counts["real_matured_events"] = counts.get("matured_events")


def _peer_bucket(peer_feasible: Any) -> str | None:
    if peer_feasible is True:
        return "feasible"
    if peer_feasible is False:
        return "infeasible"
    return None


def _base_summary(*, as_of: str | None, locks: Mapping[str, Any]) -> dict[str, Any]:
    scoring = refuse_live_or_historical_scoring()
    contract = integration_contract()
    return {
        "schema_id": SCHEMA_ID,
        "status": UNMEASURED,
        "readiness_is_not_measured_alpha": True,
        "zero_observations_are_not_measured_performance": True,
        "fixture_verified_is_not_genuine_evidence": True,
        "returns_scored": False,
        "promotion": False,
        "promotion_verdict": None,
        "confidence_score": None,
        "primary_endpoint": None,
        "plugin_live": PLUGIN_LIVE,
        "as_of": as_of,
        "parent_locked_at": PARENT_LOCK_TS,
        "locks": dict(locks),
        "issuer_receipt_contract": {
            "runtime_wired": contract.get("runtime_wired"),
            "reads_live_evidence": contract.get("reads_live_evidence"),
            "writes_evidence_ledger": contract.get("writes_evidence_ledger"),
            "prospective_evidence": False,
        },
        "maturity_deferred": True,
        "maturity_deferred_reasons": [],
        "missing": [],
        "gap_samples": [],
        "counts": _empty_counts(),
        "events": [],
        "receipts": [],
        "session_clocks_supplied": False,
        "session_clocks_verified": False,
        "regular_close_assumption_used": False,
        "exchange_calendar_certified": False,
        "calendar_inferred_from_price_bars": False,
        "close_clock_policy": None,
        "counts_are_real_only": True,
        "fixture_maturity_is_not_prospective_evidence": True,
        "synthetic_peer_readiness": False,
        "event_partition": "unknown",
        "scoring": scoring,
        "note": (
            "Readiness diagnostics are not measured E1/M1 alpha. "
            "Fixture verification is not genuine prospective evidence. "
            "measurable_events and matured_events count real observations only. "
            "Zero stored observations are not a performance result."
        ),
    }


def _snapshot_gaps(row: Mapping[str, Any]) -> list[str]:
    gaps: list[str] = []
    ticker = row.get("ticker")
    fiscal = row.get("fiscal_period")
    cik = row.get("cik")
    if not isinstance(ticker, str) or not ticker.strip() or not isinstance(fiscal, str) or not fiscal.strip():
        gaps.append("identity")
    if cik in (None, ""):
        gaps.append("identity")
    if _basis_undocumented(row.get("eps_basis")):
        gaps.append("eps_basis")
    if (
        not isinstance(row.get("receipt_utf8"), str)
        or not row.get("receipt_sha256")
        or row.get("receipt_nbytes") is None
    ):
        gaps.append("verified_original_release_bytes")
    calendar_row = row.get("calendar_row")
    snapshot_ts = parse_aware_timestamp(row.get("snapshot_ts"))
    if not isinstance(calendar_row, Mapping) or snapshot_ts is None:
        gaps.append("strict_pre_release_snapshot")
    elif calendar_row.get("actual_explicitly_null") is not True or calendar_row.get("epsActual") is not None:
        gaps.append("strict_pre_release_snapshot")
    return list(dict.fromkeys(gaps))


def _event_receipt_bundle(event: Mapping[str, Any], *, as_of: str) -> dict[str, Any] | None:
    issuer = _as_mapping(event.get("issuer_original"))
    consensus = _as_mapping(event.get("consensus_receipt") or event.get("consensus"))
    identity = _as_mapping(event.get("identity")) or {
        "ticker": event.get("ticker"),
        "cik": event.get("cik"),
        "fiscal_period": event.get("fiscal_period"),
    }
    if issuer is None or consensus is None:
        return None
    if not isinstance(issuer.get("document_utf8"), str) or not isinstance(consensus.get("receipt_utf8"), str):
        return None
    bundle = {
        "fixture": event.get("fixture") is True,
        "as_of": as_of,
        "identity": identity,
        "consensus": consensus,
        "consensus_vintages": event.get("consensus_vintages") or [consensus],
        "issuer_original": issuer,
        "issuer_amendments": event.get("issuer_amendments") or [],
        "sec_acceptance_candidate": event.get("sec_acceptance_candidate"),
    }
    return bundle


def _event_outcome_inputs(event: Mapping[str, Any]) -> dict[str, Any] | None:
    raw = _as_mapping(event.get("observed_outcome_inputs") or event.get("outcome_inputs"))
    if raw is None:
        return None
    if not isinstance(raw.get("cash_calendar"), Sequence) or isinstance(raw.get("cash_calendar"), (str, bytes)):
        return None
    if not isinstance(raw.get("ticker_bars"), Sequence) or isinstance(raw.get("ticker_bars"), (str, bytes)):
        return None
    if not isinstance(raw.get("spy_bars"), Sequence) or isinstance(raw.get("spy_bars"), (str, bytes)):
        return None
    if raw.get("sector_bars") is None or raw.get("peers") is None:
        return None
    clocks = raw.get("session_clocks")
    if clocks is None:
        clocks = event.get("session_clocks")
    return {
        "event": dict(event),
        "cash_calendar": list(raw.get("cash_calendar") or []),
        "ticker_bars": list(raw.get("ticker_bars") or []),
        "spy_bars": list(raw.get("spy_bars") or []),
        "sector_bars": list(raw.get("sector_bars") or []),
        "peers": list(raw.get("peers") or []),
        "session_clocks": clocks,
    }


def _clock_book_supplied(value: Any) -> bool:
    return value is not None


def documented_session_clocks(
    raw_inputs: Mapping[str, Any] | None,
    *,
    ledger: Mapping[str, Any] | None = None,
) -> tuple[Any, list[str]]:
    """Return session clocks only from documented evidence fields.

    Never infers a close map from price bars. Missing clocks fail closed.
    """
    reasons: list[str] = []
    candidates: list[Any] = []
    inputs = raw_inputs if isinstance(raw_inputs, Mapping) else {}
    event = _as_mapping(inputs.get("event")) or {}
    nested = _as_mapping(event.get("observed_outcome_inputs") or event.get("outcome_inputs")) or {}
    for source in (
        inputs.get("session_clocks") if "session_clocks" in inputs else None,
        event.get("session_clocks") if "session_clocks" in event else None,
        nested.get("session_clocks") if "session_clocks" in nested else None,
        ledger.get("session_clocks") if isinstance(ledger, Mapping) and "session_clocks" in ledger else None,
    ):
        if source is None:
            continue
        candidates.append(source)
    if not candidates:
        return None, ["verified_session_clocks_missing"]
    first = candidates[0]
    for other in candidates[1:]:
        if other != first:
            reasons.append("session_clocks_conflict")
            break
    if not _clock_book_supplied(first):
        reasons.append("session_clocks_malformed")
    return first, reasons


def _availability_clock_reason(event: Mapping[str, Any], as_of: datetime) -> str | None:
    raw = event.get("availability_ts") or event.get("announcement_ts")
    if raw is None:
        return None
    stamp = parse_aware_timestamp(raw)
    if stamp is None:
        return "availability_clock_invalid"
    if stamp > as_of:
        return "availability_after_as_of"
    return None


def _persisted_missing(ledger: Mapping[str, Any] | None) -> tuple[list[str], list[dict[str, Any]]]:
    missing: list[str] = []
    samples: list[dict[str, Any]] = []
    if ledger is None:
        return (
            [
                "verified_original_release_bytes",
                "eps_basis",
                "identity",
                "strict_pre_release_snapshot",
                "complete_observed_session_peer_inputs",
                "verified_session_clocks",
            ],
            [],
        )
    snapshots = [row for row in (ledger.get("consensus_snapshots") or []) if isinstance(row, Mapping)]
    events = [row for row in (ledger.get("events") or []) if isinstance(row, Mapping)]
    for row in snapshots:
        gaps = _snapshot_gaps(row)
        if gaps:
            missing.extend(gaps)
            if len(samples) < MAX_GAP_SAMPLES:
                samples.append(
                    {
                        "kind": "consensus_snapshot",
                        "ticker": row.get("ticker"),
                        "fiscal_period": row.get("fiscal_period"),
                        "missing": gaps,
                    }
                )
    if not events:
        missing.extend(
            [
                "verified_original_release_bytes",
                "complete_observed_session_peer_inputs",
                "verified_session_clocks",
            ]
        )
    for event in events:
        event_missing: list[str] = []
        if _event_receipt_bundle(event, as_of=PARENT_LOCK_TS) is None:
            event_missing.append("verified_original_release_bytes")
        if _basis_undocumented(
            event.get("eps_basis_actual") or event.get("eps_basis_consensus") or event.get("eps_basis")
        ):
            event_missing.append("eps_basis")
        if not event.get("cik") and not (_as_mapping(event.get("identity")) or {}).get("cik"):
            event_missing.append("identity")
        if parse_aware_timestamp(event.get("consensus_snapshot_ts")) is None:
            event_missing.append("strict_pre_release_snapshot")
        reconstructed = _event_outcome_inputs(event)
        if reconstructed is None:
            event_missing.append("complete_observed_session_peer_inputs")
        clocks, clock_reasons = documented_session_clocks(reconstructed or {"event": event}, ledger=ledger)
        if clocks is None or clock_reasons:
            event_missing.append("verified_session_clocks")
        if event_missing:
            missing.extend(event_missing)
            if len(samples) < MAX_GAP_SAMPLES:
                samples.append(
                    {
                        "kind": "event",
                        "ticker": event.get("ticker"),
                        "fiscal_period": event.get("fiscal_period"),
                        "missing": list(dict.fromkeys(event_missing)),
                    }
                )
    return list(dict.fromkeys(missing)), samples


def _bounded_receipt(result: Mapping[str, Any]) -> dict[str, Any]:
    fixture_verified = result.get("status") == STATUS_FIXTURE_VERIFIED_ACTUAL
    return {
        "status": result.get("status"),
        "fixture": result.get("fixture") is True,
        "fixture_verified_actual": fixture_verified,
        "genuine_verified_actual": False,
        "prospective_evidence": False,
        "verified_actual": bool(result.get("verified_actual")) and fixture_verified,
        "candidate": result.get("candidate") is True,
        "gaps": list(result.get("gaps") or [])[:12],
        "clocks": result.get("clocks"),
        "identity": result.get("identity"),
        "promotion": False,
    }


def _can_assess_maturity(inputs: Mapping[str, Any] | None) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if inputs is None:
        return False, ["complete_observed_session_peer_inputs_missing"]
    for key in OUTCOME_INPUT_KEYS:
        value = inputs.get(key)
        if value is None:
            reasons.append(f"{key}_missing")
        elif not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
            reasons.append(f"{key}_malformed")
    event = _as_mapping(inputs.get("event"))
    if event is None:
        reasons.append("event_missing")
    return (not reasons), reasons


def adapt_prospective_readiness(
    evidence: Mapping[str, Any] | None,
    *,
    as_of: Any,
    receipt_bundles: Sequence[Mapping[str, Any]] | None = None,
    outcome_inputs: Sequence[Mapping[str, Any]] | Mapping[str, Any] | None = None,
    ledger_state: str = "injected",
) -> dict[str, Any]:
    """Assess injected or persisted evidence. Never writes, fetches, or scores returns."""
    locks = inspect_locked_digests()
    as_of_clock = as_of if isinstance(as_of, datetime) else parse_aware_timestamp(as_of)
    as_of_text = _iso(as_of_clock) if as_of_clock is not None else (as_of if isinstance(as_of, str) else None)
    summary = _base_summary(as_of=as_of_text, locks=locks)
    summary["ledger_state"] = ledger_state
    deferred: list[str] = []
    missing, samples = _persisted_missing(evidence if isinstance(evidence, Mapping) else None)
    summary["missing"] = missing
    summary["gap_samples"] = samples

    if not EDGE_PROSPECTIVE_AVAILABLE:
        summary["status"] = "unavailable"
        summary["available"] = False
        summary["reason"] = "prospective_edge_modules_unavailable"
        summary["maturity_deferred_reasons"] = ["prospective_edge_modules_unavailable"]
        summary["missing"] = list(dict.fromkeys(list(missing) + ["prospective_edge_modules_unavailable"]))
        return summary
    if as_of_clock is None:
        deferred.append("as_of_must_be_timezone_aware")
        summary["maturity_deferred_reasons"] = deferred
        summary["missing"] = list(dict.fromkeys(missing + ["as_of_clock"]))
        return summary
    if not locks.get("ok"):
        deferred.extend(list(locks.get("reasons") or ["lock_verification_failed"]))
        summary["maturity_deferred_reasons"] = list(dict.fromkeys(deferred))
        return summary

    parent_lock = parse_aware_timestamp(PARENT_LOCK_TS)
    if parent_lock is not None and as_of_clock <= parent_lock:
        deferred.append("as_of_not_after_parent_lock")

    ledger = evidence if isinstance(evidence, Mapping) else None
    if ledger is not None:
        persisted_clock = parse_aware_timestamp(ledger.get("updated_at"))
        if persisted_clock is not None and as_of_clock > persisted_clock:
            deferred.append("as_of_after_persisted_evidence_clock")
    snapshots = (
        [] if ledger is None else [row for row in (ledger.get("consensus_snapshots") or []) if isinstance(row, Mapping)]
    )
    events = [] if ledger is None else [row for row in (ledger.get("events") or []) if isinstance(row, Mapping)]
    ledger_partition = _partition_event_rows(events) if ledger is not None else None
    malformed_events = [] if ledger_partition is None else list(ledger_partition["malformed"])
    if ledger is not None and ledger_partition is not None:
        summary["counts"]["consensus_snapshots"] = len(snapshots)
        summary["counts"]["real_events"] = ledger_partition["real_n"]
        summary["counts"]["fixture_events"] = ledger_partition["fixture_n"]
        summary["counts"]["malformed_fixture_flag_events"] = ledger_partition["malformed_n"]
        summary["event_partition"] = ledger_partition["label"]
        if ledger_partition["malformed_n"]:
            deferred.append("malformed_fixture_flag")
            missing = list(dict.fromkeys(list(missing) + ["malformed_fixture_flag"]))
            summary["missing"] = missing

    bundles: list[dict[str, Any]] = []
    if receipt_bundles is not None:
        for raw in receipt_bundles:
            row = _as_mapping(raw)
            if row is None:
                deferred.append("receipt_bundle_malformed")
                continue
            copied = deepcopy(row)
            copied["as_of"] = as_of_text
            bundles.append(copied)
    elif ledger is not None:
        stored = ledger.get("issuer_receipt_bundles")
        if isinstance(stored, Sequence) and not isinstance(stored, (str, bytes)):
            for raw in stored:
                row = _as_mapping(raw)
                if row is None:
                    continue
                copied = deepcopy(row)
                copied["as_of"] = as_of_text
                bundles.append(copied)
        for event in events:
            reconstructed = _event_receipt_bundle(event, as_of=as_of_text or PARENT_LOCK_TS)
            if reconstructed is not None:
                bundles.append(reconstructed)

    receipt_rows: list[dict[str, Any]] = []
    fixture_verified_n = 0
    if bundles:
        collection = validate_receipt_collection(bundles)
        for result in collection.get("results") or []:
            bounded = _bounded_receipt(result)
            receipt_rows.append(bounded)
            if bounded["fixture_verified_actual"]:
                fixture_verified_n += 1
            if result.get("status") == "VERIFIED_ACTUAL" or result.get("prospective_evidence") is True:
                deferred.append("unwired_validator_cannot_certify_genuine_evidence")
        summary["counts"]["issuer_receipts_fixture_verified"] = fixture_verified_n
        summary["counts"]["issuer_receipts_genuine_verified"] = 0
        if collection.get("gaps"):
            deferred.extend(str(gap) for gap in collection.get("gaps") or [])
    else:
        deferred.append("issuer_receipt_bundles_unavailable")
        summary["counts"]["issuer_receipts_fixture_verified"] = None
        summary["counts"]["issuer_receipts_genuine_verified"] = None

    injected_outcomes: list[Mapping[str, Any]] = []
    if outcome_inputs is None and ledger is not None:
        stored_inputs = ledger.get("outcome_inputs")
        if isinstance(stored_inputs, Mapping):
            injected_outcomes = [stored_inputs]
        elif isinstance(stored_inputs, Sequence) and not isinstance(stored_inputs, (str, bytes)):
            injected_outcomes = [row for row in stored_inputs if isinstance(row, Mapping)]
        else:
            injected_outcomes = []
            for event in events:
                reconstructed_inputs = _event_outcome_inputs(event)
                if reconstructed_inputs is not None:
                    injected_outcomes.append(reconstructed_inputs)
    elif isinstance(outcome_inputs, Mapping):
        injected_outcomes = [outcome_inputs]
    elif isinstance(outcome_inputs, Sequence) and not isinstance(outcome_inputs, (str, bytes)):
        injected_outcomes = [row for row in outcome_inputs if isinstance(row, Mapping)]

    event_rows: list[dict[str, Any]] = []
    real_measurable_n = 0
    real_matured_n = 0
    fixture_measurable_n = 0
    fixture_matured_n = 0
    real_assessed = 0
    fixture_assessed = 0
    malformed_assessed = 0
    real_peer_assessed_n = 0
    real_peer_feasible_n = 0
    fixture_peer_assessed_n = 0
    fixture_peer_feasible_n = 0
    assessed = 0
    unsafe_reasons: list[str] = []
    if not injected_outcomes:
        unsafe_reasons.append("complete_observed_session_peer_inputs_missing")
        unsafe_reasons.append("verified_session_clocks_missing")
        unsafe_reasons.append("runtime_bar_fetch_forbidden")
        unsafe_reasons.append("parquet_scan_forbidden")
    clocks_supplied_any = False
    clocks_verified_any = False
    close_policy: str | None = None
    if "as_of_after_persisted_evidence_clock" in deferred:
        injected_outcomes = []
        unsafe_reasons.append("as_of_after_persisted_evidence_clock")
        unsafe_reasons.append("future_as_of_forbidden")
    for raw_inputs in injected_outcomes:
        ok, reasons = _can_assess_maturity(raw_inputs)
        if not ok:
            unsafe_reasons.extend(reasons)
            continue
        event_row = _as_mapping(raw_inputs.get("event")) or {}
        availability_reason = _availability_clock_reason(event_row, as_of_clock)
        if availability_reason:
            unsafe_reasons.append(availability_reason)
            continue
        clocks, clock_reasons = documented_session_clocks(raw_inputs, ledger=ledger)
        if clocks is None:
            unsafe_reasons.extend(clock_reasons or ["verified_session_clocks_missing"])
            unsafe_reasons.append("regular_close_assumption_forbidden")
            continue
        if clock_reasons:
            unsafe_reasons.extend(clock_reasons)
            if "session_clocks_conflict" in clock_reasons:
                continue
        clocks_supplied_any = True
        assessed += 1
        result = assess_outcome_readiness(
            raw_inputs["event"],
            as_of=as_of_clock,
            cash_calendar=raw_inputs["cash_calendar"],
            ticker_bars=raw_inputs["ticker_bars"],
            spy_bars=raw_inputs["spy_bars"],
            sector_bars=raw_inputs.get("sector_bars"),
            peers=raw_inputs.get("peers"),
            session_clocks=clocks,
        )
        peer_feasible = (result.get("peer_inputs") or {}).get("feasible")
        clocks_verified = result.get("session_clocks_verified") is True
        assumption_used = result.get("regular_close_assumption_used") is True
        same_day_uncertified = result.get("same_day_close_uncertified") is True
        if clocks_verified:
            clocks_verified_any = True
        if isinstance(result.get("close_clock_policy"), str):
            close_policy = result.get("close_clock_policy")
        measurable = result.get("measurable") is True
        matured = result.get("matured") is True
        if assumption_used:
            matured = False
            unsafe_reasons.append("regular_close_assumption_forbidden")
        if same_day_uncertified:
            matured = False
            unsafe_reasons.append("same_day_close_uncertified")
        if not clocks_verified:
            matured = False
            unsafe_reasons.extend(list(result.get("blockers") or [])[:8] or ["session_clocks_unverified"])
        if peer_feasible is not True:
            matured = False
            unsafe_reasons.append("peer_readiness_unknown")
        flag_kind = fixture_flag_kind(event_row)
        peer_bucket = _peer_bucket(peer_feasible)
        if flag_kind == "malformed":
            malformed_assessed += 1
            unsafe_reasons.append("malformed_fixture_flag")
        elif flag_kind == "fixture":
            fixture_assessed += 1
            if measurable:
                fixture_measurable_n += 1
            if matured:
                fixture_matured_n += 1
            if peer_bucket is not None:
                fixture_peer_assessed_n += 1
                if peer_bucket == "feasible":
                    fixture_peer_feasible_n += 1
        else:
            real_assessed += 1
            if measurable:
                real_measurable_n += 1
            if matured:
                real_matured_n += 1
            if peer_bucket is not None:
                real_peer_assessed_n += 1
                if peer_bucket == "feasible":
                    real_peer_feasible_n += 1
        if len(event_rows) < MAX_EVENT_DIAGNOSTICS:
            event_rows.append(
                {
                    "event_id": result.get("event_id"),
                    "ticker": result.get("ticker"),
                    "fixture": None if flag_kind == "malformed" else flag_kind == "fixture",
                    "fixture_flag": flag_kind,
                    "fixture_flag_malformed": flag_kind == "malformed",
                    "stage": "unmeasured" if flag_kind == "malformed" else result.get("stage"),
                    "measurable": False if flag_kind == "malformed" else measurable,
                    "matured": False if flag_kind == "malformed" else matured,
                    "holdout": result.get("holdout") is True,
                    "fixture_readiness_is_not_prospective_evidence": True,
                    "returns_scored": False,
                    "blockers": list(result.get("blockers") or [])[:12],
                    "peer_feasible": None if flag_kind == "malformed" else peer_feasible,
                    "peer_readiness_is_synthetic": flag_kind == "fixture",
                    "primary_endpoint": None,
                    "session_clocks_verified": clocks_verified,
                    "close_clock_policy": result.get("close_clock_policy"),
                    "regular_close_assumption_used": assumption_used,
                    "same_day_close_uncertified": same_day_uncertified,
                    "exchange_calendar_certified": False,
                }
            )
            if not matured and event_rows[-1]["stage"] == "matured":
                event_rows[-1]["stage"] = "measurable" if measurable else event_rows[-1]["stage"]

    summary["session_clocks_supplied"] = clocks_supplied_any
    summary["session_clocks_verified"] = clocks_verified_any and not any(
        reason in {"session_clocks_conflict", "session_clocks_malformed", "verified_session_clocks_missing"}
        for reason in unsafe_reasons
    )
    summary["regular_close_assumption_used"] = False
    summary["exchange_calendar_certified"] = False
    summary["calendar_inferred_from_price_bars"] = False
    summary["close_clock_policy"] = close_policy if clocks_verified_any else None
    counts = summary["counts"]
    malformed_present = bool(malformed_events) or malformed_assessed > 0
    if assessed:
        summary["events"] = event_rows
        if fixture_assessed:
            counts["fixture_measurable_events"] = fixture_measurable_n
            counts["fixture_matured_events"] = fixture_matured_n
            if fixture_peer_assessed_n:
                counts["fixture_peer_assessed_events"] = fixture_peer_assessed_n
                counts["fixture_peer_feasible_events"] = fixture_peer_feasible_n
        if malformed_present:
            counts["measurable_events"] = None
            counts["matured_events"] = None
            counts["real_peer_assessed_events"] = None
            counts["real_peer_feasible_events"] = None
            deferred.append("malformed_fixture_flag")
            deferred.append("real_only_counts_unknown_when_fixture_flag_malformed")
        elif real_assessed:
            counts["measurable_events"] = real_measurable_n
            counts["matured_events"] = real_matured_n
            if real_peer_assessed_n:
                counts["real_peer_assessed_events"] = real_peer_assessed_n
                counts["real_peer_feasible_events"] = real_peer_feasible_n
        else:
            counts["measurable_events"] = None
            counts["matured_events"] = None
            counts["real_peer_assessed_events"] = None
            counts["real_peer_feasible_events"] = None
            deferred.append("no_real_observations_for_real_only_maturity")
        if unsafe_reasons:
            deferred.extend(unsafe_reasons)
            summary["maturity_deferred"] = True
        elif malformed_present:
            summary["maturity_deferred"] = True
        else:
            summary["maturity_deferred"] = False
        if ledger is None:
            summary["event_partition"] = event_partition_label(
                real_n=real_assessed,
                fixture_n=fixture_assessed,
                malformed_n=malformed_assessed,
            )
    else:
        counts["measurable_events"] = None
        counts["matured_events"] = None
        counts["fixture_measurable_events"] = None
        counts["fixture_matured_events"] = None
        counts["real_peer_assessed_events"] = None
        counts["real_peer_feasible_events"] = None
        counts["fixture_peer_assessed_events"] = None
        counts["fixture_peer_feasible_events"] = None
        deferred.extend(unsafe_reasons or ["maturity_inputs_unavailable"])
        summary["maturity_deferred"] = True

    _publish_real_only_aliases(counts)
    summary["counts_are_real_only"] = True
    summary["fixture_maturity_is_not_prospective_evidence"] = True
    summary["synthetic_peer_readiness"] = False

    if missing:
        deferred.append("persisted_evidence_incomplete")
    if ledger is not None and summary["counts"]["real_events"] == 0:
        deferred.append("zero_real_observations_are_not_measured_performance")
    if fixture_assessed:
        deferred.append("fixture_maturity_is_not_prospective_evidence")

    summary["receipts"] = receipt_rows[:MAX_EVENT_DIAGNOSTICS]
    summary["maturity_deferred_reasons"] = list(dict.fromkeys(deferred))
    summary["status"] = UNMEASURED
    summary["promotion"] = False
    summary["confidence_score"] = None
    summary["primary_endpoint"] = None
    summary["returns_scored"] = False
    return summary


def summarize_persisted_readiness(
    ledger: Mapping[str, Any] | None,
    *,
    as_of: Any = None,
    ledger_available: bool,
    ledger_malformed: bool = False,
) -> dict[str, Any]:
    """Bounded loader summary over stored artifacts. Does not fetch market data."""
    if ledger_malformed:
        state = "malformed"
        payload = None
    elif not ledger_available or ledger is None:
        state = "missing"
        payload = None
    elif not (ledger.get("consensus_snapshots") or ledger.get("events")):
        state = "empty"
        payload = ledger
    else:
        provisional = False
        for row in ledger.get("consensus_snapshots") or []:
            if isinstance(row, Mapping) and _snapshot_gaps(row):
                provisional = True
                break
        state = "provisional" if provisional or not (ledger.get("events") or []) else "loaded"
        payload = ledger

    clock = as_of
    if clock is None and isinstance(ledger, Mapping):
        clock = ledger.get("updated_at")
    summary = adapt_prospective_readiness(payload, as_of=clock, ledger_state=state)
    if state in {"missing", "malformed"}:
        summary["counts"] = _empty_counts()
        summary["maturity_deferred"] = True
        reasons = list(summary.get("maturity_deferred_reasons") or [])
        reasons.append("ledger_malformed" if state == "malformed" else "ledger_missing")
        summary["maturity_deferred_reasons"] = list(dict.fromkeys(reasons))
        if EDGE_PROSPECTIVE_AVAILABLE:
            summary["status"] = UNMEASURED
        summary["event_partition"] = "unknown"
        summary["counts_are_real_only"] = True
        summary["synthetic_peer_readiness"] = False
    return summary
