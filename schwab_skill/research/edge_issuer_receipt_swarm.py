"""Offline fail-closed validator for issuer earnings receipts.

Research only. Validates in-memory synthetic or caller-supplied normalized
records. Does not read the live evidence ledger, capture machinery, network,
or vendor APIs. A structurally complete fixture is not prospective evidence
and cannot promote a study.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

LOG = logging.getLogger(__name__)

SCHEMA_ID = "edge_issuer_receipt_swarm_v1"
PARENT_LOCK_TS = "2026-12-29T19:12:00Z"
PLUGIN_LIVE = "regime_v2_only"
STATUS_FIXTURE_VERIFIED_ACTUAL = "FIXTURE_VERIFIED_ACTUAL"
STATUS_VERIFIED_ACTUAL = "VERIFIED_ACTUAL"
STATUS_CANDIDATE = "CANDIDATE"
STATUS_UNMEASURED = "UNMEASURED"
STATUS_CONFLICT = "CONFLICT"

FISCAL_PERIOD_RE = re.compile(r"^(\d{4})Q([1-4])$")
DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
CIK_RE = re.compile(r"^\d{1,10}$")
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
UNDOCUMENTED_BASIS_PREFIXES = ("undocumented", "unknown", "unverified", "endpoint")
ORIGINAL_FORMS = frozenset({"issuer_press_release", "8-K"})
AMENDED_FORMS = frozenset({"8-K/A", "issuer_press_release_amendment"})
ISSUER_RELEASE_SOURCES = frozenset({"issuer_original_document"})
SEC_CANDIDATE_SOURCES = frozenset({"sec_acceptance", "sec_item_202_acceptance"})

INTEGRATION_CONTRACT: dict[str, Any] = {
    "schema_id": SCHEMA_ID,
    "runtime_wired": False,
    "writes_evidence_ledger": False,
    "reads_live_evidence": False,
    "network": False,
    "promotion": False,
    "plugin_live": PLUGIN_LIVE,
    "caller_must_supply": [
        "in-memory identity with ticker, CIK, and fiscal_period",
        "normalized pre-announcement consensus receipt with byte attestation",
        "issuer original release document with byte attestation",
        "timezone-aware as_of cutoff",
    ],
    "optional_inputs": [
        "SEC Item 2.02 acceptance candidate",
        "issuer amendments",
        "additional consensus vintages for leakage checks",
    ],
    "outputs": {
        "status": [
            STATUS_FIXTURE_VERIFIED_ACTUAL,
            STATUS_VERIFIED_ACTUAL,
            STATUS_CANDIDATE,
            STATUS_UNMEASURED,
            STATUS_CONFLICT,
        ],
        "verified_actual": "true only when original issuer release evidence passes every gate",
        "candidate": "true when SEC acceptance or incomplete issuer evidence is present without verified actual",
        "prospective_evidence": "always false in this unwired module",
        "gaps": "fail-closed reason codes",
    },
    "must_not": [
        "treat SEC acceptanceDateTime as a verified issuer release clock",
        "treat matching undocumented EPS-basis labels as issuer reconciliation",
        "treat 8-K/A or later amendments as the original release",
        "use a consensus snapshot at or after the release clock",
        "write research/out/prospective/evidence_ledger.json",
        "set release_clock_verified on live events from this module",
        "score E1/M1 returns or promote plugin_live",
    ],
    "safe_future_wiring": (
        "A later operator-owned adapter may copy verified_actual, candidate, "
        "gaps, and clocks into event diagnostics. That adapter is out of scope. "
        "Until then, capture and ledger modules must ignore this validator."
    ),
}


def integration_contract() -> dict[str, Any]:
    """Return a copy of the unwired integration contract."""
    return json.loads(json.dumps(INTEGRATION_CONTRACT))


def parse_aware_timestamp(value: Any) -> datetime | None:
    """Parse a timezone-aware timestamp. Naive, date-only, and empty values fail."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or "T" not in text:
        return None
    try:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        return None
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        return None
    return stamp.astimezone(timezone.utc)


def canonical_dumps(payload: Mapping[str, Any] | Sequence[Any] | Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_payload(payload: Any) -> str:
    return sha256_bytes(canonical_dumps(payload).encode("utf-8"))


def normalize_cik(value: Any) -> str | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        if value < 0:
            return None
        text = str(value)
    elif isinstance(value, str):
        text = value.strip()
    else:
        return None
    if not CIK_RE.fullmatch(text):
        return None
    return text.zfill(10)


def normalize_ticker(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    ticker = value.strip().upper()
    if not TICKER_RE.fullmatch(ticker):
        return None
    return ticker


def normalize_fiscal_period(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    period = value.strip().upper()
    if not FISCAL_PERIOD_RE.fullmatch(period):
        return None
    return period


def fiscal_period_from_year_quarter(year: Any, quarter: Any) -> str | None:
    if isinstance(year, bool) or isinstance(quarter, bool):
        return None
    if not isinstance(year, int) or not isinstance(quarter, int):
        return None
    return normalize_fiscal_period(f"{year}Q{quarter}")


def _valid_eps(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and DIGEST_RE.fullmatch(value) is not None


def _basis_undocumented(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return True
    lowered = value.strip().lower()
    return lowered.startswith(UNDOCUMENTED_BASIS_PREFIXES)


def _as_mapping(value: Any) -> dict[str, Any] | None:
    if isinstance(value, Mapping):
        return dict(value)
    return None


def attest_utf8_payload(
    raw_utf8: Any,
    claimed_sha256: Any,
    claimed_nbytes: Any,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Verify byte length and SHA-256, then decode canonical JSON."""
    gaps: list[str] = []
    if not isinstance(raw_utf8, str):
        return None, ["receipt_bytes_missing"]
    raw = raw_utf8.encode("utf-8")
    if not isinstance(claimed_nbytes, int) or isinstance(claimed_nbytes, bool) or claimed_nbytes != len(raw):
        gaps.append("byte_length_mismatch")
    digest = sha256_bytes(raw)
    if not _valid_digest(claimed_sha256) or claimed_sha256 != digest:
        gaps.append("digest_mismatch")
    try:
        payload = json.loads(raw_utf8)
    except json.JSONDecodeError:
        return None, gaps + ["receipt_bytes_not_json"]
    if not isinstance(payload, dict):
        return None, gaps + ["receipt_bytes_not_object"]
    return payload, gaps


def consensus_attestation_body(receipt: Mapping[str, Any]) -> dict[str, Any]:
    calendar_row = receipt.get("calendar_row")
    return {
        "ticker": receipt.get("ticker"),
        "cik": receipt.get("cik"),
        "fiscal_period": receipt.get("fiscal_period"),
        "estimate_eps": receipt.get("estimate_eps"),
        "eps_basis": receipt.get("eps_basis"),
        "issuer_eps_figure": receipt.get("issuer_eps_figure"),
        "source": receipt.get("source"),
        "snapshot_ts": receipt.get("snapshot_ts"),
        "observed_after_response": receipt.get("observed_after_response"),
        "actual_not_reported": receipt.get("actual_not_reported"),
        "calendar_row": calendar_row,
        "fixture": bool(receipt.get("fixture")),
    }


def issuer_attestation_body(document: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "ticker": document.get("ticker"),
        "cik": document.get("cik"),
        "fiscal_period": document.get("fiscal_period"),
        "document_role": document.get("document_role"),
        "form": document.get("form"),
        "document_id": document.get("document_id"),
        "amends_document_id": document.get("amends_document_id"),
        "issuer_release_ts": document.get("issuer_release_ts"),
        "availability_ts": document.get("availability_ts"),
        "release_clock_source": document.get("release_clock_source"),
        "reported_eps": document.get("reported_eps"),
        "reported_eps_basis": document.get("reported_eps_basis"),
        "adjusted_eps": document.get("adjusted_eps"),
        "adjusted_eps_basis": document.get("adjusted_eps_basis"),
        "fixture": bool(document.get("fixture")),
    }


def _identity_from(record: Mapping[str, Any] | None) -> dict[str, str | None]:
    row = record or {}
    return {
        "ticker": normalize_ticker(row.get("ticker")),
        "cik": normalize_cik(row.get("cik")),
        "fiscal_period": normalize_fiscal_period(row.get("fiscal_period")),
    }


def _identity_complete(identity: Mapping[str, str | None]) -> bool:
    return all(identity.get(key) for key in ("ticker", "cik", "fiscal_period"))


def _identity_equal(left: Mapping[str, str | None], right: Mapping[str, str | None]) -> bool:
    return _identity_complete(left) and left == right


def _empty_result(*, fixture: bool, as_of: Any) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "status": STATUS_UNMEASURED,
        "verified_actual": False,
        "candidate": False,
        "prospective_evidence": False,
        "promotion": False,
        "plugin_live": PLUGIN_LIVE,
        "runtime_wired": False,
        "fixture": bool(fixture),
        "as_of": as_of if isinstance(as_of, str) else None,
        "gaps": [],
        "identity": {"ticker": None, "cik": None, "fiscal_period": None},
        "clocks": {
            "consensus_snapshot_ts": None,
            "issuer_release_ts": None,
            "availability_ts": None,
            "sec_acceptance_ts": None,
            "release_clock_kind": "missing",
        },
        "eps": {
            "consensus_eps": None,
            "consensus_basis": None,
            "issuer_eps_figure": None,
            "reported_eps": None,
            "reported_eps_basis": None,
            "adjusted_eps": None,
            "adjusted_eps_basis": None,
            "basis_match": False,
        },
        "attestation": {
            "consensus_digest_ok": False,
            "issuer_digest_ok": False,
        },
    }


def _finalize(
    result: dict[str, Any], gaps: Sequence[str], *, conflict: bool, candidate: bool, verified: bool
) -> dict[str, Any]:
    unique_gaps = list(dict.fromkeys(gaps))
    result["gaps"] = unique_gaps
    if conflict:
        result["status"] = STATUS_CONFLICT
        result["verified_actual"] = False
        result["candidate"] = False
        return result
    if verified and not unique_gaps:
        result["verified_actual"] = True
        result["candidate"] = False
        result["status"] = STATUS_FIXTURE_VERIFIED_ACTUAL if result["fixture"] else STATUS_VERIFIED_ACTUAL
        result["clocks"]["release_clock_kind"] = "verified_issuer_original"
        return result
    result["verified_actual"] = False
    if candidate:
        result["status"] = STATUS_CANDIDATE
        result["candidate"] = True
        if result["clocks"].get("sec_acceptance_ts"):
            result["clocks"]["release_clock_kind"] = "sec_acceptance_candidate"
        return result
    result["status"] = STATUS_UNMEASURED
    result["candidate"] = False
    return result


def _check_cutoff(stamp: datetime | None, as_of: datetime | None, gap_prefix: str, gaps: list[str]) -> None:
    if stamp is None:
        gaps.append(f"{gap_prefix}_timestamp_invalid")
        return
    if as_of is None:
        gaps.append("as_of_timestamp_invalid")
        return
    if stamp > as_of:
        gaps.append(f"{gap_prefix}_after_as_of")


def _validate_consensus(
    consensus: Mapping[str, Any] | None,
    expected: Mapping[str, str | None],
    *,
    as_of: datetime | None,
    release_clock: datetime | None,
    gaps: list[str],
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "digest_ok": False,
        "snapshot_ts": None,
        "estimate_eps": None,
        "eps_basis": None,
        "issuer_eps_figure": None,
        "late": False,
        "future_or_vintage_leak": False,
    }
    if consensus is None:
        gaps.append("consensus_receipt_missing")
        return out

    identity = _identity_from(consensus)
    if not _identity_equal(identity, expected):
        gaps.append("consensus_identity_mismatch")

    payload, attest_gaps = attest_utf8_payload(
        consensus.get("receipt_utf8"),
        consensus.get("receipt_sha256"),
        consensus.get("receipt_nbytes"),
    )
    gaps.extend(f"consensus_{gap}" for gap in attest_gaps)
    expected_body = consensus_attestation_body(consensus)
    if payload is not None and payload != expected_body:
        gaps.append("consensus_payload_mismatch")
    if payload is not None and not attest_gaps and payload == expected_body:
        out["digest_ok"] = True

    calendar_row = _as_mapping(consensus.get("calendar_row"))
    if calendar_row is None:
        gaps.append("calendar_row_missing")
    else:
        row_period = fiscal_period_from_year_quarter(calendar_row.get("year"), calendar_row.get("quarter"))
        if normalize_ticker(calendar_row.get("symbol")) != expected.get("ticker"):
            gaps.append("calendar_row_ticker_mismatch")
        if row_period != expected.get("fiscal_period"):
            gaps.append("calendar_row_fiscal_period_mismatch")
        if calendar_row.get("epsEstimate") != consensus.get("estimate_eps"):
            gaps.append("calendar_row_estimate_mismatch")
        if calendar_row.get("actual_explicitly_null") is not True or calendar_row.get("epsActual") is not None:
            gaps.append("consensus_contains_actual_or_unverified_null")
            out["future_or_vintage_leak"] = True
        claimed_row_digest = consensus.get("calendar_row_sha256")
        if not _valid_digest(claimed_row_digest) or sha256_payload(calendar_row) != claimed_row_digest:
            gaps.append("calendar_row_digest_mismatch")

    if consensus.get("observed_after_response") is not True:
        gaps.append("consensus_not_observed_after_response")
    if consensus.get("actual_not_reported") is not True:
        gaps.append("consensus_actual_not_marked_unreported")
    if not _valid_eps(consensus.get("estimate_eps")):
        gaps.append("consensus_estimate_invalid")
    else:
        out["estimate_eps"] = float(consensus["estimate_eps"])

    snapshot_ts = parse_aware_timestamp(consensus.get("snapshot_ts"))
    out["snapshot_ts"] = None if snapshot_ts is None else snapshot_ts.isoformat().replace("+00:00", "Z")
    _check_cutoff(snapshot_ts, as_of, "consensus_snapshot", gaps)
    parent_lock = parse_aware_timestamp(PARENT_LOCK_TS)
    if snapshot_ts is not None and parent_lock is not None and snapshot_ts <= parent_lock:
        gaps.append("consensus_not_after_parent_lock")
    if snapshot_ts is not None and release_clock is not None and snapshot_ts >= release_clock:
        gaps.append("late_consensus")
        out["late"] = True

    out["eps_basis"] = consensus.get("eps_basis") if isinstance(consensus.get("eps_basis"), str) else None
    figure = consensus.get("issuer_eps_figure")
    out["issuer_eps_figure"] = figure if figure in {"reported", "adjusted"} else None
    if out["issuer_eps_figure"] is None:
        gaps.append("consensus_issuer_eps_figure_missing")
    if _basis_undocumented(out["eps_basis"]):
        gaps.append("consensus_eps_basis_undocumented")
    return out


def _document_is_amended(document: Mapping[str, Any]) -> bool:
    form = str(document.get("form") or "")
    role = str(document.get("document_role") or "")
    return (
        role == "amendment"
        or form in AMENDED_FORMS
        or document.get("amends_document_id") not in (None, "")
        or form.endswith("/A")
    )


def _validate_issuer_original(
    document: Mapping[str, Any] | None,
    expected: Mapping[str, str | None],
    *,
    as_of: datetime | None,
    gaps: list[str],
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "digest_ok": False,
        "issuer_release_ts": None,
        "availability_ts": None,
        "reported_eps": None,
        "reported_eps_basis": None,
        "adjusted_eps": None,
        "adjusted_eps_basis": None,
        "original": False,
        "release_clock": None,
        "availability_clock": None,
    }
    if document is None:
        gaps.append("issuer_original_missing")
        return out

    identity = _identity_from(document)
    if not _identity_equal(identity, expected):
        gaps.append("issuer_identity_mismatch")

    payload, attest_gaps = attest_utf8_payload(
        document.get("document_utf8"),
        document.get("document_sha256"),
        document.get("document_nbytes"),
    )
    gaps.extend(f"issuer_{gap}" for gap in attest_gaps)
    expected_body = issuer_attestation_body(document)
    if payload is not None and payload != expected_body:
        gaps.append("issuer_payload_mismatch")
    if payload is not None and not attest_gaps and payload == expected_body:
        out["digest_ok"] = True

    if _document_is_amended(document):
        gaps.append("amended_document_presented_as_original")
    form = str(document.get("form") or "")
    if form not in ORIGINAL_FORMS:
        gaps.append("issuer_original_form_invalid")
    if str(document.get("document_role") or "") != "original":
        gaps.append("issuer_document_role_not_original")
    if not document.get("document_id"):
        gaps.append("issuer_document_id_missing")
    source = str(document.get("release_clock_source") or "")
    if source in SEC_CANDIDATE_SOURCES or source not in ISSUER_RELEASE_SOURCES:
        gaps.append("release_clock_not_from_issuer_original")

    release_clock = parse_aware_timestamp(document.get("issuer_release_ts"))
    availability_clock = parse_aware_timestamp(document.get("availability_ts"))
    out["release_clock"] = release_clock
    out["availability_clock"] = availability_clock
    out["issuer_release_ts"] = None if release_clock is None else release_clock.isoformat().replace("+00:00", "Z")
    out["availability_ts"] = (
        None if availability_clock is None else availability_clock.isoformat().replace("+00:00", "Z")
    )
    _check_cutoff(release_clock, as_of, "issuer_release", gaps)
    _check_cutoff(availability_clock, as_of, "issuer_availability", gaps)
    parent_lock = parse_aware_timestamp(PARENT_LOCK_TS)
    if availability_clock is not None and parent_lock is not None and availability_clock <= parent_lock:
        gaps.append("availability_not_after_parent_lock")
    if release_clock is not None and availability_clock is not None and availability_clock < release_clock:
        gaps.append("availability_before_issuer_release")

    if not _valid_eps(document.get("reported_eps")):
        gaps.append("reported_eps_missing")
    else:
        out["reported_eps"] = float(document["reported_eps"])
    if not _valid_eps(document.get("adjusted_eps")):
        gaps.append("adjusted_eps_missing")
    else:
        out["adjusted_eps"] = float(document["adjusted_eps"])
    reported_basis = document.get("reported_eps_basis")
    adjusted_basis = document.get("adjusted_eps_basis")
    out["reported_eps_basis"] = reported_basis if isinstance(reported_basis, str) else None
    out["adjusted_eps_basis"] = adjusted_basis if isinstance(adjusted_basis, str) else None
    if _basis_undocumented(reported_basis):
        gaps.append("reported_eps_basis_undocumented")
    if _basis_undocumented(adjusted_basis):
        gaps.append("adjusted_eps_basis_undocumented")
    if (
        isinstance(reported_basis, str)
        and isinstance(adjusted_basis, str)
        and reported_basis.strip()
        and reported_basis == adjusted_basis
    ):
        gaps.append("reported_and_adjusted_basis_not_distinguished")

    out["original"] = (
        not _document_is_amended(document)
        and form in ORIGINAL_FORMS
        and str(document.get("document_role") or "") == "original"
        and source in ISSUER_RELEASE_SOURCES
    )
    return out


def _validate_sec_candidate(
    candidate: Mapping[str, Any] | None,
    expected: Mapping[str, str | None],
    *,
    as_of: datetime | None,
    gaps: list[str],
) -> dict[str, Any]:
    out: dict[str, Any] = {"present": False, "usable": False, "acceptance_ts": None, "clock": None}
    if candidate is None:
        return out
    out["present"] = True
    identity = {
        "ticker": normalize_ticker(candidate.get("ticker")),
        "cik": normalize_cik(candidate.get("cik")),
        "fiscal_period": normalize_fiscal_period(candidate.get("fiscal_period") or expected.get("fiscal_period")),
    }
    if identity["ticker"] != expected.get("ticker") or identity["cik"] != expected.get("cik"):
        gaps.append("sec_candidate_identity_mismatch")
        return out
    form = str(candidate.get("form") or "")
    items = str(candidate.get("items") or "")
    if form != "8-K" or not re.search(r"(?<![\d.])2\.02(?![\d.])", items):
        gaps.append("sec_candidate_not_original_item_202")
        return out
    if not candidate.get("accession"):
        gaps.append("sec_candidate_accession_missing")
        return out
    clock = parse_aware_timestamp(candidate.get("acceptance_ts"))
    if clock is None:
        gaps.append("sec_candidate_timestamp_invalid")
        return out
    _check_cutoff(clock, as_of, "sec_acceptance", gaps)
    out["clock"] = clock
    out["acceptance_ts"] = clock.isoformat().replace("+00:00", "Z")
    out["usable"] = "sec_acceptance_after_as_of" not in gaps and "sec_candidate_identity_mismatch" not in gaps
    if candidate.get("claimed_verified_release") is True:
        gaps.append("sec_acceptance_claimed_as_verified_release")
    return out


def _basis_match(consensus: Mapping[str, Any], issuer: Mapping[str, Any], gaps: list[str]) -> bool:
    figure = consensus.get("issuer_eps_figure")
    consensus_basis = consensus.get("eps_basis")
    if figure == "adjusted":
        issuer_basis = issuer.get("adjusted_eps_basis")
        issuer_value = issuer.get("adjusted_eps")
    elif figure == "reported":
        issuer_basis = issuer.get("reported_eps_basis")
        issuer_value = issuer.get("reported_eps")
    else:
        gaps.append("eps_basis_match_unresolved")
        return False
    if not _valid_eps(issuer_value) or _basis_undocumented(consensus_basis) or _basis_undocumented(issuer_basis):
        gaps.append("eps_basis_match_unresolved")
        return False
    if str(consensus_basis).strip() != str(issuer_basis).strip():
        gaps.append("issuer_eps_basis_mismatch")
        return False
    return True


def _amendment_conflicts(
    original: Mapping[str, Any] | None,
    amendments: Sequence[Any],
    expected: Mapping[str, str | None],
    gaps: list[str],
) -> bool:
    conflict = False
    if original is None:
        if amendments:
            gaps.append("amendment_without_original")
        return False
    original_release = parse_aware_timestamp(original.get("issuer_release_ts"))
    for raw in amendments:
        amendment = _as_mapping(raw)
        if amendment is None:
            gaps.append("amendment_malformed")
            conflict = True
            continue
        if not _document_is_amended(amendment):
            gaps.append("amendment_not_marked_amended")
            conflict = True
        if not _identity_equal(_identity_from(amendment), expected):
            gaps.append("amendment_identity_mismatch")
            conflict = True
        payload, attest_gaps = attest_utf8_payload(
            amendment.get("document_utf8"),
            amendment.get("document_sha256"),
            amendment.get("document_nbytes"),
        )
        if attest_gaps or payload != issuer_attestation_body(amendment):
            gaps.append("amendment_attestation_failed")
            conflict = True
        amended_release = parse_aware_timestamp(amendment.get("issuer_release_ts"))
        if original_release is not None and amended_release is not None and amended_release != original_release:
            gaps.append("amendment_release_clock_conflict")
            conflict = True
        for field in ("reported_eps", "adjusted_eps", "reported_eps_basis", "adjusted_eps_basis"):
            if amendment.get(field) != original.get(field):
                gaps.append("amendment_eps_conflict")
                conflict = True
                break
        amends = amendment.get("amends_document_id")
        if amends not in (None, "", original.get("document_id")):
            gaps.append("amendment_target_mismatch")
            conflict = True
    return conflict


def _vintage_leakage(
    selected: Mapping[str, Any] | None,
    vintages: Sequence[Any],
    release_clock: datetime | None,
    gaps: list[str],
) -> bool:
    if selected is None:
        return False
    leaked = False
    selected_ts = parse_aware_timestamp(selected.get("snapshot_ts"))
    selected_digest = selected.get("receipt_sha256")
    eligible: list[tuple[datetime, str]] = []
    for raw in vintages:
        vintage = _as_mapping(raw)
        if vintage is None:
            gaps.append("consensus_vintage_malformed")
            leaked = True
            continue
        stamp = parse_aware_timestamp(vintage.get("snapshot_ts"))
        digest = vintage.get("receipt_sha256")
        if stamp is None or not isinstance(digest, str):
            gaps.append("consensus_vintage_malformed")
            leaked = True
            continue
        calendar_row = _as_mapping(vintage.get("calendar_row")) or {}
        if calendar_row.get("epsActual") is not None:
            gaps.append("vintage_contains_actual")
            leaked = True
        if release_clock is not None and stamp < release_clock:
            eligible.append((stamp, digest))
        elif release_clock is not None and stamp >= release_clock and digest == selected_digest:
            gaps.append("post_release_vintage_selected")
            leaked = True
    if eligible and selected_ts is not None and isinstance(selected_digest, str):
        latest_ts, latest_digest = max(eligible, key=lambda item: item[0])
        if selected_ts != latest_ts or selected_digest != latest_digest:
            # Selecting an older eligible vintage is conservative, not leakage.
            # Selecting a vintage that is not the declared selected receipt is leakage.
            if selected_digest not in {digest for _, digest in eligible}:
                gaps.append("selected_consensus_not_in_pre_release_vintages")
                leaked = True
            elif selected_ts > latest_ts:
                gaps.append("later_vintage_selected")
                leaked = True
    return leaked


def validate_issuer_receipt_bundle(bundle: Mapping[str, Any] | None) -> dict[str, Any]:
    """Validate one in-memory consensus receipt against issuer original release evidence."""
    row = _as_mapping(bundle) or {}
    fixture = row.get("fixture") is True
    result = _empty_result(fixture=fixture, as_of=row.get("as_of"))
    gaps: list[str] = []
    conflict = False

    if bundle is None or not isinstance(bundle, Mapping):
        gaps.append("bundle_missing")
        return _finalize(result, gaps, conflict=False, candidate=False, verified=False)

    expected = _identity_from(_as_mapping(row.get("identity")) or row)
    result["identity"] = {
        "ticker": expected["ticker"],
        "cik": expected["cik"],
        "fiscal_period": expected["fiscal_period"],
    }
    if not _identity_complete(expected):
        gaps.append("identity_incomplete")

    as_of = parse_aware_timestamp(row.get("as_of"))
    if as_of is None:
        gaps.append("as_of_timestamp_invalid")

    issuer_doc = _as_mapping(row.get("issuer_original"))
    issuer = _validate_issuer_original(issuer_doc, expected, as_of=as_of, gaps=gaps)
    sec = _validate_sec_candidate(_as_mapping(row.get("sec_acceptance_candidate")), expected, as_of=as_of, gaps=gaps)
    release_clock = issuer.get("release_clock")
    if release_clock is None and sec.get("usable"):
        # Candidate clock may bound consensus lateness, but cannot verify actual.
        release_clock = sec.get("clock")

    consensus_row = _as_mapping(row.get("consensus"))
    consensus = _validate_consensus(
        consensus_row,
        expected,
        as_of=as_of,
        release_clock=release_clock if isinstance(release_clock, datetime) else None,
        gaps=gaps,
    )

    vintages = row.get("consensus_vintages") or []
    if vintages and not isinstance(vintages, Sequence):
        gaps.append("consensus_vintages_malformed")
        conflict = True
    elif isinstance(vintages, Sequence) and not isinstance(vintages, (str, bytes)):
        if _vintage_leakage(
            consensus_row,
            vintages,
            issuer.get("release_clock") if isinstance(issuer.get("release_clock"), datetime) else None,
            gaps,
        ):
            conflict = True

    amendments = row.get("issuer_amendments") or []
    if amendments and not isinstance(amendments, Sequence):
        gaps.append("issuer_amendments_malformed")
        conflict = True
        amendments = []
    elif isinstance(amendments, Sequence) and not isinstance(amendments, (str, bytes)):
        if _amendment_conflicts(issuer_doc, amendments, expected, gaps):
            conflict = True
    else:
        amendments = []

    if row.get("claimed_verified_actual") is True and (
        issuer_doc is None or not issuer.get("original") or "release_clock_not_from_issuer_original" in gaps
    ):
        gaps.append("false_positive_verified_actual_claim")

    basis_ok = False
    if consensus_row is not None and issuer_doc is not None:
        basis_ok = _basis_match(consensus_row, issuer_doc, gaps)
    elif consensus_row is not None:
        gaps.append("eps_basis_match_unresolved")

    result["clocks"] = {
        "consensus_snapshot_ts": consensus.get("snapshot_ts"),
        "issuer_release_ts": issuer.get("issuer_release_ts"),
        "availability_ts": issuer.get("availability_ts"),
        "sec_acceptance_ts": sec.get("acceptance_ts"),
        "release_clock_kind": "missing",
    }
    result["eps"] = {
        "consensus_eps": consensus.get("estimate_eps"),
        "consensus_basis": consensus.get("eps_basis"),
        "issuer_eps_figure": consensus.get("issuer_eps_figure"),
        "reported_eps": issuer.get("reported_eps"),
        "reported_eps_basis": issuer.get("reported_eps_basis"),
        "adjusted_eps": issuer.get("adjusted_eps"),
        "adjusted_eps_basis": issuer.get("adjusted_eps_basis"),
        "basis_match": basis_ok,
    }
    result["attestation"] = {
        "consensus_digest_ok": bool(consensus.get("digest_ok")),
        "issuer_digest_ok": bool(issuer.get("digest_ok")),
    }

    identity_conflict = any(gap.endswith("identity_mismatch") for gap in gaps)
    if identity_conflict:
        conflict = True
    if "late_consensus" in gaps or consensus.get("future_or_vintage_leak"):
        # Late consensus is a hard fail; keep UNMEASURED unless identity/revision conflict.
        pass
    if any(gap.startswith("amendment_") and gap.endswith("conflict") for gap in gaps):
        conflict = True

    candidate = bool(sec.get("usable")) and not conflict
    verified = (
        not gaps
        and not conflict
        and bool(issuer.get("original"))
        and bool(consensus.get("digest_ok"))
        and bool(issuer.get("digest_ok"))
        and basis_ok
        and fixture is True
    )
    # Non-fixture structural passes stay unwired: this module never certifies live evidence.
    if (
        not fixture
        and not gaps
        and issuer.get("original")
        and consensus.get("digest_ok")
        and issuer.get("digest_ok")
        and basis_ok
    ):
        gaps.append("non_fixture_not_certified_by_unwired_validator")
        verified = False
        candidate = candidate or bool(sec.get("usable") or issuer.get("original"))

    LOG.debug("Issuer receipt validation status pending gaps=%s", len(gaps))
    return _finalize(result, gaps, conflict=conflict, candidate=candidate and not verified, verified=verified)


def _collection_key(bundle: Mapping[str, Any]) -> tuple[str | None, str | None, str | None]:
    identity = _identity_from(_as_mapping(bundle.get("identity")) or bundle)
    return identity["ticker"], identity["cik"], identity["fiscal_period"]


def validate_receipt_collection(bundles: Sequence[Mapping[str, Any]] | None) -> dict[str, Any]:
    """Validate many bundles and fail closed on duplicate or conflicting identities."""
    rows = list(bundles or [])
    results = [validate_issuer_receipt_bundle(row) for row in rows]
    gaps: list[str] = []
    conflict = False
    grouped: dict[tuple[str | None, str | None, str | None], list[tuple[Mapping[str, Any], dict[str, Any]]]] = {}
    for bundle, result in zip(rows, results, strict=True):
        grouped.setdefault(_collection_key(bundle), []).append((bundle, result))

    for key, items in grouped.items():
        if None in key:
            gaps.append("collection_identity_incomplete")
            continue
        digests = []
        estimates = []
        clocks = []
        for bundle, _result in items:
            consensus = _as_mapping(bundle.get("consensus")) or {}
            issuer = _as_mapping(bundle.get("issuer_original")) or {}
            digests.append((consensus.get("receipt_sha256"), issuer.get("document_sha256")))
            estimates.append(consensus.get("estimate_eps"))
            clocks.append(
                issuer.get("issuer_release_ts") or (bundle.get("sec_acceptance_candidate") or {}).get("acceptance_ts")
            )
        unique_digests = set(digests)
        unique_estimates = set(estimates)
        unique_clocks = set(clocks)
        if len(items) > 1 and len(unique_digests) == 1 and len(unique_estimates) == 1 and len(unique_clocks) == 1:
            gaps.append("duplicate_identical_receipt")
        elif len(items) > 1:
            gaps.append("duplicate_conflicting_receipt")
            conflict = True

    verified = [row for row in results if row.get("verified_actual") is True]
    candidates = [row for row in results if row.get("candidate") is True]
    status = (
        STATUS_CONFLICT
        if conflict
        else (
            STATUS_FIXTURE_VERIFIED_ACTUAL
            if verified and all(row.get("fixture") for row in verified) and not gaps
            else STATUS_CANDIDATE
            if candidates and not verified
            else STATUS_UNMEASURED
            if not verified
            else STATUS_VERIFIED_ACTUAL
        )
    )
    if "duplicate_identical_receipt" in gaps and not conflict and verified:
        status = (
            STATUS_FIXTURE_VERIFIED_ACTUAL if all(row.get("fixture") for row in verified) else STATUS_VERIFIED_ACTUAL
        )
    return {
        "schema_id": SCHEMA_ID,
        "status": status,
        "verified_actual": bool(verified) and not conflict,
        "candidate": bool(candidates) and not verified and not conflict,
        "prospective_evidence": False,
        "promotion": False,
        "plugin_live": PLUGIN_LIVE,
        "runtime_wired": False,
        "n_bundles": len(rows),
        "n_verified_actual": 0 if conflict else len(verified),
        "n_candidate": len(candidates),
        "gaps": list(dict.fromkeys(gaps)),
        "results": results,
    }
