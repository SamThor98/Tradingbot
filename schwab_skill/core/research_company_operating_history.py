"""Historical quarterly operating drivers from one local SEC companyfacts member.

Research-only. Reads a single allowlisted companyfacts ZIP member. Never
extracts the archive, never fetches, never opens a broker session, never
reads ``.env`` or secrets, and never defaults to operator disk. Tenant
callers fail closed with no local reads.

Facts are cut off by original filed date. Later restatements and later
comparative reprints do not replace the original 10-Q/10-K print. Original
prints require accession report-end metadata from DEI
``DocumentPeriodEndDate`` or injected SEC submissions ``reportDate``.
YTD flows are not treated as quarters unless they are derived from the same
fiscal year. Q4 is annual minus the first three quarters only when fiscal
year, units, and source dates are coherent. Missing values and conflicts
stay unknown. The latest-vintage archive is not a certified point-in-time
dataset. No vendor consensus, price recommendation, or alpha claim.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import re
import stat
import time
import zipfile
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_company_operating_history_v1"
AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_UNAVAILABLE = "unavailable"
STATUS_INVALID = "invalid"
STATUS_REJECTED = "rejected"

FIELD_MEASURED = "measured"
FIELD_UNMEASURED = "unmeasured"
FIELD_CONFLICT = "conflict"
FIELD_INVALID_UNIT = "invalid_unit"

ALLOWED_SCOPE_KEYS = frozenset({"compact_dir", "companyfacts_zip", "submissions_dir", "source_profile"})
SOURCE_PROFILE_REVIEWED = "reviewed_live"
SOURCE_PROFILE_TEST = "test_fixture"
ALLOWED_SOURCE_PROFILES = frozenset({SOURCE_PROFILE_REVIEWED, SOURCE_PROFILE_TEST})
REVIEWED_TICKERS = ("AAPL", "NVDA", "CVX")
REVIEWED_PINS: dict[str, dict[str, Any]] = {
    "AAPL": {
        "cik": "0000320193",
        "submissions_sha256": "221a81c10669d7a810d5ced67d05a99b87751a0ea497564b2c52ac51786ee0b6",
        "submissions_bytes": 163474,
        "member_sha256": "f085735b4d08fb116ade18d24247ffabe11df8eb52eae6556b165831f15ef1ad",
        "member_bytes": 3859564,
    },
    "NVDA": {
        "cik": "0001045810",
        "submissions_sha256": "eb8fee5ad3a03994d7bab7b41140ed84d7a3db7ba2887be2b3d6363b7dccde71",
        "submissions_bytes": 159647,
        "member_sha256": "7988499a02062e73c52c5e49154dcd9c69f82a1d0809af3b5432f087e701de66",
        "member_bytes": 4146627,
    },
    "CVX": {
        "cik": "0000093410",
        "submissions_sha256": "de3241d46a1f7a8b61024bd5da4a9713866c15e4e6b00bb17de6ffaa78362f76",
        "submissions_bytes": 158359,
        "member_sha256": "43eaec6a9fa044700a81b6c2283acf92d0e29e710c1c33150429ef5e68e70336",
        "member_bytes": 4868252,
    },
}
ACCEPTANCE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")
ZIP_FILENAME = "companyfacts.zip"
CIK_MAP_NAME = "cik_map.csv"
SUBMISSIONS_NAME_RE = re.compile(r"^CIK\d{10}\.json$")

MAX_CIK_MAP_ROWS = 20_000
MAX_CIK_MAP_BYTES = 2_000_000
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
STRONG_MAPPING_HOWS = frozenset({"symbol+name"})
MAX_MEMBER_BYTES = 16_000_000
MAX_SUBMISSIONS_BYTES = 8_000_000
MAX_SUBMISSIONS_ROWS = 20_000
MAX_FACT_ROWS = 8_000
MAX_QUARTERS = 12
MIN_TARGET_QUARTERS = 8
MILLION = Decimal("1000000")

QUARTER_MIN_DAYS = 70
QUARTER_MAX_DAYS = 110
YTD_H1_MIN_DAYS = 160
YTD_H1_MAX_DAYS = 200
YTD_9M_MIN_DAYS = 250
YTD_9M_MAX_DAYS = 290
ANNUAL_MIN_DAYS = 350
ANNUAL_MAX_DAYS = 380

TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CIK_RE = re.compile(r"^\d{1,10}$")
MEMBER_RE = re.compile(r"^CIK\d{10}\.json$")
ACCN_RE = re.compile(r"^\d{10}-\d{2}-\d{6}$")

ORIGINAL_QUARTER_FORMS = frozenset({"10-Q"})
ORIGINAL_ANNUAL_FORMS = frozenset({"10-K"})
USD_UNIT = "USD"
VINTAGE = "latest_vintage_non_pit"

ALLOWLIST: tuple[str, ...] = REVIEWED_TICKERS

REVENUE_CONCEPTS: tuple[str, ...] = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
)
OPERATING_INCOME_CONCEPTS: tuple[str, ...] = ("OperatingIncomeLoss",)
NET_INCOME_CONCEPTS: tuple[str, ...] = ("NetIncomeLoss",)
OCF_CONCEPTS: tuple[str, ...] = (
    "NetCashProvidedByUsedInOperatingActivities",
    "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
)
CAPEX_CONCEPTS: tuple[str, ...] = (
    "PaymentsToAcquirePropertyPlantAndEquipment",
    "PaymentsToAcquireProductiveAssets",
)

DRIVER_KEYS: tuple[str, ...] = (
    "revenue",
    "operating_income",
    "operating_margin",
    "net_income",
    "operating_cash_flow",
    "capex",
)

FORBIDDEN_PATH_TOKENS: tuple[str, ...] = (
    ".env",
    "secret",
    "credential",
    "token",
    "oauth",
    "apikey",
    "api_key",
    "password",
)

GLOBAL_CAVEATS: tuple[str, ...] = (
    "Latest-vintage SEC companyfacts archive is not a certified point-in-time dataset.",
    "Ticker-to-CIK identity is the latest-known compact map, not a historical point-in-time identity.",
    "Original prints require accession report-end metadata from DEI DocumentPeriodEndDate or SEC submissions reportDate. Missing metadata is not treated as original.",
    "Filing availability is shown as date-only filingDate and, when present, intraday acceptanceDateTime. Neither is a certified point-in-time or backtest eligibility clock.",
    "Q4 remains annual minus the first three quarters. A comparable nine-month residual is labeled and does not change the derived value.",
    "SEC fy/fp describe the filing, not a comparative fact period.",
    "Facts are cut off by original filed date. Later restatements do not leak backward.",
    "YTD cash-flow or income amounts are not quarters unless derived from the same fiscal year.",
    "Q4 is derived as annual minus the first three quarters only when fiscal year, units, tags, and source dates cohere.",
    "Missing values, unit conflicts, and alias conflicts stay unknown. Missing is not zero.",
    "No vendor consensus, price recommendation, tradable valuation, or alpha claim.",
)


def research_company_operating_history_contract() -> dict[str, Any]:
    """Host-facing contract. No I/O."""
    return {
        "schema_id": SCHEMA_ID,
        "exports": {
            "assemble_company_operating_history": {
                "args": ["ticker", "as_of", "scope"],
                "kwargs": ["audience"],
                "returns": "JSON object of quarterly operating drivers, receipts, provenance",
            },
            "research_company_operating_history_contract": {"returns": "this contract"},
            "parse_iso_as_of": {"args": ["value"], "returns": "date or null"},
        },
        "defaults": {
            "audience": AUDIENCE_TENANT,
            "fail_closed_without_operator_scope": True,
            "tenant_local_reads": False,
            "max_quarters": MAX_QUARTERS,
        },
        "scope": {
            "compact_dir": "Injected compact root containing cik_map.csv.",
            "companyfacts_zip": "Injected path whose filename must be companyfacts.zip.",
            "submissions_dir": "Injected directory of official SEC submissions CIK##########.json files.",
            "source_profile": "reviewed_live pins the three reviewed hashes; test_fixture is explicit and separate.",
        },
        "allowlist": list(ALLOWLIST),
        "as_of": "Exact YYYY-MM-DD. Trailing junk is rejected. Cutoff is original filed date.",
        "forms": {"quarter": sorted(ORIGINAL_QUARTER_FORMS), "annual": sorted(ORIGINAL_ANNUAL_FORMS)},
        "drivers": list(DRIVER_KEYS),
        "units": {"money": USD_UNIT, "margin": "decimal", "display_money_scale": "millions"},
        "does_not_return": [
            "vendor_consensus",
            "price_recommendation",
            "tradable_valuation",
            "alpha",
            "certified_point_in_time",
        ],
        "ui": {
            "missing_stays_unknown": True,
            "derived_quarters_must_remain_labeled": True,
            "receipts_must_remain_visible": True,
            "host_must_not_treat_null_as_zero": True,
        },
        "caveats": list(GLOBAL_CAVEATS),
        "vintage": VINTAGE,
        "pit_certified": False,
        "pit_eligible": False,
        "backtest_eligible": False,
        "promotion": False,
    }


def parse_iso_as_of(value: str | date | datetime | None) -> date | None:
    """Parse an exact calendar date. Trailing junk is rejected."""
    return _parse_as_of(value)


def assemble_company_operating_history(
    ticker: str,
    as_of: str | date | datetime,
    scope: Mapping[str, Any] | None,
    audience: str = AUDIENCE_TENANT,
) -> dict[str, Any]:
    """Return quarterly operating drivers. Tenant callers never read local files."""
    started = time.perf_counter()
    role = _audience(audience)
    symbol = _normalize_ticker(ticker)
    if role not in ALLOWED_AUDIENCES:
        return _closed_payload(
            ticker=symbol or str(ticker or ""),
            as_of=as_of,
            audience=role,
            reason="invalid_audience",
            started=started,
        )
    if role != AUDIENCE_OPERATOR:
        return _closed_payload(
            ticker=symbol or str(ticker or ""),
            as_of=as_of,
            audience=role,
            reason="tenant_local_reads_forbidden",
            started=started,
        )
    cutoff = _parse_as_of(as_of)
    if cutoff is None:
        return _invalid_payload(symbol or str(ticker or ""), as_of, "invalid_as_of", role, started)
    if not symbol or not TICKER_RE.fullmatch(symbol):
        return _rejected_payload(str(ticker or ""), cutoff, "invalid_ticker", role, started)
    if symbol not in ALLOWLIST:
        return _rejected_payload(symbol, cutoff, "ticker_not_reviewed", role, started)
    resolved = _resolve_scope(scope)
    if resolved is None:
        reason = "data_scope_required" if not isinstance(scope, Mapping) or not scope else "invalid_scope"
        return _closed_payload(
            ticker=symbol,
            as_of=cutoff.isoformat(),
            audience=role,
            reason=reason,
            started=started,
            authorized=False,
        )
    compact_dir, zip_path, submissions_dir, source_profile = resolved
    if source_profile == SOURCE_PROFILE_REVIEWED and submissions_dir is None:
        return _closed_payload(
            ticker=symbol,
            as_of=cutoff.isoformat(),
            audience=role,
            reason="reviewed_submissions_required",
            started=started,
            authorized=False,
        )
    identity = _load_identity(compact_dir, symbol)
    if identity.get("status") != FIELD_MEASURED:
        payload = _base_payload(
            ticker=symbol,
            as_of=cutoff,
            audience=role,
            status=STATUS_UNAVAILABLE,
            reason=str(identity.get("reason") or "identity_unavailable"),
            started=started,
        )
        payload["identity"] = identity
        payload["warnings"] = [str(identity.get("reason") or "identity_unavailable")]
        return payload
    cik = str(identity["cik"])
    pin = REVIEWED_PINS.get(symbol)
    if pin is None or pin["cik"] != cik:
        return _rejected_payload(symbol, cutoff, "reviewed_cik_mismatch", role, started)
    facts_doc = _read_companyfacts_member(zip_path, cik)
    if source_profile == SOURCE_PROFILE_REVIEWED:
        pin_error = _reviewed_hash_mismatch(
            pin,
            member_sha256=str((facts_doc.get("provenance") or {}).get("sha256") or ""),
            member_bytes=(facts_doc.get("provenance") or {}).get("bytes"),
        )
        if facts_doc.get("status") == FIELD_MEASURED and pin_error:
            payload = _base_payload(
                ticker=symbol,
                as_of=cutoff,
                audience=role,
                status=STATUS_UNAVAILABLE,
                reason=pin_error,
                started=started,
            )
            payload["identity"] = identity
            payload["provenance"]["companyfacts"] = facts_doc.get("provenance")
            payload["warnings"] = [pin_error]
            return payload
    if facts_doc.get("status") != FIELD_MEASURED:
        payload = _base_payload(
            ticker=symbol,
            as_of=cutoff,
            audience=role,
            status=STATUS_UNAVAILABLE,
            reason=str(facts_doc.get("reason") or "companyfacts_unavailable"),
            started=started,
        )
        payload["identity"] = identity
        payload["provenance"]["companyfacts"] = facts_doc.get("provenance")
        payload["warnings"] = [str(facts_doc.get("reason") or "companyfacts_unavailable")]
        return payload
    payload_cik = _normalize_cik(facts_doc["payload"].get("cik"))
    if payload_cik != cik:
        payload = _base_payload(
            ticker=symbol,
            as_of=cutoff,
            audience=role,
            status=STATUS_REJECTED,
            reason="cik_payload_mismatch",
            started=started,
        )
        payload["identity"] = identity
        payload["warnings"] = ["cik_payload_mismatch"]
        return payload
    submissions_doc = None
    if submissions_dir is not None:
        submissions_doc = _read_submissions(submissions_dir, cik)
        if submissions_doc.get("status") != FIELD_MEASURED:
            payload = _base_payload(
                ticker=symbol,
                as_of=cutoff,
                audience=role,
                status=STATUS_UNAVAILABLE,
                reason=str(submissions_doc.get("reason") or "submissions_unavailable"),
                started=started,
            )
            payload["identity"] = identity
            payload["provenance"]["companyfacts"] = facts_doc.get("provenance")
            payload["provenance"]["submissions"] = submissions_doc.get("provenance")
            payload["warnings"] = [str(submissions_doc.get("reason") or "submissions_unavailable")]
            return payload
        if source_profile == SOURCE_PROFILE_REVIEWED:
            pin_error = _reviewed_hash_mismatch(
                pin,
                submissions_sha256=str((submissions_doc.get("provenance") or {}).get("sha256") or ""),
                submissions_bytes=(submissions_doc.get("provenance") or {}).get("bytes"),
            )
            if pin_error:
                payload = _base_payload(
                    ticker=symbol,
                    as_of=cutoff,
                    audience=role,
                    status=STATUS_UNAVAILABLE,
                    reason=pin_error,
                    started=started,
                )
                payload["identity"] = identity
                payload["provenance"]["companyfacts"] = facts_doc.get("provenance")
                payload["provenance"]["submissions"] = submissions_doc.get("provenance")
                payload["warnings"] = [pin_error]
                return payload
        submissions_cik = _normalize_cik(submissions_doc["payload"].get("cik"))
        if submissions_cik != cik:
            payload = _base_payload(
                ticker=symbol,
                as_of=cutoff,
                audience=role,
                status=STATUS_REJECTED,
                reason="submissions_cik_mismatch",
                started=started,
            )
            payload["identity"] = identity
            payload["warnings"] = ["submissions_cik_mismatch"]
            return payload
    assembled = _assemble_history(
        ticker=symbol,
        as_of=cutoff,
        identity=identity,
        facts=facts_doc["payload"],
        submissions=None if submissions_doc is None else submissions_doc["payload"],
    )
    assembled["identity"]["identity_basis"] = "latest_known_cik_map"
    assembled["identity"]["historical_pit"] = False
    assembled["elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
    assembled["provenance"]["companyfacts"] = facts_doc.get("provenance")
    assembled["provenance"]["cik_map"] = identity.get("provenance")
    if submissions_doc is not None:
        assembled["provenance"]["submissions"] = submissions_doc.get("provenance")
    assembled["identity"]["entity_name"] = str(facts_doc["payload"].get("entityName") or identity.get("sec_name") or "")
    assembled["source_profile"] = source_profile
    assembled["pit_eligible"] = False
    assembled["backtest_eligible"] = False
    return assembled


def _assemble_history(
    *,
    ticker: str,
    as_of: date,
    identity: dict[str, Any],
    facts: dict[str, Any],
    submissions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    warnings: list[str] = []
    namespaces = facts.get("facts") if isinstance(facts.get("facts"), dict) else {}
    us_gaap = namespaces.get("us-gaap") if isinstance(namespaces.get("us-gaap"), dict) else {}
    dei_index, report_warnings = _report_period_index(facts, as_of)
    warnings.extend(report_warnings)
    submissions_index: dict[str, dict[str, Any]] = {}
    if submissions is not None:
        submissions_index, submissions_warnings = _submissions_period_index(submissions, as_of)
        warnings.extend(submissions_warnings)
    report_index = _merge_report_indexes(dei_index, submissions_index, warnings)
    if report_index:
        warnings = [item for item in warnings if item != "report_period_metadata_missing"]
    elif "report_period_metadata_missing" not in warnings:
        warnings.append("report_period_metadata_missing")

    revenue = _concept_book(us_gaap, REVENUE_CONCEPTS, as_of, report_index)
    operating_income = _concept_book(us_gaap, OPERATING_INCOME_CONCEPTS, as_of, report_index)
    net_income = _concept_book(us_gaap, NET_INCOME_CONCEPTS, as_of, report_index)
    ocf = _concept_book(us_gaap, OCF_CONCEPTS, as_of, report_index)
    capex = _concept_book(us_gaap, CAPEX_CONCEPTS, as_of, report_index)
    for book in (revenue, operating_income, net_income, ocf, capex):
        warnings.extend(book["warnings"])

    period_ends, period_warnings = _collect_period_ends(revenue, operating_income, net_income, ocf, capex)
    warnings.extend(period_warnings)
    quarters: list[dict[str, Any]] = []
    for period in period_ends[:MAX_QUARTERS]:
        if period.get("kind") == "start_conflict":
            continue
        row = _quarter_row(
            period=period,
            revenue=revenue,
            operating_income=operating_income,
            net_income=net_income,
            ocf=ocf,
            capex=capex,
        )
        quarters.append(row)

    receipts = _receipts_from_quarters(quarters)
    measured_quarters = sum(1 for row in quarters if row.get("any_measured") is True)
    if measured_quarters >= MIN_TARGET_QUARTERS and all(
        row["revenue"]["status"] == FIELD_MEASURED and row["net_income"]["status"] == FIELD_MEASURED
        for row in quarters[:MIN_TARGET_QUARTERS]
    ):
        status = STATUS_OK
        reason = None
    elif measured_quarters:
        status = STATUS_PARTIAL
        reason = "partial_measured_coverage"
    else:
        status = STATUS_UNAVAILABLE
        reason = "no_measured_quarterly_drivers"

    if len(quarters) < MIN_TARGET_QUARTERS:
        warnings.append("fewer_than_eight_quarters")
    if any(row.get("derived") for row in quarters):
        warnings.append("derived_quarters_present")

    return {
        **_envelope(audience=AUDIENCE_OPERATOR, as_of=as_of.isoformat(), status=status, reason=reason),
        "ok": status in {STATUS_OK, STATUS_PARTIAL},
        "authorized": True,
        "authorization": "injected_scope",
        "ticker": ticker,
        "identity": {
            "ticker": ticker,
            "cik": identity.get("cik"),
            "sec_name": identity.get("sec_name"),
            "entity_name": identity.get("sec_name"),
            "cik_source": "compact/cik_map.csv",
            "identity_basis": "latest_known_cik_map",
            "historical_pit": False,
            "how": identity.get("how"),
            "mapping_strength": "strong",
            "status": FIELD_MEASURED,
        },
        "quarters": quarters,
        "quarter_count": len(quarters),
        "max_quarters": MAX_QUARTERS,
        "receipts": receipts,
        "vintage": VINTAGE,
        "pit_certified": False,
        "pit_eligible": False,
        "backtest_eligible": False,
        "consensus": None,
        "recommendation": None,
        "valuation": None,
        "alpha": None,
        "promotion": False,
        "warnings": _unique(warnings),
        "caveats": list(GLOBAL_CAVEATS),
        "provenance": {
            "source_id": "sec_companyfacts_zip",
            "abspath_omitted": True,
            "forms": sorted(ORIGINAL_QUARTER_FORMS | ORIGINAL_ANNUAL_FORMS),
            "filed_cutoff": as_of.isoformat(),
            "taxonomy": "us-gaap",
            "original_print_preferred": True,
            "later_restatement_leakage": False,
            "report_end_source": _report_end_source(dei_index, submissions_index),
            "availability_clock": "filingDate_date_only_and_acceptanceDateTime_intraday",
            "pit_eligible": False,
            "backtest_eligible": False,
        },
    }


def _concept_book(
    us_gaap: dict[str, Any],
    concepts: tuple[str, ...],
    as_of: date,
    report_index: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    warnings: list[str] = []
    quarterly: dict[tuple[str, str], dict[str, Any]] = {}
    ytd_h1: dict[tuple[str, str], dict[str, Any]] = {}
    ytd_9m: dict[tuple[str, str], dict[str, Any]] = {}
    annual: dict[tuple[str, str], dict[str, Any]] = {}
    unit_conflict = False
    for concept in concepts:
        collected = _collect_concept_points(us_gaap, concept, as_of, report_index)
        warnings.extend(collected["warnings"])
        if collected["unit_mismatch"]:
            unit_conflict = True
            warnings.append(f"{concept}_unit_mismatch")
        _merge_period_map(quarterly, collected["quarterly"], concept, warnings)
        _merge_period_map(ytd_h1, collected["ytd_h1"], concept, warnings)
        _merge_period_map(ytd_9m, collected["ytd_9m"], concept, warnings)
        _merge_period_map(annual, collected["annual"], concept, warnings)
    return {
        "concepts": concepts,
        "quarterly": quarterly,
        "ytd_h1": ytd_h1,
        "ytd_9m": ytd_9m,
        "annual": annual,
        "unit_conflict": unit_conflict,
        "warnings": warnings,
    }


def _merge_period_map(
    dest: dict[tuple[str, str], dict[str, Any]],
    incoming: dict[tuple[str, str], dict[str, Any]],
    concept: str,
    warnings: list[str],
) -> None:
    for key, point in incoming.items():
        existing = dest.get(key)
        if existing is None:
            dest[key] = point
            continue
        if existing.get("status") == FIELD_CONFLICT or point.get("status") == FIELD_CONFLICT:
            dest[key] = _conflict_point("alias_or_period_conflict", concept, existing)
            warnings.append("alias_same_period_conflict")
            continue
        if existing.get("raw") != point.get("raw"):
            dest[key] = _conflict_point("alias_same_period_conflict", concept, existing)
            warnings.append("alias_same_period_conflict")
            continue
        # Same value: keep the higher-priority alias already stored.


def _collect_concept_points(
    us_gaap: dict[str, Any],
    concept: str,
    as_of: date,
    report_index: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    warnings: list[str] = []
    empty = {
        "quarterly": {},
        "ytd_h1": {},
        "ytd_9m": {},
        "annual": {},
        "unit_mismatch": False,
        "warnings": warnings,
    }
    payload = us_gaap.get(concept)
    if not isinstance(payload, dict):
        return empty
    rows, mismatch = _unit_rows(payload, as_of)
    if mismatch:
        empty["unit_mismatch"] = True
    if not rows:
        if mismatch:
            warnings.append(f"{concept}_usd_unit_missing")
        return empty
    if len(rows) > MAX_FACT_ROWS:
        warnings.append(f"{concept}_too_many_rows")
        empty["warnings"] = warnings
        empty["unit_mismatch"] = mismatch
        return empty

    quarterly_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    ytd_h1_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    ytd_9m_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    annual_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    later_groups: dict[tuple[str, str, str], list[dict[str, Any]]] = {}

    for raw in rows:
        parsed = _parse_duration_point(raw, concept=concept, as_of=as_of)
        if parsed is None:
            if _looks_impossible(raw, as_of):
                warnings.append("impossible_fiscal_dates_rejected")
            continue
        kind = parsed["duration_kind"]
        key = (parsed["start"], parsed["end"])
        original = _is_original_print(parsed, report_index)
        if not original and parsed["form"] in {"10-Q", "10-K"} and parsed["accn"] not in report_index:
            warnings.append("report_period_metadata_missing")
        if original and kind == "quarter" and parsed["form"] in ORIGINAL_QUARTER_FORMS:
            quarterly_groups.setdefault(key, []).append(parsed)
        elif original and kind == "quarter" and parsed["form"] in ORIGINAL_ANNUAL_FORMS:
            quarterly_groups.setdefault(key, []).append(parsed)
        elif original and kind == "ytd_h1" and parsed["form"] in ORIGINAL_QUARTER_FORMS:
            ytd_h1_groups.setdefault(key, []).append(parsed)
        elif original and kind == "ytd_9m" and parsed["form"] in ORIGINAL_QUARTER_FORMS:
            ytd_9m_groups.setdefault(key, []).append(parsed)
        elif original and kind == "annual" and parsed["form"] in ORIGINAL_ANNUAL_FORMS:
            annual_groups.setdefault(key, []).append(parsed)
        else:
            later_groups.setdefault((parsed["start"], parsed["end"], kind), []).append(parsed)

    quarterly = _enrich_original_map(
        _select_original_map(quarterly_groups, later_groups, "quarter", warnings), report_index
    )
    ytd_h1 = _enrich_original_map(_select_original_map(ytd_h1_groups, later_groups, "ytd_h1", warnings), report_index)
    ytd_9m = _enrich_original_map(_select_original_map(ytd_9m_groups, later_groups, "ytd_9m", warnings), report_index)
    annual = _enrich_original_map(_select_original_map(annual_groups, later_groups, "annual", warnings), report_index)
    return {
        "quarterly": quarterly,
        "ytd_h1": ytd_h1,
        "ytd_9m": ytd_9m,
        "annual": annual,
        "unit_mismatch": mismatch,
        "warnings": warnings,
    }


def _report_period_index(facts: dict[str, Any], as_of: date) -> tuple[dict[str, dict[str, Any]], list[str]]:
    warnings: list[str] = []
    namespaces = facts.get("facts") if isinstance(facts.get("facts"), dict) else {}
    dei = namespaces.get("dei") if isinstance(namespaces.get("dei"), dict) else {}
    payload = dei.get("DocumentPeriodEndDate")
    if not isinstance(payload, dict):
        return {}, ["report_period_metadata_missing"]
    units = payload.get("units")
    if not isinstance(units, dict) or not units:
        return {}, ["report_period_metadata_missing"]
    grouped: dict[str, list[dict[str, Any]]] = {}
    for unit_rows in units.values():
        if not isinstance(unit_rows, list):
            continue
        for raw in unit_rows:
            if not isinstance(raw, dict):
                continue
            filed = _parse_fact_date(raw.get("filed"))
            if filed is None or filed > as_of:
                continue
            accn = str(raw.get("accn") or "").strip()
            if not accn or not ACCN_RE.fullmatch(accn):
                continue
            report_end = _parse_fact_date(raw.get("val"))
            if report_end is None:
                warnings.append("dei_report_end_value_invalid")
                continue
            fy_raw = raw.get("fy")
            try:
                fy = int(fy_raw) if fy_raw is not None and str(fy_raw).strip() != "" else None
            except (TypeError, ValueError):
                fy = None
            grouped.setdefault(accn, []).append(
                {
                    "report_end": report_end.isoformat(),
                    "fy": fy,
                    "fp": str(raw.get("fp") or "").strip().upper(),
                    "form": str(raw.get("form") or "").strip(),
                    "filed": filed.isoformat(),
                    "accn": accn,
                }
            )
    index: dict[str, dict[str, Any]] = {}
    for accn, rows in grouped.items():
        ends = {row["report_end"] for row in rows}
        fys = {row["fy"] for row in rows}
        fps = {row["fp"] for row in rows}
        forms = {row["form"] for row in rows}
        if len(ends) != 1 or len(fys) != 1 or len(fps) != 1 or len(forms) != 1:
            warnings.append("report_period_metadata_conflict")
            continue
        chosen = rows[0]
        if chosen["fy"] is None or not chosen["fp"] or chosen["form"] not in {"10-Q", "10-K"}:
            warnings.append("report_period_metadata_incomplete")
            continue
        index[accn] = chosen
    if not index:
        warnings.append("report_period_metadata_missing")
    return index, _unique(warnings)


def _is_original_print(point: dict[str, Any], report_index: dict[str, dict[str, Any]]) -> bool:
    meta = report_index.get(str(point.get("accn") or ""))
    if not isinstance(meta, dict):
        return False
    if point.get("end") != meta.get("report_end"):
        return False
    if point.get("form") != meta.get("form"):
        return False
    if point.get("filed") != meta.get("filed"):
        return False
    if meta.get("fy") is not None and point.get("fy") != meta.get("fy"):
        return False
    if meta.get("fp") and point.get("fp") != meta.get("fp"):
        return False
    form = point["form"]
    fp = point["fp"]
    kind = point["duration_kind"]
    if form == "10-Q" and kind in {"quarter", "ytd_h1", "ytd_9m"} and fp in {"Q1", "Q2", "Q3"}:
        return True
    if form == "10-K" and kind == "annual" and fp == "FY":
        return True
    if form == "10-K" and kind == "quarter" and fp in {"FY", "Q4"}:
        return True
    return False


def _report_end_source(dei_index: dict[str, dict[str, Any]], submissions_index: dict[str, dict[str, Any]]) -> str:
    if dei_index and submissions_index:
        return "dei_DocumentPeriodEndDate_and_sec_submissions_reportDate"
    if submissions_index:
        return "sec_submissions_reportDate"
    return "dei_DocumentPeriodEndDate"


def _merge_report_indexes(
    dei_index: dict[str, dict[str, Any]],
    submissions_index: dict[str, dict[str, Any]],
    warnings: list[str],
) -> dict[str, dict[str, Any]]:
    if not submissions_index:
        return dei_index
    if not dei_index:
        return submissions_index
    merged: dict[str, dict[str, Any]] = {}
    for accn in set(dei_index) | set(submissions_index):
        dei_row = dei_index.get(accn)
        sub_row = submissions_index.get(accn)
        if dei_row and sub_row:
            if (
                dei_row.get("report_end") != sub_row.get("report_end")
                or dei_row.get("form") != sub_row.get("form")
                or dei_row.get("filed") != sub_row.get("filed")
            ):
                warnings.append("report_period_metadata_conflict")
                continue
            row = dict(dei_row)
            row["submissions_report_end"] = sub_row.get("report_end")
            row["accepted_at"] = sub_row.get("accepted_at")
            row["availability_date_only"] = sub_row.get("availability_date_only")
            row["availability_intraday"] = sub_row.get("availability_intraday")
            row["availability_basis"] = sub_row.get("availability_basis")
            row["source"] = "dei_and_submissions"
            merged[accn] = row
            continue
        merged[accn] = dict(dei_row or sub_row or {})
    return merged


def _submissions_period_index(submissions: dict[str, Any], as_of: date) -> tuple[dict[str, dict[str, Any]], list[str]]:
    warnings: list[str] = []
    filings = submissions.get("filings") if isinstance(submissions.get("filings"), dict) else {}
    recent = filings.get("recent") if isinstance(filings.get("recent"), dict) else {}
    grouped: dict[str, list[dict[str, Any]]] = {}
    rows = _submissions_rows(recent)
    if len(rows) > MAX_SUBMISSIONS_ROWS:
        return {}, ["submissions_too_many_rows"]
    for raw in rows:
        form = str(raw.get("form") or "").strip()
        if form in {"10-Q/A", "10-K/A"}:
            warnings.append("submissions_revision_ignored")
            continue
        if form not in {"10-Q", "10-K"}:
            continue
        filed = _parse_fact_date(raw.get("filingDate"))
        if filed is None or filed > as_of:
            continue
        accn = str(raw.get("accessionNumber") or "").strip()
        if not accn or not ACCN_RE.fullmatch(accn):
            continue
        report_end = _parse_fact_date(raw.get("reportDate"))
        if report_end is None:
            warnings.append("submissions_report_date_missing")
            continue
        accepted = _parse_acceptance(raw.get("acceptanceDateTime"))
        if accepted is None:
            if raw.get("acceptanceDateTime") in (None, ""):
                warnings.append("submissions_acceptance_missing")
            else:
                warnings.append("submissions_acceptance_invalid")
            continue
        grouped.setdefault(accn, []).append(
            {
                "report_end": report_end.isoformat(),
                "fy": None,
                "fp": "",
                "form": form,
                "filed": filed.isoformat(),
                "accepted_at": accepted,
                "availability_date_only": filed.isoformat(),
                "availability_intraday": accepted,
                "availability_basis": "intraday_acceptance" if accepted else "date_only_filing",
                "accn": accn,
                "source": "sec_submissions_reportDate",
                "pit_eligible": False,
                "backtest_eligible": False,
            }
        )
    index: dict[str, dict[str, Any]] = {}
    for accn, items in grouped.items():
        ends = {row["report_end"] for row in items}
        forms = {row["form"] for row in items}
        filed_dates = {row["filed"] for row in items}
        accepted_times = {row.get("accepted_at") for row in items}
        if len(ends) != 1 or len(forms) != 1 or len(filed_dates) != 1 or len(accepted_times) != 1:
            warnings.append("report_period_metadata_conflict")
            continue
        index[accn] = items[0]
    if not index:
        warnings.append("report_period_metadata_missing")
    return index, _unique(warnings)


def _submissions_rows(recent: dict[str, Any]) -> list[dict[str, Any]]:
    accessions = recent.get("accessionNumber")
    if not isinstance(accessions, list):
        return []
    rows: list[dict[str, Any]] = []
    for idx, accn in enumerate(accessions):
        row = {"accessionNumber": accn}
        for key in ("form", "filingDate", "reportDate", "acceptanceDateTime"):
            values = recent.get(key)
            row[key] = values[idx] if isinstance(values, list) and idx < len(values) else None
        rows.append(row)
    return rows


def _select_original_map(
    groups: dict[tuple[str, str], list[dict[str, Any]]],
    later_groups: dict[tuple[str, str, str], list[dict[str, Any]]],
    kind: str,
    warnings: list[str],
) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for key, rows in groups.items():
        chosen = _pick_original(rows)
        if chosen.get("status") == FIELD_CONFLICT:
            out[key] = chosen
            warnings.append("original_period_conflict")
            continue
        earliest = chosen.get("filed")
        later = [item for item in rows if item.get("filed") != earliest]
        later.extend(later_groups.get((key[0], key[1], kind), []))
        later_values = {item["raw"] for item in later if item.get("raw") is not None}
        if later_values and chosen.get("raw") not in later_values:
            chosen = dict(chosen)
            chosen["later_restatement_seen"] = True
            warnings.append("later_restatement_ignored")
        elif later:
            chosen = dict(chosen)
            chosen["later_comparative_seen"] = True
        out[key] = chosen
    return out


def _pick_original(rows: list[dict[str, Any]]) -> dict[str, Any]:
    earliest_filed = min(item["filed"] for item in rows)
    original_rows = [item for item in rows if item["filed"] == earliest_filed]
    values = {item["raw"] for item in original_rows}
    if len(values) > 1:
        return _conflict_point("original_period_conflict", original_rows[0]["concept"], original_rows[0])
    chosen = min(original_rows, key=lambda item: (item["accn"], item["form"]))
    point = dict(chosen)
    point["status"] = FIELD_MEASURED
    point["original"] = True
    point["derived"] = False
    point["derivation"] = None
    return point


def _collect_period_ends(*books: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    periods: dict[tuple[str, str, str], dict[str, Any]] = {}
    warnings: list[str] = []

    def _keep(end: str, fp: str, row: dict[str, Any]) -> None:
        fy_key = str(row.get("fy") if row.get("fy") is not None else "")
        key = (fy_key, fp, end)
        current = periods.get(key)
        if current is None:
            periods[key] = row
            return
        if current.get("start") != row.get("start"):
            conflict = dict(current)
            conflict["kind"] = "start_conflict"
            periods[key] = conflict
            warnings.append("period_start_conflict")
            return
        if current.get("kind") == "start_conflict":
            return
        rank = {"reported_quarter": 3, "derived_q4": 2, "ytd_h1_window": 1, "ytd_9m_window": 1}
        if rank.get(str(row.get("kind")), 0) > rank.get(str(current.get("kind")), 0):
            periods[key] = row

    for book in books:
        for (start, end), point in book["quarterly"].items():
            fp = str(point.get("fp") or "")
            fiscal_period = fp if fp in {"Q1", "Q2", "Q3", "Q4"} else _infer_quarter_label(book, start, end)
            if fiscal_period not in {"Q1", "Q2", "Q3", "Q4"}:
                days = (date.fromisoformat(end) - date.fromisoformat(start)).days
                if QUARTER_MIN_DAYS <= days <= QUARTER_MAX_DAYS:
                    fiscal_period = "Q4" if _looks_like_q4(books, start, end) else ""
            if fiscal_period not in {"Q1", "Q2", "Q3", "Q4"}:
                continue
            fy = point.get("fy") if isinstance(point.get("fy"), int) else None
            _keep(
                end,
                fiscal_period,
                {
                    "start": start,
                    "end": end,
                    "fp": fiscal_period,
                    "fy": fy,
                    "kind": "reported_quarter",
                },
            )
        for (start, end), point in book["ytd_h1"].items():
            fy = point.get("fy") if isinstance(point.get("fy"), int) else None
            q_start = _quarter_start_from_ytd(books, start, end, "Q2")
            if q_start is None:
                continue
            _keep(
                end,
                "Q2",
                {"start": q_start, "end": end, "fp": "Q2", "fy": fy, "kind": "ytd_h1_window"},
            )
        for (start, end), point in book["ytd_9m"].items():
            fy = point.get("fy") if isinstance(point.get("fy"), int) else None
            q_start = _quarter_start_from_ytd(books, start, end, "Q3")
            if q_start is None:
                continue
            _keep(
                end,
                "Q3",
                {"start": q_start, "end": end, "fp": "Q3", "fy": fy, "kind": "ytd_9m_window"},
            )
        for (start, end), point in book["annual"].items():
            q4 = _q4_window(book, start, end)
            if q4 is None:
                continue
            fy = point.get("fy") if isinstance(point.get("fy"), int) else None
            _keep(
                q4["end"],
                "Q4",
                {
                    "start": q4["start"],
                    "end": q4["end"],
                    "fp": "Q4",
                    "fy": fy,
                    "kind": "derived_q4",
                    "fy_start": start,
                    "fy_end": end,
                },
            )
    ordered = sorted(
        (item for item in periods.values() if item.get("kind") != "start_conflict"),
        key=lambda item: (item["end"], item["start"]),
        reverse=True,
    )
    return ordered, _unique(warnings)


def _looks_like_q4(books: tuple[dict[str, Any], ...] | list[dict[str, Any]], start: str, end: str) -> bool:
    for book in books:
        for annual_start, annual_end in book["annual"]:
            q4 = _q4_window(book, annual_start, annual_end)
            if q4 and q4["start"] == start and q4["end"] == end:
                return True
    return False


def _quarter_start_from_ytd(
    books: tuple[dict[str, Any], ...] | list[dict[str, Any]], fy_start: str, ytd_end: str, fp: str
) -> str | None:
    for book in books:
        if fp == "Q2":
            for (start, end), point in book["quarterly"].items():
                if start == fy_start and str(point.get("fp") or "") in {"Q1", ""}:
                    nxt = _next_day(end)
                    if nxt and nxt <= ytd_end:
                        return nxt
        if fp == "Q3":
            for (start, end), point in book["ytd_h1"].items():
                if start == fy_start:
                    nxt = _next_day(end)
                    if nxt and nxt <= ytd_end:
                        return nxt
            q1_end = None
            for (start, end), point in book["quarterly"].items():
                if start == fy_start and str(point.get("fp") or "") == "Q1":
                    q1_end = end
                    break
            if q1_end is None:
                continue
            q2_start = _next_day(q1_end)
            if q2_start is None:
                continue
            for (start, end), point in book["quarterly"].items():
                if start == q2_start and str(point.get("fp") or "") == "Q2" and end < ytd_end:
                    nxt = _next_day(end)
                    if nxt:
                        return nxt
    return None


def _infer_quarter_label(book: dict[str, Any], start: str, end: str) -> str:
    for annual_start, annual_end in book["annual"]:
        if start == annual_start:
            return "Q1"
        q4 = _q4_window(book, annual_start, annual_end)
        if q4 and q4["start"] == start and q4["end"] == end:
            return "Q4"
    return ""


def _q4_window(book: dict[str, Any], fy_start: str, fy_end: str) -> dict[str, str] | None:
    q3_end = None
    for (start, end), point in book["quarterly"].items():
        if point.get("fp") in {"Q3", "FY"} and _q3_belongs_to_fy(book, start, end, fy_start, fy_end):
            q3_end = end
            break
    if q3_end is None:
        for (start, end), _point in book["ytd_9m"].items():
            if start == fy_start and _nine_month_belongs_to_fy(start, end, fy_start, fy_end):
                q3_end = end
                break
    if q3_end is None:
        return None
    q4_start = _next_day(q3_end)
    if q4_start is None or q4_start > fy_end:
        return None
    days = (date.fromisoformat(fy_end) - date.fromisoformat(q4_start)).days
    if days < QUARTER_MIN_DAYS or days > QUARTER_MAX_DAYS:
        return None
    return {"start": q4_start, "end": fy_end}


def _q3_belongs_to_fy(book: dict[str, Any], q3_start: str, q3_end: str, fy_start: str, fy_end: str) -> bool:
    if q3_start <= fy_start or q3_end >= fy_end:
        return False
    if _nine_month_belongs_to_fy(fy_start, q3_end, fy_start, fy_end) and (fy_start, q3_end) in book["ytd_9m"]:
        return True
    q1 = _find_original_quarter(book, fy_start, "Q1")
    if q1 is None:
        return False
    q2_start = _next_day(str(q1.get("end") or ""))
    if q2_start is None:
        return False
    q2_end = None
    for (start, end), point in book["quarterly"].items():
        if start == q2_start and point.get("fp") == "Q2" and point.get("status") == FIELD_MEASURED:
            q2_end = end
            break
    if q2_end is None:
        return False
    return _next_day(q2_end) == q3_start


def _nine_month_belongs_to_fy(start: str, end: str, fy_start: str, fy_end: str) -> bool:
    if start != fy_start or end >= fy_end:
        return False
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days
    return YTD_9M_MIN_DAYS <= days <= YTD_9M_MAX_DAYS


def _find_original_quarter(book: dict[str, Any], start: str, fp: str) -> dict[str, Any] | None:
    for (row_start, _end), point in book["quarterly"].items():
        if row_start == start and point.get("fp") == fp and point.get("status") == FIELD_MEASURED:
            return point
    return None


def _quarter_row(
    *,
    period: dict[str, Any],
    revenue: dict[str, Any],
    operating_income: dict[str, Any],
    net_income: dict[str, Any],
    ocf: dict[str, Any],
    capex: dict[str, Any],
) -> dict[str, Any]:
    start = period["start"]
    end = period["end"]
    fp = period["fp"]
    fy = period.get("fy")
    rev = _driver_for_period(revenue, start, end, fp, fy)
    oi = _driver_for_period(operating_income, start, end, fp, fy)
    ni = _driver_for_period(net_income, start, end, fp, fy)
    cash = _driver_for_period(ocf, start, end, fp, fy)
    spend = _driver_for_period(capex, start, end, fp, fy)
    margin = _operating_margin(oi, rev)
    drivers = {
        "revenue": rev,
        "operating_income": oi,
        "operating_margin": margin,
        "net_income": ni,
        "operating_cash_flow": cash,
        "capex": spend,
    }
    derived = any(isinstance(field, dict) and field.get("derived") is True for field in drivers.values())
    any_measured = any(isinstance(field, dict) and field.get("status") == FIELD_MEASURED for field in drivers.values())
    return {
        "fiscal_year": period.get("fy"),
        "fiscal_period": fp,
        "start": start,
        "end": end,
        "derived": derived,
        "any_measured": any_measured,
        **drivers,
    }


def _driver_for_period(book: dict[str, Any], start: str, end: str, fp: str, fy: Any) -> dict[str, Any]:
    if book.get("unit_conflict"):
        return _field_from_point(_invalid_unit_point("unit_conflict"), raw_unit=USD_UNIT)
    key = (start, end)
    reported = book["quarterly"].get(key)
    if reported is not None:
        if not _fiscal_labels_match(reported, fp, fy):
            return _unmeasured_field("fiscal_label_mismatch")
        return _field_from_point(reported, raw_unit=USD_UNIT)
    if fp == "Q1":
        return _unmeasured_field("original_quarterly_fact_unavailable")
    if fp in {"Q2", "Q3"}:
        derived = _derive_from_ytd(book, start, end, fp, fy)
        if derived is not None:
            return derived
        ytd_present = _ytd_covers_end(book, end, fp)
        if ytd_present:
            return _unmeasured_field("ytd_flow_not_a_quarter")
        return _unmeasured_field("original_quarterly_fact_unavailable")
    if fp == "Q4":
        derived = _derive_q4(book, start, end)
        if derived is not None:
            return derived
        return _unmeasured_field("q4_derivation_unavailable")
    return _unmeasured_field("original_quarterly_fact_unavailable")


def _ytd_covers_end(book: dict[str, Any], end: str, fp: str) -> bool:
    source = book["ytd_h1"] if fp == "Q2" else book["ytd_9m"]
    return any(period_end == end for _start, period_end in source)


def _derive_from_ytd(book: dict[str, Any], start: str, end: str, fp: str, fy: Any = None) -> dict[str, Any] | None:
    ytd_map = book["ytd_h1"] if fp == "Q2" else book["ytd_9m"]
    ytd = None
    for (ytd_start, ytd_end), point in ytd_map.items():
        if ytd_end == end:
            ytd = point
            fy_start = ytd_start
            break
    else:
        return None
    if fy is not None and ytd.get("fy") != fy:
        return None
    expected_fp = "Q2" if fp == "Q2" else "Q3"
    if str(ytd.get("fp") or "") not in {expected_fp, ""}:
        return None
    if ytd.get("status") != FIELD_MEASURED:
        return _field_from_point(ytd, raw_unit=USD_UNIT)
    prior = _prior_stub(book, fy_start, start, fp)
    if prior is None or prior.get("status") != FIELD_MEASURED:
        return None
    if fy is not None and prior.get("fy") not in {fy, None} and prior.get("derived") is not True:
        return None
    if str(prior.get("concept") or "") != str(ytd.get("concept") or ""):
        return None
    if prior.get("unit") != ytd.get("unit") or prior.get("unit") != USD_UNIT:
        return _field_from_point(_conflict_point("unit_conflict", ytd.get("concept") or ""), raw_unit=USD_UNIT)
    if ytd.get("start") != fy_start:
        return None
    expected_kind = "ytd_h1" if fp == "Q2" else "ytd_9m"
    if ytd.get("duration_kind") not in {expected_kind, None} and ytd.get("duration_kind") != expected_kind:
        return None
    if _next_day(str(prior.get("end") or "")) != start:
        return None
    if not _coherent_dates(prior.get("filed"), ytd.get("filed")):
        return None
    raw = _subtract_raw(ytd.get("raw"), prior.get("raw"))
    if raw is None:
        return None
    return _derived_field(
        raw=raw,
        label="derived_ytd_minus_prior_same_fiscal_year",
        start=start,
        end=end,
        fp=fp,
        fy=ytd.get("fy"),
        components=[prior, ytd],
        concept=str(ytd.get("concept") or ""),
    )


def _prior_stub(book: dict[str, Any], fy_start: str, quarter_start: str, fp: str) -> dict[str, Any] | None:
    prior_end = _prev_day(quarter_start)
    if fp == "Q2":
        if prior_end is not None:
            q1 = book["quarterly"].get((fy_start, prior_end))
            if q1 is not None:
                return q1
        for (start, _end), point in book["quarterly"].items():
            if start == fy_start and str(point.get("fp") or "") == "Q1":
                return point
        return None
    if prior_end is None:
        return None
    h1 = book["ytd_h1"].get((fy_start, prior_end))
    if h1 is not None:
        return h1
    q1 = None
    q2 = None
    for (start, end), point in book["quarterly"].items():
        if start == fy_start and point.get("fp") == "Q1":
            q1 = point
        if end == prior_end and point.get("fp") == "Q2":
            q2 = point
    if q1 and q2 and q1.get("status") == FIELD_MEASURED and q2.get("status") == FIELD_MEASURED:
        if str(q1.get("concept") or "") != str(q2.get("concept") or ""):
            return None
        if q1.get("unit") != q2.get("unit") or q1.get("unit") != USD_UNIT:
            return None
        if _next_day(str(q1.get("end") or "")) != str(q2.get("start") or ""):
            return None
        total = _add_raw(q1.get("raw"), q2.get("raw"))
        if total is None:
            return None
        stub = dict(q2)
        stub["raw"] = total
        stub["start"] = fy_start
        stub["end"] = prior_end
        stub["concept"] = q1.get("concept")
        stub["unit"] = USD_UNIT
        stub["filed"] = max(str(q1.get("filed") or ""), str(q2.get("filed") or ""))
        stub["derived"] = True
        stub["derivation"] = "q1_plus_q2"
        stub["components"] = [q1, q2]
        stub["accn"] = q2.get("accn")
        stub["form"] = q2.get("form")
        accepted_times = [str(item.get("accepted_at") or "") for item in (q1, q2) if item.get("accepted_at")]
        stub["accepted_at"] = max(accepted_times) if len(accepted_times) == 2 else None
        stub["availability_date_only"] = stub["filed"]
        stub["availability_intraday"] = stub["accepted_at"]
        stub["availability_basis"] = "intraday_acceptance" if stub["accepted_at"] else "date_only_filing"
        return stub
    return None


def _derive_q4(book: dict[str, Any], start: str, end: str) -> dict[str, Any] | None:
    annual_point = None
    fy_start = None
    for (a_start, a_end), point in book["annual"].items():
        if a_end == end:
            annual_point = point
            fy_start = a_start
            break
    if annual_point is None or fy_start is None:
        return None
    if annual_point.get("status") != FIELD_MEASURED:
        return _field_from_point(annual_point, raw_unit=USD_UNIT)
    annual_fy = annual_point.get("fy")
    q1 = _quarter_or_derived(book, fy_start, None, "Q1", annual_fy)
    q2 = _quarter_or_derived(book, fy_start, None, "Q2", annual_fy)
    q3 = _quarter_or_derived(book, fy_start, None, "Q3", annual_fy)
    parts = [q1, q2, q3]
    if any(part is None or part.get("status") != FIELD_MEASURED for part in parts):
        return None
    units = {annual_point.get("unit"), *(part.get("unit") for part in parts if part)}
    tags = {str(annual_point.get("concept") or ""), *(str(part.get("concept") or "") for part in parts if part)}
    if units != {USD_UNIT}:
        return _field_from_point(_conflict_point("unit_conflict", annual_point.get("concept") or ""), raw_unit=USD_UNIT)
    if len(tags) != 1 or "" in tags:
        return None
    if q1 and q1.get("start") != fy_start:
        return None
    filed_dates = [annual_point.get("filed"), *(part.get("filed") for part in parts if part)]
    if not _coherent_q4_dates(filed_dates):
        return None
    q3_end = q3.get("end") if q3 else None
    if q3_end is None or _next_day(str(q3_end)) != start:
        return None
    total_first_three = Decimal("0")
    for part in parts:
        value = _parse_decimal(part.get("raw") if part else None)
        if value is None:
            return None
        total_first_three += value
    raw = _subtract_raw(annual_point.get("raw"), total_first_three)
    if raw is None:
        return None
    field = _derived_field(
        raw=raw,
        label="derived_q4_annual_minus_first_three",
        start=start,
        end=end,
        fp="Q4",
        fy=annual_point.get("fy"),
        components=[annual_point, q1, q2, q3],
        concept=str(annual_point.get("concept") or ""),
    )
    field["derivation_basis"] = "annual_minus_first_three"
    nine = None
    q3_end = str(q3.get("end") or "")
    for (ytd_start, ytd_end), point in book["ytd_9m"].items():
        if ytd_start == fy_start and ytd_end == q3_end and point.get("status") == FIELD_MEASURED:
            nine = point
            break
    if nine is not None and str(nine.get("concept") or "") == str(annual_point.get("concept") or ""):
        alternate = _subtract_raw(annual_point.get("raw"), nine.get("raw"))
        if alternate is not None:
            residual = raw - alternate
            provenance = field.get("provenance") if isinstance(field.get("provenance"), dict) else {}
            provenance["derivation_basis"] = "annual_minus_first_three"
            provenance["alternate_basis"] = "annual_minus_nine_month"
            provenance["alternate_raw"] = _json_number(alternate)
            provenance["rounding_residual_raw"] = _json_number(residual)
            provenance["method_switched"] = False
            field["provenance"] = provenance
            if residual != 0:
                field.setdefault("warnings", []).append("source_rounding_residual_vs_nine_month")
    return field


def _quarter_or_derived(
    book: dict[str, Any],
    fy_start: str,
    _unused: str | None,
    fp: str,
    fy: Any = None,
) -> dict[str, Any] | None:
    q1_end = None
    for (start, end), point in book["quarterly"].items():
        if start != fy_start:
            continue
        if point.get("fp") in {"FY", "Q4"}:
            return None
        if point.get("fp") != "Q1":
            continue
        if fy is not None and point.get("fy") != fy:
            return None
        q1_end = end
        if fp == "Q1" and point.get("status") == FIELD_MEASURED:
            return _quarter_component(point, start, end)
    if fp == "Q1":
        return None
    expected_start = None
    if fp == "Q2" and q1_end:
        expected_start = _next_day(q1_end)
    elif fp == "Q3":
        q2 = _quarter_or_derived(book, fy_start, None, "Q2", fy)
        if q2 and q2.get("end"):
            expected_start = _next_day(str(q2["end"]))
    if expected_start:
        for (start, end), point in book["quarterly"].items():
            if start != expected_start:
                continue
            if point.get("fp") in {"FY", "Q4"}:
                return None
            if point.get("fp") != fp:
                continue
            if fy is not None and point.get("fy") != fy:
                return None
            return _quarter_component(point, start, end)
    source = book["ytd_h1"] if fp == "Q2" else book["ytd_9m"]
    for (start, end), point in source.items():
        if start != fy_start:
            continue
        if fy is not None and point.get("fy") != fy:
            return None
        q_start = expected_start
        if q_start is None and fp == "Q2":
            q1 = _quarter_or_derived(book, fy_start, None, "Q1", fy)
            if q1 and q1.get("end"):
                q_start = _next_day(str(q1["end"]))
        if q_start:
            derived = _derive_from_ytd(book, q_start, end, fp, fy)
            if derived and derived.get("status") == FIELD_MEASURED:
                derived["unit"] = USD_UNIT
                derived["end"] = end
                derived["start"] = q_start
                provenance = derived.get("provenance") if isinstance(derived.get("provenance"), dict) else {}
                derived["filed"] = provenance.get("filed")
                derived["accepted_at"] = provenance.get("accepted_at")
                derived["availability_date_only"] = provenance.get("availability_date_only")
                derived["availability_intraday"] = provenance.get("availability_intraday")
                derived["availability_basis"] = provenance.get("availability_basis")
                derived["concept"] = provenance.get("tag")
                derived["accn"] = provenance.get("accn")
                derived["form"] = provenance.get("form")
                derived["fy"] = provenance.get("fy")
                derived["fp"] = provenance.get("fp")
                return derived
    return None


def _quarter_component(point: dict[str, Any], start: str, end: str) -> dict[str, Any]:
    field = _field_from_point(point, raw_unit=USD_UNIT)
    field["unit"] = point.get("unit") or USD_UNIT
    field["filed"] = point.get("filed")
    field["accepted_at"] = point.get("accepted_at")
    field["availability_date_only"] = point.get("availability_date_only") or point.get("filed")
    field["availability_intraday"] = point.get("availability_intraday") or point.get("accepted_at")
    field["availability_basis"] = point.get("availability_basis") or "date_only_filing"
    field["end"] = end
    field["start"] = start
    field["concept"] = point.get("concept")
    field["accn"] = point.get("accn")
    field["form"] = point.get("form")
    field["fy"] = point.get("fy")
    field["fp"] = point.get("fp")
    return field


def _operating_margin(operating_income: dict[str, Any], revenue: dict[str, Any]) -> dict[str, Any]:
    if operating_income.get("status") != FIELD_MEASURED or revenue.get("status") != FIELD_MEASURED:
        return _unmeasured_field("operating_margin_unavailable", raw_unit="decimal")
    oi_prov = operating_income.get("provenance") if isinstance(operating_income.get("provenance"), dict) else {}
    rev_prov = revenue.get("provenance") if isinstance(revenue.get("provenance"), dict) else {}
    if oi_prov.get("start") != rev_prov.get("start") or oi_prov.get("end") != rev_prov.get("end"):
        return _unmeasured_field("operating_income_and_revenue_not_comparable", raw_unit="decimal")
    if bool(operating_income.get("derived")) != bool(revenue.get("derived")):
        return _unmeasured_field("operating_margin_derivation_mismatch", raw_unit="decimal")
    top = _parse_decimal(operating_income.get("raw"))
    bottom = _parse_decimal(revenue.get("raw"))
    if top is None or bottom is None or bottom == 0:
        return _unmeasured_field("operating_margin_undefined", raw_unit="decimal")
    ratio = top / bottom
    oi_filed = str(oi_prov.get("filed") or "")
    rev_filed = str(rev_prov.get("filed") or "")
    if not _parse_fact_date(oi_filed) or not _parse_fact_date(rev_filed):
        return _unmeasured_field("operating_margin_availability_unknown", raw_unit="decimal")
    availability = max(oi_filed, rev_filed)
    oi_accepted = str(oi_prov.get("accepted_at") or "")
    rev_accepted = str(rev_prov.get("accepted_at") or "")
    accepted_times = [item for item in (oi_accepted, rev_accepted) if item]
    latest_accepted = max(accepted_times) if len(accepted_times) == 2 else None
    availability_basis = "intraday_acceptance" if latest_accepted else "date_only_filing"
    return {
        "status": FIELD_MEASURED,
        "reason": None,
        "raw": _json_number(ratio),
        "raw_unit": "decimal",
        "usd_millions": None,
        "value": _json_number(ratio),
        "derived": bool(operating_income.get("derived") or revenue.get("derived")),
        "derivation": "operating_income/revenue" if operating_income.get("derived") else None,
        "provenance": {
            "formula": "OperatingIncomeLoss/Revenue",
            "start": rev_prov.get("start"),
            "end": rev_prov.get("end"),
            "filed": availability,
            "availability_filed": availability,
            "accepted_at": latest_accepted,
            "availability_date_only": availability,
            "availability_intraday": latest_accepted,
            "availability_basis": availability_basis,
            "accn": rev_prov.get("accn"),
            "form": rev_prov.get("form"),
            "numerator_tag": oi_prov.get("tag"),
            "denominator_tag": rev_prov.get("tag"),
            "numerator_accn": oi_prov.get("accn"),
            "denominator_accn": rev_prov.get("accn"),
            "numerator_filed": oi_filed,
            "denominator_filed": rev_filed,
            "numerator_accepted_at": oi_accepted or None,
            "denominator_accepted_at": rev_accepted or None,
            "component_accessions": [oi_prov.get("accn"), rev_prov.get("accn")],
            "component_filed": [oi_filed, rev_filed],
            "component_accepted_at": [oi_accepted, rev_accepted],
            "component_tags": [oi_prov.get("tag"), rev_prov.get("tag")],
            "pit_eligible": False,
            "backtest_eligible": False,
        },
        "warnings": ["measured_historical_ratio_not_forecast_margin"],
    }


def _derived_field(
    *,
    raw: Decimal,
    label: str,
    start: str,
    end: str,
    fp: str,
    fy: Any,
    components: list[dict[str, Any]],
    concept: str,
) -> dict[str, Any]:
    legs: list[dict[str, Any]] = []
    for item in components:
        nested = item.get("components") if isinstance(item, dict) else None
        provenance = (
            item.get("provenance") if isinstance(item, dict) and isinstance(item.get("provenance"), dict) else {}
        )
        component_accns = provenance.get("component_accessions")
        if isinstance(nested, list) and nested:
            legs.extend([leg for leg in nested if isinstance(leg, dict)])
        elif isinstance(component_accns, list) and component_accns:
            filed_list = (
                provenance.get("component_filed") if isinstance(provenance.get("component_filed"), list) else []
            )
            tags = provenance.get("component_tags") if isinstance(provenance.get("component_tags"), list) else []
            accepted_list = (
                provenance.get("component_accepted_at")
                if isinstance(provenance.get("component_accepted_at"), list)
                else []
            )
            for idx, accn in enumerate(component_accns):
                legs.append(
                    {
                        "accn": accn,
                        "filed": filed_list[idx]
                        if idx < len(filed_list)
                        else item.get("filed") or provenance.get("filed"),
                        "accepted_at": accepted_list[idx]
                        if idx < len(accepted_list)
                        else item.get("accepted_at") or provenance.get("accepted_at"),
                        "concept": tags[idx] if idx < len(tags) else item.get("concept") or provenance.get("tag"),
                        "form": item.get("form") or provenance.get("form"),
                    }
                )
        elif isinstance(item, dict):
            legs.append(item)
    filed_dates = [str(item.get("filed") or "") for item in legs if item.get("filed")]
    accepted_times = [str(item.get("accepted_at") or "") for item in legs if item.get("accepted_at")]
    accns = [str(item.get("accn") or "") for item in legs if item.get("accn")]
    forms = [str(item.get("form") or "") for item in legs if item.get("form")]
    tags = [str(item.get("concept") or concept) for item in legs]
    latest_filed = max(filed_dates) if filed_dates else None
    latest_accepted = max(accepted_times) if accepted_times and len(accepted_times) == len(legs) else None
    availability_basis = "intraday_acceptance" if latest_accepted else "date_only_filing"
    return {
        "status": FIELD_MEASURED,
        "reason": None,
        "raw": _json_number(raw),
        "raw_unit": USD_UNIT,
        "usd_millions": _to_millions(raw),
        "value": _to_millions(raw),
        "derived": True,
        "derivation": label,
        "unit": USD_UNIT,
        "filed": latest_filed,
        "start": start,
        "end": end,
        "concept": concept,
        "provenance": {
            "taxonomy": "us-gaap",
            "tag": concept,
            "unit": USD_UNIT,
            "start": start,
            "end": end,
            "fy": fy,
            "fp": fp,
            "form": "+".join(_unique(forms)) if forms else None,
            "filed": latest_filed,
            "accepted_at": latest_accepted,
            "availability_date_only": latest_filed,
            "availability_intraday": latest_accepted,
            "availability_basis": availability_basis,
            "accn": accns[0] if accns else None,
            "source": "derived_from_original_filings",
            "derivation": label,
            "derivation_basis": label,
            "component_accessions": accns,
            "component_tags": tags,
            "component_filed": filed_dates,
            "component_accepted_at": accepted_times,
            "original": False,
            "pit_eligible": False,
            "backtest_eligible": False,
        },
        "warnings": [label],
    }


def _field_from_point(point: dict[str, Any], *, raw_unit: str) -> dict[str, Any]:
    status = str(point.get("status") or FIELD_UNMEASURED)
    if status != FIELD_MEASURED:
        field = _unmeasured_field(str(point.get("reason") or status), raw_unit=raw_unit)
        field["status"] = status
        if point.get("concept"):
            field["provenance"] = {"tag": point.get("concept")}
        return field
    raw = _parse_decimal(point.get("raw"))
    if raw is None:
        return _unmeasured_field("unreadable_value", raw_unit=raw_unit)
    millions = _to_millions(raw) if raw_unit == USD_UNIT else None
    return {
        "status": FIELD_MEASURED,
        "reason": None,
        "raw": _json_number(raw),
        "raw_unit": raw_unit,
        "usd_millions": millions,
        "value": millions if raw_unit == USD_UNIT else _json_number(raw),
        "derived": bool(point.get("derived")),
        "derivation": point.get("derivation"),
        "provenance": {
            "taxonomy": "us-gaap",
            "tag": point.get("concept"),
            "unit": point.get("unit") or USD_UNIT,
            "start": point.get("start"),
            "end": point.get("end"),
            "fy": point.get("fy"),
            "fp": point.get("fp"),
            "form": point.get("form"),
            "filed": point.get("filed"),
            "accepted_at": point.get("accepted_at"),
            "availability_date_only": point.get("availability_date_only") or point.get("filed"),
            "availability_intraday": point.get("availability_intraday") or point.get("accepted_at"),
            "availability_basis": point.get("availability_basis") or "date_only_filing",
            "accn": point.get("accn"),
            "frame": point.get("frame"),
            "source": "original_10q_10k",
            "original": True,
            "pit_eligible": False,
            "backtest_eligible": False,
            "later_restatement_seen": bool(point.get("later_restatement_seen")),
            "later_comparative_seen": bool(point.get("later_comparative_seen")),
        },
        "warnings": ["later_restatement_ignored"] if point.get("later_restatement_seen") else [],
    }


def _unmeasured_field(reason: str, *, raw_unit: str = USD_UNIT) -> dict[str, Any]:
    return {
        "status": FIELD_UNMEASURED,
        "reason": reason,
        "raw": None,
        "raw_unit": raw_unit,
        "usd_millions": None,
        "value": None,
        "derived": False,
        "derivation": None,
        "provenance": None,
        "warnings": [],
    }


def _conflict_point(reason: str, concept: str, source: dict[str, Any] | None = None) -> dict[str, Any]:
    point = {
        "status": FIELD_CONFLICT,
        "reason": reason,
        "concept": concept,
        "raw": None,
        "unit": USD_UNIT,
    }
    if isinstance(source, dict):
        for key in ("start", "end", "fp", "fy", "form", "filed", "accn"):
            if source.get(key) is not None:
                point[key] = source.get(key)
    return point


def _invalid_unit_point(reason: str) -> dict[str, Any]:
    return {
        "status": FIELD_INVALID_UNIT,
        "reason": reason,
        "raw": None,
        "unit": None,
    }


def _receipts_from_quarters(quarters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str]] = set()
    receipts: list[dict[str, Any]] = []
    for row in quarters:
        for key in DRIVER_KEYS:
            field = row.get(key)
            if not isinstance(field, dict) or field.get("status") != FIELD_MEASURED:
                continue
            provenance = field.get("provenance") if isinstance(field.get("provenance"), dict) else {}
            accns = provenance.get("component_accessions")
            if isinstance(accns, list) and accns:
                filed_list = (
                    provenance.get("component_filed") if isinstance(provenance.get("component_filed"), list) else []
                )
                tags = provenance.get("component_tags") if isinstance(provenance.get("component_tags"), list) else []
                for idx, accn in enumerate(accns):
                    filed = str(filed_list[idx]) if idx < len(filed_list) else str(provenance.get("filed") or "")
                    tag = str(tags[idx]) if idx < len(tags) else str(provenance.get("tag") or "")
                    item_key = (str(accn), filed, tag)
                    if item_key in seen or not accn:
                        continue
                    seen.add(item_key)
                    accepted_list = (
                        provenance.get("component_accepted_at")
                        if isinstance(provenance.get("component_accepted_at"), list)
                        else []
                    )
                    accepted = str(accepted_list[idx]) if idx < len(accepted_list) else ""
                    receipts.append(
                        {
                            "accn": accn,
                            "filed": filed or None,
                            "accepted_at": accepted or None,
                            "availability_date_only": filed or None,
                            "availability_intraday": accepted or None,
                            "availability_basis": "intraday_acceptance" if accepted else "date_only_filing",
                            "tag": tag or None,
                            "form": provenance.get("form"),
                            "period_end": row.get("end"),
                            "fiscal_period": row.get("fiscal_period"),
                            "derived_use": True,
                            "pit_eligible": False,
                            "backtest_eligible": False,
                        }
                    )
                continue
            accn = str(provenance.get("accn") or "")
            filed = str(provenance.get("filed") or "")
            tag = str(provenance.get("tag") or "")
            item_key = (accn, filed, tag)
            if not accn or item_key in seen:
                continue
            seen.add(item_key)
            receipts.append(
                {
                    "accn": accn,
                    "filed": filed or None,
                    "accepted_at": provenance.get("accepted_at"),
                    "availability_date_only": provenance.get("availability_date_only") or filed or None,
                    "availability_intraday": provenance.get("availability_intraday") or provenance.get("accepted_at"),
                    "availability_basis": provenance.get("availability_basis") or "date_only_filing",
                    "tag": tag or None,
                    "form": provenance.get("form"),
                    "start": provenance.get("start"),
                    "end": provenance.get("end"),
                    "fp": provenance.get("fp"),
                    "fy": provenance.get("fy"),
                    "period_end": row.get("end"),
                    "fiscal_period": row.get("fiscal_period"),
                    "derived_use": False,
                    "source": provenance.get("source"),
                    "pit_eligible": False,
                    "backtest_eligible": False,
                }
            )
    receipts.sort(key=lambda item: (str(item.get("filed") or ""), str(item.get("accn") or "")), reverse=True)
    return receipts


def _parse_duration_point(raw: Mapping[str, Any], *, concept: str, as_of: date) -> dict[str, Any] | None:
    form = str(raw.get("form") or "").strip()
    if form not in {"10-Q", "10-K", "10-Q/A", "10-K/A"}:
        return None
    filed = _parse_fact_date(raw.get("filed"))
    if filed is None or filed > as_of:
        return None
    start = _parse_fact_date(raw.get("start"))
    end = _parse_fact_date(raw.get("end"))
    if start is None or end is None or start >= end:
        return None
    if end > as_of or filed < end:
        return None
    days = (end - start).days
    kind = _duration_kind(days)
    if kind is None:
        return None
    number = _parse_decimal(raw.get("val"))
    if number is None:
        return None
    accn = str(raw.get("accn") or "").strip()
    if not accn or not ACCN_RE.fullmatch(accn):
        return None
    fy_raw = raw.get("fy")
    fy: int | None
    try:
        fy = int(fy_raw) if fy_raw is not None and str(fy_raw).strip() != "" else None
    except (TypeError, ValueError):
        fy = None
    frame = raw.get("frame")
    frame_text = str(frame).strip() if frame not in (None, "") else None
    return {
        "concept": concept,
        "unit": USD_UNIT,
        "raw": number,
        "form": form,
        "fp": str(raw.get("fp") or "").strip().upper(),
        "fy": fy,
        "filed": filed.isoformat(),
        "accn": accn,
        "frame": frame_text,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "duration_days": days,
        "duration_kind": kind,
    }


def _looks_impossible(raw: Mapping[str, Any], as_of: date) -> bool:
    start = _parse_fact_date(raw.get("start"))
    end = _parse_fact_date(raw.get("end"))
    filed = _parse_fact_date(raw.get("filed"))
    if raw.get("start") not in (None, "") and start is None:
        return True
    if raw.get("end") not in (None, "") and end is None:
        return True
    if start is not None and end is not None and start >= end:
        return True
    if end is not None and end > as_of:
        return True
    if filed is not None and end is not None and filed < end:
        return True
    return False


def _duration_kind(days: int) -> str | None:
    if QUARTER_MIN_DAYS <= days <= QUARTER_MAX_DAYS:
        return "quarter"
    if YTD_H1_MIN_DAYS <= days <= YTD_H1_MAX_DAYS:
        return "ytd_h1"
    if YTD_9M_MIN_DAYS <= days <= YTD_9M_MAX_DAYS:
        return "ytd_9m"
    if ANNUAL_MIN_DAYS <= days <= ANNUAL_MAX_DAYS:
        return "annual"
    return None


def _filed_on_or_before(raw: Mapping[str, Any], as_of: date) -> bool:
    filed = _parse_fact_date(raw.get("filed"))
    return filed is not None and filed <= as_of


def _unit_rows(concept_payload: dict[str, Any], as_of: date) -> tuple[list[dict[str, Any]], bool]:
    units = concept_payload.get("units")
    if not isinstance(units, dict):
        return [], False
    cutoff_units: dict[str, list[dict[str, Any]]] = {}
    for key, val in units.items():
        if not isinstance(val, list):
            continue
        kept = [row for row in val if isinstance(row, dict) and _filed_on_or_before(row, as_of)]
        if kept:
            cutoff_units[str(key)] = kept
    rows = cutoff_units.get(USD_UNIT) or []
    mismatch = any(key != USD_UNIT and kept for key, kept in cutoff_units.items())
    if not rows:
        return [], mismatch or bool(cutoff_units)
    return rows, mismatch


def _read_companyfacts_member(zip_path: Path, cik: str) -> dict[str, Any]:
    member = f"CIK{cik}.json"
    if not MEMBER_RE.fullmatch(member):
        return {"status": FIELD_UNMEASURED, "reason": "invalid_member_name"}
    if not _is_regular_file(zip_path) or zip_path.name != ZIP_FILENAME:
        return {"status": FIELD_UNMEASURED, "reason": "companyfacts_zip_unreadable"}
    try:
        with zipfile.ZipFile(zip_path, "r") as archive:
            matches = [item for item in archive.infolist() if item.filename == member]
            if len(matches) > 1:
                return {
                    "status": FIELD_UNMEASURED,
                    "reason": "duplicate_zip_member",
                    "provenance": {"member": member, "abspath_omitted": True},
                }
            try:
                info = archive.getinfo(member)
            except KeyError:
                return {
                    "status": FIELD_UNMEASURED,
                    "reason": "companyfacts_member_missing",
                    "provenance": {"member": member, "abspath_omitted": True},
                }
            if info.filename != member or "/" in info.filename or "\\" in info.filename or ".." in info.filename:
                return {"status": FIELD_UNMEASURED, "reason": "zip_member_path_rejected"}
            if info.file_size > MAX_MEMBER_BYTES or info.file_size <= 0:
                return {
                    "status": FIELD_UNMEASURED,
                    "reason": "companyfacts_member_too_large"
                    if info.file_size > MAX_MEMBER_BYTES
                    else "companyfacts_member_empty",
                    "provenance": {"member": member, "bytes": info.file_size, "abspath_omitted": True},
                }
            raw = archive.read(member)
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        LOG.warning("Unable to read companyfacts member %s: %s", member, exc)
        return {"status": FIELD_UNMEASURED, "reason": "companyfacts_zip_unreadable"}
    if len(raw) > MAX_MEMBER_BYTES:
        return {"status": FIELD_UNMEASURED, "reason": "companyfacts_member_too_large"}
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        LOG.warning("Malformed companyfacts member %s: %s", member, exc)
        return {"status": FIELD_UNMEASURED, "reason": "companyfacts_member_malformed"}
    if not isinstance(payload, dict):
        return {"status": FIELD_UNMEASURED, "reason": "companyfacts_member_malformed"}
    digest = hashlib.sha256(raw).hexdigest()
    return {
        "status": FIELD_MEASURED,
        "payload": payload,
        "provenance": {
            "member": member,
            "sha256": digest,
            "bytes": len(raw),
            "hashed_exact_member_bytes": True,
            "zip_filename": ZIP_FILENAME,
            "abspath_omitted": True,
            "extracted": False,
        },
    }


def _read_submissions(submissions_dir: Path, cik: str) -> dict[str, Any]:
    member = f"CIK{cik}.json"
    if not SUBMISSIONS_NAME_RE.fullmatch(member):
        return {"status": FIELD_UNMEASURED, "reason": "invalid_submissions_name"}
    path = _safe_join(submissions_dir, member)
    if path is None or not _is_regular_file(path):
        return {
            "status": FIELD_UNMEASURED,
            "reason": "submissions_missing",
            "provenance": {"member": member, "abspath_omitted": True},
        }
    try:
        raw = path.read_bytes()
    except OSError as exc:
        LOG.warning("Unreadable submissions file: %s", exc)
        return {"status": FIELD_UNMEASURED, "reason": "submissions_unreadable"}
    if len(raw) > MAX_SUBMISSIONS_BYTES or not raw:
        return {"status": FIELD_UNMEASURED, "reason": "submissions_too_large" if raw else "submissions_empty"}
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        LOG.warning("Malformed submissions file %s: %s", member, exc)
        return {"status": FIELD_UNMEASURED, "reason": "submissions_malformed"}
    if not isinstance(payload, dict):
        return {"status": FIELD_UNMEASURED, "reason": "submissions_malformed"}
    digest = hashlib.sha256(raw).hexdigest()
    return {
        "status": FIELD_MEASURED,
        "payload": payload,
        "provenance": {
            "member": member,
            "sha256": digest,
            "bytes": len(raw),
            "hashed_exact_parsed_bytes": True,
            "source": "sec_edgar_submissions",
            "abspath_omitted": True,
        },
    }


def _load_identity(compact_dir: Path, ticker: str) -> dict[str, Any]:
    path = _safe_join(compact_dir, CIK_MAP_NAME)
    if path is None or not _is_regular_file(path):
        return {"status": FIELD_UNMEASURED, "reason": "cik_map_missing", "ticker": ticker}
    try:
        raw = path.read_bytes()
    except OSError as exc:
        LOG.warning("Unreadable CIK map: %s", exc)
        return {"status": FIELD_UNMEASURED, "reason": "cik_map_unreadable", "ticker": ticker}
    if len(raw) > MAX_CIK_MAP_BYTES:
        return {"status": FIELD_UNMEASURED, "reason": "cik_map_too_large", "ticker": ticker}
    digest = hashlib.sha256(raw).hexdigest()
    matches: list[dict[str, str]] = []
    rows = 0
    try:
        text = raw.decode("utf-8")
        reader = csv.DictReader(text.splitlines())
        for row in reader:
            rows += 1
            if rows > MAX_CIK_MAP_ROWS:
                return {"status": FIELD_UNMEASURED, "reason": "cik_map_too_large", "ticker": ticker}
            code = str(row.get("code") or "").strip().upper()
            if code == ticker:
                matches.append({str(k): str(v) if v is not None else "" for k, v in row.items()})
    except (UnicodeError, csv.Error) as exc:
        LOG.warning("Unreadable CIK map: %s", exc)
        return {"status": FIELD_UNMEASURED, "reason": "cik_map_unreadable", "ticker": ticker}
    if not matches:
        return {"status": FIELD_UNMEASURED, "reason": "cik_unmapped", "ticker": ticker}
    hows = {str(item.get("how") or "").strip() for item in matches}
    if "unmatched" in hows:
        return {"status": FIELD_UNMEASURED, "reason": "cik_unmapped", "ticker": ticker}
    if "ambiguous" in hows or any(item.startswith("name_exact_best_of_") for item in hows):
        return {"status": FIELD_UNMEASURED, "reason": "cik_ambiguous", "ticker": ticker}
    if hows != STRONG_MAPPING_HOWS and not hows.issubset(STRONG_MAPPING_HOWS):
        return {"status": FIELD_UNMEASURED, "reason": "cik_mapping_not_strong", "ticker": ticker}
    if any(str(item.get("how") or "").strip() not in STRONG_MAPPING_HOWS for item in matches):
        return {"status": FIELD_UNMEASURED, "reason": "cik_mapping_not_strong", "ticker": ticker}
    ciks = {_normalize_cik(item.get("cik")) for item in matches}
    if None in ciks:
        return {"status": FIELD_UNMEASURED, "reason": "cik_blank_or_invalid", "ticker": ticker}
    if len(ciks) != 1:
        return {"status": FIELD_UNMEASURED, "reason": "cik_ambiguous", "ticker": ticker}
    cik = next(iter(ciks))
    if cik is None:
        return {"status": FIELD_UNMEASURED, "reason": "cik_blank_or_invalid", "ticker": ticker}
    return {
        "status": FIELD_MEASURED,
        "ticker": ticker,
        "cik": cik,
        "sec_name": matches[0].get("sec_name") or "",
        "how": matches[0].get("how") or "",
        "identity_basis": "latest_known_cik_map",
        "historical_pit": False,
        "mapping_strength": "strong",
        "provenance": {
            "relpath": CIK_MAP_NAME,
            "sha256": digest,
            "bytes": len(raw),
            "hashed_exact_parsed_bytes": True,
            "abspath_omitted": True,
        },
    }


def _resolve_scope(scope: Mapping[str, Any] | None) -> tuple[Path, Path, Path | None, str] | None:
    if not isinstance(scope, Mapping) or not scope:
        return None
    extra = set(scope) - ALLOWED_SCOPE_KEYS
    if extra:
        return None
    source_profile = str(scope.get("source_profile") or "").strip()
    if source_profile not in ALLOWED_SOURCE_PROFILES:
        return None
    compact_raw = scope.get("compact_dir")
    zip_raw = scope.get("companyfacts_zip")
    if compact_raw in (None, "") or zip_raw in (None, ""):
        return None
    compact_dir = Path(str(compact_raw))
    zip_path = Path(str(zip_raw))
    if not compact_dir.is_absolute() or not zip_path.is_absolute():
        return None
    if ".." in compact_dir.parts or ".." in zip_path.parts:
        return None
    if (
        _path_forbidden(compact_dir)
        or _path_forbidden(zip_path)
        or _is_reparse_or_symlink(compact_dir)
        or _is_reparse_or_symlink(zip_path)
        or _has_reparse_ancestor(compact_dir)
        or _has_reparse_ancestor(zip_path)
    ):
        return None
    try:
        compact_resolved = compact_dir.resolve()
        zip_resolved = zip_path.resolve()
    except OSError:
        return None
    if (
        _path_forbidden(compact_resolved)
        or _path_forbidden(zip_resolved)
        or _is_reparse_or_symlink(compact_resolved)
        or _is_reparse_or_symlink(zip_resolved)
        or _has_reparse_ancestor(compact_resolved)
        or _has_reparse_ancestor(zip_resolved)
    ):
        return None
    if not compact_resolved.is_dir() or not _is_regular_file(zip_resolved):
        return None
    if zip_resolved.name != ZIP_FILENAME or zip_path.name != ZIP_FILENAME:
        return None
    cik_map = _safe_join(compact_resolved, CIK_MAP_NAME)
    if cik_map is None or not _is_regular_file(cik_map):
        return None
    submissions_resolved = None
    submissions_raw = scope.get("submissions_dir")
    if submissions_raw not in (None, ""):
        submissions_dir = Path(str(submissions_raw))
        if not submissions_dir.is_absolute() or ".." in submissions_dir.parts:
            return None
        if (
            _path_forbidden(submissions_dir)
            or _is_reparse_or_symlink(submissions_dir)
            or _has_reparse_ancestor(submissions_dir)
        ):
            return None
        try:
            submissions_resolved = submissions_dir.resolve()
        except OSError:
            return None
        if (
            not submissions_resolved.is_dir()
            or _path_forbidden(submissions_resolved)
            or _is_reparse_or_symlink(submissions_resolved)
            or _has_reparse_ancestor(submissions_resolved)
        ):
            return None
    if source_profile == SOURCE_PROFILE_REVIEWED and submissions_resolved is None:
        return None
    return compact_resolved, zip_resolved, submissions_resolved, source_profile


def _safe_join(root: Path, *parts: str) -> Path | None:
    for part in parts:
        text = str(part)
        if not text or text in {".", ".."} or "/" in text or "\\" in text or ":" in text:
            return None
    try:
        candidate = root.joinpath(*parts)
        if candidate.exists() and _is_reparse_or_symlink(candidate):
            return None
        resolved = candidate.resolve()
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        LOG.warning("Rejected path outside injected root")
        return None
    if _path_forbidden(candidate) or _path_forbidden(resolved):
        return None
    if resolved.exists() and (_is_reparse_or_symlink(resolved) or _has_reparse_ancestor(resolved)):
        return None
    if candidate.name != parts[-1]:
        return None
    return resolved


def _path_forbidden(path: Path) -> bool:
    lowered = str(path).replace("\\", "/").lower()
    return any(token in lowered for token in FORBIDDEN_PATH_TOKENS)


def _has_reparse_ancestor(path: Path) -> bool:
    current = path
    for _ in range(64):
        if current.exists() and _is_reparse_or_symlink(current):
            return True
        parent = current.parent
        if parent == current:
            return False
        current = parent
    return True


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return False
    attributes = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def _is_regular_file(path: Path) -> bool:
    try:
        if _is_reparse_or_symlink(path):
            return False
        mode = path.lstat().st_mode
    except OSError:
        return False
    return stat.S_ISREG(mode)


def _coherent_dates(prior_filed: Any, later_filed: Any) -> bool:
    prior = _parse_fact_date(prior_filed)
    later = _parse_fact_date(later_filed)
    if prior is None or later is None:
        return False
    return later >= prior


def _coherent_q4_dates(filed_dates: list[Any]) -> bool:
    parsed = [_parse_fact_date(item) for item in filed_dates]
    if any(item is None for item in parsed):
        return False
    dates = [item for item in parsed if item is not None]
    annual_filed = dates[0]
    return annual_filed >= max(dates[1:])


def _next_day(value: str) -> str | None:
    parsed = _parse_fact_date(value)
    if parsed is None:
        return None
    return (parsed + timedelta(days=1)).isoformat()


def _prev_day(value: str) -> str | None:
    parsed = _parse_fact_date(value)
    if parsed is None:
        return None
    return (parsed - timedelta(days=1)).isoformat()


def _to_millions(raw: Decimal) -> str:
    millions = raw / MILLION
    text = format(millions, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def _json_number(value: Decimal) -> int | float | str:
    if value == value.to_integral_value():
        as_int = int(value)
        if abs(as_int) <= 2**53:
            return as_int
        return format(value, "f")
    as_float = float(value)
    if math.isfinite(as_float) and Decimal(str(as_float)) == value:
        return as_float
    return format(value, "f")


def _parse_decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        if isinstance(value, Decimal):
            number = value
        elif isinstance(value, int):
            number = Decimal(value)
        elif isinstance(value, float):
            if not math.isfinite(value):
                return None
            number = Decimal(str(value))
        else:
            number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if not number.is_finite():
        return None
    return number


def _add_raw(left: Any, right: Any) -> Decimal | None:
    a = _parse_decimal(left)
    b = _parse_decimal(right)
    if a is None or b is None:
        return None
    return a + b


def _subtract_raw(left: Any, right: Any) -> Decimal | None:
    a = _parse_decimal(left)
    b = _parse_decimal(right)
    if a is None or b is None:
        return None
    return a - b


def _normalize_ticker(ticker: str) -> str:
    return str(ticker or "").strip().upper()


def _normalize_cik(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if text.endswith(".0") and text.replace(".", "", 1).isdigit():
        text = text[:-2]
    if not CIK_RE.fullmatch(text):
        return None
    return text.zfill(10)


def _audience(audience: str) -> str:
    return str(audience or AUDIENCE_TENANT).strip().lower() or AUDIENCE_TENANT


def _parse_as_of(value: str | date | datetime | None) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not ISO_DATE_RE.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _parse_acceptance(value: Any) -> str | None:
    if value in (None, ""):
        return None
    text = str(value).strip()
    match = ACCEPTANCE_RE.fullmatch(text)
    if match is None:
        return None
    accepted_date = _parse_fact_date(match.group(1))
    if accepted_date is None:
        return None
    return text


def _reviewed_hash_mismatch(
    pin: dict[str, Any],
    *,
    member_sha256: str | None = None,
    member_bytes: Any = None,
    submissions_sha256: str | None = None,
    submissions_bytes: Any = None,
) -> str | None:
    if member_sha256 is not None:
        if member_sha256 != pin["member_sha256"] or member_bytes != pin["member_bytes"]:
            return "reviewed_companyfacts_hash_mismatch"
    if submissions_sha256 is not None:
        if submissions_sha256 != pin["submissions_sha256"] or submissions_bytes != pin["submissions_bytes"]:
            return "reviewed_submissions_hash_mismatch"
    return None


def _fiscal_labels_match(point: dict[str, Any], fp: str, fy: Any) -> bool:
    point_fp = str(point.get("fp") or "")
    if fy is not None and point.get("fy") != fy:
        return False
    if fp == "Q4":
        return point_fp in {"Q4", "FY"}
    return point_fp == fp


def _enrich_original_map(
    rows: dict[tuple[str, str], dict[str, Any]],
    report_index: dict[str, dict[str, Any]],
) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for key, point in rows.items():
        meta = report_index.get(str(point.get("accn") or ""))
        enriched = dict(point)
        if isinstance(meta, dict):
            enriched["accepted_at"] = meta.get("accepted_at")
            enriched["availability_date_only"] = meta.get("availability_date_only") or point.get("filed")
            enriched["availability_intraday"] = meta.get("availability_intraday") or meta.get("accepted_at")
            enriched["availability_basis"] = meta.get("availability_basis") or "date_only_filing"
        else:
            enriched["availability_date_only"] = point.get("filed")
            enriched["availability_basis"] = "date_only_filing"
        enriched["pit_eligible"] = False
        enriched["backtest_eligible"] = False
        out[key] = enriched
    return out


def _parse_fact_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    text = str(value).strip()
    if not ISO_DATE_RE.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _unique(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        out.append(item)
    return out


def _envelope(*, audience: str, as_of: Any, status: str, reason: str | None) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience,
        "as_of": as_of if isinstance(as_of, str) or as_of is None else str(as_of),
        "status": status,
        "reason": reason,
    }


def _base_payload(
    *,
    ticker: str,
    as_of: date,
    audience: str,
    status: str,
    reason: str | None,
    started: float,
) -> dict[str, Any]:
    return {
        **_envelope(audience=audience, as_of=as_of.isoformat(), status=status, reason=reason),
        "ok": False,
        "authorized": True,
        "authorization": "injected_scope",
        "ticker": ticker,
        "identity": None,
        "quarters": [],
        "quarter_count": 0,
        "receipts": [],
        "vintage": VINTAGE,
        "pit_certified": False,
        "pit_eligible": False,
        "backtest_eligible": False,
        "consensus": None,
        "recommendation": None,
        "valuation": None,
        "alpha": None,
        "promotion": False,
        "warnings": [],
        "caveats": list(GLOBAL_CAVEATS),
        "provenance": {"abspath_omitted": True},
        "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 3),
    }


def _closed_payload(
    *,
    ticker: str,
    as_of: Any,
    audience: str,
    reason: str,
    started: float,
    authorized: bool = False,
) -> dict[str, Any]:
    as_of_text = as_of.isoformat() if isinstance(as_of, date) else (str(as_of) if as_of is not None else None)
    return {
        **_envelope(audience=audience, as_of=as_of_text, status=STATUS_UNAVAILABLE, reason=reason),
        "ok": False,
        "authorized": authorized,
        "authorization": "not_authorized",
        "ticker": ticker,
        "identity": None,
        "quarters": [],
        "quarter_count": 0,
        "receipts": [],
        "vintage": VINTAGE,
        "pit_certified": False,
        "pit_eligible": False,
        "backtest_eligible": False,
        "consensus": None,
        "recommendation": None,
        "valuation": None,
        "alpha": None,
        "promotion": False,
        "warnings": [reason],
        "caveats": list(GLOBAL_CAVEATS),
        "provenance": {"abspath_omitted": True, "local_reads": False},
        "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 3),
    }


def _invalid_payload(ticker: str, as_of: Any, reason: str, audience: str, started: float) -> dict[str, Any]:
    payload = _closed_payload(
        ticker=ticker,
        as_of=as_of,
        audience=audience,
        reason=reason,
        started=started,
        authorized=True,
    )
    payload["status"] = STATUS_INVALID
    payload["authorization"] = "injected_scope"
    return payload


def _rejected_payload(ticker: str, as_of: date, reason: str, audience: str, started: float) -> dict[str, Any]:
    payload = _closed_payload(
        ticker=ticker,
        as_of=as_of,
        audience=audience,
        reason=reason,
        started=started,
        authorized=True,
    )
    payload["status"] = STATUS_REJECTED
    payload["authorization"] = "injected_scope"
    return payload
