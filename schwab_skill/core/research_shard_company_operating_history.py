"""Isolated shard company operating-history adapter.

Read-only. Serves META, GOOGL, and WMT from hash-pinned report109 artifacts.
Canonical sources are fixed. Callers cannot inject paths. No network, no
.env, no broker, no production mount.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import os
import re
import stat
import time
import zipfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

from core.cio_evidence_paths import compact_dir, companyfacts_zip, frozen_company_history_core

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

ADAPTER_ROOT = Path(os.environ.get("TRADINGBOT_CIO_COMPANY_SHARD_ADAPTER_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "company_shard_adapter"))
SOURCE_ROOT = Path(os.environ.get("TRADINGBOT_CIO_COMPANY_SHARDS_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "company_shards"))
COMPACT_DIR = compact_dir()
COMPANYFACTS_ZIP = companyfacts_zip()
FROZEN_CORE = frozen_company_history_core()
FROZEN_CORE_SHA256 = "a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153"
FROZEN_CORE_BYTES = 102663
REVIEWED_AS_OF = "2026-12-29"
REPORT109_SHA256 = "1433f898911245c51cd3fd7c91e09ac5479caaadbeb93943c2531aeef7cb5c39"
REPORT109_BYTES = 10317
COVERAGE_SHA256 = "0d67172abf5c1208191be9a52d3178f90c1368397edf005ecb6fed593976ebde"
COVERAGE_BYTES = 14113
SUMMARY_SHA256 = "43d6fe0219745002560b53e1336c3334bf020555216229ed450d9822cd9355c4"
SUMMARY_BYTES = 553
MERGE_SHA256 = "4527371e62866bf0d7c6998c4c01cc9dc3fdab9ce758428a1df73737a1bd3787"
MERGE_BYTES = 2840
MANIFEST_SHA256 = "c81f819e0a95f0de475cf342260d2e4488bf5f78ec4619045179af8e2d0a9cbd"
MANIFEST_BYTES = 3048
CROSSCHECK_SHA256 = "8c38f220a4f2b30783fdce930d0b2e317b69ada54cc4b9fc4a940419e4a96a69"
CROSSCHECK_BYTES = 168932
CIK_MAP_NAME = "cik_map.csv"
CIK_MAP_SHA256 = "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953"
CIK_MAP_BYTES = 246697
ZIP_FILENAME = "companyfacts.zip"
SOURCE_PROFILE = "shard_reviewed_quarantine"
VINTAGE = "latest_vintage_non_pit"
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ACCEPTANCE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")
MEMBER_RE = re.compile(r"^CIK\d{10}\.json$")
MAX_QUARTERS = 12
MAX_CIK_MAP_ROWS = 20_000
MAX_CIK_MAP_BYTES = 2_000_000
MAX_MEMBER_BYTES = 16_000_000
MAX_SUBMISSIONS_BYTES = 8_000_000
MAX_HISTORY_BYTES = 2_000_000
MAX_PIN_JSON_BYTES = 1_000_000
MAX_CORE_BYTES = 1_000_000
MAX_ZIP_BYTES = 2_000_000_000
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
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

REVIEWED_TICKERS: tuple[str, ...] = ("META", "GOOGL", "WMT")
EXCLUDED_TICKERS: tuple[str, ...] = (
    "GOOG",
    "ASML",
    "MSFT",
    "CAT",
    "AMZN",
    "AVGO",
    "AMD",
    "AAPL",
    "NVDA",
    "CVX",
)
DRIVER_KEYS: tuple[str, ...] = (
    "revenue",
    "operating_income",
    "operating_margin",
    "net_income",
    "operating_cash_flow",
    "capex",
)
MONEY_KEYS: tuple[str, ...] = (
    "revenue",
    "operating_income",
    "net_income",
    "operating_cash_flow",
    "capex",
)
WMT_QUARTER_ENDS: tuple[str, ...] = (
    "2026-10-31",
    "2026-07-31",
    "2026-04-30",
    "2026-01-31",
    "2025-10-31",
    "2025-07-31",
    "2025-04-30",
    "2025-01-31",
    "2024-10-31",
    "2024-07-31",
    "2024-04-30",
    "2024-01-31",
)

REVIEWED_PINS: dict[str, dict[str, Any]] = {
    "META": {
        "cik": "0001326801",
        "sec_name": "Meta Platforms, Inc.",
        "how": "symbol+name",
        "history_relpath": "out/meta_validated_history.json",
        "history_sha256": "113ebc016d2ec11dee2253f71e9b689a2872fee8ea776120ee5103b0f60f3688",
        "history_bytes": 169552,
        "submissions_sha256": "7f68af56c34b2643fc905cfce4e61518d4a083c9c883237cc8ef1b8497f73131",
        "submissions_bytes": 596078,
        "member_sha256": "f8e539cea9d363752df2f9bb33078c19ae897ff7f34d49fe4d9a732d032b94f7",
        "member_bytes": 2810958,
        "receipt_count": 75,
        "direct_count": 33,
        "derived_count": 27,
        "margin_count": 12,
        "status": STATUS_OK,
        "reason": None,
    },
    "GOOGL": {
        "cik": "0001652044",
        "sec_name": "Alphabet Inc.",
        "how": "symbol+name",
        "history_relpath": "out/googl_validated_history.json",
        "history_sha256": "93c535ff16e23682983c9f2a2448dc928db42b1e3eb20994bf99a8ce119d8970",
        "history_bytes": 164653,
        "submissions_sha256": "12ceceabada5b9f4c0776ddedc9bacbc8d773f7711f7f7e1d8630877cd0f295e",
        "submissions_bytes": 390494,
        "member_sha256": "e4b7685f57b8d6fc9be74c23dc891dfd81de5716d0551338914385fa11bf43a6",
        "member_bytes": 3251685,
        "receipt_count": 74,
        "direct_count": 33,
        "derived_count": 26,
        "margin_count": 11,
        "status": STATUS_PARTIAL,
        "reason": "partial_measured_coverage",
        "required_unknown": {"revenue": 1, "operating_margin": 1},
        "required_unknown_ends": {
            "revenue": ("2025-12-31",),
            "operating_margin": ("2025-12-31",),
        },
        "required_unknown_reasons": {
            "revenue": "q4_derivation_unavailable",
            "operating_margin": "operating_margin_unavailable",
        },
    },
    "WMT": {
        "cik": "0000104169",
        "sec_name": "Walmart Inc.",
        "how": "symbol+name",
        "history_relpath": "out/wmt_validated_history.json",
        "history_sha256": "0233ebd1a634b3bd2f986d358bd90b3076ecddb5368eec6d96dd2490d4191e83",
        "history_bytes": 128490,
        "submissions_sha256": "bd26f0f2663da0582ab51ff084d80862b5328add2e1b9dd3bf9f770f65c42809",
        "submissions_bytes": 625791,
        "member_sha256": "05aff527f9a1343daa31292b3747885b9dc4dade59223c65e2e142698f9fe93b",
        "member_bytes": 3818425,
        "receipt_count": 60,
        "direct_count": 24,
        "derived_count": 24,
        "margin_count": 0,
        "status": STATUS_PARTIAL,
        "reason": "partial_measured_coverage",
        "required_unknown": {"revenue": 12, "operating_margin": 12},
        "required_conflict": {"revenue": WMT_QUARTER_ENDS},
    },
}

GLOBAL_CAVEATS: tuple[str, ...] = (
    "Latest-vintage SEC companyfacts archive is not a certified point-in-time dataset.",
    "Ticker-to-CIK identity is the latest-known compact map, not a historical point-in-time identity.",
    "This shard adapter serves only META, GOOGL, and WMT from pinned report109 artifacts.",
    "Missing values, unit conflicts, and alias conflicts stay unknown. Missing is not zero.",
    "GOOGL 2025-12-31 revenue remains unknown because Q4 derivation is unavailable.",
    "WMT revenue and operating margin remain unknown on all twelve quarters.",
    "GOOG and ASML are not allowed. No mapping is borrowed.",
    "No vendor consensus, price recommendation, tradable valuation, or alpha claim.",
    "This adapter is not mounted on the current production or preview routes.",
)


def research_shard_company_operating_history_contract() -> dict[str, Any]:
    """Host-facing contract. No I/O."""
    return {
        "schema_id": SCHEMA_ID,
        "adapter": "research_shard_company_operating_history",
        "source_profile": SOURCE_PROFILE,
        "quarantine_root_canonical": True,
        "caller_paths_accepted": False,
        "allowlist": list(REVIEWED_TICKERS),
        "excluded": list(EXCLUDED_TICKERS),
        "as_of": REVIEWED_AS_OF,
        "max_quarters": MAX_QUARTERS,
        "drivers": list(DRIVER_KEYS),
        "pit_certified": False,
        "pit_eligible": False,
        "backtest_eligible": False,
        "promotion": False,
        "production_integration": False,
        "alpha": None,
        "caveats": list(GLOBAL_CAVEATS),
    }


def parse_iso_as_of(value: str | date | datetime | None) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not ISO_DATE_RE.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def assemble_shard_company_operating_history(
    ticker: str,
    as_of: str | date | datetime,
    audience: str = AUDIENCE_TENANT,
) -> dict[str, Any]:
    """Return the reviewed shard history. Tenant callers never read disk."""
    started = time.perf_counter()
    role = str(audience or "").strip().lower()
    symbol = str(ticker or "").strip().upper()
    if role not in ALLOWED_AUDIENCES:
        return _closed_payload(
            ticker=None,
            as_of=None,
            audience=None,
            reason="invalid_audience",
            started=started,
        )
    if role != AUDIENCE_OPERATOR:
        safe_ticker = symbol if TICKER_RE.fullmatch(symbol) else None
        safe_as_of = as_of if parse_iso_as_of(as_of) is not None else None
        return _closed_payload(
            ticker=safe_ticker,
            as_of=safe_as_of,
            audience=role,
            reason="tenant_local_reads_forbidden",
            started=started,
        )
    cutoff = parse_iso_as_of(as_of)
    if cutoff is None:
        return _invalid_payload(None, None, "invalid_as_of", role, started)
    if cutoff.isoformat() != REVIEWED_AS_OF:
        return _invalid_payload(
            symbol if TICKER_RE.fullmatch(symbol) else None,
            cutoff.isoformat(),
            "as_of_not_reviewed_cutoff",
            role,
            started,
        )
    if not symbol or not TICKER_RE.fullmatch(symbol):
        return _rejected_payload(None, cutoff, "invalid_ticker", role, started)
    if symbol not in REVIEWED_TICKERS:
        reason = (
            "candidate_excluded_from_reviewed_set"
            if symbol in EXCLUDED_TICKERS
            else "ticker_not_reviewed"
        )
        return _rejected_payload(symbol, cutoff, reason, role, started)

    pin = REVIEWED_PINS[symbol]
    pin_error = _verify_global_pins()
    if pin_error:
        return _unavailable(symbol, cutoff, role, pin_error, started)
    identity, identity_error = _load_pinned_identity(symbol, pin)
    if identity_error:
        return _unavailable(symbol, cutoff, role, identity_error, started)
    source_error, provenance = _verify_source_pins(symbol, pin)
    if source_error:
        payload = _unavailable(symbol, cutoff, role, source_error, started)
        payload["identity"] = identity
        payload["provenance"].update(provenance)
        return payload
    history, history_error = _load_pinned_history(symbol, pin)
    if history_error:
        payload = _unavailable(symbol, cutoff, role, history_error, started)
        payload["identity"] = identity
        payload["provenance"].update(provenance)
        return payload
    assert history is not None  # a missing payload always carries history_error
    shape_error = _verify_history_shape(symbol, pin, history)
    if shape_error:
        payload = _unavailable(symbol, cutoff, role, shape_error, started)
        payload["identity"] = identity
        payload["provenance"].update(provenance)
        return payload

    quarters = history["quarters"]
    receipts = history["receipts"]
    warnings = [
        "shard_reviewed_quarantine",
        "derived_quarters_present",
    ]
    if pin["status"] == STATUS_PARTIAL:
        warnings.append("partial_metrics_remain_unknown")
    if symbol == "GOOGL":
        warnings.append("googl_2025_q4_revenue_unknown")
        warnings.append("dual_class_identity_distinct")
    if symbol == "WMT":
        warnings.append("wmt_revenue_alias_conflict_unknown")

    payload = {
        "schema_id": SCHEMA_ID,
        "audience": role,
        "as_of": REVIEWED_AS_OF,
        "status": pin["status"],
        "reason": pin["reason"],
        "ok": True,
        "authorized": True,
        "authorization": "canonical_quarantine",
        "ticker": symbol,
        "identity": identity,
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
        "production_integration": False,
        "source_profile": SOURCE_PROFILE,
        "warnings": warnings,
        "caveats": list(GLOBAL_CAVEATS),
        "provenance": {
            "source_id": "shard_quarantine_reviewed_artifacts",
            "abspath_omitted": True,
            "filed_cutoff": REVIEWED_AS_OF,
            "taxonomy": "us-gaap",
            "original_print_preferred": True,
            "later_restatement_leakage": False,
            "availability_clock": "filingDate_date_only_and_acceptanceDateTime_intraday",
            "pit_eligible": False,
            "backtest_eligible": False,
            "report109_review": "independent_raw_reviewer_approved",
            **provenance,
        },
        "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 3),
    }
    if symbol == "GOOGL":
        payload["dual_class"] = history.get("dual_class")
    return payload


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _path_forbidden(path: Path) -> bool:
    lowered = str(path).replace("\\", "/").lower()
    return any(token in lowered for token in FORBIDDEN_PATH_TOKENS)


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return False
    attributes = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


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


def _is_regular_file(path: Path) -> bool:
    try:
        if _is_reparse_or_symlink(path):
            return False
        mode = path.lstat().st_mode
    except OSError:
        return False
    return stat.S_ISREG(mode)


def _contained_root(path: Path) -> Path | None:
    if not path.is_absolute() or ".." in path.parts:
        return None
    if (
        _path_forbidden(path)
        or _is_reparse_or_symlink(path)
        or _has_reparse_ancestor(path)
    ):
        return None
    try:
        resolved = path.resolve()
    except OSError:
        return None
    if (
        _path_forbidden(resolved)
        or _is_reparse_or_symlink(resolved)
        or _has_reparse_ancestor(resolved)
    ):
        return None
    return resolved


def _safe_join(root: Path, *parts: str) -> Path | None:
    for part in parts:
        text = str(part)
        if (
            not text
            or text in {".", ".."}
            or "/" in text
            or "\\" in text
            or ":" in text
        ):
            return None
    try:
        candidate = root.joinpath(*parts)
        if candidate.exists() and _is_reparse_or_symlink(candidate):
            return None
        resolved = candidate.resolve()
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        LOG.warning("Rejected path outside canonical root")
        return None
    if _path_forbidden(candidate) or _path_forbidden(resolved):
        return None
    if resolved.exists() and (
        _is_reparse_or_symlink(resolved) or _has_reparse_ancestor(resolved)
    ):
        return None
    if candidate.name != parts[-1]:
        return None
    return resolved


def _read_exact_file(
    path: Path, *, expected_bytes: int, max_bytes: int
) -> tuple[bytes | None, str | None]:
    if not _is_regular_file(path):
        return None, "fixed_input_missing_or_unsafe"
    try:
        size = path.stat().st_size
    except OSError as exc:
        LOG.warning("Unreadable fixed input: %s", exc)
        return None, "fixed_input_unreadable"
    if size <= 0 or size > max_bytes:
        return (
            None,
            "fixed_input_too_large" if size > max_bytes else "fixed_input_empty",
        )
    if size != expected_bytes:
        return None, "fixed_input_size_mismatch"
    try:
        raw = path.read_bytes()
    except OSError as exc:
        LOG.warning("Unreadable fixed input: %s", exc)
        return None, "fixed_input_unreadable"
    if len(raw) != expected_bytes or len(raw) != size:
        return None, "fixed_input_read_race"
    return raw, None


def _verify_named_pin(
    path: Path | None,
    *,
    expected_sha256: str,
    expected_bytes: int,
    mismatch_reason: str,
) -> str | None:
    if path is None:
        return mismatch_reason
    raw, read_error = _read_exact_file(
        path, expected_bytes=expected_bytes, max_bytes=MAX_PIN_JSON_BYTES
    )
    if read_error or raw is None:
        return mismatch_reason
    if _sha256_bytes(raw) != expected_sha256:
        return mismatch_reason
    return None


def _verify_global_pins() -> str | None:
    core_root = _contained_root(FROZEN_CORE.parent)
    if core_root is None:
        return "frozen_core_path_unsafe"
    core_path = _safe_join(core_root, FROZEN_CORE.name)
    if core_path is None:
        return "frozen_core_path_unsafe"
    core_raw, core_error = _read_exact_file(
        core_path, expected_bytes=FROZEN_CORE_BYTES, max_bytes=MAX_CORE_BYTES
    )
    if core_error or core_raw is None:
        return "frozen_core_hash_mismatch"
    if _sha256_bytes(core_raw) != FROZEN_CORE_SHA256:
        return "frozen_core_hash_mismatch"

    source = _contained_root(SOURCE_ROOT)
    if source is None:
        return "source_root_unsafe"
    report = _safe_join(source, "report109_company_history_shards.md")
    report_error = _verify_named_pin(
        report,
        expected_sha256=REPORT109_SHA256,
        expected_bytes=REPORT109_BYTES,
        mismatch_reason="report109_pin_mismatch",
    )
    if report_error:
        return report_error
    out_dir = _safe_join(source, "out")
    if out_dir is None or not out_dir.is_dir():
        return "source_root_unsafe"
    pin_files = (
        ("coverage.json", COVERAGE_SHA256, COVERAGE_BYTES, "coverage_pin_mismatch"),
        ("summary.json", SUMMARY_SHA256, SUMMARY_BYTES, "summary_pin_mismatch"),
        ("merge_report.json", MERGE_SHA256, MERGE_BYTES, "merge_pin_mismatch"),
        (
            "crosscheck.json",
            CROSSCHECK_SHA256,
            CROSSCHECK_BYTES,
            "crosscheck_pin_mismatch",
        ),
    )
    for name, digest, nbytes, reason in pin_files:
        path = _safe_join(out_dir, name)
        error = _verify_named_pin(
            path,
            expected_sha256=digest,
            expected_bytes=nbytes,
            mismatch_reason=reason,
        )
        if error:
            return error
    shard_dir = _safe_join(out_dir, "raw_shards")
    if shard_dir is None or not shard_dir.is_dir():
        return "manifest_pin_mismatch"
    manifest = _safe_join(shard_dir, "manifest.json")
    return _verify_named_pin(
        manifest,
        expected_sha256=MANIFEST_SHA256,
        expected_bytes=MANIFEST_BYTES,
        mismatch_reason="manifest_pin_mismatch",
    )


def _load_pinned_identity(
    ticker: str, pin: dict[str, Any]
) -> tuple[dict[str, Any] | None, str | None]:
    compact = _contained_root(COMPACT_DIR)
    if compact is None or not compact.is_dir():
        return None, "cik_map_unavailable"
    path = _safe_join(compact, CIK_MAP_NAME)
    if path is None:
        return None, "cik_map_unavailable"
    raw, read_error = _read_exact_file(
        path, expected_bytes=CIK_MAP_BYTES, max_bytes=MAX_CIK_MAP_BYTES
    )
    if read_error or raw is None:
        if read_error == "fixed_input_too_large":
            return None, "cik_map_too_large"
        if read_error == "fixed_input_unreadable":
            return None, "cik_map_unreadable"
        return None, "cik_map_unavailable"
    if _sha256_bytes(raw) != CIK_MAP_SHA256:
        return None, "cik_map_hash_mismatch"
    matches: list[dict[str, str]] = []
    rows = 0
    try:
        reader = csv.DictReader(raw.decode("utf-8").splitlines())
        for row in reader:
            rows += 1
            if rows > MAX_CIK_MAP_ROWS:
                return None, "cik_map_too_large"
            if str(row.get("code") or "").strip().upper() == ticker:
                matches.append(
                    {str(k): str(v) if v is not None else "" for k, v in row.items()}
                )
    except (UnicodeError, csv.Error) as exc:
        LOG.warning("Unreadable CIK map: %s", exc)
        return None, "cik_map_unreadable"
    if len(matches) != 1:
        return None, "identity_row_mismatch"
    row = matches[0]
    cik = str(row.get("cik") or "").strip()
    how = str(row.get("how") or "").strip()
    sec_name = str(row.get("sec_name") or "").strip()
    if cik != pin["cik"] or how != pin["how"] or sec_name != pin["sec_name"]:
        return None, "identity_pin_mismatch"
    identity = {
        "ticker": ticker,
        "cik": cik,
        "sec_name": sec_name,
        "entity_name": sec_name,
        "cik_source": "compact/cik_map.csv",
        "identity_basis": "latest_known_cik_map",
        "historical_pit": False,
        "how": how,
        "mapping_strength": "strong",
        "status": "measured",
    }
    return identity, None


def _read_zip_member(
    zip_path: Path, member: str, *, expected_bytes: int
) -> tuple[bytes | None, str | None]:
    if not MEMBER_RE.fullmatch(member):
        return None, "invalid_member_name"
    zip_parent = _contained_root(zip_path.parent)
    if zip_parent is None:
        return None, "companyfacts_unavailable"
    contained = _safe_join(zip_parent, zip_path.name)
    if (
        contained is None
        or not _is_regular_file(contained)
        or contained.name != ZIP_FILENAME
    ):
        return None, "companyfacts_unavailable"
    try:
        zip_size = contained.stat().st_size
    except OSError as exc:
        LOG.warning("Unreadable companyfacts zip: %s", exc)
        return None, "companyfacts_unavailable"
    if zip_size <= 0 or zip_size > MAX_ZIP_BYTES:
        return None, "companyfacts_zip_too_large"
    try:
        with zipfile.ZipFile(contained, "r") as archive:
            matches = [item for item in archive.infolist() if item.filename == member]
            if len(matches) > 1:
                return None, "duplicate_zip_member"
            try:
                info = archive.getinfo(member)
            except KeyError:
                return None, "companyfacts_member_unavailable"
            if (
                info.filename != member
                or "/" in info.filename
                or "\\" in info.filename
                or ".." in info.filename
            ):
                return None, "zip_member_path_rejected"
            if info.file_size <= 0 or info.file_size > MAX_MEMBER_BYTES:
                return None, "companyfacts_member_too_large"
            if info.file_size != expected_bytes:
                return None, "companyfacts_pin_mismatch"
            if info.compress_size < 0 or info.compress_size > MAX_MEMBER_BYTES:
                return None, "companyfacts_member_oversized_compression"
            if info.compress_size == 0:
                return None, "companyfacts_member_oversized_compression"
            raw = archive.read(member)
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        LOG.warning("Unable to read companyfacts member %s: %s", member, exc)
        return None, "companyfacts_unavailable"
    if len(raw) != expected_bytes or len(raw) != info.file_size:
        return None, "companyfacts_read_race"
    if len(raw) > MAX_MEMBER_BYTES:
        return None, "companyfacts_member_too_large"
    return raw, None


def _verify_source_pins(
    ticker: str, pin: dict[str, Any]
) -> tuple[str | None, dict[str, Any]]:
    cik = str(pin["cik"])
    provenance: dict[str, Any] = {}
    source = _contained_root(SOURCE_ROOT)
    if source is None:
        return "source_root_unsafe", provenance
    submissions_dir = _safe_join(source, "out", "sec_submissions")
    if submissions_dir is None or not submissions_dir.is_dir():
        return "submissions_unavailable", provenance
    member_name = f"CIK{cik}.json"
    submissions = _safe_join(submissions_dir, member_name)
    if submissions is None:
        return "submissions_unavailable", provenance
    raw_sub, sub_error = _read_exact_file(
        submissions,
        expected_bytes=int(pin["submissions_bytes"]),
        max_bytes=MAX_SUBMISSIONS_BYTES,
    )
    if sub_error or raw_sub is None:
        if sub_error == "fixed_input_too_large":
            return "submissions_too_large", provenance
        if sub_error == "fixed_input_unreadable":
            return "submissions_unreadable", provenance
        return "submissions_unavailable", provenance
    provenance["submissions"] = {
        "member": member_name,
        "sha256": _sha256_bytes(raw_sub),
        "bytes": len(raw_sub),
        "hashed_exact_parsed_bytes": True,
        "abspath_omitted": True,
    }
    if provenance["submissions"]["sha256"] != pin["submissions_sha256"]:
        return "submissions_pin_mismatch", provenance
    try:
        payload = json.loads(raw_sub.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "submissions_unreadable", provenance
    payload_cik = str(payload.get("cik") or "").zfill(10)
    if payload_cik != cik:
        return "submissions_cik_mismatch", provenance

    raw_member, member_error = _read_zip_member(
        COMPANYFACTS_ZIP, member_name, expected_bytes=int(pin["member_bytes"])
    )
    if member_error or raw_member is None:
        return member_error or "companyfacts_member_unavailable", provenance
    provenance["companyfacts"] = {
        "member": member_name,
        "sha256": _sha256_bytes(raw_member),
        "bytes": len(raw_member),
        "hashed_exact_member_bytes": True,
        "zip_filename": ZIP_FILENAME,
        "extracted": False,
        "abspath_omitted": True,
    }
    if provenance["companyfacts"]["sha256"] != pin["member_sha256"]:
        return "companyfacts_pin_mismatch", provenance
    try:
        facts = json.loads(raw_member.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "companyfacts_unreadable", provenance
    if str(facts.get("cik") or "").zfill(10) != cik:
        return "cik_payload_mismatch", provenance
    provenance["reviewed_history"] = {
        "relpath": pin["history_relpath"],
        "sha256": pin["history_sha256"],
        "bytes": pin["history_bytes"],
        "abspath_omitted": True,
    }
    provenance["ticker"] = ticker
    return None, provenance


def _load_pinned_history(
    ticker: str, pin: dict[str, Any]
) -> tuple[dict[str, Any] | None, str | None]:
    source = _contained_root(SOURCE_ROOT)
    if source is None:
        return None, "source_root_unsafe"
    relpath = str(pin["history_relpath"])
    parts = tuple(relpath.replace("\\", "/").split("/"))
    path = _safe_join(source, *parts)
    if path is None:
        return None, "history_pin_mismatch"
    raw, read_error = _read_exact_file(
        path,
        expected_bytes=int(pin["history_bytes"]),
        max_bytes=MAX_HISTORY_BYTES,
    )
    if read_error or raw is None:
        return None, "history_pin_mismatch"
    if _sha256_bytes(raw) != pin["history_sha256"]:
        return None, "history_pin_mismatch"
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "history_unreadable"
    if not isinstance(payload, dict) or payload.get("ticker") != ticker:
        return None, "history_ticker_mismatch"
    return payload, None


def _verify_history_shape(
    ticker: str, pin: dict[str, Any], history: dict[str, Any]
) -> str | None:
    if history.get("as_of") != REVIEWED_AS_OF:
        return "history_as_of_mismatch"
    if history.get("status") != pin["status"] and ticker == "META":
        return "history_status_mismatch"
    identity: Any = (
        history.get("identity") if isinstance(history.get("identity"), dict) else {}
    )
    if (
        identity.get("cik") != pin["cik"]
        or identity.get("how") != pin["how"]
        or identity.get("sec_name") != pin["sec_name"]
    ):
        return "history_identity_mismatch"
    if ticker == "GOOGL":
        dual: Any = (
            history.get("dual_class")
            if isinstance(history.get("dual_class"), dict)
            else {}
        )
        if (
            dual.get("class_label") != "Alphabet Class A"
            or dual.get("paired_ticker") != "GOOG"
        ):
            return "history_dual_class_mismatch"
    quarters = history.get("quarters")
    receipts = history.get("receipts")
    if not isinstance(quarters, list) or len(quarters) != MAX_QUARTERS:
        return "quarter_window_mismatch"
    if history.get("validated_quarter_count") != MAX_QUARTERS:
        return "quarter_window_mismatch"
    if not isinstance(receipts, list) or len(receipts) != pin["receipt_count"]:
        return "receipt_count_mismatch"
    ends: list[str] = []
    direct = derived = margins = 0
    unknown_counts = {key: 0 for key in MONEY_KEYS}
    unknown_counts["operating_margin"] = 0
    conflict_ends: dict[str, list[str]] = {key: [] for key in MONEY_KEYS}
    unknown_ends: dict[str, list[str]] = {key: [] for key in DRIVER_KEYS}
    for row in quarters:
        if not isinstance(row, dict):
            return "quarter_shape_mismatch"
        end = str(row.get("end") or "")
        start = str(row.get("start") or "")
        if not ISO_DATE_RE.fullmatch(end) or not ISO_DATE_RE.fullmatch(start):
            return "quarter_end_invalid"
        if ends and end >= ends[-1]:
            return "quarters_not_contiguous_descending"
        ends.append(end)
        for key in DRIVER_KEYS:
            field = row.get(key)
            if not isinstance(field, dict):
                return "driver_shape_mismatch"
            status = field.get("status")
            if status == "measured":
                field_error = _verify_measured_field(key, field)
                if field_error:
                    return field_error
                if key == "operating_margin":
                    margins += 1
                elif field.get("derived") is True:
                    derived += 1
                else:
                    direct += 1
            else:
                if (
                    field.get("raw") is not None
                    or field.get("value") is not None
                    or field.get("usd_millions") is not None
                ):
                    return "unknown_metric_silently_filled"
                if key in unknown_counts:
                    unknown_counts[key] += 1
                unknown_ends[key].append(end)
                if status == "conflict" and key in conflict_ends:
                    conflict_ends[key].append(end)
    if (
        direct != pin["direct_count"]
        or derived != pin["derived_count"]
        or margins != pin["margin_count"]
    ):
        return "driver_count_mismatch"
    required_unknown = pin.get("required_unknown") or {}
    required_unknown_ends = pin.get("required_unknown_ends") or {}
    required_unknown_reasons = pin.get("required_unknown_reasons") or {}
    for key, count in required_unknown.items():
        if unknown_counts.get(key) != count:
            return "required_unknown_gap_mismatch"
        expected_ends = required_unknown_ends.get(key)
        if expected_ends is not None and tuple(unknown_ends.get(key) or ()) != tuple(
            expected_ends
        ):
            return "required_unknown_gap_mismatch"
        expected_reason = required_unknown_reasons.get(key)
        for row in quarters:
            field = row.get(key) or {}
            if field.get("status") == "measured":
                if expected_ends is None or row.get("end") in (expected_ends or ()):
                    return "required_unknown_gap_mismatch"
            elif (
                expected_ends is not None
                and row.get("end") in expected_ends
                and expected_reason
                and field.get("reason") != expected_reason
            ):
                return "required_unknown_gap_mismatch"
    required_conflict = pin.get("required_conflict") or {}
    for key, expected_ends in required_conflict.items():
        if tuple(conflict_ends.get(key) or ()) != tuple(expected_ends):
            return "required_conflict_gap_mismatch"
        for row in quarters:
            if row.get("end") in expected_ends:
                field = row.get(key) or {}
                if (
                    field.get("status") != "conflict"
                    or field.get("reason") != "alias_same_period_conflict"
                    or field.get("raw") is not None
                    or field.get("value") is not None
                ):
                    return "required_conflict_gap_mismatch"
    receipt_error = _verify_receipts(receipts)
    if receipt_error:
        return receipt_error
    if ticker == "META":
        for row in quarters:
            if (row.get("revenue") or {}).get("status") != "measured" or (
                row.get("net_income") or {}
            ).get("status") != "measured":
                return "complete_name_gap"
    return None


def _accepted_on_or_before_cutoff(accepted: str) -> bool:
    match = ACCEPTANCE_RE.fullmatch(accepted)
    if match is None:
        return False
    return match.group(1) <= REVIEWED_AS_OF


def _derived_clocks_error(provenance: dict[str, Any]) -> str | None:
    accns = provenance.get("component_accessions")
    tags = provenance.get("component_tags")
    filed_list = provenance.get("component_filed")
    accepted_list = provenance.get("component_accepted_at")
    if not (
        isinstance(accns, list)
        and isinstance(tags, list)
        and isinstance(filed_list, list)
        and isinstance(accepted_list, list)
        and accns
        and len(accns) == len(tags) == len(filed_list) == len(accepted_list)
    ):
        return "derived_receipt_shape_mismatch"
    for filed_item, accepted_item in zip(filed_list, accepted_list, strict=True):
        filed_text = str(filed_item or "")
        accepted_text = str(accepted_item or "")
        if not ISO_DATE_RE.fullmatch(filed_text) or filed_text > REVIEWED_AS_OF:
            return "measured_filed_invalid"
        if not _accepted_on_or_before_cutoff(accepted_text):
            return "derived_accepted_at_invalid"
    return None


def _verify_measured_field(kind: str, field: dict[str, Any]) -> str | None:
    provenance = field.get("provenance")
    if not isinstance(provenance, dict):
        return "measured_field_missing_provenance"
    filed = str(provenance.get("filed") or "")
    accepted = str(provenance.get("accepted_at") or "")
    if not ISO_DATE_RE.fullmatch(filed) or filed > REVIEWED_AS_OF:
        return "measured_filed_invalid"
    if not _accepted_on_or_before_cutoff(accepted):
        return "measured_accepted_at_invalid"
    if provenance.get("pit_eligible") is not False:
        return "measured_eligibility_not_false"
    if provenance.get("backtest_eligible") is not False:
        return "measured_eligibility_not_false"
    if field.get("derived") is True:
        derived_error = _derived_clocks_error(provenance)
        if derived_error:
            return derived_error
    if kind == "operating_margin":
        if field.get("raw_unit") != "decimal":
            return "margin_unit_not_decimal"
        if field.get("value") is None or field.get("usd_millions") is not None:
            return "margin_value_schema_mismatch"
        return None
    if field.get("raw_unit") != "USD" or str(provenance.get("unit") or "") != "USD":
        return "measured_unit_not_usd"
    if (
        not isinstance(field.get("raw"), int)
        or not isinstance(field.get("value"), str)
        or not isinstance(field.get("usd_millions"), str)
    ):
        return "measured_value_schema_mismatch"
    if field.get("derived") is True:
        return None
    if not provenance.get("accn") or not provenance.get("tag"):
        return "direct_receipt_missing_accn_or_tag"
    return None


def _verify_receipts(receipts: list[Any]) -> str | None:
    for receipt in receipts:
        if not isinstance(receipt, dict):
            return "receipt_shape_mismatch"
        if (
            not receipt.get("accn")
            or not receipt.get("tag")
            or not receipt.get("filed")
        ):
            return "receipt_missing_accn_tag_or_filed"
        accepted = str(receipt.get("accepted_at") or "")
        if not _accepted_on_or_before_cutoff(accepted):
            return "receipt_accepted_at_invalid"
        if receipt.get("availability_basis") != "intraday_acceptance":
            return "receipt_availability_not_intraday"
        if receipt.get("pit_eligible") is not False:
            return "receipt_eligibility_not_false"
        if receipt.get("backtest_eligible") is not False:
            return "receipt_eligibility_not_false"
        if str(receipt.get("filed") or "") > REVIEWED_AS_OF:
            return "receipt_filed_after_cutoff"
        period_end = str(receipt.get("period_end") or "")
        if not ISO_DATE_RE.fullmatch(period_end):
            return "receipt_period_end_invalid"
    return None


def _closed_payload(
    *,
    ticker: str | None,
    as_of: Any,
    audience: str | None,
    reason: str,
    started: float,
    authorized: bool = False,
) -> dict[str, Any]:
    as_of_text = (
        as_of.isoformat()
        if isinstance(as_of, date)
        else (str(as_of) if as_of is not None else None)
    )
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience,
        "as_of": as_of_text,
        "status": STATUS_UNAVAILABLE,
        "reason": reason,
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
        "production_integration": False,
        "warnings": [reason],
        "caveats": list(GLOBAL_CAVEATS),
        "provenance": {"abspath_omitted": True, "local_reads": False},
        "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 3),
    }


def _invalid_payload(
    ticker: str | None, as_of: Any, reason: str, audience: str, started: float
) -> dict[str, Any]:
    payload = _closed_payload(
        ticker=ticker,
        as_of=as_of,
        audience=audience,
        reason=reason,
        started=started,
        authorized=True,
    )
    payload["status"] = STATUS_INVALID
    payload["authorization"] = "canonical_quarantine"
    return payload


def _rejected_payload(
    ticker: str | None, as_of: date, reason: str, audience: str, started: float
) -> dict[str, Any]:
    payload = _closed_payload(
        ticker=ticker,
        as_of=as_of,
        audience=audience,
        reason=reason,
        started=started,
        authorized=True,
    )
    payload["status"] = STATUS_REJECTED
    payload["authorization"] = "canonical_quarantine"
    return payload


def _unavailable(
    ticker: str,
    as_of: date,
    audience: str,
    reason: str,
    started: float,
) -> dict[str, Any]:
    payload = _closed_payload(
        ticker=ticker,
        as_of=as_of,
        audience=audience,
        reason=reason,
        started=started,
        authorized=True,
    )
    payload["authorization"] = "canonical_quarantine"
    payload["provenance"]["local_reads"] = True
    return payload
