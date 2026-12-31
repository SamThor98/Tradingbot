"""Read-only operator diagnostic for the locked sector total-return artifact.

This loader reads one fixed isolated directory. It does not accept caller
paths, does not serve tenant audiences, and does not replace production
caches or the earlier 178-month price-only Industry baseline. The payload
is a failed matched diagnostic. It is not qualification, not promotion,
and not alpha. Spec parameters stay locked. Missing or tampered input
fail-closes. No network, Schwab, orders, or ``.env`` reads.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import logging
import math
import os
import stat
from collections.abc import Mapping
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SCHEMA_ID = "industry_total_return_evidence_v1"
AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_OK = "diagnostic_not_qualified_no_promotion"
STATUS_REJECTED = "rejected"
STATUS_INVALID = "invalid"
STATUS_UNAVAILABLE = "unavailable"

LOCKED_ARTIFACT_DIR = Path(os.environ.get("TRADINGBOT_CIO_INDUSTRY_TR_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "industry_tr"))
LOCKED_ARTIFACT_LABEL = "locked_sector_total_return_20261229"
ENGINE_RELATIVE = Path("core") / "industry_study.py"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400

MANIFEST_NAME = "manifest.json"
PRICE_STUDY_NAME = "study_price_only.json"
CASH_STUDY_NAME = "study_cash_reinvested.json"
EXTRACT_NAME = "verified_issuer_sector_source_extract.csv"

ALLOWLIST_FILES: tuple[str, ...] = (
    MANIFEST_NAME,
    PRICE_STUDY_NAME,
    CASH_STUDY_NAME,
    "sector_daily_candidates.csv",
    "sector_monthly_matched_panel.csv",
    "sector_issuer_distributions_audited.csv",
    EXTRACT_NAME,
)

PINNED_SHA256: dict[str, str] = {
    MANIFEST_NAME: "f309cf12ff54f49847928ad06190fb81871f40f22debfcfb25d5f7a17e482d9b",
    PRICE_STUDY_NAME: "41130f7a33d042380b566819dffbe0b3acca658d2b0501114e25f806c3a05520",
    CASH_STUDY_NAME: "c65723aa120533072dd51f021339adf7a800bb1e9226c6e5db69385a8bb937e7",
    "sector_daily_candidates.csv": "0b183b941d5e0de6d8ded8d8d9e756fc558418d7ffc6802618efac16ce350b86",
    "sector_monthly_matched_panel.csv": "c549e0584d8547245f81aabe124ee45427fa1c24f1bdc4e150fe61c1653c44b8",
    "sector_issuer_distributions_audited.csv": "034710194c19e291ef78983a686424dc536440d9f1ab7103775c3eb436f38ca4",
    EXTRACT_NAME: "5edbd781a4a076aba1abd8104ff2c2942a621bdb9e640b7d218036d86404cb59",
}

PINNED_ENGINE_SHA256 = "d9f78a80b9872c2278a1ab94049065ae869626765d39235e4475e1a80b715bcf"
PINNED_ISSUER_WORKBOOK_SHA256 = "cda51ef2c83cf024abc960ef072cdb7e4b452598d762bc793a99bd1a7c50e663"
PINNED_MANIFEST_STATUS = "diagnostic_not_qualified_no_promotion"

MAX_BYTES: dict[str, int] = {
    MANIFEST_NAME: 64_000,
    PRICE_STUDY_NAME: 512_000,
    CASH_STUDY_NAME: 512_000,
    "sector_daily_candidates.csv": 8_000_000,
    "sector_monthly_matched_panel.csv": 256_000,
    "sector_issuer_distributions_audited.csv": 256_000,
    EXTRACT_NAME: 256_000,
}
ENGINE_MAX_BYTES = 256_000

LOCKED_SPEC: dict[str, Any] = {
    "signal": "momentum",
    "lookback": 12,
    "skip": 1,
    "trading_cost_bps": 10,
    "annual_borrow_bps": 50,
    "start": None,
    "end": None,
    "as_of": "2026-12-29",
}

LOCKED_GROUPS: tuple[str, ...] = (
    "XLB",
    "XLC",
    "XLE",
    "XLF",
    "XLI",
    "XLK",
    "XLP",
    "XLRE",
    "XLU",
    "XLV",
    "XLY",
)

LOCKED_N_MONTHS = 88
LOCKED_FIRST_HOLDING = "2019-08-31"
LOCKED_LAST_HOLDING = "2026-11-30"
LOCKED_ORDERED_BOOK_LIST_CHANGES = 34
LOCKED_MEMBERSHIP_OR_WEIGHT_CHANGES = 29
LOCKED_ORDER_ONLY_HOLDING_DATES: tuple[str, ...] = (
    "2024-06-30",
    "2026-05-31",
    "2026-06-30",
    "2026-07-31",
    "2026-11-30",
)
LOCKED_PANEL_ROWS = 1111
LOCKED_PANEL_MONTHS = 101
LOCKED_COMMON_PRICE_START = "2018-06-29"
LOCKED_COMMON_PRICE_END = "2026-11-30"
LOCKED_PRICE_BASIS = "split-adjusted close"
LOCKED_PRICE_FIELD = "close"
LOCKED_ENGINE = "industry_study_v1"
LOCKED_ISSUER_TOTAL_ROWS = 515
LOCKED_CANDIDATE_ROWS = 506
LOCKED_EXCLUDED_CANDIDATE_ROWS = 9
LOCKED_COMMON_PANEL_DISTRIBUTION_ROWS = 365
LOCKED_XLY_ABS_ERROR_USD = 0.00620950000000009

PINNED_SUMMARIES: dict[str, dict[str, Any]] = {
    "price_only": {
        "n_months": 88,
        "first_holding_date": "2019-08-31",
        "last_holding_date": "2026-11-30",
        "cagr_gross": 0.016255886537725583,
        "cagr_net": 0.006481466626434784,
        "max_drawdown_net": 0.17813437144216135,
        "ending_equity_gross": 1.1255268959962186,
        "ending_equity_net": 1.0485176272781156,
        "mean_turnover": 0.597276437199925,
        "cash_months": 0,
        "terminal_positions_open": True,
        "terminal_open_gross": 1.024326995656837,
        "terminal_estimated_liquidation_turnover": 1.024326995656837,
        "terminal_estimated_liquidation_cost": 0.001024326995656837,
        "terminal_liquidation_charged": False,
        "ending_equity_net_after_estimated_close": 1.0474436023670726,
    },
    "cash_reinvested": {
        "n_months": 88,
        "first_holding_date": "2019-08-31",
        "last_holding_date": "2026-11-30",
        "cagr_gross": -0.0033308581185040875,
        "cagr_net": -0.012345493998746182,
        "max_drawdown_net": 0.2600512086398103,
        "ending_equity_gross": 0.9758298286260882,
        "ending_equity_net": 0.9129290554653544,
        "mean_turnover": 0.548295417196393,
        "cash_months": 0,
        "terminal_positions_open": True,
        "terminal_open_gross": 1.0243269956568373,
        "terminal_estimated_liquidation_turnover": 1.0243269956568373,
        "terminal_estimated_liquidation_cost": 0.0010243269956568372,
        "terminal_liquidation_charged": False,
        "ending_equity_net_after_estimated_close": 0.9119939175887218,
    },
}

PRIOR_178_PRICE_ONLY: dict[str, Any] = {
    "id": "earlier_178_month_price_only",
    "label": "Earlier 178-month price-only Industry baseline",
    "n_months": 178,
    "first_holding_date": "2012-02-29",
    "last_holding_date": "2026-11-30",
    "return_basis": "price_only",
    "comparable_to_matched_88": False,
    "remeasured_by_this_loader": False,
    "verified_by_locked_artifact": False,
    "note": (
        "Separate earlier period. This loader did not remeasure that baseline "
        "and does not treat undocumented figures as verified by the locked "
        "88-month artifact. Do not compare windows without matching dates."
    ),
}

STANDING_CAVEATS: tuple[str, ...] = (
    "This is a locked matched diagnostic. It is not qualification, not promotion, and not alpha.",
    "Cash-reinvested issuer distributions reverse the positive 88-month price-only result.",
    "Ordered ranked-book list changes are not the same as target-weight or membership changes.",
    "The earlier 178-month price-only Industry baseline is a separate period and was not remeasured here.",
    "Locked spec is 12-month momentum, one skip, 10 bp trading cost, 50 bp annual borrow. No retune.",
    "Gross cash reinvestment at ex-date close is not official NAV, payable-date cash, or a tax result.",
    "XLY FY25 annual 0.006 USD reconciliation failed. The one-cent sanity check is not a waiver.",
    "Terminal positions stay open. Estimated liquidation cost is reported separately and is not charged.",
    "Production caches, scanner inputs, and the earlier Industry baseline are not replaced.",
)


class IndustryTotalReturnEvidenceError(ValueError):
    """Fail-closed diagnostic read error. The reason is operator-facing."""


def industry_total_return_evidence_contract() -> dict[str, Any]:
    """Host-facing contract. No I/O."""
    signature = inspect.signature(load_industry_total_return_evidence)
    return {
        "schema_id": SCHEMA_ID,
        "exports": {
            "load_industry_total_return_evidence": {
                "kwargs": ["audience"],
                "returns": "JSON object of the locked matched diagnostic",
            },
            "industry_total_return_evidence_contract": {"returns": "this contract"},
        },
        "defaults": {
            "audience": AUDIENCE_TENANT,
            "tenant_local_reads": False,
            "arbitrary_paths": False,
            "data_replacement": False,
        },
        "locked_artifact_label": LOCKED_ARTIFACT_LABEL,
        "allowlist": list(ALLOWLIST_FILES),
        "load_parameters": list(signature.parameters),
        "research_only": True,
        "promotion": False,
        "profitability_claim": False,
        "alpha_claim": False,
        "qualification": False,
        "retune": False,
        "caveats": list(STANDING_CAVEATS),
    }


def load_industry_total_return_evidence(*, audience: str = AUDIENCE_TENANT) -> dict[str, Any]:
    """Load the locked matched diagnostic. Tenant callers never read disk."""
    role = _audience(audience)
    if role not in ALLOWED_AUDIENCES:
        return _closed_payload(
            audience=role,
            status=STATUS_REJECTED,
            reason="invalid_audience",
            leak_research=False,
        )
    if role != AUDIENCE_OPERATOR:
        return _closed_payload(
            audience=role,
            status=STATUS_REJECTED,
            reason="tenant_access_denied",
            leak_research=False,
        )
    try:
        return _load_operator_locked()
    except IndustryTotalReturnEvidenceError as exc:
        LOG.warning("industry total-return evidence fail-closed: %s", exc)
        return _closed_payload(
            audience=role,
            status=STATUS_INVALID,
            reason=str(exc),
            leak_research=True,
        )
    except OSError as exc:
        LOG.warning("industry total-return evidence unreadable: %s", exc)
        return _closed_payload(
            audience=role,
            status=STATUS_UNAVAILABLE,
            reason="artifact_unreadable",
            leak_research=True,
        )


def _audience(value: str | None) -> str:
    return str(value or AUDIENCE_TENANT).strip().lower() or AUDIENCE_TENANT


def _closed_payload(*, audience: str, status: str, reason: str, leak_research: bool) -> dict[str, Any]:
    payload = {
        "schema_id": SCHEMA_ID,
        "ok": False,
        "status": status,
        "reason": reason,
        "authorized": False,
        "audience": audience,
        "research_only": True,
        "promotion": False,
        "profitability_claim": False,
        "alpha_claim": False,
        "qualification": False,
        "retune": False,
        "data_replacement": False,
        "artifact_label": LOCKED_ARTIFACT_LABEL,
        "limitations": [],
        "caveats": [],
    }
    if leak_research:
        payload["authorized"] = audience == AUDIENCE_OPERATOR
        payload["matched"] = None
        payload["receipts"] = None
        payload["coverage_notes"] = None
        payload["prior_price_only_178"] = dict(PRIOR_178_PRICE_ONLY)
        payload["caveats"] = list(STANDING_CAVEATS)
    return payload


def _load_operator_locked() -> dict[str, Any]:
    root = _locked_root()
    blobs = {name: _read_allowlisted(root, name) for name in ALLOWLIST_FILES}
    hashes = {name: hashlib.sha256(blob).hexdigest() for name, blob in blobs.items()}
    for name, digest in hashes.items():
        expected = PINNED_SHA256[name]
        if digest != expected:
            raise IndustryTotalReturnEvidenceError("sha256_mismatch:%s" % name)

    engine_digest = _engine_sha256()
    if engine_digest != PINNED_ENGINE_SHA256:
        raise IndustryTotalReturnEvidenceError("engine_sha256_mismatch")

    manifest = _parse_json_object(blobs[MANIFEST_NAME], MANIFEST_NAME)
    price = _parse_json_object(blobs[PRICE_STUDY_NAME], PRICE_STUDY_NAME)
    cash = _parse_json_object(blobs[CASH_STUDY_NAME], CASH_STUDY_NAME)
    _validate_manifest(manifest, hashes)
    _validate_study(price, expected_basis="price_only", pinned_summary=PINNED_SUMMARIES["price_only"])
    _validate_study(cash, expected_basis="cash_reinvested", pinned_summary=PINNED_SUMMARIES["cash_reinvested"])
    changes = _book_change_counts(price, cash)
    if changes["ordered_book_list_changes"] != LOCKED_ORDERED_BOOK_LIST_CHANGES:
        raise IndustryTotalReturnEvidenceError("ordered_book_list_changes_mismatch")
    if changes["membership_or_weight_changes"] != LOCKED_MEMBERSHIP_OR_WEIGHT_CHANGES:
        raise IndustryTotalReturnEvidenceError("membership_or_weight_changes_mismatch")
    if tuple(changes["order_only_holding_dates"]) != LOCKED_ORDER_ONLY_HOLDING_DATES:
        raise IndustryTotalReturnEvidenceError("order_only_holding_dates_mismatch")
    changed_books: Any = manifest.get("changed_books")
    if int(changed_books) != LOCKED_ORDERED_BOOK_LIST_CHANGES:
        raise IndustryTotalReturnEvidenceError("manifest_changed_books_mismatch")

    limitations = _string_list(manifest.get("limitations"))
    if not limitations:
        raise IndustryTotalReturnEvidenceError("manifest_limitations_missing")
    coverage = _coverage_notes(manifest)

    return {
        "schema_id": SCHEMA_ID,
        "ok": True,
        "status": STATUS_OK,
        "reason": None,
        "authorized": True,
        "audience": AUDIENCE_OPERATOR,
        "research_only": True,
        "promotion": False,
        "profitability_claim": False,
        "alpha_claim": False,
        "qualification": False,
        "retune": False,
        "data_replacement": False,
        "artifact_label": LOCKED_ARTIFACT_LABEL,
        "engine": LOCKED_ENGINE,
        "spec": dict(LOCKED_SPEC),
        "period": {
            "common_price_start": LOCKED_COMMON_PRICE_START,
            "common_price_end": LOCKED_COMMON_PRICE_END,
            "panel_months": LOCKED_PANEL_MONTHS,
            "monthly_panel_rows": LOCKED_PANEL_ROWS,
            "n_months": LOCKED_N_MONTHS,
            "first_holding_date": LOCKED_FIRST_HOLDING,
            "last_holding_date": LOCKED_LAST_HOLDING,
            "as_of": LOCKED_SPEC["as_of"],
        },
        "basis": {
            "price_field": LOCKED_PRICE_FIELD,
            "price_basis": LOCKED_PRICE_BASIS,
            "price_only": "price_only",
            "cash_reinvested": "cash_reinvested",
            "etf_proxy": True,
            "french_industry_dataset": False,
        },
        "matched": {
            "n_months": LOCKED_N_MONTHS,
            "changed_books": changes["ordered_book_list_changes"],
            "ordered_book_list_changes": changes["ordered_book_list_changes"],
            "membership_or_weight_changes": changes["membership_or_weight_changes"],
            "order_only_holding_dates": list(changes["order_only_holding_dates"]),
            "price_only": _summary_view(price, "price_only"),
            "cash_reinvested": _summary_view(cash, "cash_reinvested"),
            "headline": {
                "price_only_cagr_net": PINNED_SUMMARIES["price_only"]["cagr_net"],
                "cash_reinvested_cagr_net": PINNED_SUMMARIES["cash_reinvested"]["cagr_net"],
                "price_only_max_drawdown_net": PINNED_SUMMARIES["price_only"]["max_drawdown_net"],
                "cash_reinvested_max_drawdown_net": PINNED_SUMMARIES["cash_reinvested"]["max_drawdown_net"],
                "price_only_cagr_net_pct": 0.6481,
                "cash_reinvested_cagr_net_pct": -1.2345,
                "price_only_max_drawdown_net_pct": 17.8134,
                "cash_reinvested_max_drawdown_net_pct": 26.0051,
            },
        },
        "prior_price_only_178": dict(PRIOR_178_PRICE_ONLY),
        "receipts": {
            "manifest_sha256": hashes[MANIFEST_NAME],
            "artifact_sha256": {name: hashes[name] for name in ALLOWLIST_FILES if name != MANIFEST_NAME},
            "engine_sha256": engine_digest,
            "issuer_workbook_sha256": PINNED_ISSUER_WORKBOOK_SHA256,
            "extract_sha256": hashes[EXTRACT_NAME],
        },
        "limitations": limitations,
        "caveats": list(STANDING_CAVEATS),
        "coverage_notes": coverage,
    }


def _locked_root() -> Path:
    root = Path(LOCKED_ARTIFACT_DIR)
    try:
        st = os.lstat(root)
    except OSError as exc:
        raise IndustryTotalReturnEvidenceError("locked_artifact_dir_missing") from exc
    if _stat_redirected(st):
        raise IndustryTotalReturnEvidenceError("locked_root_redirected")
    if not stat.S_ISDIR(st.st_mode):
        raise IndustryTotalReturnEvidenceError("locked_artifact_dir_missing")
    return root


def _read_allowlisted(root: Path, name: str) -> bytes:
    if name not in ALLOWLIST_FILES:
        raise IndustryTotalReturnEvidenceError("file_not_allowlisted")
    if Path(name).name != name or "/" in name or "\\" in name:
        raise IndustryTotalReturnEvidenceError("file_not_allowlisted")
    path = root / name
    if path.parent != root:
        raise IndustryTotalReturnEvidenceError("path_escape")
    return _read_regular_bounded(path, MAX_BYTES[name], name)


def _engine_sha256() -> str:
    skill_dir = Path(__file__).resolve().parents[1]
    path = skill_dir / ENGINE_RELATIVE
    try:
        path.relative_to(skill_dir)
    except ValueError as exc:
        raise IndustryTotalReturnEvidenceError("engine_path_escape") from exc
    data = _read_regular_bounded(path, ENGINE_MAX_BYTES, "industry_study.py")
    return hashlib.sha256(data).hexdigest()


def _read_regular_bounded(path: Path, limit: int, label: str) -> bytes:
    try:
        st = os.lstat(path)
    except OSError as exc:
        raise IndustryTotalReturnEvidenceError("missing_file:%s" % label) from exc
    if _stat_redirected(st):
        raise IndustryTotalReturnEvidenceError("redirected_file:%s" % label)
    if not stat.S_ISREG(st.st_mode):
        raise IndustryTotalReturnEvidenceError("not_regular_file:%s" % label)
    flags = os.O_RDONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise IndustryTotalReturnEvidenceError("missing_file:%s" % label) from exc
    try:
        opened = os.fstat(fd)
        if _stat_redirected(opened) or not stat.S_ISREG(opened.st_mode):
            raise IndustryTotalReturnEvidenceError("not_regular_file:%s" % label)
        data = os.read(fd, limit + 1)
    finally:
        os.close(fd)
    if not data or len(data) > limit:
        raise IndustryTotalReturnEvidenceError("bounded_size_rejected:%s" % label)
    digest_check = hashlib.sha256(data).hexdigest()
    if label in PINNED_SHA256 and digest_check != PINNED_SHA256[label]:
        raise IndustryTotalReturnEvidenceError("sha256_mismatch:%s" % label)
    return data


def _stat_redirected(st: os.stat_result) -> bool:
    if stat.S_ISLNK(st.st_mode):
        return True
    attributes = int(getattr(st, "st_file_attributes", 0) or 0)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def _parse_json_object(blob: bytes, name: str) -> dict[str, Any]:
    try:
        text = blob.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise IndustryTotalReturnEvidenceError("malformed_utf8:%s" % name) from exc
    try:
        payload = json.loads(text, parse_constant=_reject_json_constant)
    except json.JSONDecodeError as exc:
        raise IndustryTotalReturnEvidenceError("malformed_json:%s" % name) from exc
    if not isinstance(payload, dict):
        raise IndustryTotalReturnEvidenceError("malformed_json_object:%s" % name)
    return payload


def _reject_json_constant(value: str) -> Any:
    raise IndustryTotalReturnEvidenceError("nonfinite_json:%s" % value)


def _validate_manifest(manifest: Mapping[str, Any], hashes: Mapping[str, str]) -> None:
    if manifest.get("status") != PINNED_MANIFEST_STATUS:
        raise IndustryTotalReturnEvidenceError("manifest_status_mismatch")
    if manifest.get("engine_sha256") != PINNED_ENGINE_SHA256:
        raise IndustryTotalReturnEvidenceError("manifest_engine_sha256_mismatch")
    workbook = manifest.get("issuer_workbook")
    if not isinstance(workbook, dict):
        raise IndustryTotalReturnEvidenceError("manifest_issuer_workbook_missing")
    if workbook.get("sha256") != PINNED_ISSUER_WORKBOOK_SHA256:
        raise IndustryTotalReturnEvidenceError("issuer_workbook_sha256_mismatch")
    if workbook.get("extract_sha256") != PINNED_SHA256[EXTRACT_NAME]:
        raise IndustryTotalReturnEvidenceError("extract_sha256_mismatch")
    if hashes[EXTRACT_NAME] != workbook.get("extract_sha256"):
        raise IndustryTotalReturnEvidenceError("extract_sha256_mismatch")
    if manifest.get("common_price_start") != LOCKED_COMMON_PRICE_START:
        raise IndustryTotalReturnEvidenceError("period_mismatch:common_price_start")
    if manifest.get("common_price_end") != LOCKED_COMMON_PRICE_END:
        raise IndustryTotalReturnEvidenceError("period_mismatch:common_price_end")
    if manifest.get("monthly_panel_rows") != LOCKED_PANEL_ROWS:
        raise IndustryTotalReturnEvidenceError("period_mismatch:monthly_panel_rows")
    if manifest.get("panel_months") != LOCKED_PANEL_MONTHS:
        raise IndustryTotalReturnEvidenceError("period_mismatch:panel_months")
    _require_spec(manifest.get("spec"), "manifest_spec")
    artifact_sha = manifest.get("artifact_sha256")
    if not isinstance(artifact_sha, dict):
        raise IndustryTotalReturnEvidenceError("manifest_artifact_sha256_missing")
    for name in (
        PRICE_STUDY_NAME,
        CASH_STUDY_NAME,
        "sector_daily_candidates.csv",
        "sector_monthly_matched_panel.csv",
        "sector_issuer_distributions_audited.csv",
    ):
        recorded = artifact_sha.get(name)
        if recorded != PINNED_SHA256[name] or recorded != hashes[name]:
            raise IndustryTotalReturnEvidenceError("manifest_artifact_sha256_mismatch:%s" % name)
    summaries = manifest.get("summaries")
    if not isinstance(summaries, dict):
        raise IndustryTotalReturnEvidenceError("manifest_summaries_missing")
    _require_summary(summaries.get("price_only"), PINNED_SUMMARIES["price_only"], "manifest_price_only")
    _require_summary(
        summaries.get("cash_reinvested"),
        PINNED_SUMMARIES["cash_reinvested"],
        "manifest_cash_reinvested",
    )
    _coverage_notes(manifest)


def _coverage_notes(manifest: Mapping[str, Any]) -> dict[str, Any]:
    if manifest.get("issuer_total_rows") != LOCKED_ISSUER_TOTAL_ROWS:
        raise IndustryTotalReturnEvidenceError("issuer_total_rows_mismatch")
    if manifest.get("candidate_rows") != LOCKED_CANDIDATE_ROWS:
        raise IndustryTotalReturnEvidenceError("candidate_rows_mismatch")
    if manifest.get("excluded_candidate_rows") != LOCKED_EXCLUDED_CANDIDATE_ROWS:
        raise IndustryTotalReturnEvidenceError("excluded_candidate_rows_mismatch")
    if manifest.get("common_panel_distribution_rows") != LOCKED_COMMON_PANEL_DISTRIBUTION_ROWS:
        raise IndustryTotalReturnEvidenceError("common_panel_distribution_rows_mismatch")
    coverage = manifest.get("coverage")
    if not isinstance(coverage, dict):
        raise IndustryTotalReturnEvidenceError("manifest_coverage_missing")
    xly = coverage.get("XLY")
    if not isinstance(xly, dict):
        raise IndustryTotalReturnEvidenceError("manifest_xly_coverage_missing")
    action = xly.get("action_qa")
    if not isinstance(action, dict) or action.get("strict_0_006_amount_pass") is not False:
        raise IndustryTotalReturnEvidenceError("xly_strict_check_not_failed")
    if action.get("annual_amount_abs_error_usd") != LOCKED_XLY_ABS_ERROR_USD:
        raise IndustryTotalReturnEvidenceError("xly_abs_error_mismatch")
    workbook = manifest.get("issuer_workbook")
    if not isinstance(workbook, dict):
        raise IndustryTotalReturnEvidenceError("manifest_issuer_workbook_missing")
    return {
        "issuer_workbook_sha256": workbook.get("sha256"),
        "extract_sha256": workbook.get("extract_sha256"),
        "issuer_total_rows": LOCKED_ISSUER_TOTAL_ROWS,
        "candidate_rows": LOCKED_CANDIDATE_ROWS,
        "excluded_candidate_rows": LOCKED_EXCLUDED_CANDIDATE_ROWS,
        "common_panel_distribution_rows": LOCKED_COMMON_PANEL_DISTRIBUTION_ROWS,
        "xly_strict_0_006_amount_pass": False,
        "xly_annual_amount_abs_error_usd": LOCKED_XLY_ABS_ERROR_USD,
        "xly_one_cent_sanity_only": True,
    }


def _validate_study(study: Mapping[str, Any], *, expected_basis: str, pinned_summary: Mapping[str, Any]) -> None:
    if study.get("ok") is not True or study.get("status") != "complete":
        raise IndustryTotalReturnEvidenceError("study_not_complete:%s" % expected_basis)
    if study.get("engine") != LOCKED_ENGINE:
        raise IndustryTotalReturnEvidenceError("study_engine_mismatch:%s" % expected_basis)
    if study.get("research_only") is not True:
        raise IndustryTotalReturnEvidenceError("study_research_only_mismatch:%s" % expected_basis)
    if study.get("promotion") is not False or study.get("profitability_claim") is not False:
        raise IndustryTotalReturnEvidenceError("study_claim_flags_mismatch:%s" % expected_basis)
    _require_spec(study.get("spec"), "study_spec:%s" % expected_basis)
    source = study.get("source")
    if not isinstance(source, dict):
        raise IndustryTotalReturnEvidenceError("study_source_missing:%s" % expected_basis)
    if source.get("return_basis") != expected_basis:
        raise IndustryTotalReturnEvidenceError("basis_mismatch:%s" % expected_basis)
    if source.get("price_basis") != LOCKED_PRICE_BASIS or source.get("price_field") != LOCKED_PRICE_FIELD:
        raise IndustryTotalReturnEvidenceError("price_basis_mismatch:%s" % expected_basis)
    if source.get("etf_proxy") is not True or source.get("french_industry_dataset") is not False:
        raise IndustryTotalReturnEvidenceError("source_kind_mismatch:%s" % expected_basis)
    if source.get("row_count") != LOCKED_PANEL_ROWS:
        raise IndustryTotalReturnEvidenceError("period_mismatch:row_count:%s" % expected_basis)
    groups = source.get("groups")
    if list(groups or []) != list(LOCKED_GROUPS):
        raise IndustryTotalReturnEvidenceError("groups_mismatch:%s" % expected_basis)
    months = study.get("months")
    if not isinstance(months, list) or len(months) != LOCKED_N_MONTHS:
        raise IndustryTotalReturnEvidenceError("period_mismatch:n_months:%s" % expected_basis)
    first = months[0] if isinstance(months[0], dict) else None
    last = months[-1] if isinstance(months[-1], dict) else None
    if not first or not last:
        raise IndustryTotalReturnEvidenceError("malformed_months:%s" % expected_basis)
    if first.get("holding_date") != LOCKED_FIRST_HOLDING or last.get("holding_date") != LOCKED_LAST_HOLDING:
        raise IndustryTotalReturnEvidenceError("period_mismatch:holding_dates:%s" % expected_basis)
    for row in months:
        if not isinstance(row, dict):
            raise IndustryTotalReturnEvidenceError("malformed_months:%s" % expected_basis)
        if row.get("eligible_count") != 11:
            raise IndustryTotalReturnEvidenceError("eligible_count_mismatch:%s" % expected_basis)
        if not isinstance(row.get("longs"), list) or not isinstance(row.get("shorts"), list):
            raise IndustryTotalReturnEvidenceError("malformed_books:%s" % expected_basis)
        if not isinstance(row.get("weights"), dict):
            raise IndustryTotalReturnEvidenceError("malformed_weights:%s" % expected_basis)
    _require_summary(study.get("summary"), pinned_summary, "study_summary:%s" % expected_basis)
    recomputed = _cagr_from_equity(pinned_summary["ending_equity_net"], LOCKED_N_MONTHS)
    if recomputed != pinned_summary["cagr_net"]:
        raise IndustryTotalReturnEvidenceError("cagr_recompute_mismatch:%s" % expected_basis)


def _require_spec(spec: Any, label: str) -> None:
    if not isinstance(spec, dict):
        raise IndustryTotalReturnEvidenceError("%s_missing" % label)
    for key, expected in LOCKED_SPEC.items():
        if spec.get(key) != expected:
            raise IndustryTotalReturnEvidenceError("%s_mismatch:%s" % (label, key))


def _require_summary(summary: Any, pinned: Mapping[str, Any], label: str) -> None:
    if not isinstance(summary, dict):
        raise IndustryTotalReturnEvidenceError("%s_missing" % label)
    for key, expected in pinned.items():
        actual = summary.get(key)
        if actual != expected:
            raise IndustryTotalReturnEvidenceError("%s_mismatch:%s" % (label, key))


def _book_change_counts(price: Mapping[str, Any], cash: Mapping[str, Any]) -> dict[str, Any]:
    price_months = price.get("months")
    cash_months = cash.get("months")
    if not isinstance(price_months, list) or not isinstance(cash_months, list):
        raise IndustryTotalReturnEvidenceError("malformed_months:changed_books")
    if len(price_months) != len(cash_months):
        raise IndustryTotalReturnEvidenceError("period_mismatch:matched_length")
    ordered = 0
    membership = 0
    order_only: list[str] = []
    for left, right in zip(price_months, cash_months, strict=True):
        if not isinstance(left, dict) or not isinstance(right, dict):
            raise IndustryTotalReturnEvidenceError("malformed_months:changed_books")
        holding = left.get("holding_date")
        if holding != right.get("holding_date") or not isinstance(holding, str):
            raise IndustryTotalReturnEvidenceError("period_mismatch:holding_alignment")
        left_longs = left.get("longs")
        left_shorts = left.get("shorts")
        right_longs = right.get("longs")
        right_shorts = right.get("shorts")
        left_weights = left.get("weights")
        right_weights = right.get("weights")
        if not isinstance(left_longs, list) or not isinstance(left_shorts, list):
            raise IndustryTotalReturnEvidenceError("malformed_books:price_only")
        if not isinstance(right_longs, list) or not isinstance(right_shorts, list):
            raise IndustryTotalReturnEvidenceError("malformed_books:cash_reinvested")
        if not isinstance(left_weights, dict) or not isinstance(right_weights, dict):
            raise IndustryTotalReturnEvidenceError("malformed_weights:changed_books")
        list_changed = (left_longs, left_shorts) != (right_longs, right_shorts)
        membership_changed = (set(left_longs), set(left_shorts)) != (set(right_longs), set(right_shorts))
        weight_changed = left_weights != right_weights
        if list_changed:
            ordered += 1
        if membership_changed or weight_changed:
            membership += 1
        if list_changed and not membership_changed and not weight_changed:
            order_only.append(holding)
    return {
        "ordered_book_list_changes": ordered,
        "membership_or_weight_changes": membership,
        "order_only_holding_dates": order_only,
    }


def _cagr_from_equity(ending_equity_net: float, n_months: int) -> float:
    if n_months <= 0 or not math.isfinite(ending_equity_net) or ending_equity_net <= 0:
        raise IndustryTotalReturnEvidenceError("cagr_inputs_invalid")
    return ending_equity_net ** (12 / n_months) - 1


def _summary_view(study: Mapping[str, Any], basis: str) -> dict[str, Any]:
    summary = study.get("summary")
    source = study.get("source")
    if not isinstance(summary, dict) or not isinstance(source, dict):
        raise IndustryTotalReturnEvidenceError("study_summary_missing:%s" % basis)
    view = {key: summary[key] for key in PINNED_SUMMARIES[basis]}
    view["return_basis"] = basis
    view["price_basis"] = source.get("price_basis")
    view["price_field"] = source.get("price_field")
    return view


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        if isinstance(item, str) and item.strip():
            out.append(item)
    return out
