"""Measured valuation-workbook prefill candidates from local SEC and price caches.

Research-only. Reads one allowlisted companyfacts ZIP member and one vetted
cached close. Never fetches, never opens a broker session, never reads
``.env`` or secrets, and never defaults to operator disk. Tenant callers
fail closed with no local reads. This module does not compute a tradable
valuation and does not fill WACC, growth, tax, or other analyst assumptions.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import re
import time
import zipfile
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SCHEMA_ID = "valuation_workbook_sources_v1"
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

ALLOWED_SCOPE_KEYS = frozenset({"compact_dir", "companyfacts_zip"})
ZIP_FILENAME = "companyfacts.zip"
CIK_MAP_NAME = "cik_map.csv"
PRICE_SUBDIR = "eod"
PRICE_FIELD = "close"
PRICE_BASIS = "split_adjusted_close"
SHARE_BASIS_COVER = "cover_page_actual_common_shares"
SHARE_BASIS_DILUTED_WA = "historical_diluted_weighted_average"

MAX_CIK_MAP_ROWS = 20_000
MAX_MEMBER_BYTES = 16_000_000
MAX_PRICE_ROWS = 20_000
MAX_FACT_ROWS = 8_000
ANNUAL_MIN_DAYS = 350
ANNUAL_MAX_DAYS = 380
STALE_PERIOD_MONTHS = 18
MILLION = Decimal("1000000")

TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CIK_RE = re.compile(r"^\d{1,10}$")
MEMBER_RE = re.compile(r"^CIK\d{10}\.json$")
ACCN_RE = re.compile(r"^\d{10}-\d{2}-\d{6}$")

ANNUAL_FORMS = frozenset({"10-K", "10-K/A"})
USD_UNIT = "USD"
SHARES_UNIT = "shares"

# Same 40 liquid names as the driver-study source adapter.
LIQUID_TICKERS: tuple[str, ...] = (
    "AAPL",
    "MSFT",
    "NVDA",
    "AMZN",
    "GOOGL",
    "GOOG",
    "META",
    "TSLA",
    "AVGO",
    "JPM",
    "V",
    "MA",
    "UNH",
    "XOM",
    "JNJ",
    "WMT",
    "PG",
    "HD",
    "COST",
    "NFLX",
    "AMD",
    "BAC",
    "ORCL",
    "CRM",
    "ADBE",
    "CSCO",
    "PEP",
    "KO",
    "MRK",
    "ABBV",
    "CVX",
    "LLY",
    "CAT",
    "GE",
    "IBM",
    "QCOM",
    "TXN",
    "AMAT",
    "INTU",
    "ISRG",
)
ALLOWLIST: tuple[str, ...] = LIQUID_TICKERS
SHARE_CLASS_TICKERS = frozenset({"GOOG", "GOOGL"})

REVENUE_CONCEPTS: tuple[str, ...] = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
)
OPERATING_INCOME_CONCEPT = "OperatingIncomeLoss"
GROSS_PROFIT_CONCEPT = "GrossProfit"
CASH_CONCEPT = "CashAndCashEquivalentsAtCarryingValue"
CASH_RESTRICTED_CONCEPT = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
DEBT_NONCURRENT = "LongTermDebtNoncurrent"
DEBT_CURRENT_LTD = "LongTermDebtCurrent"
DEBT_LONG_TOTAL = "LongTermDebt"
DEBT_CURRENT = "DebtCurrent"
DEBT_ST_BORROWINGS = "ShortTermBorrowings"
DEBT_COMMERCIAL_PAPER = "CommercialPaper"
COVER_SHARES_CONCEPT = "EntityCommonStockSharesOutstanding"
DILUTED_WA_CONCEPTS: tuple[str, ...] = (
    "WeightedAverageNumberOfDilutedSharesOutstanding",
    "WeightedAverageNumberOfSharesOutstandingDiluted",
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
    "Research-only measured candidates. Not a tradable valuation.",
    "Analyst assumptions, WACC, growth, tax, and terminal margin are not filled.",
    "otherClaims is unmeasured; missing claims are not assumed to be zero.",
    "Compact close is split-adjusted and is not certified equivalent to cover-page shares.",
    "Diluted weighted-average shares are historical period averages, not current shares outstanding.",
    "10-Q, mixed quarters, and revenue inferred from EPS are rejected.",
    "Missing debt or cash is unmeasured, not zero.",
)


def valuation_workbook_source_contract() -> dict[str, Any]:
    """Host-facing contract. No I/O."""
    return {
        "schema_id": SCHEMA_ID,
        "exports": {
            "assemble_valuation_prefill": {
                "args": ["ticker", "as_of", "scope"],
                "kwargs": ["audience"],
                "returns": "JSON object of measured field candidates, provenance, warnings",
            },
            "valuation_workbook_source_contract": {"returns": "this contract"},
            "parse_iso_as_of": {"args": ["value"], "returns": "date or null"},
        },
        "defaults": {
            "audience": AUDIENCE_TENANT,
            "fail_closed_without_operator_scope": True,
            "tenant_local_reads": False,
        },
        "scope": {
            "compact_dir": "Injected compact root containing cik_map.csv and eod/.",
            "companyfacts_zip": "Injected path whose filename must be companyfacts.zip.",
        },
        "allowlist": list(ALLOWLIST),
        "as_of": "Exact YYYY-MM-DD. Trailing junk is rejected.",
        "forms": sorted(ANNUAL_FORMS),
        "units": {"money": USD_UNIT, "shares": SHARES_UNIT, "workbook_money_scale": "millions"},
        "does_not_return": [
            "tradable_valuation",
            "wacc",
            "revenue_cagr",
            "terminal_growth",
            "terminal_margin",
            "tax_rate",
            "incremental_sales_to_capital",
            "terminal_roic",
            "other_claims_assumption",
        ],
        "ui": {
            "candidates_are_not_workbook_actuals": True,
            "host_must_not_auto_fill_assumptions": True,
            "host_must_not_treat_null_as_zero": True,
            "workbook_actuals_require_operator_review": True,
            "dilutedShares_math_field_is_not_cover_shares": True,
            "share_price_basis_mismatch_must_remain_visible": True,
            "stale_period_months": STALE_PERIOD_MONTHS,
            "stale_period_stops_automatic_apply": True,
            "share_price_mismatch_blocks_share_auto_apply": True,
            "other_claims_remain_unknown": True,
            "host_apply_key": "host_apply",
            "candidate_flag_keys": ["auto_apply", "stale", "applicable", "apply_block_reason"],
        },
        "caveats": list(GLOBAL_CAVEATS),
    }


def parse_iso_as_of(value: str | date | datetime | None) -> date | None:
    """Parse an exact calendar date. Trailing junk is rejected."""
    return _parse_as_of(value)


def assemble_valuation_prefill(
    ticker: str,
    as_of: str | date | datetime,
    scope: Mapping[str, Any] | None,
    audience: str = AUDIENCE_TENANT,
) -> dict[str, Any]:
    """Return measured prefill candidates. Tenant callers never read local files."""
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
        return _rejected_payload(symbol, cutoff, "ticker_not_allowlisted", role, started)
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
    compact_dir, zip_path = resolved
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
    facts_doc = _read_companyfacts_member(zip_path, cik)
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
    price = _read_cached_close(compact_dir, symbol, cutoff)
    assembled = _assemble_candidates(
        ticker=symbol,
        as_of=cutoff,
        identity=identity,
        facts=facts_doc["payload"],
        price=price,
    )
    assembled["elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
    assembled["provenance"]["companyfacts"] = facts_doc.get("provenance")
    assembled["provenance"]["cik_map"] = identity.get("provenance")
    assembled["provenance"]["price"] = price.get("provenance")
    assembled["identity"]["entity_name"] = str(facts_doc["payload"].get("entityName") or identity.get("sec_name") or "")
    return assembled


def _assemble_candidates(
    *,
    ticker: str,
    as_of: date,
    identity: dict[str, Any],
    facts: dict[str, Any],
    price: dict[str, Any],
) -> dict[str, Any]:
    warnings: list[str] = []
    namespaces: Any = facts.get("facts") if isinstance(facts.get("facts"), dict) else {}
    us_gaap: Any = namespaces.get("us-gaap") if isinstance(namespaces.get("us-gaap"), dict) else {}
    dei: Any = namespaces.get("dei") if isinstance(namespaces.get("dei"), dict) else {}

    revenue, revenue_warn = _select_annual_duration(us_gaap, REVENUE_CONCEPTS, as_of, usd=True)
    warnings.extend(revenue_warn)
    income_pair = _pair_operating_income(us_gaap, revenue, as_of)
    warnings.extend(income_pair["warnings"])
    operating_income = income_pair["operating_income"]
    if income_pair.get("revenue") is not None:
        revenue = income_pair["revenue"]

    gross = _unmeasured("gross_profit_unavailable", raw_unit=USD_UNIT)
    gross_margin = _unmeasured("gross_margin_unavailable", raw_unit="decimal")
    if revenue.get("status") == FIELD_MEASURED:
        gp, gp_warn = _select_matching_duration(
            us_gaap,
            GROSS_PROFIT_CONCEPT,
            as_of,
            start=str(revenue["provenance"]["start"]),
            end=str(revenue["provenance"]["end"]),
            accn=str(revenue["provenance"]["accn"]),
            usd=True,
        )
        warnings.extend(gp_warn)
        if gp.get("status") == FIELD_MEASURED:
            gross = gp
            gross_margin = _ratio_field(gp, revenue, "gross_margin")
        else:
            warnings.append("gross_profit_not_comparable")

    operating_margin = _unmeasured("operating_margin_unavailable", raw_unit="decimal")
    if revenue.get("status") == FIELD_MEASURED and operating_income.get("status") == FIELD_MEASURED:
        operating_margin = _ratio_field(operating_income, revenue, "operating_margin")
    elif revenue.get("status") == FIELD_MEASURED or operating_income.get("status") == FIELD_MEASURED:
        warnings.append("operating_income_and_revenue_not_coherent")

    balance = _select_balance_sheet(us_gaap, as_of)
    warnings.extend(balance["warnings"])

    cover = _select_cover_shares(dei, as_of, ticker=ticker)
    warnings.extend(cover.get("warnings") or [])
    diluted = _select_diluted_weighted_average(us_gaap, as_of, revenue)
    warnings.extend(diluted.get("warnings") or [])

    price_field: Any = (
        price.get("field")
        if isinstance(price.get("field"), dict)
        else _unmeasured(
            str(price.get("reason") or "price_unavailable"),
            raw_unit="USD_per_share",
        )
    )
    if price.get("status") != FIELD_MEASURED:
        warnings.append(str(price.get("reason") or "price_unavailable"))

    share_price = {
        "share_basis": cover.get("share_basis") if cover.get("status") == FIELD_MEASURED else None,
        "price_basis": PRICE_BASIS if price_field.get("status") == FIELD_MEASURED else None,
        "corporate_action_equivalence_certified": False,
        "mismatch": True,
        "reason": "cover_page_shares_and_split_adjusted_close_are_not_certified_equivalent",
    }
    warnings.append("share_price_basis_mismatch")
    if ticker in SHARE_CLASS_TICKERS:
        warnings.append("share_class_ticker_uses_entity_level_cover_shares")
        share_price["share_class_note"] = "GOOG/GOOGL share one CIK; cover shares are entity-level."

    other_claims = _unmeasured("no_other_claims_assumption", raw_unit=USD_UNIT)
    candidates = {
        "baseRevenue": revenue,
        "operatingIncome": operating_income,
        "operatingMargin": operating_margin,
        "grossProfit": gross,
        "grossMargin": gross_margin,
        "cash": balance["cash"],
        "cashAndRestricted": balance["cash_and_restricted"],
        "debt": balance["debt"],
        "debtLongTerm": balance["debt_long_term"],
        "debtShortTerm": balance["debt_short_term"],
        "debtComponents": balance["components"],
        "coverShares": cover,
        "dilutedSharesWeightedAverage": diluted,
        "pricePerShare": price_field,
        "otherClaims": other_claims,
    }
    host_apply = _apply_host_flags(candidates, as_of=as_of, share_price=share_price)
    if host_apply["stale_period"]:
        warnings.append("annual_period_stale_over_18_months")
    if host_apply["share_auto_apply"] is False:
        warnings.append("share_auto_apply_blocked")
    unmeasured = [
        name
        for name, field in candidates.items()
        if name != "debtComponents" and isinstance(field, dict) and field.get("status") != FIELD_MEASURED
    ]
    measured_core = [
        candidates["baseRevenue"]["status"] == FIELD_MEASURED,
        candidates["operatingIncome"]["status"] == FIELD_MEASURED,
        candidates["cash"]["status"] == FIELD_MEASURED,
        candidates["pricePerShare"]["status"] == FIELD_MEASURED,
    ]
    if all(measured_core) and candidates["debt"]["status"] == FIELD_MEASURED and cover.get("status") == FIELD_MEASURED:
        status = STATUS_OK
        reason = None
    elif any(
        field.get("status") == FIELD_MEASURED
        for field in candidates.values()
        if isinstance(field, dict) and "status" in field
    ):
        status = STATUS_PARTIAL
        reason = "partial_measured_coverage"
    else:
        status = STATUS_UNAVAILABLE
        reason = "no_measured_candidates"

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
            "status": FIELD_MEASURED,
        },
        "candidates": candidates,
        "workbook_units_suggested": {
            "moneyScale": "millions",
            "shareScale": "millions",
            "rateUnit": "decimal",
            "priceUnit": "currency_per_share",
        },
        "share_price_basis": share_price,
        "host_apply": host_apply,
        "assumptions": None,
        "valuation": None,
        "recommendation": None,
        "unmeasured": unmeasured,
        "warnings": _unique(warnings),
        "caveats": list(GLOBAL_CAVEATS),
        "provenance": {
            "source_id": "sec_companyfacts_zip+eodhd_compact_close",
            "abspath_omitted": True,
            "forms": sorted(ANNUAL_FORMS),
            "filed_cutoff": as_of.isoformat(),
            "taxonomy_income": "us-gaap",
            "taxonomy_cover_shares": "dei",
        },
    }


def _pair_operating_income(
    us_gaap: dict[str, Any],
    revenue: dict[str, Any],
    as_of: date,
) -> dict[str, Any]:
    warnings: list[str] = []
    empty_income = _unmeasured("operating_income_unavailable", raw_unit=USD_UNIT)
    if revenue.get("status") != FIELD_MEASURED:
        income, income_warn = _select_annual_duration(us_gaap, (OPERATING_INCOME_CONCEPT,), as_of, usd=True)
        warnings.extend(income_warn)
        if income.get("status") == FIELD_MEASURED:
            warnings.append("operating_income_without_coherent_revenue")
        return {
            "revenue": revenue,
            "operating_income": income if income.get("status") == FIELD_MEASURED else empty_income,
            "warnings": warnings,
        }

    start = str(revenue["provenance"]["start"])
    end = str(revenue["provenance"]["end"])
    accn = str(revenue["provenance"]["accn"])
    matched, match_warn = _select_matching_duration(
        us_gaap,
        OPERATING_INCOME_CONCEPT,
        as_of,
        start=start,
        end=end,
        accn=accn,
        usd=True,
    )
    warnings.extend(match_warn)
    if matched.get("status") == FIELD_MEASURED:
        return {"revenue": revenue, "operating_income": matched, "warnings": warnings}
    warnings.append("no_coherent_revenue_operating_income_pair")
    return {"revenue": revenue, "operating_income": empty_income, "warnings": warnings}


def _select_annual_duration(
    us_gaap: dict[str, Any],
    concepts: tuple[str, ...],
    as_of: date,
    *,
    usd: bool,
) -> tuple[dict[str, Any], list[str]]:
    """Search every allowed alias. Latest eligible period and accession win first."""
    warnings: list[str] = []
    candidates: list[dict[str, Any]] = []
    conflict_keys: set[tuple[str, str, str, str]] = set()
    saw_unit_mismatch = False
    saw_any_conflict = False
    for rank, concept in enumerate(concepts):
        collected = _annual_duration_rows(us_gaap, concept, as_of, usd=usd)
        warnings.extend(collected["warnings"])
        if collected["unit_mismatch"]:
            saw_unit_mismatch = True
            warnings.append(f"{concept}_unit_mismatch")
        if collected["conflict"]:
            saw_any_conflict = True
            warnings.append(f"{concept}_historical_or_period_conflict")
        for key in collected.get("conflict_keys") or []:
            conflict_keys.add((concept, str(key[0]), str(key[1]), str(key[2])))
        for row in collected["rows"]:
            item = dict(row)
            item["rank"] = rank
            candidates.append(item)
    if not candidates:
        if saw_any_conflict:
            return _conflict_field(concepts[0], "duplicate_conflicting_values", usd=usd), warnings
        reason = "annual_usd_fact_unavailable" if usd else "annual_shares_fact_unavailable"
        if saw_unit_mismatch:
            field = _unmeasured(reason, raw_unit=USD_UNIT if usd else SHARES_UNIT)
            field["status"] = FIELD_INVALID_UNIT
            return field, warnings
        return _unmeasured(reason, raw_unit=USD_UNIT if usd else SHARES_UNIT), warnings

    latest_end = max(str(row["end"]) for row in candidates)
    period_rows = [row for row in candidates if str(row["end"]) == latest_end]
    latest_filed, latest_accn = max((str(row["filed"]), str(row["accn"])) for row in period_rows)
    accession_rows = [
        row for row in period_rows if str(row["filed"]) == latest_filed and str(row["accn"]) == latest_accn
    ]
    selected_conflicts = [key for key in conflict_keys if key[2] == latest_end and key[3] == latest_accn]
    if selected_conflicts:
        warnings.append("latest_period_accession_conflict")
        return _conflict_field(
            accession_rows[0]["concept"] if accession_rows else concepts[0], "latest_period_accession_conflict", usd=usd
        ), warnings
    distinct_raw = {row["raw"] for row in accession_rows}
    if len(distinct_raw) > 1:
        warnings.append("alias_same_period_accession_conflict")
        field = _conflict_field("revenue_alias", "alias_same_period_accession_conflict", usd=usd)
        field["provenance"] = {
            "end": latest_end,
            "accn": latest_accn,
            "filed": latest_filed,
            "aliases": sorted({str(row["concept"]) for row in accession_rows}),
            "raw_values": sorted(str(value) for value in distinct_raw),
        }
        return field, warnings
    chosen = min(accession_rows, key=lambda row: (int(row["rank"]), str(row["concept"])))
    preferred = concepts[0] if concepts else ""
    if chosen["concept"] != preferred:
        warnings.append("revenue_concept_fallback_newer_period")
    return _duration_field(chosen, usd=usd), warnings


def _select_matching_duration(
    us_gaap: dict[str, Any],
    concept: str,
    as_of: date,
    *,
    start: str,
    end: str,
    accn: str,
    usd: bool,
) -> tuple[dict[str, Any], list[str]]:
    collected = _annual_duration_rows(us_gaap, concept, as_of, usd=usd)
    warnings = list(collected["warnings"])
    conflict_keys = {(str(key[0]), str(key[1]), str(key[2])) for key in collected.get("conflict_keys") or []}
    if (start, end, accn) in conflict_keys:
        return _conflict_field(concept, collected["conflict_reason"], usd=usd), warnings
    matches = [row for row in collected["rows"] if row["start"] == start and row["end"] == end and row["accn"] == accn]
    if not matches:
        return _unmeasured(f"{concept}_not_same_period_accession", raw_unit=USD_UNIT if usd else SHARES_UNIT), warnings
    chosen = max(matches, key=lambda row: (row["filed"], row["accn"]))
    return _duration_field(chosen, usd=usd), warnings


def _annual_duration_rows(
    us_gaap: dict[str, Any],
    concept: str,
    as_of: date,
    *,
    usd: bool,
) -> dict[str, Any]:
    warnings: list[str] = []
    block = us_gaap.get(concept)
    if not isinstance(block, dict):
        return {
            "rows": [],
            "warnings": warnings,
            "conflict": False,
            "conflict_reason": None,
            "conflict_keys": [],
            "unit_mismatch": False,
        }
    unit_rows, unit_mismatch = _unit_rows(block, usd=usd)
    parsed: list[dict[str, Any]] = []
    for raw in unit_rows[:MAX_FACT_ROWS]:
        point = _parse_duration_point(raw, concept=concept, as_of=as_of, usd=usd)
        if point is None:
            continue
        parsed.append(point)
    deduped, conflict, conflict_reason, conflict_keys = _dedup_points(parsed, duration=True)
    return {
        "rows": deduped,
        "warnings": warnings,
        "conflict": conflict,
        "conflict_reason": conflict_reason,
        "conflict_keys": conflict_keys,
        "unit_mismatch": unit_mismatch,
    }


def _select_balance_sheet(us_gaap: dict[str, Any], as_of: date) -> dict[str, Any]:
    warnings: list[str] = []
    cash_rows = _instant_rows(us_gaap, CASH_CONCEPT, as_of, usd=True)
    restricted_rows = _instant_rows(us_gaap, CASH_RESTRICTED_CONCEPT, as_of, usd=True)
    warnings.extend(cash_rows["warnings"])
    warnings.extend(restricted_rows["warnings"])
    debt_tags = (
        DEBT_NONCURRENT,
        DEBT_CURRENT_LTD,
        DEBT_LONG_TOTAL,
        DEBT_CURRENT,
        DEBT_ST_BORROWINGS,
        DEBT_COMMERCIAL_PAPER,
    )
    debt_by_tag = {tag: _instant_rows(us_gaap, tag, as_of, usd=True) for tag in debt_tags}
    for collected in debt_by_tag.values():
        warnings.extend(collected["warnings"])

    period = _latest_balance_period(cash_rows, debt_by_tag, restricted_rows)
    empty_components = {tag: _unmeasured(f"{tag}_unavailable", raw_unit=USD_UNIT) for tag in debt_tags}
    if period is None:
        return {
            "cash": _unmeasured("cash_unavailable", raw_unit=USD_UNIT),
            "cash_and_restricted": _unmeasured("cash_and_restricted_unavailable", raw_unit=USD_UNIT),
            "debt": _unmeasured("debt_unavailable", raw_unit=USD_UNIT),
            "debt_long_term": _unmeasured("long_term_debt_unavailable", raw_unit=USD_UNIT),
            "debt_short_term": _unmeasured("short_term_debt_unavailable", raw_unit=USD_UNIT),
            "components": empty_components,
            "warnings": warnings + ["balance_sheet_period_unavailable"],
        }

    end, accn, filed = period
    cash = _instant_at(cash_rows, end=end, accn=accn, concept=CASH_CONCEPT)
    cash_and_restricted = _instant_at(restricted_rows, end=end, accn=accn, concept=CASH_RESTRICTED_CONCEPT)
    if cash_and_restricted.get("status") == FIELD_MEASURED:
        cash_and_restricted["warnings"] = list(cash_and_restricted.get("warnings") or []) + [
            "includes_restricted_cash_not_equivalent_to_cash_carrying_value"
        ]
    components = {
        tag: _instant_at(collected, end=end, accn=accn, concept=tag) for tag, collected in debt_by_tag.items()
    }
    assembled = _assemble_debt(components)
    warnings.extend(assembled["warnings"])
    if cash.get("status") != FIELD_MEASURED:
        warnings.append("cash_missing_on_balance_period")
        if cash_and_restricted.get("status") == FIELD_MEASURED:
            warnings.append("cash_carrying_value_missing_restricted_inclusive_candidate_available")
    cash["balance_period"] = {"end": end, "accn": accn, "filed": filed}
    cash_and_restricted["balance_period"] = {"end": end, "accn": accn, "filed": filed}
    return {
        "cash": cash,
        "cash_and_restricted": cash_and_restricted,
        "debt": assembled["debt"],
        "debt_long_term": assembled["debt_long_term"],
        "debt_short_term": assembled["debt_short_term"],
        "components": components,
        "warnings": warnings,
    }


def _latest_balance_period(
    cash_rows: dict[str, Any],
    debt_by_tag: dict[str, dict[str, Any]],
    restricted_rows: dict[str, Any] | None = None,
) -> tuple[str, str, str] | None:
    keys: list[tuple[str, str, str]] = []
    extras = (restricted_rows,) if restricted_rows is not None else ()
    for collected in (cash_rows, *extras, *debt_by_tag.values()):
        for row in collected.get("rows") or []:
            keys.append((row["end"], row["accn"], row["filed"]))
    if not keys:
        return None
    # Latest fiscal period end, then latest filing of that end.
    latest_end = max(item[0] for item in keys)
    same_end = [item for item in keys if item[0] == latest_end]
    chosen = max(same_end, key=lambda item: (item[2], item[1]))
    return chosen[0], chosen[1], chosen[2]


def _assemble_debt(components: dict[str, dict[str, Any]]) -> dict[str, Any]:
    warnings: list[str] = []
    noncurrent = components[DEBT_NONCURRENT]
    current_ltd = components[DEBT_CURRENT_LTD]
    long_total = components[DEBT_LONG_TOTAL]
    debt_current = components[DEBT_CURRENT]
    st_borrow = components[DEBT_ST_BORROWINGS]
    commercial = components[DEBT_COMMERCIAL_PAPER]

    long_field = _unmeasured("long_term_debt_unavailable", raw_unit=USD_UNIT)
    if noncurrent.get("status") == FIELD_MEASURED and current_ltd.get("status") == FIELD_MEASURED:
        long_field = _sum_fields(
            [noncurrent, current_ltd],
            tag="LongTermDebtNoncurrent+LongTermDebtCurrent",
            note="current_and_noncurrent_components",
        )
        if long_total.get("status") == FIELD_MEASURED:
            if not _raw_equal(long_total.get("raw"), long_field.get("raw")):
                warnings.append("long_term_debt_total_differs_from_component_sum")
            else:
                warnings.append("long_term_debt_overlaps_current_and_noncurrent_not_added_twice")
    elif long_total.get("status") == FIELD_MEASURED:
        long_field = dict(long_total)
        long_field["warnings"] = list(long_field.get("warnings") or []) + [
            "LongTermDebt_typically_includes_current_maturities"
        ]
        if current_ltd.get("status") == FIELD_MEASURED:
            warnings.append("LongTermDebtCurrent_not_added_to_LongTermDebt")
    elif noncurrent.get("status") == FIELD_MEASURED and current_ltd.get("status") != FIELD_MEASURED:
        warnings.append("long_term_debt_current_portion_missing")
        long_field = _unmeasured("long_term_debt_incomplete_current_portion_unknown", raw_unit=USD_UNIT)
    elif current_ltd.get("status") == FIELD_MEASURED and noncurrent.get("status") != FIELD_MEASURED:
        warnings.append("long_term_debt_noncurrent_missing")
        long_field = _unmeasured("long_term_debt_incomplete_noncurrent_unknown", raw_unit=USD_UNIT)

    short_field = _unmeasured("short_term_debt_unavailable", raw_unit=USD_UNIT)
    short_complete = False
    if debt_current.get("status") == FIELD_MEASURED:
        # DebtCurrent is current interest-bearing debt. If current LTD is known,
        # extra short-term is the residual only when residual is non-negative.
        if current_ltd.get("status") == FIELD_MEASURED:
            residual = _subtract_raw(debt_current.get("raw"), current_ltd.get("raw"))
            if residual is None or residual < 0:
                warnings.append("debt_current_overlaps_long_term_debt_current_unresolved")
                short_field = _unmeasured("short_term_debt_overlap_unresolved", raw_unit=USD_UNIT)
            else:
                short_field = _scalar_usd_field(
                    residual,
                    tag="DebtCurrent-LongTermDebtCurrent",
                    provenance=debt_current.get("provenance"),
                    warnings=["short_term_excludes_current_maturities_already_in_long_term"],
                )
                short_complete = True
        elif long_total.get("status") == FIELD_MEASURED:
            warnings.append("DebtCurrent_may_overlap_LongTermDebt_current_maturities")
            short_field = _unmeasured("short_term_debt_overlap_with_LongTermDebt_unknown", raw_unit=USD_UNIT)
        else:
            short_field = dict(debt_current)
            short_complete = True
        if st_borrow.get("status") == FIELD_MEASURED or commercial.get("status") == FIELD_MEASURED:
            warnings.append("short_term_components_not_added_on_top_of_DebtCurrent")
    else:
        parts: list[dict[str, Any]] = []
        missing_short = False
        if st_borrow.get("status") == FIELD_MEASURED:
            parts.append(st_borrow)
        if commercial.get("status") == FIELD_MEASURED:
            parts.append(commercial)
        if parts:
            short_field = _sum_fields(parts, tag="+".join(str(p.get("provenance", {}).get("tag") or "") for p in parts))
            # Untagged sibling short-term concepts stay unknown, so short-term is incomplete.
            if st_borrow.get("status") != FIELD_MEASURED or commercial.get("status") != FIELD_MEASURED:
                missing_short = True
                warnings.append("short_term_debt_incomplete_untagged_component_unknown")
            short_complete = not missing_short
        else:
            warnings.append("short_term_debt_untagged_not_assumed_zero")

    debt_total = _unmeasured("interest_bearing_debt_incomplete", raw_unit=USD_UNIT)
    if long_field.get("status") == FIELD_MEASURED and short_complete and short_field.get("status") == FIELD_MEASURED:
        debt_total = _sum_fields([long_field, short_field], tag="interest_bearing_debt")
    else:
        warnings.append("interest_bearing_debt_incomplete_unknown")

    return {
        "debt": debt_total,
        "debt_long_term": long_field,
        "debt_short_term": short_field,
        "warnings": warnings,
    }


def _select_cover_shares(dei: dict[str, Any], as_of: date, *, ticker: str) -> dict[str, Any]:
    block = dei.get(COVER_SHARES_CONCEPT)
    if not isinstance(block, dict):
        field = _unmeasured("cover_shares_unavailable", raw_unit=SHARES_UNIT)
        field["warnings"] = ["cover_page_shares_missing"]
        return field
    unit_rows, unit_mismatch = _unit_rows(block, usd=False)
    warnings: list[str] = []
    if unit_mismatch:
        warnings.append("cover_shares_unit_mismatch")
        field = _unmeasured("cover_shares_unit_mismatch", raw_unit=SHARES_UNIT)
        field["status"] = FIELD_INVALID_UNIT
        field["warnings"] = warnings
        return field
    parsed: list[dict[str, Any]] = []
    for raw in unit_rows[:MAX_FACT_ROWS]:
        point = _parse_instant_point(raw, concept=COVER_SHARES_CONCEPT, as_of=as_of, usd=False)
        if point is None:
            continue
        parsed.append(point)
    if not parsed:
        field = _unmeasured("cover_shares_unavailable", raw_unit=SHARES_UNIT)
        field["warnings"] = warnings
        return field
    latest_filed = max(row["filed"] for row in parsed)
    latest = [row for row in parsed if row["filed"] == latest_filed]
    values = {row["raw"] for row in latest}
    ends = {row["end"] for row in latest}
    if len(values) != 1 or len(ends) != 1:
        field = _conflict_field(COVER_SHARES_CONCEPT, "cover_shares_ambiguous_unit_or_entity", usd=False)
        field["warnings"] = warnings + ["cover_shares_ambiguous"]
        return field
    chosen = max(latest, key=lambda row: (row["end"], row["accn"]))
    field = _instant_field(chosen, usd=False)
    field["share_basis"] = SHARE_BASIS_COVER
    field["current_share_count"] = True
    field["warnings"] = warnings
    if ticker in SHARE_CLASS_TICKERS:
        field["warnings"] = list(field["warnings"]) + ["entity_level_share_count"]
    return field


def _select_diluted_weighted_average(
    us_gaap: dict[str, Any],
    as_of: date,
    revenue: dict[str, Any],
) -> dict[str, Any]:
    warnings = ["diluted_weighted_average_is_not_current_share_count"]
    for concept in DILUTED_WA_CONCEPTS:
        collected = _annual_duration_rows(us_gaap, concept, as_of, usd=False)
        if collected["unit_mismatch"]:
            warnings.append(f"{concept}_unit_mismatch")
        rows = collected["rows"]
        if revenue.get("status") == FIELD_MEASURED:
            start = str(revenue["provenance"]["start"])
            end = str(revenue["provenance"]["end"])
            accn = str(revenue["provenance"]["accn"])
            conflict_keys = {(str(key[0]), str(key[1]), str(key[2])) for key in collected.get("conflict_keys") or []}
            if (start, end, accn) in conflict_keys:
                field = _conflict_field(concept, collected["conflict_reason"], usd=False)
                field["warnings"] = warnings
                field["share_basis"] = SHARE_BASIS_DILUTED_WA
                field["current_share_count"] = False
                return field
            matched = [row for row in rows if row["start"] == start and row["end"] == end and row["accn"] == accn]
            if matched:
                chosen = max(matched, key=lambda row: (row["filed"], row["accn"]))
                field = _duration_field(chosen, usd=False)
                field["share_basis"] = SHARE_BASIS_DILUTED_WA
                field["current_share_count"] = False
                field["warnings"] = warnings
                return field
            continue
        if collected["conflict"] and not rows:
            field = _conflict_field(concept, collected["conflict_reason"], usd=False)
            field["warnings"] = warnings
            field["share_basis"] = SHARE_BASIS_DILUTED_WA
            field["current_share_count"] = False
            return field
        if rows:
            chosen = max(rows, key=lambda row: (row["end"], row["filed"], row["accn"]))
            field = _duration_field(chosen, usd=False)
            field["share_basis"] = SHARE_BASIS_DILUTED_WA
            field["current_share_count"] = False
            field["warnings"] = warnings + ["diluted_shares_period_not_tied_to_selected_revenue"]
            return field
    field = _unmeasured("diluted_weighted_average_unavailable", raw_unit=SHARES_UNIT)
    field["share_basis"] = SHARE_BASIS_DILUTED_WA
    field["current_share_count"] = False
    field["warnings"] = warnings
    return field


def _instant_rows(us_gaap: dict[str, Any], concept: str, as_of: date, *, usd: bool) -> dict[str, Any]:
    warnings: list[str] = []
    block = us_gaap.get(concept)
    if not isinstance(block, dict):
        return {"rows": [], "warnings": warnings, "conflict": False, "conflict_keys": [], "unit_mismatch": False}
    unit_rows, unit_mismatch = _unit_rows(block, usd=usd)
    if unit_mismatch:
        warnings.append(f"{concept}_unit_mismatch")
    parsed: list[dict[str, Any]] = []
    for raw in unit_rows[:MAX_FACT_ROWS]:
        point = _parse_instant_point(raw, concept=concept, as_of=as_of, usd=usd)
        if point is None:
            continue
        parsed.append(point)
    deduped, conflict, conflict_reason, conflict_keys = _dedup_points(parsed, duration=False)
    if conflict:
        warnings.append(conflict_reason or f"{concept}_conflict")
    return {
        "rows": deduped,
        "warnings": warnings,
        "conflict": conflict,
        "conflict_keys": conflict_keys,
        "unit_mismatch": unit_mismatch,
    }


def _instant_at(collected: dict[str, Any], *, end: str, accn: str, concept: str) -> dict[str, Any]:
    conflict_keys = {(str(key[0]), str(key[1])) for key in collected.get("conflict_keys") or []}
    if (end, accn) in conflict_keys:
        return _conflict_field(concept, f"{concept}_conflict", usd=True)
    if collected.get("unit_mismatch") and not collected.get("rows"):
        field = _unmeasured(f"{concept}_unit_mismatch", raw_unit=USD_UNIT)
        field["status"] = FIELD_INVALID_UNIT
        return field
    matches = [row for row in collected.get("rows") or [] if row["end"] == end and row["accn"] == accn]
    if not matches:
        return _unmeasured(f"{concept}_missing_on_balance_period", raw_unit=USD_UNIT)
    chosen = max(matches, key=lambda row: (row["filed"], row["accn"]))
    return _instant_field(chosen, usd=True)


def _parse_duration_point(raw: Mapping[str, Any], *, concept: str, as_of: date, usd: bool) -> dict[str, Any] | None:
    base = _parse_common_point(raw, concept=concept, as_of=as_of, usd=usd)
    if base is None:
        return None
    start = _parse_fact_date(raw.get("start"))
    end = _parse_fact_date(raw.get("end"))
    if start is None or end is None or start >= end:
        return None
    days = (end - start).days
    if days < ANNUAL_MIN_DAYS or days > ANNUAL_MAX_DAYS:
        return None
    if str(raw.get("fp") or "").strip().upper() != "FY":
        return None
    base["start"] = start.isoformat()
    base["end"] = end.isoformat()
    base["duration_days"] = days
    return base


def _parse_instant_point(raw: Mapping[str, Any], *, concept: str, as_of: date, usd: bool) -> dict[str, Any] | None:
    base = _parse_common_point(raw, concept=concept, as_of=as_of, usd=usd)
    if base is None:
        return None
    start_raw = raw.get("start")
    if start_raw not in (None, ""):
        return None
    end = _parse_fact_date(raw.get("end"))
    if end is None:
        return None
    fp = str(raw.get("fp") or "").strip().upper()
    if fp and fp != "FY":
        return None
    base["start"] = None
    base["end"] = end.isoformat()
    return base


def _parse_common_point(raw: Mapping[str, Any], *, concept: str, as_of: date, usd: bool) -> dict[str, Any] | None:
    form = str(raw.get("form") or "").strip()
    if form not in ANNUAL_FORMS:
        return None
    filed = _parse_fact_date(raw.get("filed"))
    if filed is None or filed > as_of:
        return None
    number = _parse_decimal(raw.get("val"))
    if number is None:
        return None
    accn = str(raw.get("accn") or "").strip()
    if not accn:
        return None
    fy_raw = raw.get("fy")
    fy: int | None
    try:
        fy = int(fy_raw) if fy_raw is not None and str(fy_raw).strip() != "" else None
    except (TypeError, ValueError):
        fy = None
    frame = raw.get("frame")
    frame_text = str(frame).strip() if frame not in (None, "") else None
    if frame_text and "Q" in frame_text.upper() and not frame_text.upper().endswith("I"):
        # Duration quarter frames such as CY2018Q2 are not annual periods.
        if raw.get("start") not in (None, ""):
            return None
    return {
        "concept": concept,
        "taxonomy": "dei" if concept == COVER_SHARES_CONCEPT else "us-gaap",
        "unit": USD_UNIT if usd else SHARES_UNIT,
        "raw": number,
        "form": form,
        "fp": str(raw.get("fp") or "").strip().upper(),
        "fy": fy,
        "filed": filed.isoformat(),
        "accn": accn,
        "frame": frame_text,
    }


def _dedup_points(
    rows: list[dict[str, Any]], *, duration: bool
) -> tuple[list[dict[str, Any]], bool, str | None, list[tuple[Any, ...]]]:
    grouped: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for row in rows:
        key = (
            (row["start"], row["end"], row["accn"], row["form"]) if duration else (row["end"], row["accn"], row["form"])
        )
        grouped.setdefault(key, []).append(row)
    out: list[dict[str, Any]] = []
    conflict_keys: list[tuple[Any, ...]] = []
    for key, group in grouped.items():
        values = {item["raw"] for item in group}
        if len(values) > 1:
            conflict_keys.append(key)
            continue
        chosen = max(group, key=lambda item: (item["filed"], item["accn"]))
        out.append(chosen)
    if conflict_keys:
        return out, True, "duplicate_conflicting_values", conflict_keys
    return out, False, None, []


def _unit_rows(concept_payload: dict[str, Any], *, usd: bool) -> tuple[list[dict[str, Any]], bool]:
    units = concept_payload.get("units")
    if not isinstance(units, dict):
        return [], False
    wanted = USD_UNIT if usd else SHARES_UNIT
    rows = units.get(wanted)
    mismatch = any(str(key) != wanted and isinstance(val, list) and val for key, val in units.items())
    if not isinstance(rows, list) or not rows:
        return [], mismatch or bool(units)
    cleaned = [row for row in rows if isinstance(row, dict)]
    return cleaned, mismatch


def _read_companyfacts_member(zip_path: Path, cik: str) -> dict[str, Any]:
    member = f"CIK{cik}.json"
    if not MEMBER_RE.fullmatch(member):
        return {"status": FIELD_UNMEASURED, "reason": "invalid_member_name"}
    try:
        with zipfile.ZipFile(zip_path, "r") as archive:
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
            "zip_filename": ZIP_FILENAME,
            "abspath_omitted": True,
        },
    }


def _load_identity(compact_dir: Path, ticker: str) -> dict[str, Any]:
    path = _safe_join(compact_dir, CIK_MAP_NAME)
    if path is None or not path.is_file():
        return {"status": FIELD_UNMEASURED, "reason": "cik_map_missing", "ticker": ticker}
    matches: list[dict[str, str]] = []
    rows = 0
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                rows += 1
                if rows > MAX_CIK_MAP_ROWS:
                    return {"status": FIELD_UNMEASURED, "reason": "cik_map_too_large", "ticker": ticker}
                code = str(row.get("code") or "").strip().upper()
                if code == ticker:
                    matches.append({str(k): str(v) if v is not None else "" for k, v in row.items()})
    except (OSError, UnicodeError, csv.Error) as exc:
        LOG.warning("Unreadable CIK map: %s", exc)
        return {"status": FIELD_UNMEASURED, "reason": "cik_map_unreadable", "ticker": ticker}
    if not matches:
        return {"status": FIELD_UNMEASURED, "reason": "cik_unmapped", "ticker": ticker}
    if len(matches) > 1:
        ciks = {_normalize_cik(item.get("cik")) for item in matches}
        if len(ciks) != 1:
            return {"status": FIELD_UNMEASURED, "reason": "cik_ambiguous", "ticker": ticker}
    cik = _normalize_cik(matches[0].get("cik"))
    if cik is None:
        return {"status": FIELD_UNMEASURED, "reason": "cik_blank_or_invalid", "ticker": ticker}
    digest = _sha256_file(path)
    return {
        "status": FIELD_MEASURED,
        "ticker": ticker,
        "cik": cik,
        "sec_name": matches[0].get("sec_name") or "",
        "how": matches[0].get("how") or "",
        "provenance": {
            "relpath": CIK_MAP_NAME,
            "sha256": digest,
            "abspath_omitted": True,
        },
    }


def _read_cached_close(compact_dir: Path, ticker: str, as_of: date) -> dict[str, Any]:
    parquet = _safe_join(compact_dir, PRICE_SUBDIR, f"{ticker}.parquet")
    csv_path = _safe_join(compact_dir, PRICE_SUBDIR, f"{ticker}.csv")
    path: Path | None = None
    kind = ""
    if parquet is not None and parquet.is_file():
        path = parquet
        kind = "parquet"
    elif csv_path is not None and csv_path.is_file():
        path = csv_path
        kind = "csv"
    if path is None:
        return {
            "status": FIELD_UNMEASURED,
            "reason": "price_file_missing",
            "field": _unmeasured("price_file_missing", raw_unit="USD_per_share"),
        }
    try:
        rows = _load_price_rows(path, kind)
    except Exception as exc:
        LOG.warning("Unreadable price cache for %s: %s", ticker, exc)
        return {
            "status": FIELD_UNMEASURED,
            "reason": "price_file_unreadable",
            "field": _unmeasured("price_file_unreadable", raw_unit="USD_per_share"),
        }
    if rows is None:
        return {
            "status": FIELD_UNMEASURED,
            "reason": "price_file_unreadable",
            "field": _unmeasured("price_file_unreadable", raw_unit="USD_per_share"),
        }
    chosen: tuple[date, Decimal] | None = None
    future_excluded = 0
    invalid = 0
    seen: set[str] = set()
    duplicate_conflict = False
    for stamp, close in rows:
        if stamp is None or close is None:
            invalid += 1
            continue
        key = stamp.isoformat()
        if key in seen:
            duplicate_conflict = True
            break
        seen.add(key)
        if stamp > as_of:
            future_excluded += 1
            continue
        if close <= 0:
            invalid += 1
            continue
        if chosen is None or stamp > chosen[0]:
            chosen = (stamp, close)
    if duplicate_conflict:
        field = _conflict_field("close", "duplicate_price_dates", usd=True)
        field["raw_unit"] = "USD_per_share"
        return {"status": FIELD_CONFLICT, "reason": "duplicate_price_dates", "field": field}
    if chosen is None:
        return {
            "status": FIELD_UNMEASURED,
            "reason": "price_unavailable_on_or_before_cutoff",
            "field": _unmeasured("price_unavailable_on_or_before_cutoff", raw_unit="USD_per_share"),
            "future_excluded": future_excluded,
        }
    digest = _sha256_file(path)
    field = {
        "status": FIELD_MEASURED,
        "raw": _json_number(chosen[1]),
        "raw_unit": "USD_per_share",
        "value": _json_number(chosen[1]),
        "usd_millions": None,
        "share_millions": None,
        "price_basis": PRICE_BASIS,
        "price_date": chosen[0].isoformat(),
        "provenance": {
            "relpath": f"{PRICE_SUBDIR}/{path.name}",
            "sha256": digest,
            "field": PRICE_FIELD,
            "price_basis": PRICE_BASIS,
            "corporate_action_equivalence_certified": False,
            "abspath_omitted": True,
        },
        "warnings": [
            "close_is_split_adjusted_not_total_return",
            "no_corporate_action_equivalence_certification",
        ],
        "future_excluded": future_excluded,
        "invalid_rows": invalid,
    }
    return {
        "status": FIELD_MEASURED,
        "reason": None,
        "field": field,
        "provenance": field["provenance"],
        "future_excluded": future_excluded,
    }


def _load_price_rows(path: Path, kind: str) -> list[tuple[date | None, Decimal | None]] | None:
    if kind == "csv":
        out: list[tuple[date | None, Decimal | None]] = []
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for idx, row in enumerate(reader):
                if idx >= MAX_PRICE_ROWS:
                    return None
                stamp = _parse_fact_date(row.get("date") or row.get("Date"))
                close = _parse_decimal(row.get(PRICE_FIELD) or row.get("Close"))
                out.append((stamp, close))
        return out
    import pandas as pd

    frame = pd.read_parquet(path)
    if len(frame) > MAX_PRICE_ROWS:
        return None
    if "date" not in frame.columns and "Date" not in frame.columns:
        frame = frame.reset_index()
    date_col = "date" if "date" in frame.columns else "Date" if "Date" in frame.columns else frame.columns[0]
    close_col = PRICE_FIELD if PRICE_FIELD in frame.columns else "Close" if "Close" in frame.columns else None
    if close_col is None:
        return None
    out = []
    for stamp_raw, close_raw in zip(frame[date_col].tolist(), frame[close_col].tolist(), strict=False):
        stamp = _parse_bar_date(stamp_raw)
        close = _parse_decimal(close_raw)
        out.append((stamp, close))
    return out


def _resolve_scope(scope: Mapping[str, Any] | None) -> tuple[Path, Path] | None:
    if not isinstance(scope, Mapping) or not scope:
        return None
    extra = set(scope) - ALLOWED_SCOPE_KEYS
    if extra:
        return None
    compact_raw = scope.get("compact_dir")
    zip_raw = scope.get("companyfacts_zip")
    if compact_raw in (None, "") or zip_raw in (None, ""):
        return None
    compact_dir = Path(str(compact_raw))
    zip_path = Path(str(zip_raw))
    if _path_forbidden(compact_dir) or _path_forbidden(zip_path):
        return None
    try:
        compact_resolved = compact_dir.resolve()
        zip_resolved = zip_path.resolve()
    except OSError:
        return None
    if not compact_resolved.is_dir() or not zip_resolved.is_file():
        return None
    if zip_resolved.name != ZIP_FILENAME:
        return None
    return compact_resolved, zip_resolved


def _safe_join(root: Path, *parts: str) -> Path | None:
    for part in parts:
        text = str(part)
        if not text or text in {".", ".."} or "/" in text or "\\" in text or ":" in text:
            return None
    try:
        candidate = root.joinpath(*parts).resolve()
        candidate.relative_to(root.resolve())
    except (OSError, ValueError):
        LOG.warning("Rejected path outside injected root")
        return None
    if _path_forbidden(candidate):
        return None
    return candidate


def _path_forbidden(path: Path) -> bool:
    lowered = str(path).replace("\\", "/").lower()
    return any(token in lowered for token in FORBIDDEN_PATH_TOKENS)


def _period_age_months(period_end: date, as_of: date) -> int:
    months = (as_of.year - period_end.year) * 12 + (as_of.month - period_end.month)
    if as_of.day < period_end.day:
        months -= 1
    return months


def _apply_host_flags(
    candidates: dict[str, Any],
    *,
    as_of: date,
    share_price: dict[str, Any],
) -> dict[str, Any]:
    blocked: list[str] = []
    stale_period = False
    share_fields = {"coverShares", "dilutedSharesWeightedAverage"}
    never_auto = {"otherClaims", "cashAndRestricted", "debtComponents"}
    for name, field in candidates.items():
        if name == "debtComponents" or not isinstance(field, dict):
            continue
        field.setdefault("auto_apply", False)
        field.setdefault("stale", False)
        field.setdefault("applicable", field.get("status") == FIELD_MEASURED)
        field.setdefault("apply_block_reason", None)
        period_end = None
        provenance: Any = field.get("provenance") if isinstance(field.get("provenance"), dict) else {}
        end_text = provenance.get("end") or field.get("price_date")
        if isinstance(end_text, str):
            period_end = _parse_fact_date(end_text)
        if field.get("status") != FIELD_MEASURED:
            field["auto_apply"] = False
            field["applicable"] = False
            field["apply_block_reason"] = str(field.get("reason") or field.get("status") or "unmeasured")
            blocked.append(name)
            continue
        if name in never_auto:
            field["auto_apply"] = False
            field["apply_block_reason"] = "not_a_workbook_actual_or_unknown"
            blocked.append(name)
            continue
        if period_end is not None and name != "pricePerShare":
            age = _period_age_months(period_end, as_of)
            field["period_age_months"] = age
            if age > STALE_PERIOD_MONTHS:
                field["stale"] = True
                field["applicable"] = False
                field["auto_apply"] = False
                field["apply_block_reason"] = "period_age_exceeds_18_months"
                stale_period = True
                blocked.append(name)
                continue
        if name in share_fields or (name == "coverShares" and share_price.get("mismatch") is True):
            field["auto_apply"] = False
            field["apply_block_reason"] = (
                "share_price_basis_mismatch"
                if share_price.get("mismatch") is True
                else "diluted_weighted_average_is_not_current_share_count"
            )
            blocked.append(name)
            continue
        if name == "dilutedSharesWeightedAverage":
            field["auto_apply"] = False
            field["apply_block_reason"] = "diluted_weighted_average_is_not_current_share_count"
            blocked.append(name)
            continue
        field["auto_apply"] = True
        field["applicable"] = True
        field["stale"] = False
        field["apply_block_reason"] = None
    return {
        "automatic_workbook_write": False,
        "operator_review_required": True,
        "stale_period": stale_period,
        "stale_period_months": STALE_PERIOD_MONTHS,
        "share_auto_apply": False,
        "other_claims_auto_apply": False,
        "blocked_fields": blocked,
        "share_price_mismatch": bool(share_price.get("mismatch")),
    }


def _duration_field(row: dict[str, Any], *, usd: bool) -> dict[str, Any]:
    field = _value_field(row, usd=usd)
    field["provenance"]["start"] = row["start"]
    field["provenance"]["duration_days"] = row.get("duration_days")
    return field


def _instant_field(row: dict[str, Any], *, usd: bool) -> dict[str, Any]:
    return _value_field(row, usd=usd)


def _value_field(row: dict[str, Any], *, usd: bool) -> dict[str, Any]:
    raw = row["raw"]
    millions = _to_millions(raw)
    return {
        "status": FIELD_MEASURED,
        "raw": _json_number(raw),
        "raw_unit": USD_UNIT if usd else SHARES_UNIT,
        "usd_millions": millions if usd else None,
        "share_millions": None if usd else millions,
        "value": millions,
        "provenance": {
            "taxonomy": row["taxonomy"],
            "tag": row["concept"],
            "unit": row["unit"],
            "start": row.get("start"),
            "end": row["end"],
            "fy": row.get("fy"),
            "fp": row.get("fp"),
            "form": row["form"],
            "filed": row["filed"],
            "accn": row["accn"],
            "frame": row.get("frame"),
        },
        "warnings": [],
    }


def _ratio_field(numer: dict[str, Any], denom: dict[str, Any], name: str) -> dict[str, Any]:
    top = _parse_decimal(numer.get("raw"))
    bottom = _parse_decimal(denom.get("raw"))
    if top is None or bottom is None or bottom == 0:
        return _unmeasured(f"{name}_undefined", raw_unit="decimal")
    ratio = top / bottom
    return {
        "status": FIELD_MEASURED,
        "raw": _json_number(ratio),
        "raw_unit": "decimal",
        "usd_millions": None,
        "share_millions": None,
        "value": _json_number(ratio),
        "provenance": {
            "formula": f"{numer['provenance']['tag']}/{denom['provenance']['tag']}",
            "start": denom["provenance"].get("start"),
            "end": denom["provenance"].get("end"),
            "accn": denom["provenance"].get("accn"),
            "filed": denom["provenance"].get("filed"),
            "form": denom["provenance"].get("form"),
            "numerator_tag": numer["provenance"]["tag"],
            "denominator_tag": denom["provenance"]["tag"],
        },
        "warnings": ["measured_historical_ratio_not_forecast_margin"],
    }


def _sum_fields(fields: list[dict[str, Any]], *, tag: str, note: str | None = None) -> dict[str, Any]:
    total = Decimal("0")
    provenances = []
    for field in fields:
        raw = _parse_decimal(field.get("raw"))
        if raw is None:
            return _unmeasured("debt_component_unreadable", raw_unit=USD_UNIT)
        total += raw
        provenances.append(field.get("provenance"))
    first = fields[0].get("provenance") if fields else {}
    warnings = [note] if note else []
    return {
        "status": FIELD_MEASURED,
        "raw": _json_number(total),
        "raw_unit": USD_UNIT,
        "usd_millions": _to_millions(total),
        "share_millions": None,
        "value": _to_millions(total),
        "provenance": {
            "taxonomy": "us-gaap",
            "tag": tag,
            "unit": USD_UNIT,
            "start": None,
            "end": (first or {}).get("end"),
            "fy": (first or {}).get("fy"),
            "fp": (first or {}).get("fp"),
            "form": (first or {}).get("form"),
            "filed": (first or {}).get("filed"),
            "accn": (first or {}).get("accn"),
            "components": provenances,
        },
        "warnings": warnings,
    }


def _scalar_usd_field(
    raw: Decimal,
    *,
    tag: str,
    provenance: Mapping[str, Any] | None,
    warnings: list[str],
) -> dict[str, Any]:
    prov = dict(provenance or {})
    prov["tag"] = tag
    return {
        "status": FIELD_MEASURED,
        "raw": _json_number(raw),
        "raw_unit": USD_UNIT,
        "usd_millions": _to_millions(raw),
        "share_millions": None,
        "value": _to_millions(raw),
        "provenance": prov,
        "warnings": warnings,
    }


def _unmeasured(reason: str, *, raw_unit: str) -> dict[str, Any]:
    return {
        "status": FIELD_UNMEASURED,
        "reason": reason,
        "raw": None,
        "raw_unit": raw_unit,
        "usd_millions": None,
        "share_millions": None,
        "value": None,
        "provenance": None,
        "warnings": [],
    }


def _conflict_field(concept: str, reason: str | None, *, usd: bool) -> dict[str, Any]:
    field = _unmeasured(reason or "conflict", raw_unit=USD_UNIT if usd else SHARES_UNIT)
    field["status"] = FIELD_CONFLICT
    field["provenance"] = {"tag": concept}
    return field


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


def _raw_equal(left: Any, right: Any) -> bool:
    a = _parse_decimal(left)
    b = _parse_decimal(right)
    if a is None or b is None:
        return False
    return a == b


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


def _parse_fact_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    text = str(value).strip()[:10]
    if not ISO_DATE_RE.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _parse_bar_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if ISO_DATE_RE.fullmatch(text[:10]) and (len(text) == 10 or text[10] in {" ", "T"}):
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None
    parsed = getattr(value, "date", None)
    if callable(parsed):
        try:
            out = parsed()
        except Exception:
            return None
        if isinstance(out, datetime):
            return out.date()
        if isinstance(out, date):
            return out
    return None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item and item not in seen:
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
        "candidates": {},
        "assumptions": None,
        "valuation": None,
        "recommendation": None,
        "unmeasured": [],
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
        "candidates": {},
        "assumptions": None,
        "valuation": None,
        "recommendation": None,
        "unmeasured": [],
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
