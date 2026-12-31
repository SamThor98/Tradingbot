"""Read-only dataset-repair acceptance matrix from verified compact receipts.

This module never fetches, never opens a broker session, never reads ``.env``
or secrets, and never defaults to operator disk. Tenant callers fail closed.
Operator disk reads are limited to server-owned canonical roots unless a
test-only fixture scope is explicit. Hashed is not verified. Missing or
invalid SHA claims fail closed. Candidate repairs are not certified data.
Promotion stays false.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import math
import os
import re
import stat
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_data_repair_readiness_v1"
ENGINE_ID = "research_data_repair_readiness_v1"

AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_NOT_QUALIFIED = "NOT_QUALIFIED"
STATUS_BLOCKED = "BLOCKED_NOT_QUALIFIED"
STATUS_CANDIDATE = "CANDIDATE_ONLY"
STATUS_FAIL_CLOSED = "FAIL_CLOSED"
STATUS_MISSING = "missing"
STATUS_INVALID = "invalid"
STATUS_HASHED = "hashed"
STATUS_VERIFIED = "verified"
STATUS_UNCHECKED = "unchecked"
QUALIFICATION_NOT_CERTIFIED = "NOT_CERTIFIED"

DIM_IDENTITY = "identity"
DIM_PIT = "pit_membership"
DIM_DELISTINGS = "delistings_terminal"
DIM_ACTIONS = "corporate_actions"
DIM_BENCHMARK = "benchmark"
DIM_PRICES = "independent_price_sources"
DIMENSIONS: tuple[str, ...] = (
    DIM_IDENTITY,
    DIM_PIT,
    DIM_DELISTINGS,
    DIM_ACTIONS,
    DIM_BENCHMARK,
    DIM_PRICES,
)

ALLOWED_SCOPE_KEYS: tuple[str, ...] = (
    "membership_dir",
    "quarantine_dir",
    "symbol_chain_dir",
    "acceptance_dir",
    "spy_benchmark_dir",
    "price_repair_dir",
    "compact_dir",
)

MAX_JSON_BYTES = 256_000
MAX_CSV_BYTES = 1_000_000
MAX_CSV_ROWS = 10_000
MAX_TEXT_BYTES = 64_000
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ABS_PATH_RE = re.compile(r"(?i)(?:[a-z]:[\\/]|\\\\|/(?:Users|home|tmp|var|opt)/)[^\s\"']+")
PERSONAL_RE = re.compile(r"(?i)\b(?:ssn|account[_-]?number|password|api[_-]?key|secret)\b")
FILE_ATTRIBUTE_REPARSE_POINT = 0x400

MEMBERSHIP_FILES: dict[str, str] = {
    "followup_summary": "followup_summary.json",
    "summary": "summary.json",
    "candidate_v2": "membership_sp1500_CANDIDATE_V2_NOT_CERTIFIED.csv",
    "candidate_v1": "membership_sp1500_CANDIDATE_NOT_CERTIFIED.csv",
    "remaining_overlap": "remaining_cross_index_overlap_2026_12_24.csv",
}
QUARANTINE_FILES: dict[str, str] = {
    "data_gate": "DATA_GATE.json",
    "quarantine_summary": "quarantine_summary.json",
    "quarantine_manifest": "quarantine_manifest.csv",
    "triage_json": "jump_root_cause_triage.json",
    "triage_csv": "jump_root_cause_triage.csv",
    "reuse_receipts": "confirmed_ticker_reuse/RECEIPTS.json",
    "more_reuse_receipts": "more_reused_symbol_candidates/RECEIPTS.json",
    "reuse_inventory": "symbol_reuse_inventory/summary.json",
}
CHAIN_FILES: dict[str, str] = {
    "chain_results": "chain_results.json",
    "pvac_rocc": "PVAC_ROCC_raw_candidate_90d_each_side.csv",
    "coh_tpr": "COH_TPR_raw_candidate_90d_each_side.csv",
    "atu_epac": "ATU_EPAC_raw_candidate_90d_each_side.csv",
    "myl_vtrs": "MYL_VTRS_raw_candidate_90d_each_side.csv",
}
ACCEPTANCE_FILES: dict[str, str] = {
    "asrt_report": "ASRT_ACCEPTANCE_REPORT.json",
    "asrt_manifest": "ASRT_unresolved_manifest.json",
}
SPY_FILES: dict[str, str] = {
    "manifest": "manifest.json",
    "distributions": "spy_issuer_distributions.csv",
    "candidate": "spy_total_return_candidate.csv",
    "lean_overlap": "spy_lean_overlap_reconciliation.csv",
}
PRICE_FILES: dict[str, str] = {
    "receipts": "repair_receipts.json",
    "asrt_depo": "ASRT_DEPO_candidate.csv",
    "caa_spf": "CAA_SPF_candidate.csv",
    "aoi_pyx": "AOI_PYX_candidate.csv",
    "anchors": "external_anchor_checks.csv",
}
COMPACT_FILES: dict[str, str] = {
    "membership": "membership_sp1500.csv",
    "cik_map": "cik_map.csv",
    "sector_map": "sector_map.csv",
    "flag_file": "price_jump_flagged.txt",
}

# Reviewed 2026-12-29 compact receipt digests. Hashed bytes must match these pins.
REVIEWED_DIGESTS: dict[str, str] = {
    "membership.followup_summary": "c0b578d107135f2ec8effd1827b134cf0f06c1f75cc15ad5fc4181fcca29d5eb",
    "membership.summary": "15bc4768c3ed03821111c0decb7f6930bd12ead663449405d5d5e14cdac26bea",
    "membership.candidate_v2": "935ea77c3817e532b8aed1fe25db3e9de9254c9abfbee334b60e8c88077152e9",
    "membership.candidate_v1": "26905fd8c38dd3a2aca544b1df564ef250c632f3c5329087b3e4fd530d247be2",
    "membership.remaining_overlap": "9f0e3688e6eae0cf7ba4bfaa93bd9925f5ccec591679fcfb111606a5fbe508b9",
    "quarantine.data_gate": "2b65a72f5812f84107ab9a9ccf43a35475e623ff320e9fc61245259e33f06883",
    "quarantine.quarantine_summary": "bbf2efdf0af919f47d2bf3d47a40500bd6eabec721ee077a39fe42faf3271fe8",
    "quarantine.quarantine_manifest": "c5438ba6c3e78022f77f12bed162419c9f357c984b4a79cee37f1479682ce2b8",
    "quarantine.triage_json": "f12e988b1b8a00fd8906551ede5c8caf63a650324f790f38ee4f6121a1418e24",
    "quarantine.triage_csv": "8a2d9aef1291c224962a33393c96261e298936b6f3cc219f353f73720fc05553",
    "quarantine.reuse_receipts": "83e8611b1db03090e9a8f347ef2f22b5a5fb7ab7960552450001e0cbd3cea5d1",
    "quarantine.more_reuse_receipts": "b9abe8ca39ff15364d72f9915c65318d610c80302b742eb634923300afb4ddab",
    "quarantine.reuse_inventory": "9537a9304d39d73c45fe23db08de9a6b998f9d1a78b31fc8232125d47e0a2bba",
    "symbol_chain.chain_results": "a3d8af863b2af2a07217f2a5e74245fd50085e05038ede691faa6e4da3b695c3",
    "symbol_chain.pvac_rocc": "44ef090b30dc20a263088347b0e9e46a6ccd8c87c967cea619366ad67fb107ce",
    "symbol_chain.coh_tpr": "b945fd4d9f369282e2e800e4335ceac9fe4ab96284d0fc6c6e2f4c9a22a51c7e",
    "symbol_chain.atu_epac": "a2e9d2f6eff45194937502a07ff39e71c1dec107a3d09b4c07315eb5817c0afd",
    "symbol_chain.myl_vtrs": "0060fdd0e3d6870d8e3e8e8ec0e4bfad34850365f983b150fb67d995afc5a244",
    "acceptance.asrt_report": "e15c23c68771dc1f9bc322e669ab35620d28f6b6aa6cc58695187f44fe87db19",
    "acceptance.asrt_manifest": "b17be0932e57e979fa7801c51a1b6f41cbf4a5b423deb55364dd2c68fe5a736a",
    "spy_benchmark.manifest": "a87cdad32543bd99bb727e765db4a0ffa5a5cb5d286e7fe8235d9fe75fb5d8a8",
    "spy_benchmark.distributions": "1d00b25f2a23856457a2738670511e49af99617f254d26bb7277accb901cd2d9",
    "spy_benchmark.candidate": "aaeb1ea85e6caf427735da84e5f1c07f31e495f36c22cd182dfc42f6defb0979",
    "spy_benchmark.lean_overlap": "b47855a14264954c40b6ba084b857e01b46da4b89fa343b5a231dfb88996df06",
    "price_repair.receipts": "e674adf92850896e94872c7801b9df8d3ad237e4493432e479b96df93e4d81a9",
    "price_repair.asrt_depo": "04e55afd1d9febc552fee0db9d4ab1dbf470529ddbb24b38a5164cdc439fb176",
    "price_repair.caa_spf": "754da91135ff28c730baeacbb54064919f5f22461b4c5db716251579ac2c1d71",
    "price_repair.aoi_pyx": "52bde2a553b6ebf92abf2839d41dfb66d3d790233b83348f814532aeaca84737",
    "price_repair.anchors": "02b6cd47f47512cc02977fa1a4c419ab1ad69e2bc7ae941c413d0d800445e364",
    "compact.membership": "a1f0ea81d274f5deca30ba7ccc439ee85172b9935db987a6501a1426bf9bd80f",
    "compact.cik_map": "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953",
    "compact.sector_map": "1a2251d183c08cfd1596901aa1187a282a6c05e35aec346a77e6ce622eaadf0a",
    "compact.flag_file": "f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9",
}

CSV_REQUIRED_HEADERS: dict[str, tuple[str, ...]] = {
    "membership.candidate_v2": ("ticker", "start_date", "end_date", "index"),
    "membership.candidate_v1": ("ticker", "start_date", "end_date", "index"),
    "membership.remaining_overlap": ("ticker", "start_date", "end_date", "index"),
    "quarantine.quarantine_manifest": ("ticker", "status"),
    "quarantine.triage_csv": ("ticker", "classification"),
    "symbol_chain.pvac_rocc": ("date",),
    "symbol_chain.coh_tpr": ("date",),
    "symbol_chain.atu_epac": ("date",),
    "symbol_chain.myl_vtrs": ("date",),
    "spy_benchmark.distributions": ("ex_date", "ticker", "cash_distribution_usd"),
    "spy_benchmark.candidate": ("date", "cash_distribution_usd"),
    "spy_benchmark.lean_overlap": ("date", "cash_distribution_usd", "lean_implied_cash_from_factor_usd"),
    "price_repair.asrt_depo": ("date", "close"),
    "price_repair.caa_spf": ("date", "close"),
    "price_repair.aoi_pyx": ("date", "close"),
    "price_repair.anchors": ("ticker", "source_class", "matches_at_cent"),
    "compact.membership": ("ticker", "start_date", "end_date", "index"),
    "compact.cik_map": ("code", "how"),
    "compact.sector_map": ("code",),
}

JSON_REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "membership.followup_summary": ("v1_sha256", "v2_sha256", "candidate"),
    "membership.summary": ("unresolved_cik_codes", "source"),
    "quarantine.data_gate": (
        "status",
        "can_promote",
        "blank_start",
        "members_without_bars",
        "source_sha256",
        "unresolved_identity_count",
        "preflagged_histories",
    ),
    "quarantine.quarantine_summary": ("flagged_tickers", "extreme_sessions_in_flagged_histories"),
    "quarantine.triage_json": ("events", "tickers_with_events"),
    "quarantine.reuse_receipts": ("status", "confirmed_identity_reuse_cases"),
    "quarantine.more_reuse_receipts": ("status", "reports"),
    "quarantine.reuse_inventory": ("unique_tickers",),
    "acceptance.asrt_report": ("status", "qualification_status", "can_promote", "blockers", "file_receipts"),
    "acceptance.asrt_manifest": ("candidate_rows", "scope"),
    "spy_benchmark.manifest": ("status", "artifact_sha256"),
    "price_repair.receipts": ("candidates",),
}

DIMENSION_FILES: dict[str, tuple[str, ...]] = {
    DIM_IDENTITY: (
        "compact.cik_map",
        "quarantine.data_gate",
        "quarantine.reuse_receipts",
    ),
    DIM_PIT: (
        "compact.membership",
        "membership.candidate_v2",
        "membership.followup_summary",
        "quarantine.data_gate",
    ),
    DIM_DELISTINGS: (
        "quarantine.data_gate",
        "quarantine.more_reuse_receipts",
    ),
    DIM_ACTIONS: (
        "compact.flag_file",
        "quarantine.quarantine_manifest",
        "quarantine.triage_csv",
        "price_repair.asrt_depo",
        "price_repair.caa_spf",
        "price_repair.aoi_pyx",
        "price_repair.receipts",
    ),
    DIM_BENCHMARK: (
        "spy_benchmark.manifest",
        "spy_benchmark.distributions",
        "spy_benchmark.candidate",
        "spy_benchmark.lean_overlap",
    ),
    DIM_PRICES: (
        "acceptance.asrt_report",
        "price_repair.anchors",
        "price_repair.receipts",
    ),
}

MEASURED_ALLOWLIST: tuple[str, ...] = (
    "frozen_membership_rows",
    "frozen_blank_start",
    "frozen_blank_start_and_end",
    "candidate_v2_rows",
    "candidate_v2_blank_start",
    "candidate_v2_inverted",
    "unresolved_cik",
    "cik_unmatched",
    "cik_ambiguous",
    "membership_tickers_missing_cik_row",
    "missing_bars",
    "flagged_histories",
    "flagged_events",
    "triage_classifications",
    "sector_rows",
    "spy_distributions",
    "spy_candidate_sessions",
    "spy_strict_tolerance_failures",
    "spy_lean_overlap_distribution_events",
    "price_repair_candidate_rows",
    "issuer_primary_anchors",
    "secondary_unverified_anchors",
    "symbol_chain_rows",
    "symbol_chain_independent_bars_verified",
    "acceptance_missing_independent_receipts",
    "confirmed_reuse_cases",
    "reuse_inventory_tickers",
    "remaining_overlap_rows",
    "candidate_v2_duplicates_2015_01_02",
)
DIAGNOSTIC_ALLOWLIST: tuple[str, ...] = (
    "schema_id",
    "status",
    "qualification",
    "can_promote",
    "candidate_repairs_are_not_certified_data",
    "as_of",
    "reason",
    "measured",
    "hash_checks",
    "hash_mismatches",
    "acceptance_matrix",
    "blockers",
    "limitations",
)
MATRIX_ALLOWLIST: tuple[str, ...] = (
    "dimension",
    "status",
    "certified",
    "frozen_count",
    "candidate_count",
    "blocker",
)
HASH_FILE_ALLOWLIST: tuple[str, ...] = ("bundle", "name", "status", "sha256")

STRICT_SPY_TOLERANCE_USD = 0.002
EXTERNAL_EVIDENCE_ROOT = Path(os.environ.get("TRADINGBOT_CIO_EVIDENCE_ROOT") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "alpha_evidence"))


def canonical_evidence_roots() -> dict[str, Path]:
    """Server-owned compact evidence roots. Callers cannot extend this map."""
    skill_dir = Path(__file__).resolve().parents[1]
    repo_root = skill_dir.parent
    return {
        "membership_dir": EXTERNAL_EVIDENCE_ROOT / "membership_repair_candidates",
        "quarantine_dir": EXTERNAL_EVIDENCE_ROOT / "data_integrity_quarantine",
        "symbol_chain_dir": EXTERNAL_EVIDENCE_ROOT / "symbol_chain_candidates",
        "acceptance_dir": EXTERNAL_EVIDENCE_ROOT / "data_acceptance_contract",
        "spy_benchmark_dir": Path(os.environ.get("TRADINGBOT_CIO_SPY_BENCHMARK_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "spy_benchmark")),
        "price_repair_dir": Path(os.environ.get("TRADINGBOT_CIO_PRICE_REPAIR_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "price_repair")),
        "compact_dir": repo_root / "data" / "eodhd" / "compact",
    }


def research_data_repair_readiness_contract() -> dict[str, Any]:
    """Pure JSON contract and later root-integration hooks."""
    return {
        "schema_id": SCHEMA_ID,
        "engine": ENGINE_ID,
        "module": "core.research_data_repair_readiness",
        "functions": {
            "build_research_data_repair_readiness": {
                "kwargs": ["snapshot", "evidence_scope", "audience", "as_of", "fixture_mode"],
                "returns": "JSON acceptance matrix with frozen vs candidate counts",
            },
            "compact_research_data_repair_diagnostic": {
                "kwargs": ["payload"],
                "returns": "Compact diagnostic for dashboard or root review",
            },
            "research_data_repair_readiness_contract": {
                "returns": "This contract",
            },
        },
        "audience_default": AUDIENCE_TENANT,
        "fail_closed_without_scope": True,
        "tenant_reads_disk": False,
        "allowed_scope_keys": list(ALLOWED_SCOPE_KEYS),
        "canonical_roots_required": True,
        "fixture_mode_test_only": True,
        "dimensions": list(DIMENSIONS),
        "network": False,
        "live_api": False,
        "can_promote": False,
        "qualification": QUALIFICATION_NOT_CERTIFIED,
        "candidate_repairs_are_not_certified_data": True,
        "hashed_is_not_verified": True,
        "integration": {
            "host_id": "researchDataRepairReadinessBody",
            "route_later": "GET /api/research-desk/data-repair-readiness",
            "nav_aliases_later": ["data-repair-readiness", "dataset-acceptance"],
            "diagnostic_export": "compact_research_data_repair_diagnostic",
            "tenant_rule": "Do not pass operator evidence or compact paths to tenants.",
            "do_not_edit": [
                "DATA_GATE.json",
                "ASRT_ACCEPTANCE_REPORT.json",
                "signal_edge_ledger.json",
                "phase1_progress_signal_gate.json",
            ],
        },
    }


def build_research_data_repair_readiness(
    *,
    snapshot: Mapping[str, Any] | None = None,
    evidence_scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
    as_of: str | None = None,
    fixture_mode: bool = False,
) -> dict[str, Any]:
    """Build the fail-closed acceptance matrix.

    ``audience`` defaults to tenant and never reads disk. Operator mode reads
    only canonical roots unless ``fixture_mode`` is explicit for tests.
    Snapshot injection is test-only and cannot certify data.
    """
    audience_key = str(audience or AUDIENCE_TENANT).strip().lower()
    if audience_key not in ALLOWED_AUDIENCES:
        return _fail_closed_payload(
            audience=audience_key,
            as_of=as_of,
            reason="unknown_audience",
        )
    if audience_key == AUDIENCE_TENANT:
        if evidence_scope or snapshot is not None or fixture_mode:
            LOG.warning("Tenant data-repair readiness refused operator evidence scope")
        return _fail_closed_payload(
            audience=AUDIENCE_TENANT,
            as_of=as_of,
            reason="tenant_fail_closed",
        )
    if snapshot is not None:
        if not fixture_mode:
            return _fail_closed_payload(
                audience=AUDIENCE_OPERATOR,
                as_of=as_of,
                reason="snapshot_requires_fixture_mode",
            )
        if not isinstance(snapshot, Mapping):
            return _fail_closed_payload(
                audience=AUDIENCE_OPERATOR,
                as_of=as_of,
                reason="invalid_snapshot",
            )
        return _finalize_payload(_payload_from_snapshot(snapshot, as_of=as_of))
    if not evidence_scope:
        return _fail_closed_payload(
            audience=AUDIENCE_OPERATOR,
            as_of=as_of,
            reason="missing_evidence_scope",
        )
    scope_error = _validate_scope(evidence_scope, fixture_mode=fixture_mode)
    if scope_error:
        return _fail_closed_payload(
            audience=AUDIENCE_OPERATOR,
            as_of=as_of,
            reason=scope_error,
        )
    measured = _measure_scope(evidence_scope, fixture_mode=fixture_mode)
    return _finalize_payload(_payload_from_measured(measured, as_of=as_of))


def compact_research_data_repair_diagnostic(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    """Return a compact allowlisted diagnostic. Invalid input fails closed."""
    if not isinstance(payload, Mapping):
        return _redact_value(
            {
                "schema_id": SCHEMA_ID,
                "status": STATUS_FAIL_CLOSED,
                "qualification": QUALIFICATION_NOT_CERTIFIED,
                "can_promote": False,
                "reason": "invalid_payload",
                "candidate_repairs_are_not_certified_data": True,
            }
        )
    matrix = []
    for row in payload.get("acceptance_matrix") or []:
        if not isinstance(row, Mapping):
            continue
        matrix.append({key: row.get(key) for key in MATRIX_ALLOWLIST})
        matrix[-1]["certified"] = False
    measured_in = payload.get("measured") if isinstance(payload.get("measured"), Mapping) else {}
    measured = {key: measured_in.get(key) for key in MEASURED_ALLOWLIST} if measured_in else {}
    hash_checks_in: Any = payload.get("hash_checks") if isinstance(payload.get("hash_checks"), Mapping) else {}
    files = []
    for item in hash_checks_in.get("files") or []:
        if isinstance(item, Mapping):
            files.append({key: item.get(key) for key in HASH_FILE_ALLOWLIST})
    diagnostic = {
        "schema_id": SCHEMA_ID,
        "status": payload.get("status") or STATUS_FAIL_CLOSED,
        "qualification": QUALIFICATION_NOT_CERTIFIED,
        "can_promote": False,
        "candidate_repairs_are_not_certified_data": True,
        "as_of": payload.get("as_of"),
        "reason": payload.get("reason"),
        "measured": measured,
        "hash_checks": {
            "passed": hash_checks_in.get("passed", 0),
            "failed": hash_checks_in.get("failed", 0),
            "missing": hash_checks_in.get("missing", 0),
            "hashed": hash_checks_in.get("hashed", 0),
            "verified": hash_checks_in.get("verified", hash_checks_in.get("passed", 0)),
            "files": files,
        },
        "hash_mismatches": list(payload.get("hash_mismatches") or []),
        "acceptance_matrix": matrix,
        "blockers": list(payload.get("blockers") or []),
        "limitations": list(payload.get("limitations") or []),
    }
    return _redact_value({key: diagnostic[key] for key in DIAGNOSTIC_ALLOWLIST})


def _fail_closed_payload(*, audience: str, as_of: str | None, reason: str) -> dict[str, Any]:
    matrix = [
        {
            "dimension": dimension,
            "status": STATUS_FAIL_CLOSED,
            "certified": False,
            "frozen_count": None,
            "candidate_count": None,
            "frozen_label": "unmeasured",
            "candidate_label": "unmeasured",
            "blocker": reason,
            "notes": ["Missing or unauthorized evidence is fail-closed, not a zero count."],
        }
        for dimension in DIMENSIONS
    ]
    payload = {
        "schema_id": SCHEMA_ID,
        "engine": ENGINE_ID,
        "audience": audience,
        "as_of": as_of,
        "status": STATUS_FAIL_CLOSED,
        "qualification": QUALIFICATION_NOT_CERTIFIED,
        "can_promote": False,
        "candidate_repairs_are_not_certified_data": True,
        "reason": reason,
        "measured": {},
        "hash_checks": {
            "passed": 0,
            "failed": 0,
            "missing": 0,
            "hashed": 0,
            "verified": 0,
            "files": [],
        },
        "hash_mismatches": [],
        "acceptance_matrix": matrix,
        "blockers": [reason],
        "receipts": [],
        "limitations": [
            "No certified dataset is available from this diagnostic.",
            "Candidate repairs remain quarantined and unqualified.",
        ],
        "integration": research_data_repair_readiness_contract()["integration"],
    }
    return _redact_value(payload)


def _validate_scope(evidence_scope: Mapping[str, Any], *, fixture_mode: bool) -> str | None:
    unknown = [key for key in evidence_scope if key not in ALLOWED_SCOPE_KEYS]
    if unknown:
        return "unknown_scope_key"
    if set(evidence_scope) != set(ALLOWED_SCOPE_KEYS):
        return "incomplete_scope"
    canonical = canonical_evidence_roots()
    for key in ALLOWED_SCOPE_KEYS:
        value = evidence_scope.get(key)
        if value in (None, ""):
            return "incomplete_scope"
        text = str(value)
        if _is_env_alias_text(text):
            return "forbidden_env_path"
        path = Path(text)
        if ".." in path.parts:
            return "path_escape"
        plain = _plain_existing_dir(path)
        if plain is None:
            return "scope_path_missing_or_redirected"
        if not fixture_mode:
            expected = _plain_existing_dir(canonical[key])
            if expected is None:
                return "canonical_root_unavailable"
            if plain != expected:
                return "scope_not_canonical"
    return None


def _measure_scope(evidence_scope: Mapping[str, Any], *, fixture_mode: bool) -> dict[str, Any]:
    measured: dict[str, Any] = {
        "receipts": [],
        "hash_checks": {
            "passed": 0,
            "failed": 0,
            "missing": 0,
            "hashed": 0,
            "verified": 0,
            "files": [],
        },
        "invalid": [],
        "missing": [],
        "verified_ids": set(),
    }
    roots = {key: _plain_existing_dir(Path(str(evidence_scope.get(key)))) for key in ALLOWED_SCOPE_KEYS}

    membership = _read_bundle(roots["membership_dir"], MEMBERSHIP_FILES, "membership")
    quarantine = _read_bundle(roots["quarantine_dir"], QUARANTINE_FILES, "quarantine")
    chains = _read_bundle(roots["symbol_chain_dir"], CHAIN_FILES, "symbol_chain")
    acceptance = _read_bundle(roots["acceptance_dir"], ACCEPTANCE_FILES, "acceptance")
    spy = _read_bundle(roots["spy_benchmark_dir"], SPY_FILES, "spy_benchmark")
    price = _read_bundle(roots["price_repair_dir"], PRICE_FILES, "price_repair")
    compact = _read_bundle(roots["compact_dir"], COMPACT_FILES, "compact")
    bundles = (membership, quarantine, chains, acceptance, spy, price, compact)

    for bundle in bundles:
        measured["receipts"].extend(bundle["receipts"])
        measured["hash_checks"]["hashed"] += bundle["hash_checks"]["hashed"]
        measured["hash_checks"]["failed"] += bundle["hash_checks"]["failed"]
        measured["hash_checks"]["missing"] += bundle["hash_checks"]["missing"]
        measured["hash_checks"]["files"].extend(bundle["hash_checks"]["files"])
        measured["invalid"].extend(bundle["invalid"])
        measured["missing"].extend(bundle["missing"])

    mismatches = _verify_receipts(bundles, fixture_mode=fixture_mode)
    measured["hash_mismatches"] = mismatches
    if mismatches:
        measured["invalid"].extend(mismatches)
        measured["hash_checks"]["failed"] += len(mismatches)

    verified_ids = set()
    for bundle in bundles:
        for receipt in bundle["receipts"]:
            file_id = f"{receipt['bundle']}.{receipt['name']}"
            if receipt.get("status") == STATUS_VERIFIED:
                verified_ids.add(file_id)
                measured["hash_checks"]["verified"] += 1
                measured["hash_checks"]["passed"] += 1
            elif receipt.get("status") == STATUS_HASHED:
                receipt["status"] = STATUS_INVALID
                measured["invalid"].append(file_id)
                measured["hash_checks"]["failed"] += 1
        for item in bundle["hash_checks"]["files"]:
            file_id = f"{item['bundle']}.{item['name']}"
            if file_id in verified_ids:
                item["status"] = STATUS_VERIFIED
            elif item.get("status") == STATUS_HASHED:
                item["status"] = STATUS_INVALID
    measured["verified_ids"] = verified_ids
    measured["hash_checks"]["files"] = [item for bundle in bundles for item in bundle["hash_checks"]["files"]]

    _drop_unverified_files(bundles, verified_ids)
    measured["membership"] = _measure_membership(membership)
    measured["quarantine"] = _measure_quarantine(quarantine, compact, roots["compact_dir"], verified_ids)
    measured["chains"] = _measure_chains(chains)
    measured["acceptance"] = _measure_acceptance(acceptance)
    measured["spy"] = _measure_spy(spy)
    measured["price"] = _measure_price(price)
    measured["compact"] = _measure_compact(compact, roots["compact_dir"], measured["quarantine"])
    measured["dimension_verified"] = {
        dimension: all(file_id in verified_ids for file_id in required)
        for dimension, required in DIMENSION_FILES.items()
    }
    return measured


def _plain_existing_dir(path: Path) -> Path | None:
    if _is_env_alias_path(path) or _path_has_redirect(path):
        return None
    try:
        resolved = path.resolve()
    except OSError:
        return None
    if _is_env_alias_path(resolved) or _path_has_redirect(resolved):
        return None
    try:
        st = os.lstat(resolved)
    except OSError:
        return None
    if not stat.S_ISDIR(st.st_mode):
        return None
    return resolved


def _path_has_redirect(path: Path) -> bool:
    current = Path(path.anchor) if path.anchor else Path()
    parts = path.parts[1:] if path.anchor else path.parts
    try:
        if path.anchor:
            if _is_reparse_or_symlink(Path(path.anchor)):
                return True
        else:
            current = Path()
        for part in parts:
            current = current / part if str(current) else Path(part)
            if current.exists() or current.is_symlink():
                if _is_reparse_or_symlink(current):
                    return True
    except OSError:
        return True
    return False


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return True
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = int(getattr(st, "st_file_attributes", 0) or 0)
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def _is_env_alias_text(text: str) -> bool:
    lowered = text.replace("\\", "/").lower()
    parts = [part for part in lowered.split("/") if part]
    return any(_is_env_alias_name(part) for part in parts)


def _is_env_alias_path(path: Path) -> bool:
    return any(_is_env_alias_name(part) for part in path.parts)


def _is_env_alias_name(name: str) -> bool:
    lowered = str(name or "").strip().lower()
    return lowered == ".env" or lowered.startswith(".env.") or lowered.endswith(".env")


def _read_bundle(root: Path | None, files: Mapping[str, str], bundle_id: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "bundle_id": bundle_id,
        "root_present": root is not None,
        "files": {},
        "receipts": [],
        "invalid": [],
        "missing": [],
        "hash_checks": {"hashed": 0, "failed": 0, "missing": 0, "files": []},
    }
    if root is None:
        for name in files:
            result["missing"].append(f"{bundle_id}.{name}")
            result["hash_checks"]["missing"] += 1
            result["hash_checks"]["files"].append(
                {"bundle": bundle_id, "name": name, "status": STATUS_MISSING, "sha256": None}
            )
        return result
    for name, relpath in files.items():
        file_id = f"{bundle_id}.{name}"
        path = _safe_join(root, relpath)
        receipt: dict[str, Any] = {
            "bundle": bundle_id,
            "name": name,
            "relpath": relpath.replace("\\", "/"),
            "status": STATUS_MISSING,
            "sha256": None,
            "bytes": None,
        }
        if path is None:
            result["invalid"].append(file_id)
            result["hash_checks"]["failed"] += 1
            receipt["status"] = STATUS_INVALID
            result["hash_checks"]["files"].append(
                {"bundle": bundle_id, "name": name, "status": STATUS_INVALID, "sha256": None}
            )
            result["receipts"].append(receipt)
            continue
        raw, digest, size, error = _read_regular_file(path)
        if error == "missing":
            result["missing"].append(file_id)
            result["hash_checks"]["missing"] += 1
            result["hash_checks"]["files"].append(
                {"bundle": bundle_id, "name": name, "status": STATUS_MISSING, "sha256": None}
            )
            result["receipts"].append(receipt)
            continue
        if error:
            receipt["status"] = STATUS_INVALID
            result["invalid"].append(file_id)
            result["hash_checks"]["failed"] += 1
            result["hash_checks"]["files"].append(
                {"bundle": bundle_id, "name": name, "status": STATUS_INVALID, "sha256": None}
            )
            result["receipts"].append(receipt)
            continue
        parsed, parse_error = _parse_receipt_bytes(raw or b"", relpath, file_id)
        receipt["sha256"] = digest
        receipt["bytes"] = size
        if parse_error:
            receipt["status"] = STATUS_INVALID
            result["invalid"].append(file_id)
            result["hash_checks"]["failed"] += 1
            result["files"][name] = None
        else:
            receipt["status"] = STATUS_HASHED
            result["hash_checks"]["hashed"] += 1
            result["files"][name] = parsed
        result["hash_checks"]["files"].append(
            {"bundle": bundle_id, "name": name, "status": receipt["status"], "sha256": digest}
        )
        result["receipts"].append(receipt)
    return result


def _safe_join(root: Path, relpath: str) -> Path | None:
    relative = Path(relpath)
    if relative.is_absolute() or ".." in relative.parts:
        return None
    if _is_env_alias_path(relative):
        return None
    candidate = root / relative
    if _path_has_redirect(candidate):
        return None
    try:
        resolved = candidate.resolve()
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        return None
    if _is_env_alias_path(resolved) or _path_has_redirect(resolved):
        return None
    return resolved


def _read_regular_file(path: Path) -> tuple[bytes | None, str | None, int | None, str | None]:
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None, None, None, "missing"
    except OSError as exc:
        LOG.warning("Unreadable receipt %s: %s", path.name, exc)
        return None, None, None, "unreadable"
    if _is_reparse_or_symlink(path) or not stat.S_ISREG(st.st_mode):
        return None, None, None, "not_regular"
    suffix = path.suffix.lower()
    cap = MAX_JSON_BYTES if suffix == ".json" else MAX_CSV_BYTES
    if suffix == ".txt":
        cap = MAX_TEXT_BYTES
    if st.st_size > cap:
        LOG.warning("Receipt exceeds size cap: %s", path.name)
        return None, None, st.st_size, "too_large"
    try:
        with open(path, "rb") as handle:
            data = handle.read(cap + 1)
    except OSError as exc:
        LOG.warning("Unreadable receipt %s: %s", path.name, exc)
        return None, None, st.st_size, "unreadable"
    if len(data) > cap:
        return None, None, len(data), "too_large"
    return data, hashlib.sha256(data).hexdigest(), len(data), None


def _parse_receipt_bytes(raw: bytes, relpath: str, file_id: str) -> tuple[Any, str | None]:
    suffix = Path(relpath).suffix.lower()
    try:
        text = raw.decode("utf-8")
        if suffix == ".json":
            payload = json.loads(text)
            schema_error = _json_schema_error(file_id, payload)
            if schema_error:
                return None, schema_error
            return payload, None
        if suffix == ".csv":
            reader = csv.DictReader(io.StringIO(text))
            headers = tuple(reader.fieldnames or ())
            required = CSV_REQUIRED_HEADERS.get(file_id, ())
            if not headers or any(name not in headers for name in required):
                return None, "malformed_header"
            rows: list[dict[str, str]] = []
            for row in reader:
                if None in row:
                    return None, "malformed_row"
                rows.append({str(k): "" if v is None else str(v) for k, v in row.items() if k is not None})
                if len(rows) > MAX_CSV_ROWS:
                    return None, "too_many_rows"
            return rows, None
        if suffix == ".txt":
            return text, None
    except (UnicodeError, json.JSONDecodeError, csv.Error) as exc:
        LOG.warning("Invalid receipt %s: %s", Path(relpath).name, exc)
        return None, "invalid"
    return None, "unsupported"


def _json_schema_error(file_id: str, payload: Any) -> str | None:
    required = JSON_REQUIRED_FIELDS.get(file_id)
    if file_id == "symbol_chain.chain_results":
        if not isinstance(payload, list) or not payload:
            return "malformed_schema"
        for item in payload:
            if not isinstance(item, Mapping):
                return "malformed_schema"
            if _sha_or_none(item.get("output_sha256")) is None or not item.get("output_file"):
                return "missing_sha_claim"
        return None
    if required is None:
        return None if isinstance(payload, (Mapping, list)) else "malformed_schema"
    if not isinstance(payload, Mapping):
        return "malformed_schema"
    for field in required:
        if field not in payload:
            return "malformed_schema"
    if file_id == "membership.followup_summary":
        if _sha_or_none(payload.get("v1_sha256")) is None or _sha_or_none(payload.get("v2_sha256")) is None:
            return "missing_sha_claim"
        if not isinstance(payload.get("candidate"), Mapping):
            return "malformed_schema"
    if file_id == "quarantine.data_gate":
        source = payload.get("source_sha256")
        if not isinstance(source, Mapping):
            return "malformed_schema"
        for key in ("membership", "cik", "sector", "price_jump_flags"):
            if _sha_or_none(source.get(key)) is None:
                return "missing_sha_claim"
        if not isinstance(payload.get("members_without_bars"), list):
            return "malformed_schema"
    if file_id == "spy_benchmark.manifest":
        artifacts = payload.get("artifact_sha256")
        if not isinstance(artifacts, Mapping):
            return "malformed_schema"
        for name in (
            "spy_issuer_distributions.csv",
            "spy_total_return_candidate.csv",
            "spy_lean_overlap_reconciliation.csv",
        ):
            if _sha_or_none(artifacts.get(name)) is None:
                return "missing_sha_claim"
    if file_id == "price_repair.receipts":
        candidates = payload.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            return "malformed_schema"
        for item in candidates:
            if not isinstance(item, Mapping) or _sha_or_none(item.get("sha256")) is None:
                return "missing_sha_claim"
    if file_id == "acceptance.asrt_report":
        receipts = payload.get("file_receipts")
        if not isinstance(receipts, Mapping):
            return "malformed_schema"
        gate = receipts.get("gate")
        if not isinstance(gate, Mapping) or _sha_or_none(gate.get("sha256")) is None:
            return "missing_sha_claim"
        if not isinstance(payload.get("blockers"), list):
            return "malformed_schema"
    return None


def _verify_receipts(bundles: Sequence[Mapping[str, Any]], *, fixture_mode: bool) -> list[str]:
    mismatches: list[str] = []
    receipts = [receipt for bundle in bundles for receipt in bundle.get("receipts") or []]
    by_id = {f"{item['bundle']}.{item['name']}": item for item in receipts}
    files = {}
    for bundle in bundles:
        bundle_id = str(bundle.get("bundle_id"))
        for name, parsed in (bundle.get("files") or {}).items():
            files[f"{bundle_id}.{name}"] = parsed

    for file_id, receipt in by_id.items():
        actual = _sha_or_none(receipt.get("sha256"))
        if receipt.get("status") != STATUS_HASHED or actual is None:
            continue
        if not fixture_mode:
            pinned = REVIEWED_DIGESTS.get(file_id)
            if pinned is None or pinned != actual:
                mismatches.append(file_id)
                receipt["status"] = STATUS_INVALID
                continue
        receipt["status"] = STATUS_VERIFIED

    claim_pairs = _required_claim_pairs(files, by_id)
    for file_id, claimed in claim_pairs:
        actual = _sha_or_none((by_id.get(file_id) or {}).get("sha256"))
        if claimed is None or actual is None or claimed != actual:
            mismatches.append(file_id)
            if file_id in by_id:
                by_id[file_id]["status"] = STATUS_INVALID
    # Unique preserve order
    seen: set[str] = set()
    ordered: list[str] = []
    for item in mismatches:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def _required_claim_pairs(
    files: Mapping[str, Any],
    receipts: Mapping[str, Mapping[str, Any]],
) -> list[tuple[str, str | None]]:
    pairs: list[tuple[str, str | None]] = []
    followup = files.get("membership.followup_summary")
    if isinstance(followup, Mapping):
        pairs.append(("membership.candidate_v2", _sha_or_none(followup.get("v2_sha256"))))
        pairs.append(("membership.candidate_v1", _sha_or_none(followup.get("v1_sha256"))))
    else:
        pairs.append(("membership.candidate_v2", None))
        pairs.append(("membership.candidate_v1", None))
    spy_manifest = files.get("spy_benchmark.manifest")
    spy_map = {
        "spy_issuer_distributions.csv": "spy_benchmark.distributions",
        "spy_total_return_candidate.csv": "spy_benchmark.candidate",
        "spy_lean_overlap_reconciliation.csv": "spy_benchmark.lean_overlap",
    }
    artifacts = spy_manifest.get("artifact_sha256") if isinstance(spy_manifest, Mapping) else None
    for filename, file_id in spy_map.items():
        claimed = _sha_or_none(artifacts.get(filename)) if isinstance(artifacts, Mapping) else None
        pairs.append((file_id, claimed))
    receipts_json = files.get("price_repair.receipts")
    price_map = {
        "ASRT_DEPO_candidate.csv": "price_repair.asrt_depo",
        "CAA_SPF_candidate.csv": "price_repair.caa_spf",
        "AOI_PYX_candidate.csv": "price_repair.aoi_pyx",
    }
    claimed_price = {}
    if isinstance(receipts_json, Mapping) and isinstance(receipts_json.get("candidates"), list):
        for item in receipts_json["candidates"]:
            if isinstance(item, Mapping):
                claimed_price[str(item.get("file") or "")] = _sha_or_none(item.get("sha256"))
    for filename, file_id in price_map.items():
        pairs.append((file_id, claimed_price.get(filename)))
    chain_results = files.get("symbol_chain.chain_results")
    chain_map = {
        "PVAC_ROCC_raw_candidate_90d_each_side.csv": "symbol_chain.pvac_rocc",
        "COH_TPR_raw_candidate_90d_each_side.csv": "symbol_chain.coh_tpr",
        "ATU_EPAC_raw_candidate_90d_each_side.csv": "symbol_chain.atu_epac",
        "MYL_VTRS_raw_candidate_90d_each_side.csv": "symbol_chain.myl_vtrs",
    }
    claimed_chain = {}
    if isinstance(chain_results, list):
        for item in chain_results:
            if isinstance(item, Mapping):
                claimed_chain[str(item.get("output_file") or "")] = _sha_or_none(item.get("output_sha256"))
    for filename, file_id in chain_map.items():
        pairs.append((file_id, claimed_chain.get(filename)))
    report = files.get("acceptance.asrt_report")
    gate_claimed = None
    if isinstance(report, Mapping) and isinstance(report.get("file_receipts"), Mapping):
        gate_ref = report["file_receipts"].get("gate")
        if isinstance(gate_ref, Mapping):
            gate_claimed = _sha_or_none(gate_ref.get("sha256"))
    pairs.append(("quarantine.data_gate", gate_claimed))
    gate = files.get("quarantine.data_gate")
    source = gate.get("source_sha256") if isinstance(gate, Mapping) else None
    source_map = {
        "membership": "compact.membership",
        "cik": "compact.cik_map",
        "sector": "compact.sector_map",
        "price_jump_flags": "compact.flag_file",
    }
    for key, file_id in source_map.items():
        claimed = _sha_or_none(source.get(key)) if isinstance(source, Mapping) else None
        pairs.append((file_id, claimed))
    _ = receipts
    return pairs


def _drop_unverified_files(bundles: Sequence[dict[str, Any]], verified_ids: set[str]) -> None:
    for bundle in bundles:
        bundle_id = str(bundle.get("bundle_id"))
        kept = {}
        for name, parsed in (bundle.get("files") or {}).items():
            if f"{bundle_id}.{name}" in verified_ids:
                kept[name] = parsed
        bundle["files"] = kept


def _measure_membership(bundle: Mapping[str, Any]) -> dict[str, Any]:
    files = bundle.get("files") or {}
    v2_rows = files.get("candidate_v2")
    v1_rows = files.get("candidate_v1")
    followup: Any = files.get("followup_summary") if isinstance(files.get("followup_summary"), Mapping) else None
    summary = files.get("summary") if isinstance(files.get("summary"), Mapping) else None
    overlap_rows = files.get("remaining_overlap")
    measured: dict[str, Any] = {
        "v2_rows": _count_rows(v2_rows),
        "v2_blank_start": _count_blank_start(v2_rows),
        "v2_blank_both": _count_blank_both(v2_rows),
        "v2_inverted": _count_inverted(v2_rows),
        "v1_rows": _count_rows(v1_rows),
        "v1_blank_start": _count_blank_start(v1_rows),
        "remaining_overlap_rows": _count_rows(overlap_rows),
        "followup_qualification_study": None,
        "claimed_v2_sha256": None,
        "claimed_v1_sha256": None,
        "unresolved_cik_from_summary": None,
        "duplicate_2015_01_02": _active_duplicates(v2_rows, "2015-01-02"),
    }
    if isinstance(followup, Mapping):
        measured["followup_qualification_study"] = followup.get("qualification_study")
        measured["claimed_v2_sha256"] = _sha_or_none(followup.get("v2_sha256"))
        measured["claimed_v1_sha256"] = _sha_or_none(followup.get("v1_sha256"))
    if isinstance(summary, Mapping):
        measured["unresolved_cik_from_summary"] = _int_or_none(summary.get("unresolved_cik_codes"))
    return measured


def _measure_quarantine(
    bundle: Mapping[str, Any],
    compact: Mapping[str, Any],
    compact_dir: Path | None,
    verified_ids: set[str],
) -> dict[str, Any]:
    files = bundle.get("files") or {}
    gate = files.get("data_gate") if isinstance(files.get("data_gate"), Mapping) else None
    summary = files.get("quarantine_summary") if isinstance(files.get("quarantine_summary"), Mapping) else None
    manifest = files.get("quarantine_manifest")
    triage_json = files.get("triage_json") if isinstance(files.get("triage_json"), Mapping) else None
    triage_csv = files.get("triage_csv")
    reuse = files.get("reuse_receipts") if isinstance(files.get("reuse_receipts"), Mapping) else None
    more = files.get("more_reuse_receipts") if isinstance(files.get("more_reuse_receipts"), Mapping) else None
    inventory = files.get("reuse_inventory") if isinstance(files.get("reuse_inventory"), Mapping) else None
    missing_bars = None
    missing_bar_tickers: list[str] = []
    if isinstance(gate, Mapping):
        raw_missing = gate.get("members_without_bars")
        if isinstance(raw_missing, list):
            missing_bar_tickers = [str(item) for item in raw_missing]
            missing_bars = len(missing_bar_tickers)
    independent_missing = None
    if compact_dir is not None and missing_bar_tickers and "quarantine.data_gate" in verified_ids:
        independent_missing = _count_absent_bars(compact_dir, missing_bar_tickers)
    return {
        "gate_status": None if gate is None else gate.get("status"),
        "gate_can_promote": None if gate is None else gate.get("can_promote"),
        "gate_blank_start": None if gate is None else _int_or_none(gate.get("blank_start")),
        "gate_blank_both": None if gate is None else _int_or_none(gate.get("blank_start_and_end")),
        "gate_unresolved_identity": None if gate is None else _int_or_none(gate.get("unresolved_identity_count")),
        "gate_missing_bars": missing_bars,
        "gate_flagged": None if gate is None else _list_len(gate.get("preflagged_histories")),
        "gate_tickers": None if gate is None else _int_or_none(gate.get("tickers")),
        "gate_membership_rows": None if gate is None else _int_or_none(gate.get("membership_rows")),
        "independent_missing_bars": independent_missing,
        "quarantine_manifest_rows": _count_rows(manifest),
        "quarantine_unique_tickers": _unique_field(manifest, "ticker"),
        "summary_flagged": None if summary is None else _int_or_none(summary.get("flagged_tickers")),
        "summary_extreme_sessions": None
        if summary is None
        else _int_or_none(summary.get("extreme_sessions_in_flagged_histories")),
        "triage_events": _count_rows(triage_csv),
        "triage_tickers": _unique_field(triage_csv, "ticker"),
        "triage_classifications": _classification_counts(triage_csv),
        "triage_json_events": None if triage_json is None else _int_or_none(triage_json.get("events")),
        "confirmed_reuse_cases": None if reuse is None else _int_or_none(reuse.get("confirmed_identity_reuse_cases")),
        "confirmed_reuse_status": None if reuse is None else reuse.get("status"),
        "more_reuse_tickers": _report_tickers(more),
        "more_reuse_status": None if more is None else more.get("status"),
        "reuse_inventory_tickers": None if inventory is None else _int_or_none(inventory.get("unique_tickers")),
        "compact_flag_count": _flag_count((compact.get("files") or {}).get("flag_file")),
    }


def _measure_chains(bundle: Mapping[str, Any]) -> dict[str, Any]:
    files = bundle.get("files") or {}
    results = files.get("chain_results")
    windows: dict[str, Any] = {
        "pvac_rocc": _count_rows(files.get("pvac_rocc")),
        "coh_tpr": _count_rows(files.get("coh_tpr")),
        "atu_epac": _count_rows(files.get("atu_epac")),
        "myl_vtrs": _count_rows(files.get("myl_vtrs")),
    }
    independent_verified = None
    chain_count = None
    if isinstance(results, list):
        chain_count = len(results)
        flags = [item.get("independent_dated_market_bars_verified") for item in results if isinstance(item, Mapping)]
        independent_verified = bool(flags) and all(flag is True for flag in flags)
        if any(flag is None for flag in flags):
            independent_verified = None
    row_total = None
    if all(value is not None for value in windows.values()):
        row_total = sum(int(value) for value in windows.values())
    return {
        "chain_count": chain_count,
        "window_rows": windows,
        "window_row_total": row_total,
        "independent_dated_market_bars_verified": independent_verified,
    }


def _measure_acceptance(bundle: Mapping[str, Any]) -> dict[str, Any]:
    files = bundle.get("files") or {}
    report = files.get("asrt_report") if isinstance(files.get("asrt_report"), Mapping) else None
    manifest = files.get("asrt_manifest") if isinstance(files.get("asrt_manifest"), Mapping) else None
    missing_external = None
    if isinstance(report, Mapping):
        blockers = report.get("blockers")
        if isinstance(blockers, list):
            missing_external = len(blockers)
    return {
        "status": None if report is None else report.get("status"),
        "qualification_status": None if report is None else report.get("qualification_status"),
        "can_promote": None if report is None else report.get("can_promote"),
        "missing_independent_receipts": missing_external,
        "candidate_rows": None if manifest is None else _int_or_none(manifest.get("candidate_rows")),
        "local_receipts_consistent": None if report is None else report.get("local_receipts_consistent"),
        "external_receipts_consistent": None if report is None else report.get("external_receipts_consistent"),
    }


def _measure_spy(bundle: Mapping[str, Any]) -> dict[str, Any]:
    files = bundle.get("files") or {}
    manifest = files.get("manifest") if isinstance(files.get("manifest"), Mapping) else None
    distributions = files.get("distributions")
    candidate = files.get("candidate")
    overlap = files.get("lean_overlap")
    return {
        "manifest_status": None if manifest is None else manifest.get("status"),
        "distribution_rows": _valid_spy_distribution_count(distributions),
        "unique_ex_dates": _unique_field(distributions, "ex_date"),
        "candidate_sessions": _valid_dated_row_count(candidate),
        "candidate_distribution_rows": _nonzero_numeric(candidate, "cash_distribution_usd"),
        "lean_overlap_sessions": _valid_dated_row_count(overlap),
        "lean_overlap_distribution_events": _nonzero_numeric(overlap, "cash_distribution_usd"),
        "strict_tolerance_failures": _strict_spy_failures(overlap),
        "post_overlap_independent_prices": False if manifest is not None else None,
    }


def _measure_price(bundle: Mapping[str, Any]) -> dict[str, Any]:
    files = bundle.get("files") or {}
    receipts = files.get("receipts") if isinstance(files.get("receipts"), Mapping) else None
    anchors = files.get("anchors")
    windows: dict[str, Any] = {
        "asrt_depo": _count_rows(files.get("asrt_depo")),
        "caa_spf": _count_rows(files.get("caa_spf")),
        "aoi_pyx": _count_rows(files.get("aoi_pyx")),
    }
    row_total = None
    if all(value is not None for value in windows.values()):
        row_total = sum(int(value) for value in windows.values())
    primary = None
    secondary = None
    matches = None
    if isinstance(anchors, list):
        primary = sum(1 for row in anchors if row.get("source_class") == "issuer_primary")
        secondary = sum(
            1 for row in anchors if row.get("source_class") == "secondary_published_price_upstream_unverified"
        )
        matches = sum(1 for row in anchors if str(row.get("matches_at_cent")).lower() == "true")
    return {
        "window_rows": windows,
        "window_row_total": row_total,
        "anchor_rows": _count_rows(anchors),
        "issuer_primary_anchors": primary,
        "secondary_unverified_anchors": secondary,
        "anchor_cent_matches": matches,
        "all_primary_anchor_match": None if receipts is None else receipts.get("all_primary_anchor_match"),
    }


def _measure_compact(
    bundle: Mapping[str, Any],
    compact_dir: Path | None,
    quarantine: Mapping[str, Any],
) -> dict[str, Any]:
    files = bundle.get("files") or {}
    membership = files.get("membership")
    cik_rows = files.get("cik_map")
    sector_rows = files.get("sector_map")
    cik_unresolved = None
    cik_unmatched = None
    cik_ambiguous = None
    cik_codes = None
    membership_tickers = None
    missing_cik_codes = None
    if isinstance(cik_rows, list):
        cik_codes = len({row.get("code") for row in cik_rows if row.get("code")})
        cik_unmatched = sum(1 for row in cik_rows if row.get("how") == "unmatched")
        cik_ambiguous = sum(1 for row in cik_rows if row.get("how") == "ambiguous")
        cik_unresolved = cik_unmatched + cik_ambiguous
    if isinstance(membership, list):
        membership_tickers = len({row.get("ticker") for row in membership if row.get("ticker")})
        if isinstance(cik_rows, list):
            cik_set = {row.get("code") for row in cik_rows}
            missing_cik_codes = sorted(
                ticker for ticker in {row.get("ticker") for row in membership} if ticker and ticker not in cik_set
            )
    return {
        "compact_present": compact_dir is not None,
        "membership_rows": _count_rows(membership),
        "membership_blank_start": _count_blank_start(membership),
        "membership_blank_both": _count_blank_both(membership),
        "membership_tickers": membership_tickers,
        "cik_rows": _count_rows(cik_rows),
        "cik_codes": cik_codes,
        "cik_unmatched": cik_unmatched,
        "cik_ambiguous": cik_ambiguous,
        "cik_unresolved": cik_unresolved,
        "membership_tickers_missing_cik_row": None if missing_cik_codes is None else len(missing_cik_codes),
        "sector_rows": _count_rows(sector_rows),
        "flag_count": _flag_count(files.get("flag_file")),
        "gate_missing_bars_rechecked": quarantine.get("independent_missing_bars"),
    }


def _payload_from_measured(measured: Mapping[str, Any], *, as_of: str | None) -> dict[str, Any]:
    compact = measured.get("compact") or {}
    membership = measured.get("membership") or {}
    quarantine = measured.get("quarantine") or {}
    chains = measured.get("chains") or {}
    acceptance = measured.get("acceptance") or {}
    spy = measured.get("spy") or {}
    price = measured.get("price") or {}
    invalid = list(measured.get("invalid") or [])
    missing = list(measured.get("missing") or [])
    dimension_verified = measured.get("dimension_verified") or {}

    frozen_blank = compact.get("membership_blank_start")
    candidate_blank = membership.get("v2_blank_start")
    frozen_cik = compact.get("cik_unresolved")
    frozen_flags = compact.get("flag_count")
    missing_bars = quarantine.get("independent_missing_bars")
    if missing_bars is None:
        missing_bars = quarantine.get("gate_missing_bars")

    matrix = [
        _matrix_row(
            DIM_IDENTITY,
            frozen_count=frozen_cik,
            candidate_count=quarantine.get("confirmed_reuse_cases"),
            frozen_label="unresolved_cik_mappings",
            candidate_label="confirmed_reuse_cases_review_only",
            blocker="permanent_security_id_and_dated_cik_unresolved",
            notes=[
                "Unresolved CIK mappings remain on the frozen compact map.",
                "Confirmed reuse receipts are review-only and do not certify identity.",
            ],
            invalid=invalid,
            missing=missing,
            verified=bool(dimension_verified.get(DIM_IDENTITY)),
        ),
        _matrix_row(
            DIM_PIT,
            frozen_count=frozen_blank,
            candidate_count=candidate_blank,
            frozen_label="frozen_blank_start_rows",
            candidate_label="candidate_v2_blank_start_rows",
            blocker="blank_starts_and_non_pit_classification",
            notes=[
                "Candidate V2 blank-start repairs are not a certified PIT universe.",
                "Blank starts stay unknown; they are not inferred from first bars.",
                "Exclusive end: a spell is inverted when start >= end.",
            ],
            invalid=invalid,
            missing=missing,
            verified=bool(dimension_verified.get(DIM_PIT)),
        ),
        _matrix_row(
            DIM_DELISTINGS,
            frozen_count=missing_bars,
            candidate_count=_list_len(quarantine.get("more_reuse_tickers")),
            frozen_label="members_without_bars",
            candidate_label="terminal_identity_receipts_review_only",
            blocker="missing_bars_and_unverified_terminal_proceeds",
            notes=[
                "Missing bars stay missing; proceeds are not imputed as zero.",
                "SEC terminal notes are not independent daily-price certification.",
            ],
            invalid=invalid,
            missing=missing,
            verified=bool(dimension_verified.get(DIM_DELISTINGS)),
        ),
        _matrix_row(
            DIM_ACTIONS,
            frozen_count=frozen_flags,
            candidate_count=price.get("window_row_total"),
            frozen_label="flagged_histories",
            candidate_label="bounded_price_repair_candidate_rows",
            blocker="flagged_histories_unreconciled",
            notes=[
                "Flagged histories remain quarantined.",
                "Bounded candidate windows are same-provider and not certified.",
            ],
            invalid=invalid,
            missing=missing,
            verified=bool(dimension_verified.get(DIM_ACTIONS)),
        ),
        _matrix_row(
            DIM_BENCHMARK,
            frozen_count=spy.get("distribution_rows"),
            candidate_count=spy.get("candidate_sessions"),
            frozen_label="issuer_distribution_rows",
            candidate_label="spy_candidate_sessions",
            blocker="benchmark_not_independently_certified",
            notes=[
                "Issuer distributions can be counted without certifying total return.",
                "Post-overlap independent daily prices remain missing.",
            ],
            invalid=invalid,
            missing=missing,
            verified=bool(dimension_verified.get(DIM_BENCHMARK)),
        ),
        _matrix_row(
            DIM_PRICES,
            frozen_count=acceptance.get("missing_independent_receipts"),
            candidate_count=price.get("issuer_primary_anchors"),
            frozen_label="missing_independent_receipts",
            candidate_label="issuer_primary_numeric_anchors",
            blocker="independent_full_history_prices_missing",
            notes=[
                "Issuer anchors are not an independent full daily-price source.",
                "Same-vendor alternate symbols are not independent price evidence.",
            ],
            invalid=invalid,
            missing=missing,
            verified=bool(dimension_verified.get(DIM_PRICES)),
        ),
    ]
    blockers = [
        "qualification_not_certified",
        "candidate_repairs_are_not_certified_data",
        "independent_price_source_missing",
        "permanent_identity_unresolved",
        "pit_membership_incomplete",
        "delisting_and_terminal_unverified",
        "corporate_action_flags_unresolved",
        "benchmark_candidate_uncertified",
    ]
    if invalid:
        blockers.append("invalid_or_hash_mismatched_receipts")
    if missing:
        blockers.append("missing_receipts")
    status = STATUS_NOT_QUALIFIED
    if invalid or missing:
        status = STATUS_BLOCKED
    measured_out = {
        "frozen_membership_rows": compact.get("membership_rows"),
        "frozen_blank_start": frozen_blank,
        "frozen_blank_start_and_end": compact.get("membership_blank_both"),
        "candidate_v2_rows": membership.get("v2_rows"),
        "candidate_v2_blank_start": candidate_blank,
        "candidate_v2_inverted": membership.get("v2_inverted"),
        "unresolved_cik": frozen_cik,
        "cik_unmatched": compact.get("cik_unmatched"),
        "cik_ambiguous": compact.get("cik_ambiguous"),
        "membership_tickers_missing_cik_row": compact.get("membership_tickers_missing_cik_row"),
        "missing_bars": missing_bars,
        "flagged_histories": frozen_flags,
        "flagged_events": quarantine.get("triage_events"),
        "triage_classifications": quarantine.get("triage_classifications"),
        "sector_rows": compact.get("sector_rows"),
        "spy_distributions": spy.get("distribution_rows"),
        "spy_candidate_sessions": spy.get("candidate_sessions"),
        "spy_strict_tolerance_failures": spy.get("strict_tolerance_failures"),
        "spy_lean_overlap_distribution_events": spy.get("lean_overlap_distribution_events"),
        "price_repair_candidate_rows": price.get("window_row_total"),
        "issuer_primary_anchors": price.get("issuer_primary_anchors"),
        "secondary_unverified_anchors": price.get("secondary_unverified_anchors"),
        "symbol_chain_rows": chains.get("window_row_total"),
        "symbol_chain_independent_bars_verified": chains.get("independent_dated_market_bars_verified"),
        "acceptance_missing_independent_receipts": acceptance.get("missing_independent_receipts"),
        "confirmed_reuse_cases": quarantine.get("confirmed_reuse_cases"),
        "reuse_inventory_tickers": quarantine.get("reuse_inventory_tickers"),
        "remaining_overlap_rows": membership.get("remaining_overlap_rows"),
        "candidate_v2_duplicates_2015_01_02": membership.get("duplicate_2015_01_02"),
    }
    measured_out = _null_unverified_measured(measured_out, dimension_verified)
    return {
        "schema_id": SCHEMA_ID,
        "engine": ENGINE_ID,
        "audience": AUDIENCE_OPERATOR,
        "as_of": as_of,
        "status": status,
        "qualification": QUALIFICATION_NOT_CERTIFIED,
        "can_promote": False,
        "candidate_repairs_are_not_certified_data": True,
        "reason": None,
        "measured": measured_out,
        "hash_checks": measured.get("hash_checks") or {},
        "hash_mismatches": list(measured.get("hash_mismatches") or []),
        "acceptance_matrix": matrix,
        "blockers": blockers,
        "receipts": [
            {
                "bundle": item.get("bundle"),
                "name": item.get("name"),
                "status": item.get("status"),
                "sha256": item.get("sha256"),
            }
            for item in (measured.get("receipts") or [])
        ],
        "limitations": [
            "Candidate repairs remain quarantined and are not certified data.",
            "Hashed bytes are not verified until the reviewed digest and required SHA claim match.",
            "Same-provider histories and issuer anchors do not independently certify daily prices.",
            "This diagnostic does not edit acceptance gates, ledgers, or production caches.",
            "Missing or invalid receipts stay fail-closed and are not reported as zero.",
        ],
        "integration": research_data_repair_readiness_contract()["integration"],
        "frozen_gate_status": quarantine.get("gate_status"),
        "acceptance_status": acceptance.get("status"),
        "spy_manifest_status": spy.get("manifest_status"),
    }


def _null_unverified_measured(measured: dict[str, Any], dimension_verified: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(measured)
    if not dimension_verified.get(DIM_IDENTITY):
        for key in (
            "unresolved_cik",
            "cik_unmatched",
            "cik_ambiguous",
            "membership_tickers_missing_cik_row",
            "confirmed_reuse_cases",
        ):
            out[key] = None
    if not dimension_verified.get(DIM_PIT):
        for key in (
            "frozen_membership_rows",
            "frozen_blank_start",
            "frozen_blank_start_and_end",
            "candidate_v2_rows",
            "candidate_v2_blank_start",
            "candidate_v2_inverted",
            "remaining_overlap_rows",
            "candidate_v2_duplicates_2015_01_02",
        ):
            out[key] = None
    if not dimension_verified.get(DIM_DELISTINGS):
        out["missing_bars"] = None
    if not dimension_verified.get(DIM_ACTIONS):
        for key in ("flagged_histories", "flagged_events", "triage_classifications", "price_repair_candidate_rows"):
            out[key] = None
    if not dimension_verified.get(DIM_BENCHMARK):
        for key in (
            "spy_distributions",
            "spy_candidate_sessions",
            "spy_strict_tolerance_failures",
            "spy_lean_overlap_distribution_events",
        ):
            out[key] = None
    if not dimension_verified.get(DIM_PRICES):
        for key in (
            "issuer_primary_anchors",
            "secondary_unverified_anchors",
            "acceptance_missing_independent_receipts",
        ):
            out[key] = None
    return out


def _payload_from_snapshot(snapshot: Mapping[str, Any], *, as_of: str | None) -> dict[str, Any]:
    measured = snapshot.get("measured")
    if not isinstance(measured, Mapping):
        return _fail_closed_payload(audience=AUDIENCE_OPERATOR, as_of=as_of, reason="invalid_snapshot")
    payload = _payload_from_measured(
        {
            "compact": measured.get("compact") or {},
            "membership": measured.get("membership") or {},
            "quarantine": measured.get("quarantine") or {},
            "chains": measured.get("chains") or {},
            "acceptance": measured.get("acceptance") or {},
            "spy": measured.get("spy") or {},
            "price": measured.get("price") or {},
            "invalid": list(snapshot.get("invalid") or ["snapshot_unverified"]),
            "missing": list(snapshot.get("missing") or []),
            "hash_checks": snapshot.get("hash_checks")
            or {"passed": 0, "failed": 0, "missing": 0, "hashed": 0, "verified": 0, "files": []},
            "hash_mismatches": list(snapshot.get("hash_mismatches") or []),
            "receipts": list(snapshot.get("receipts") or []),
            "dimension_verified": snapshot.get("dimension_verified") or {},
        },
        as_of=as_of or snapshot.get("as_of"),
    )
    return payload


def _matrix_row(
    dimension: str,
    *,
    frozen_count: Any,
    candidate_count: Any,
    frozen_label: str,
    candidate_label: str,
    blocker: str,
    notes: Sequence[str],
    invalid: Sequence[str],
    missing: Sequence[str],
    verified: bool,
) -> dict[str, Any]:
    if not verified:
        frozen_count = None
        candidate_count = None
    status = STATUS_CANDIDATE
    if not verified or (frozen_count is None and candidate_count is None):
        status = STATUS_FAIL_CLOSED
    elif invalid:
        status = STATUS_BLOCKED
    elif missing and frozen_count is None:
        status = STATUS_FAIL_CLOSED
    return {
        "dimension": dimension,
        "status": status,
        "certified": False,
        "qualification": QUALIFICATION_NOT_CERTIFIED,
        "frozen_count": frozen_count,
        "candidate_count": candidate_count,
        "frozen_label": frozen_label,
        "candidate_label": candidate_label,
        "blocker": blocker,
        "notes": list(notes),
    }


def _finalize_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(payload)
    out["can_promote"] = False
    out["qualification"] = QUALIFICATION_NOT_CERTIFIED
    out["candidate_repairs_are_not_certified_data"] = True
    if out.get("status") not in {STATUS_FAIL_CLOSED, STATUS_BLOCKED, STATUS_NOT_QUALIFIED}:
        out["status"] = STATUS_NOT_QUALIFIED
    return _redact_value(out)


def _count_rows(rows: Any) -> int | None:
    if not isinstance(rows, list):
        return None
    return len(rows)


def _count_blank_start(rows: Any) -> int | None:
    if not isinstance(rows, list):
        return None
    return sum(1 for row in rows if not str(row.get("start_date") or "").strip())


def _count_blank_both(rows: Any) -> int | None:
    if not isinstance(rows, list):
        return None
    return sum(
        1 for row in rows if not str(row.get("start_date") or "").strip() and not str(row.get("end_date") or "").strip()
    )


def _count_inverted(rows: Any) -> int | None:
    if not isinstance(rows, list):
        return None
    inverted = 0
    for row in rows:
        start = str(row.get("start_date") or "").strip()
        end = str(row.get("end_date") or "").strip()
        # Exclusive end: start == end is an empty inverted spell.
        if start and end and start >= end:
            inverted += 1
    return inverted


def _active_duplicates(rows: Any, as_of: str) -> list[str] | None:
    if not isinstance(rows, list):
        return None
    counts: dict[str, int] = {}
    for row in rows:
        start = str(row.get("start_date") or "").strip()
        end = str(row.get("end_date") or "").strip()
        ticker = str(row.get("ticker") or "").strip()
        if not ticker:
            continue
        if start and start > as_of:
            continue
        if end and as_of >= end:
            continue
        counts[ticker] = counts.get(ticker, 0) + 1
    return sorted(ticker for ticker, count in counts.items() if count > 1)


def _classification_counts(rows: Any) -> dict[str, int] | None:
    if not isinstance(rows, list):
        return None
    counts: dict[str, int] = {}
    for row in rows:
        key = str(row.get("classification") or "").strip()
        if not key:
            return None
        counts[key] = counts.get(key, 0) + 1
    return counts


def _unique_field(rows: Any, field: str) -> int | None:
    if not isinstance(rows, list):
        return None
    values = []
    for row in rows:
        text = str(row.get(field) or "").strip()
        if not text:
            return None
        values.append(text)
    return len(set(values))


def _flag_count(text: Any) -> int | None:
    if not isinstance(text, str):
        return None
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
    return len(set(lines))


def _count_absent_bars(compact_dir: Path, tickers: Sequence[str]) -> int | None:
    absent = 0
    for ticker in tickers:
        symbol = str(ticker or "").strip()
        if not symbol or "/" in symbol or "\\" in symbol or ".." in symbol:
            return None
        found = False
        for folder in ("eod", "eod_extra"):
            path = _safe_join(compact_dir, f"{folder}/{symbol}.parquet")
            if path is None:
                continue
            try:
                st = os.lstat(path)
            except FileNotFoundError:
                continue
            except OSError:
                return None
            if _is_reparse_or_symlink(path) or not stat.S_ISREG(st.st_mode):
                return None
            found = True
            break
        if not found:
            absent += 1
    return absent


def _finite_float(raw: Any) -> float | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    return value


def _valid_spy_distribution_count(rows: Any) -> int | None:
    if not isinstance(rows, list):
        return None
    count = 0
    seen: set[str] = set()
    for row in rows:
        ex_date = str(row.get("ex_date") or "").strip()
        ticker = str(row.get("ticker") or "").strip()
        cash = _finite_float(row.get("cash_distribution_usd"))
        if not ex_date or ticker != "SPY" or cash is None or cash <= 0:
            return None
        if ex_date in seen:
            return None
        seen.add(ex_date)
        count += 1
    return count


def _valid_dated_row_count(rows: Any) -> int | None:
    if not isinstance(rows, list):
        return None
    seen: set[str] = set()
    for row in rows:
        date_text = str(row.get("date") or "").strip()
        if not date_text or date_text in seen:
            return None
        seen.add(date_text)
        if "cash_distribution_usd" in row and row.get("cash_distribution_usd") not in (None, ""):
            if _finite_float(row.get("cash_distribution_usd")) is None:
                return None
    return len(rows)


def _nonzero_numeric(rows: Any, field: str) -> int | None:
    if not isinstance(rows, list):
        return None
    count = 0
    for row in rows:
        raw = str(row.get(field) or "").strip()
        if not raw:
            return None
        value = _finite_float(raw)
        if value is None:
            return None
        if value != 0.0:
            count += 1
    return count


def _strict_spy_failures(rows: Any) -> int | None:
    if not isinstance(rows, list):
        return None
    failures = 0
    events = 0
    for row in rows:
        cash = _finite_float(row.get("cash_distribution_usd"))
        lean = _finite_float(row.get("lean_implied_cash_from_factor_usd"))
        if cash is None or lean is None:
            return None
        if cash == 0.0:
            continue
        events += 1
        if abs(cash - lean) > STRICT_SPY_TOLERANCE_USD:
            failures += 1
    return failures if events or rows == [] else 0


def _report_tickers(payload: Any) -> list[str] | None:
    if not isinstance(payload, Mapping):
        return None
    reports = payload.get("reports")
    if not isinstance(reports, list):
        return None
    tickers = []
    for item in reports:
        if isinstance(item, Mapping) and item.get("ticker"):
            tickers.append(str(item.get("ticker")))
    return tickers


def _sha_or_none(value: Any) -> str | None:
    text = str(value or "").strip().lower()
    if SHA256_RE.match(text):
        return text
    return None


def _int_or_none(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number


def _list_len(value: Any) -> int | None:
    if not isinstance(value, list):
        return None
    return len(value)


def _redact_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _redact_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact_value(item) for item in value]
    if isinstance(value, tuple):
        return [_redact_value(item) for item in value]
    if isinstance(value, str):
        return _redact_text(value)
    return value


def _redact_text(text: str) -> str:
    redacted = ABS_PATH_RE.sub("[redacted-path]", text)
    redacted = PERSONAL_RE.sub("[redacted]", redacted)
    return redacted
