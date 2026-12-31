"""Read-only independent SPY benchmark qualification evidence.

This module never fetches, never opens a broker session, never reads ``.env``
or secrets, and never defaults to operator disk for tenants. Operator reads
are limited to one canonical quarantined folder unless fixture mode is
explicit. Hash mismatch, path escape, and wrong cutoff fail closed.

Issuer NAV corroboration is not daily market qualification. Missing
independent market dates stay blocked. Promotion and alpha stay false.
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
import zipfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_benchmark_qualification_evidence_v1"
ENGINE_ID = "research_benchmark_qualification_evidence_v1"
SUMMARY_SCHEMA_ID = "research_benchmark_qualification_reviewed_summary_v1"

AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_BLOCKED = "BLOCKED_NOT_QUALIFIED"
STATUS_FAIL_CLOSED = "FAIL_CLOSED"
STATUS_UNAVAILABLE = "unavailable"
QUALIFICATION_NOT_CERTIFIED = "NOT_CERTIFIED"

AS_OF = "2026-12-29"
WINDOW_START = "2015-01-02"
WINDOW_END = "2026-12-29"
GROWTH_BASE_CLOSE = "2015-01-02"
SAME_WINDOW_START = "2015-01-05"
SAME_WINDOW_CUTOFF = "2026-12-28"
PINNED_FILE_COUNT = 18
POST_2021_START = "2021-04-01"
LEAN_END = "2021-03-31"
STRICT_TOLERANCE_USD = 0.002

CANONICAL_ROOT = Path(os.environ.get("TRADINGBOT_CIO_BENCHMARK_QUAL_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "benchmark_qual"))
ALLOWED_SCOPE_KEYS: tuple[str, ...] = ("benchmark_independent_dir",)

PINNED_FILES: dict[str, str] = {
    "reviewed_summary": "reviewed_summary.json",
    "manifest": "manifest.json",
    "missing_market": "missing_independent_market_coverage.json",
    "nav_daily": "parsed/ssga_spy_nav_daily.csv",
    "distributions": "parsed/ssga_spy_distributions_2015_2026.csv",
    "nav_market_tr": "parsed/nav_constructed_tr_vs_market_candidate.csv",
    "market_flags": "parsed/post_2021_local_sessions_independent_market_flag.csv",
    "nav_vs_close": "parsed/local_close_vs_issuer_nav.csv",
    "raw_navhist": "raw/navhist-us-en-spy.xlsx",
    "raw_distributions": "raw/spdr-etf-historical-distributions.xlsx",
    "raw_product_data": "raw/spdr-product-data-us-en.xlsx",
    "raw_pdhist": "raw/pdhist-us-en-spy.xlsx",
    "raw_lean_zip": "raw/lean_master_spy_daily.zip",
    "raw_lean_factors": "raw/lean_master_spy_factors.csv",
    "raw_nyse_20260701": "raw/EQY_US_ARCA_SUM_CLOSE_20260701.txt",
    "raw_nyse_20260702": "raw/EQY_US_ARCA_SUM_CLOSE_20260702.txt",
    "raw_performance": "raw/spdr-performance-us-en.xlsx",
    "raw_factsheet": "raw/factsheet-us-en-spy.pdf",
}

REVIEWED_DIGESTS: dict[str, str] = {
    "reviewed_summary": "6a047d2fb49dc311ff2a564605e0d97631cc254e060177db8209155cfe35a3e8",
    "manifest": "695dada465e829a7e245f465d942bed42b6c9a345f57c3b5f5ada714121cd3f6",
    "missing_market": "a798e17d3a9bbc5e8dd337ad7f770bbd0a4bfd64016a04f78285714d29fd6a14",
    "nav_daily": "f44b16ccb56491f3e4d9398462ea19d91837dd559431fded3abb93c510ff1b80",
    "distributions": "b99520ac5d294d1694728f9ca4c34cac6fd4dee96a903e447cd3a2c586bdc887",
    "nav_market_tr": "26022b84fa4fb70c4ff955e87736f03c2f432a754c0a92cfa9601dae2f8594cd",
    "market_flags": "32028338306710262fe7678b0086d017c4c7c4bac376e666ad2ecf0a131ee2e0",
    "nav_vs_close": "42dc9226359301d3153b803372c719aa3dde81f9be4b65cc3488b174120407eb",
    "raw_navhist": "e785327943d4e7c54ee5ee0a2feb3a50a182258cdcc1f34de571d9f6dab87cc6",
    "raw_distributions": "cda51ef2c83cf024abc960ef072cdb7e4b452598d762bc793a99bd1a7c50e663",
    "raw_product_data": "c7db84bf9db95968e399f948d60bf547770a935ebd5f5d43c8ac521e4c3aae16",
    "raw_pdhist": "ed88a5f41693cd1c4fd8cc564db3029f0ed07496c1fdd5bd6d19a226a5e481e1",
    "raw_lean_zip": "aaa1febad0cb8f91011212c92ff7caac6d4d6415a3b7f73c4b98c438db4274ad",
    "raw_lean_factors": "ad53e292de2e7076ff36721e1dcffd1db0d04fe6813b59aeece8620fb0d4cec1",
    "raw_nyse_20260701": "1108f9e8d6191811f8e42b482cc582771de155d49ccefe137fcd75182858edd8",
    "raw_nyse_20260702": "3e9f99641c808ef9a9d453878f8db4a371ce7da9c3ae4d32d17797741788da0e",
    "raw_performance": "9f8a8eed52eeeb5ceeba28ddef4a0ffa329a3db786a26283aeafddf3802706b1",
    "raw_factsheet": "b4daa578ceb976dc6debab7e7b202ccf282f17d291fe31d9fe2240d4becbdcfa",
}

OFFICIAL_URLS: dict[str, str] = {
    "navhist": "https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-spy.xlsx",
    "distributions": "https://www.ssga.com/library-content/products/fund-data/etfs/us/spdr-etf-historical-distributions.xlsx",
    "product_data": "https://www.ssga.com/library-content/products/fund-data/etfs/us/spdr-product-data-us-en.xlsx",
    "pdhist": "https://www.ssga.com/library-content/products/fund-data/etfs/us/pdhist-us-en-spy.xlsx",
    "nyse_sample_dir": "https://ftp.nyse.com/Historical%20Data%20Samples/TAQ%20CLOSING%20PRICES/",
    "lean_factors": "https://raw.githubusercontent.com/QuantConnect/Lean/master/Data/equity/usa/factor_files/spy.csv",
    "lean_daily": "https://raw.githubusercontent.com/QuantConnect/Lean/master/Data/equity/usa/daily/spy.zip",
    "fred_sp500": "https://fred.stlouisfed.org/series/SP500",
    "fred_sp500_csv": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500",
    "performance": "https://www.ssga.com/library-content/products/fund-data/etfs/us/spdr-performance-us-en.xlsx",
    "factsheet": "https://www.ssga.com/library-content/products/factsheets/etfs/us/factsheet-us-en-spy.pdf",
    "nyse_20260701": "https://ftp.nyse.com/Historical%20Data%20Samples/TAQ%20CLOSING%20PRICES/EQY_US_ARCA_SUM_CLOSE_20260701.txt",
    "nyse_20260702": "https://ftp.nyse.com/Historical%20Data%20Samples/TAQ%20CLOSING%20PRICES/EQY_US_ARCA_SUM_CLOSE_20260702.txt",
}

RECEIPT_PIN_NAMES: dict[str, str] = {
    "ssga_navhist_spy": "raw_navhist",
    "ssga_pdhist_spy": "raw_pdhist",
    "ssga_distributions": "raw_distributions",
    "ssga_product_data": "raw_product_data",
    "ssga_performance": "raw_performance",
    "ssga_factsheet_spy": "raw_factsheet",
    "lean_master_spy_factors": "raw_lean_factors",
    "lean_master_spy_daily": "raw_lean_zip",
    "nyse_arca_close_sample_20260701": "raw_nyse_20260701",
    "nyse_arca_close_sample_20260702": "raw_nyse_20260702",
}

MAX_JSON_BYTES = 256_000
MAX_CSV_BYTES = 500_000
MAX_TEXT_BYTES = 1_200_000
MAX_RAW_BYTES = 2_000_000
MAX_CSV_ROWS = 10_000
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ABS_PATH_RE = re.compile(
    r"(?i)(?:(?<![A-Za-z])[A-Za-z]:[\\/][^\s\"']+|\\\\[^\s\"']+|/(?:Users|home|tmp|var|opt)/[^\s\"']+)"
)
FILE_ATTRIBUTE_REPARSE_POINT = 0x400

CSV_HEADERS: dict[str, tuple[str, ...]] = {
    "nav_daily": ("date", "nav"),
    "distributions": ("ex_date", "cash_distribution_usd"),
    "nav_market_tr": (
        "date",
        "nav_price_return",
        "nav_cash_reinvested_exdate_return",
        "price_return",
        "cash_reinvested_total_return",
    ),
    "market_flags": ("date", "close", "independent_market_close_confirmed", "independent_source"),
    "nav_vs_close": ("date", "close", "nav"),
    "raw_lean_factors": (),
}


def canonical_benchmark_root() -> Path:
    return CANONICAL_ROOT


def research_benchmark_qualification_evidence_contract() -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "engine": ENGINE_ID,
        "module": "core.research_benchmark_qualification_evidence",
        "audience_default": AUDIENCE_TENANT,
        "tenant_reads_disk": False,
        "canonical_root_required": True,
        "fixture_mode_test_only": True,
        "network": False,
        "live_api": False,
        "promotion": False,
        "alpha_claim": False,
        "qualification": False,
        "certification": False,
        "tolerance_waived": False,
        "as_of": AS_OF,
        "same_window_cutoff": SAME_WINDOW_CUTOFF,
        "growth_base_close": GROWTH_BASE_CLOSE,
        "first_return_date": SAME_WINDOW_START,
        "pinned_file_count": PINNED_FILE_COUNT,
        "allowed_scope_keys": list(ALLOWED_SCOPE_KEYS),
        "official_urls": dict(OFFICIAL_URLS),
        "abspath_omitted": True,
        "integration": {
            "route_later": "source coverage extension after independent review",
            "do_not_edit": [
                "signal_edge_ledger.json",
                "phase1_progress_signal_gate.json",
            ],
        },
    }


def build_research_benchmark_qualification_evidence(
    *,
    snapshot: Mapping[str, Any] | None = None,
    evidence_scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
    as_of: str | None = None,
    fixture_mode: bool = False,
) -> dict[str, Any]:
    audience_key = str(audience or AUDIENCE_TENANT).strip().lower()
    cutoff = AS_OF if as_of in (None, "") else str(as_of).strip()
    if audience_key not in ALLOWED_AUDIENCES:
        return _closed(audience=audience_key, as_of=cutoff, reason="unknown_audience")
    if audience_key == AUDIENCE_TENANT:
        if evidence_scope or snapshot is not None or fixture_mode:
            LOG.warning("Tenant benchmark qualification refused operator evidence scope")
        return _closed(audience=AUDIENCE_TENANT, as_of=cutoff, reason="tenant_fail_closed")
    if cutoff != AS_OF or not DATE_RE.match(cutoff):
        return _closed(audience=AUDIENCE_OPERATOR, as_of=cutoff, reason="wrong_cutoff")
    if snapshot is not None:
        return _closed(audience=AUDIENCE_OPERATOR, as_of=cutoff, reason="snapshot_injection_forbidden")
    if not evidence_scope:
        return _closed(audience=AUDIENCE_OPERATOR, as_of=cutoff, reason="missing_evidence_scope")
    scope_error = _validate_scope(evidence_scope, fixture_mode=fixture_mode)
    if scope_error:
        status = STATUS_UNAVAILABLE if scope_error == "canonical_root_unavailable" else STATUS_FAIL_CLOSED
        return _closed(audience=AUDIENCE_OPERATOR, as_of=cutoff, reason=scope_error, status=status)
    root = _plain_existing_dir(Path(str(evidence_scope["benchmark_independent_dir"])))
    if root is None:
        return _closed(
            audience=AUDIENCE_OPERATOR,
            as_of=cutoff,
            reason="canonical_root_unavailable",
            status=STATUS_UNAVAILABLE,
        )
    measured = _measure_root(root, fixture_mode=fixture_mode)
    return _finalize(measured, as_of=cutoff)


def compact_research_benchmark_qualification_diagnostic(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        return _redact(
            {
                "schema_id": SCHEMA_ID,
                "status": STATUS_FAIL_CLOSED,
                "reason": "invalid_payload",
                "promotion": False,
                "alpha_claim": False,
                "qualification": False,
            }
        )
    keep = (
        "schema_id",
        "status",
        "reason",
        "as_of",
        "audience",
        "promotion",
        "alpha_claim",
        "qualification",
        "certification",
        "tolerance_waived",
        "nav_economic_corroboration",
        "daily_market_qualification",
        "same_window_returns",
        "lean_strict",
        "official_market_closes",
        "missing_market",
        "source_clocks",
        "hash_checks",
        "blockers",
    )
    return _redact({key: payload.get(key) for key in keep})


def _closed(
    *,
    audience: str,
    as_of: str | None,
    reason: str,
    status: str = STATUS_FAIL_CLOSED,
) -> dict[str, Any]:
    return _redact(
        {
            "schema_id": SCHEMA_ID,
            "engine": ENGINE_ID,
            "ok": False,
            "status": status,
            "reason": reason,
            "audience": audience,
            "authorized": audience == AUDIENCE_OPERATOR and status != STATUS_FAIL_CLOSED,
            "as_of": as_of,
            "research_only": True,
            "promotion": False,
            "alpha_claim": False,
            "qualification": False,
            "certification": False,
            "tolerance_waived": False,
            "nav_economic_corroboration": {"status": "unmeasured", "measured": False},
            "daily_market_qualification": {
                "status": "blocked",
                "qualified": False,
                "missing_sessions": None,
            },
            "same_window_returns": None,
            "lean_strict": None,
            "official_market_closes": [],
            "missing_market": None,
            "source_clocks": {},
            "official_urls": dict(OFFICIAL_URLS),
            "hash_checks": {
                "passed": 0,
                "failed": 0,
                "missing": 0,
                "verified": 0,
                "expected": PINNED_FILE_COUNT,
                "files": [],
            },
            "hash_mismatches": [],
            "blockers": [reason, "daily_market_qualification_blocked"],
            "abspath_omitted": True,
            "network": False,
        }
    )


def _validate_scope(evidence_scope: Mapping[str, Any], *, fixture_mode: bool) -> str | None:
    if not isinstance(evidence_scope, Mapping):
        return "malformed_scope"
    unknown = [key for key in evidence_scope if key not in ALLOWED_SCOPE_KEYS]
    if unknown:
        return "unknown_scope_key"
    if set(evidence_scope) != set(ALLOWED_SCOPE_KEYS):
        return "incomplete_scope"
    value = evidence_scope.get("benchmark_independent_dir")
    if value in (None, ""):
        return "incomplete_scope"
    text = str(value)
    if _is_env_alias_text(text):
        return "forbidden_env_path"
    path = Path(text)
    if ".." in path.parts:
        return "path_escape"
    if not fixture_mode:
        expected = _plain_existing_dir(CANONICAL_ROOT)
        if expected is None:
            return "canonical_root_unavailable"
    plain = _plain_existing_dir(path)
    if plain is None:
        return "scope_path_missing_or_redirected"
    if not fixture_mode:
        expected = _plain_existing_dir(CANONICAL_ROOT)
        if expected is None:
            return "canonical_root_unavailable"
        if plain != expected:
            return "scope_not_canonical"
    return None


def _measure_root(root: Path, *, fixture_mode: bool) -> dict[str, Any]:
    files: dict[str, Any] = {}
    hash_files: list[dict[str, Any]] = []
    mismatches: list[str] = []
    missing: list[str] = []
    failed = 0
    hashed = 0
    for name, relpath in PINNED_FILES.items():
        path = _safe_join(root, relpath)
        receipt = {"name": name, "relpath": relpath, "status": "missing", "sha256": None}
        if path is None:
            receipt["status"] = "invalid"
            failed += 1
            hash_files.append(receipt)
            mismatches.append(name)
            continue
        raw, digest, _size, error = _read_regular_file(path)
        if error == "missing":
            missing.append(name)
            hash_files.append(receipt)
            continue
        if error or raw is None or digest is None:
            receipt["status"] = "invalid"
            failed += 1
            hash_files.append(receipt)
            mismatches.append(name)
            continue
        hashed += 1
        receipt["sha256"] = digest
        expected = REVIEWED_DIGESTS[name]
        if digest != expected:
            receipt["status"] = "hash_mismatch"
            failed += 1
            mismatches.append(name)
            hash_files.append(receipt)
            continue
        parsed, parse_error = _parse_bytes(name, relpath, raw)
        if parse_error:
            receipt["status"] = "invalid"
            failed += 1
            mismatches.append(name)
            hash_files.append(receipt)
            continue
        receipt["status"] = "verified"
        files[name] = parsed
        hash_files.append(receipt)
    return {
        "files": files,
        "hash_files": hash_files,
        "mismatches": mismatches,
        "missing": missing,
        "hashed": hashed,
        "failed": failed,
        "fixture_mode": fixture_mode,
    }


def _finalize(measured: Mapping[str, Any], *, as_of: str) -> dict[str, Any]:
    missing = list(measured["missing"])
    mismatches = list(measured["mismatches"])
    hash_checks = {
        "passed": sum(1 for row in measured["hash_files"] if row["status"] == "verified"),
        "failed": measured["failed"],
        "missing": len(missing),
        "hashed": measured["hashed"],
        "verified": sum(1 for row in measured["hash_files"] if row["status"] == "verified"),
        "files": [
            {"name": row["name"], "status": row["status"], "sha256": row["sha256"]}
            for row in measured["hash_files"]
        ],
    }
    if missing and not measured["files"]:
        return _closed(
            audience=AUDIENCE_OPERATOR,
            as_of=as_of,
            reason="canonical_root_unavailable",
            status=STATUS_UNAVAILABLE,
        )
    if missing or mismatches or hash_checks["verified"] != len(PINNED_FILES):
        payload = _closed(
            audience=AUDIENCE_OPERATOR,
            as_of=as_of,
            reason="hash_or_source_invalid" if mismatches else "missing_source",
        )
        payload["hash_checks"] = hash_checks
        payload["hash_mismatches"] = mismatches
        payload["blockers"] = [payload["reason"], "daily_market_qualification_blocked"]
        return _redact(payload)

    files = measured["files"]
    recomputed = _recompute(files)
    if recomputed.get("error"):
        payload = _closed(audience=AUDIENCE_OPERATOR, as_of=as_of, reason=str(recomputed["error"]))
        payload["hash_checks"] = hash_checks
        return _redact(payload)

    summary = files["reviewed_summary"]
    if not _summary_matches(summary, recomputed):
        payload = _closed(audience=AUDIENCE_OPERATOR, as_of=as_of, reason="reviewed_summary_mismatch")
        payload["hash_checks"] = hash_checks
        return _redact(payload)

    clocks = _source_clocks(files["manifest"])
    payload = {
        "schema_id": SCHEMA_ID,
        "engine": ENGINE_ID,
        "ok": True,
        "status": STATUS_BLOCKED,
        "reason": "independent_daily_market_history_missing",
        "audience": AUDIENCE_OPERATOR,
        "authorized": True,
        "as_of": as_of,
        "research_only": True,
        "promotion": False,
        "alpha_claim": False,
        "qualification": False,
        "certification": False,
        "tolerance_waived": False,
        "window": {
            "start": WINDOW_START,
            "end": WINDOW_END,
            "growth_base_close": GROWTH_BASE_CLOSE,
            "first_return_date": SAME_WINDOW_START,
            "same_window_start": SAME_WINDOW_START,
            "same_window_cutoff": SAME_WINDOW_CUTOFF,
            "post_2021_start": POST_2021_START,
            "lean_independent_end": LEAN_END,
        },
        "nav_economic_corroboration": {
            "status": "measured",
            "measured": True,
            "basis": "issuer_nav_per_share",
            "distinct_from_market": True,
            "post_2021_nav_sessions": recomputed["nav_post_2021"],
            "post_2021_local_sessions": recomputed["post_2021_local"],
            "coverage_label": f"{recomputed['nav_post_2021']}/{recomputed['post_2021_local']}",
            "nav_last": recomputed["nav_last"],
            "missing_dates": recomputed["nav_missing_post_2021"],
            "qualifies_daily_market": False,
        },
        "daily_market_qualification": {
            "status": "blocked",
            "qualified": False,
            "basis": "secondary_market_close",
            "independent_daily_history_post_2021": False,
            "confirmed_closes": recomputed["confirmed_count"],
            "missing_sessions": recomputed["missing_count"],
            "missing_first": recomputed["missing_first"],
            "missing_last": recomputed["missing_last"],
        },
        "same_window_returns": {
            "base_close_date": GROWTH_BASE_CLOSE,
            "first_return_date": SAME_WINDOW_START,
            "start": SAME_WINDOW_START,
            "end": SAME_WINDOW_CUTOFF,
            "nav_price_growth_pct": recomputed["nav_price_growth_pct"],
            "nav_cash_reinvested_growth_pct": recomputed["nav_cash_growth_pct"],
            "market_price_growth_pct": recomputed["market_price_growth_pct"],
            "market_cash_reinvested_growth_pct": recomputed["market_cash_growth_pct"],
            "nav_basis": "issuer_nav",
            "market_basis": "local_secondary_close_unqualified_post_2021",
            "price_vs_cash_separated": True,
        },
        "lean_strict": {
            "tolerance_usd": STRICT_TOLERANCE_USD,
            "matched_distribution_events": recomputed["lean_events"],
            "strict_failures": recomputed["lean_failures"],
            "passed": False,
            "waived": False,
            "failures": recomputed["lean_failure_rows"],
            "failures_source": "reviewed_manifest",
            "freshly_recomputed_from_raw": False,
        },
        "official_market_closes": recomputed["official_closes"],
        "missing_market": {
            "blocked": True,
            "missing_sessions": recomputed["missing_count"],
            "missing_first": recomputed["missing_first"],
            "missing_last": recomputed["missing_last"],
        },
        "source_clocks": clocks,
        "official_urls": dict(OFFICIAL_URLS),
        "hash_checks": {**hash_checks, "expected": PINNED_FILE_COUNT},
        "hash_mismatches": [],
        "blockers": [
            "independent_daily_market_history_missing",
            "strict_lean_cash_tolerance_failed",
            "nav_is_not_market_qualification",
        ],
        "limitations": [
            "Issuer NAV corroboration is not daily market qualification.",
            "Three official closes are not a dated daily history.",
            "Aligned growth uses base close 2015-01-02 through 2026-12-28. First return date is 2015-01-05.",
            "Strict 0.002 USD LEAN cash check failed 12 of 25 events. Failures are loaded from the reviewed manifest, not freshly recomputed from raw factor files. Tolerance is not waived.",
            "The 2026-12-28 SSGA snapshot close is taken from pinned market_flags, not freshly recomputed from the product-data workbook.",
            "FRED SP500 is price-only. The failed attempt stored no raw bytes or hash.",
            "Promotion stays false. This is not alpha and not certification.",
        ],
        "abspath_omitted": True,
        "network": False,
    }
    return _redact(payload)


def _recompute(files: Mapping[str, Any]) -> dict[str, Any]:
    nav_rows = files["nav_daily"]
    dist_rows = files["distributions"]
    tr_rows = files["nav_market_tr"]
    flag_rows = files["market_flags"]
    close_rows = files["nav_vs_close"]
    nyse_a = files["raw_nyse_20260701"]
    nyse_b = files["raw_nyse_20260702"]
    lean_zip = files["raw_lean_zip"]
    manifest = files["manifest"]
    missing_doc = files["missing_market"]

    nav_dates = [row["date"] for row in nav_rows if DATE_RE.match(row.get("date", ""))]
    if not nav_dates:
        return {"error": "missing_nav_dates"}
    nav_post = [d for d in nav_dates if POST_2021_START <= d <= WINDOW_END]
    flag_dates = [row["date"] for row in flag_rows if DATE_RE.match(row.get("date", ""))]
    if len(flag_dates) != 1443:
        return {"error": "malformed_market_flag_dates"}
    confirmed = [
        row
        for row in flag_rows
        if str(row.get("independent_market_close_confirmed", "")).strip().lower() in {"true", "1"}
    ]
    missing = [
        row
        for row in flag_rows
        if str(row.get("independent_market_close_confirmed", "")).strip().lower() not in {"true", "1"}
    ]
    if [row["date"] for row in confirmed] != ["2026-07-01", "2026-07-02", "2026-12-28"]:
        return {"error": "official_market_dates_mismatch"}
    if not isinstance(missing_doc, Mapping):
        return {"error": "malformed_missing_market"}
    if missing_doc.get("independent_market_closes_confirmed") != 3:
        return {"error": "official_market_dates_mismatch"}
    if missing_doc.get("missing_independent_market_close_sessions") != 1440:
        return {"error": "missing_market_count_mismatch"}
    if missing_doc.get("missing_first") != "2021-04-01" or missing_doc.get("missing_last") != WINDOW_END:
        return {"error": "missing_market_dates_mismatch"}

    spy_a = _nyse_spy_last(nyse_a)
    spy_b = _nyse_spy_last(nyse_b)
    if spy_a is None or spy_b is None:
        return {"error": "missing_nyse_spy_row"}
    flag_close = {row["date"]: _finite(row.get("close")) for row in confirmed}
    if flag_close.get("2026-07-01") != spy_a["last"] or flag_close.get("2026-07-02") != spy_b["last"]:
        return {"error": "nyse_close_mismatch"}
    if spy_a["cusip"] != "78462F103" or spy_b["cusip"] != "78462F103":
        return {"error": "nyse_cusip_mismatch"}
    snapshot_close = flag_close.get("2026-12-28")
    if snapshot_close is None:
        return {"error": "missing_snapshot_close"}

    if not tr_rows or tr_rows[0]["date"] != SAME_WINDOW_START or tr_rows[-1]["date"] != SAME_WINDOW_CUTOFF:
        return {"error": "wrong_same_window_cutoff"}
    if not close_rows or close_rows[0].get("date") != GROWTH_BASE_CLOSE or close_rows[-1].get("date") != SAME_WINDOW_CUTOFF:
        return {"error": "wrong_growth_base_close"}

    def growth(column: str) -> float | None:
        total = 1.0
        for row in tr_rows:
            value = _finite(row.get(column))
            if value is None:
                return None
            total *= 1.0 + value
        return (total - 1.0) * 100.0

    nav_price = growth("nav_price_return")
    nav_cash = growth("nav_cash_reinvested_exdate_return")
    mkt_price = growth("price_return")
    mkt_cash = growth("cash_reinvested_total_return")
    if None in (nav_price, nav_cash, mkt_price, mkt_cash):
        return {"error": "nonfinite_return"}

    lean_events = [
        row
        for row in dist_rows
        if DATE_RE.match(row.get("ex_date", "")) and WINDOW_START <= row["ex_date"] <= LEAN_END
    ]
    fail_rows = []
    detail = ((manifest.get("reconciliation") or {}).get("strict_failures_detail")) or []
    if not isinstance(detail, list):
        return {"error": "malformed_lean_failures"}
    for item in detail:
        if not isinstance(item, Mapping):
            return {"error": "malformed_lean_failures"}
        date = str(item.get("date") or "")
        cash = _finite(item.get("cash_distribution_usd"))
        implied = _finite(item.get("lean_implied_cash_from_factor_usd"))
        err = _finite(item.get("abs_err"))
        if not DATE_RE.match(date) or cash is None or implied is None or err is None:
            return {"error": "malformed_lean_failures"}
        if err < STRICT_TOLERANCE_USD:
            return {"error": "strict_failure_below_threshold"}
        fail_rows.append(
            {
                "date": date,
                "cash_distribution_usd": cash,
                "lean_implied_cash_from_factor_usd": implied,
                "abs_err": err,
            }
        )
    lean_last = _lean_zip_last_date(lean_zip)
    if lean_last != LEAN_END:
        return {"error": "lean_end_mismatch"}

    return {
        "nav_post_2021": len(nav_post),
        "post_2021_local": len(flag_dates),
        "nav_last": nav_dates[-1],
        "nav_missing_post_2021": [WINDOW_END] if WINDOW_END not in nav_post else [],
        "confirmed_count": len(confirmed),
        "missing_count": len(missing),
        "missing_first": missing[0]["date"] if missing else None,
        "missing_last": missing[-1]["date"] if missing else None,
        "nav_price_growth_pct": nav_price,
        "nav_cash_growth_pct": nav_cash,
        "market_price_growth_pct": mkt_price,
        "market_cash_growth_pct": mkt_cash,
        "lean_events": len(lean_events),
        "lean_failures": len(fail_rows),
        "lean_failure_rows": fail_rows,
        "official_closes": [
            {
                "date": "2026-07-01",
                "close": spy_a["last"],
                "source": confirmed[0].get("independent_source") or "nyse_arca_taq_sample_last",
                "cusip": spy_a["cusip"],
                "url": OFFICIAL_URLS["nyse_20260701"],
                "close_loaded_from": "pinned_nyse_raw_and_market_flags",
            },
            {
                "date": "2026-07-02",
                "close": spy_b["last"],
                "source": confirmed[1].get("independent_source") or "nyse_arca_taq_sample_last",
                "cusip": spy_b["cusip"],
                "url": OFFICIAL_URLS["nyse_20260702"],
                "close_loaded_from": "pinned_nyse_raw_and_market_flags",
            },
            {
                "date": "2026-12-28",
                "close": snapshot_close,
                "source": confirmed[2].get("independent_source") or "ssga_product_data_snapshot_closing_price",
                "cusip": "78462F103",
                "url": OFFICIAL_URLS["product_data"],
                "close_loaded_from": "pinned_market_flags",
                "freshly_recomputed_from_raw_product_data": False,
            },
        ],
    }


def _summary_matches(summary: Any, recomputed: Mapping[str, Any]) -> bool:
    if not isinstance(summary, Mapping):
        return False
    if summary.get("schema_id") != SUMMARY_SCHEMA_ID:
        return False
    if summary.get("as_of") != AS_OF or summary.get("same_window_cutoff") != SAME_WINDOW_CUTOFF:
        return False
    if summary.get("promotion") is not False or summary.get("alpha_claim") is not False:
        return False
    if summary.get("tolerance_waived") is not False:
        return False
    nav: Any = summary.get("nav") if isinstance(summary.get("nav"), Mapping) else {}
    market: Any = summary.get("market") if isinstance(summary.get("market"), Mapping) else {}
    returns: Any = summary.get("returns_same_window") if isinstance(summary.get("returns_same_window"), Mapping) else {}
    lean: Any = summary.get("lean_strict") if isinstance(summary.get("lean_strict"), Mapping) else {}
    checks = [
        nav.get("post_2021_rows") == recomputed["nav_post_2021"],
        nav.get("post_2021_local_sessions") == recomputed["post_2021_local"],
        market.get("confirmed_count") == recomputed["confirmed_count"],
        market.get("missing_count") == recomputed["missing_count"],
        market.get("blocked") is True,
        lean.get("matched_distribution_events") == recomputed["lean_events"] == 25,
        lean.get("strict_failures") == recomputed["lean_failures"] == 12,
        lean.get("waived") is False,
        returns.get("end") == SAME_WINDOW_CUTOFF,
        _close(returns.get("nav_cash_reinvested_growth_pct"), recomputed["nav_cash_growth_pct"]),
        _close(returns.get("market_cash_reinvested_growth_pct"), recomputed["market_cash_growth_pct"]),
        _close(returns.get("nav_price_growth_pct"), recomputed["nav_price_growth_pct"]),
        _close(returns.get("market_price_growth_pct"), recomputed["market_price_growth_pct"]),
    ]
    return all(checks)


def _source_clocks(manifest: Any) -> dict[str, Any]:
    clocks: dict[str, Any] = {}
    if not isinstance(manifest, Mapping):
        return clocks
    for rec in manifest.get("receipts") or []:
        if not isinstance(rec, Mapping):
            continue
        rec_id = str(rec.get("id") or "")
        url = str(rec.get("url") or "")
        if not rec_id or not url.startswith("https://"):
            continue
        digest = str(rec.get("sha256") or "")
        pin_name = RECEIPT_PIN_NAMES.get(rec_id)
        failed_no_bytes = rec.get("ok") is False and (rec.get("bytes") in (0, None) or not SHA256_RE.match(digest))
        if rec_id == "fred_sp500_price" or failed_no_bytes:
            clocks[rec_id] = {
                "url": url,
                "status": "FAILED_NO_BYTES",
                "attempted_at_utc": rec.get("retrieved_at_utc"),
                "retrieved_at_utc": None,
                "sha256": None,
                "http_status": rec.get("http_status"),
                "successful_receipt": False,
                "hash_verified": False,
                "basis": rec.get("basis")
                or ("sp500_price_index_not_total_return_not_spy" if rec_id == "fred_sp500_price" else None),
                "price_only": rec_id.startswith("fred_"),
            }
            continue
        if rec.get("ok") is not True:
            clocks[rec_id] = {
                "url": url,
                "status": "FAILED_HTTP",
                "attempted_at_utc": rec.get("retrieved_at_utc"),
                "retrieved_at_utc": None,
                "sha256": digest if SHA256_RE.match(digest) else None,
                "http_status": rec.get("http_status"),
                "successful_receipt": False,
                "hash_verified": False,
                "pin_status": "receipt_only_unverified",
            }
            continue
        verified = bool(pin_name and digest == REVIEWED_DIGESTS.get(pin_name))
        clocks[rec_id] = {
            "url": url,
            "status": "PINNED_VERIFIED" if verified else "RECEIPT_ONLY_UNVERIFIED",
            "retrieved_at_utc": rec.get("retrieved_at_utc"),
            "attempted_at_utc": None,
            "sha256": digest if SHA256_RE.match(digest) else None,
            "http_status": rec.get("http_status"),
            "successful_receipt": True,
            "hash_verified": verified,
            "pin_name": pin_name,
            "basis": rec.get("basis"),
        }
    return clocks


def _nyse_spy_last(text: str) -> dict[str, Any] | None:
    for line in str(text).splitlines():
        parts = line.split("|")
        if parts and parts[0] == "SPY" and len(parts) > 8:
            last = _finite(parts[5])
            if last is None:
                return None
            return {"cusip": parts[1], "last": last, "trade_date": parts[8]}
    return None


def _lean_zip_last_date(raw: bytes) -> str | None:
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            name = archive.namelist()[0]
            lines = archive.read(name).decode("utf-8").strip().splitlines()
    except (OSError, zipfile.BadZipFile, UnicodeError, IndexError):
        return None
    if not lines:
        return None
    stamp = lines[-1].split(",")[0][:8]
    if len(stamp) != 8 or not stamp.isdigit():
        return None
    return f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}"


def _parse_bytes(name: str, relpath: str, raw: bytes) -> tuple[Any, str | None]:
    suffix = Path(relpath).suffix.lower()
    try:
        if suffix in {".xlsx", ".zip", ".pdf"}:
            return raw, None
        text = raw.decode("utf-8")
        if suffix == ".json":
            payload = json.loads(text)
            if not isinstance(payload, Mapping):
                return None, "malformed_schema"
            return payload, None
        if suffix == ".csv":
            if name == "raw_lean_factors":
                return text, None
            reader = csv.DictReader(io.StringIO(text))
            headers = tuple(reader.fieldnames or ())
            required = CSV_HEADERS.get(name, ())
            if not headers or any(col not in headers for col in required):
                return None, "malformed_header"
            rows = []
            for row in reader:
                if None in row:
                    return None, "malformed_row"
                rows.append({str(k): "" if v is None else str(v) for k, v in row.items() if k is not None})
                if len(rows) > MAX_CSV_ROWS:
                    return None, "too_many_rows"
            return rows, None
        if suffix == ".txt":
            return text, None
    except (UnicodeError, json.JSONDecodeError, csv.Error):
        return None, "invalid"
    return None, "unsupported"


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
    if suffix == ".json":
        cap = MAX_JSON_BYTES
    elif suffix == ".csv":
        cap = MAX_CSV_BYTES
    elif suffix == ".txt":
        cap = MAX_TEXT_BYTES
    else:
        cap = MAX_RAW_BYTES
    if st.st_size > cap:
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
        if path.anchor and _is_reparse_or_symlink(Path(path.anchor)):
            return True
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


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _close(left: Any, right: Any, tol: float = 1e-9) -> bool:
    a = _finite(left)
    b = _finite(right)
    if a is None or b is None:
        return False
    return abs(a - b) <= tol


def _redact(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(k): _redact(v) for k, v in value.items() if not _looks_like_secret_key(str(k))}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, str):
        if value.startswith("https://") or value.startswith("http://"):
            return value
        return ABS_PATH_RE.sub("[path omitted]", value)
    return value


def _looks_like_secret_key(key: str) -> bool:
    lowered = key.lower()
    return any(token in lowered for token in ("password", "secret", "token", "api_key", "authorization"))
