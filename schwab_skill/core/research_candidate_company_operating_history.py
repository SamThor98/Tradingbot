"""Isolated candidate company operating-history adapter.

Read-only. Serves the five report106 names approved by independent raw review.
Canonical sources are hash-pinned under the quarantine root. Callers cannot
inject paths. No network, no .env, no broker, no production mount.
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

QUARANTINE_ROOT = Path(os.environ.get("TRADINGBOT_CIO_COMPANY_EXPANSION_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "company_expansion"))
COMPACT_DIR = compact_dir()
COMPANYFACTS_ZIP = companyfacts_zip()
FROZEN_CORE = frozen_company_history_core()
FROZEN_CORE_SHA256 = "a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153"
FROZEN_CORE_BYTES = 102663
REVIEWED_AS_OF = "2026-12-29"
COVERAGE_SHA256 = "2efb1f560a18fdd478723a984c26e45c5420c12fc4f4aebd8d5357e6b3964fff"
COVERAGE_BYTES = 31282
MANIFEST_SHA256 = "ccbb5f03313cd4931c4bbe32244356dbaf996f8c5df34d19438808121f89d2fa"
MANIFEST_BYTES = 9298
CIK_MAP_NAME = "cik_map.csv"
CIK_MAP_SHA256 = "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953"
CIK_MAP_BYTES = 246697
ZIP_FILENAME = "companyfacts.zip"
SOURCE_PROFILE = "candidate_reviewed_quarantine"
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

REVIEWED_TICKERS: tuple[str, ...] = ("MSFT", "CAT", "AMZN", "AVGO", "AMD")
EXCLUDED_TICKERS: tuple[str, ...] = (
    "WMT",
    "META",
    "GOOGL",
    "GOOG",
    "ASML",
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

REVIEWED_PINS: dict[str, dict[str, Any]] = {
    "MSFT": {
        "cik": "0000789019",
        "sec_name": "MICROSOFT CORP",
        "how": "symbol+name",
        "history_relpath": "out/msft_validated_history.json",
        "history_sha256": "af2ec700950d67dd7c4c7a18d8b5abaeb0fdf188254f58b6b6f6b5a6f9cbb9a2",
        "history_bytes": 151346,
        "submissions_sha256": "79ffac766dceefdf0106ec4152e1b7d401cb804c791cf99c05abe3f59dbf1ff4",
        "submissions_bytes": 186996,
        "member_sha256": "8c1903c041f5c27e86ed15f37debb1f41882b7904bba129ef9edc76478b1e8ea",
        "member_bytes": 4938072,
        "receipt_count": 65,
        "direct_count": 45,
        "derived_count": 15,
        "margin_count": 12,
        "status": STATUS_OK,
        "reason": None,
    },
    "CAT": {
        "cik": "0000018230",
        "sec_name": "CATERPILLAR INC",
        "how": "symbol+name",
        "history_relpath": "out/cat_validated_history.json",
        "history_sha256": "3877f82dcf444333e9007630f5622b2dc9680d1384054721dd1c9a4de5af1158",
        "history_bytes": 145913,
        "submissions_sha256": "5f259c8148a54fdefeda3847a5c59f5c28c73a201180127d0579cc70e1ea6822",
        "submissions_bytes": 167163,
        "member_sha256": "0fe50d57bf90ee91f2997ca309353b4b86c2adc192ba9c469623ea7c2f52cfb7",
        "member_bytes": 5937122,
        "receipt_count": 60,
        "direct_count": 24,
        "derived_count": 24,
        "margin_count": 12,
        "status": STATUS_PARTIAL,
        "reason": "partial_measured_coverage",
        "required_unknown": {"net_income": 12},
    },
    "AMZN": {
        "cik": "0001018724",
        "sec_name": "AMAZON.COM, INC.",
        "how": "symbol+name",
        "history_relpath": "out/amzn_validated_history.json",
        "history_sha256": "32e19880be28bf67a7ec89ef362690fd67eefafdb77207cdb112ecf35f382c26",
        "history_bytes": 157602,
        "submissions_sha256": "718793cf61a484505c028d5d5fa3e0ae623a76f8e30f3b1a095fe36d00119d7b",
        "submissions_bytes": 159820,
        "member_sha256": "acddb7c0a6973a1fd08372de3b292298a34eae7f42a7eedc4bdebd3ac659c8fd",
        "member_bytes": 4554378,
        "receipt_count": 75,
        "direct_count": 45,
        "derived_count": 15,
        "margin_count": 12,
        "status": STATUS_OK,
        "reason": None,
    },
    "AVGO": {
        "cik": "0001730168",
        "sec_name": "Broadcom Inc.",
        "how": "symbol+name",
        "history_relpath": "out/avgo_validated_history.json",
        "history_sha256": "ea246c066d7e9f7efe709d891190e0d34ab4829e68c62af337f19b3d163157b8",
        "history_bytes": 141575,
        "submissions_sha256": "1543a9f1133cfb0586a20a44a8e08c51d3bff860c37188c86b4b9bb94ff753d7",
        "submissions_bytes": 161304,
        "member_sha256": "41cb318ed73daae2eff67e236942c4eaeb39eb8971baa6a3416e8da627967011",
        "member_bytes": 2436735,
        "receipt_count": 48,
        "direct_count": 24,
        "derived_count": 24,
        "margin_count": 12,
        "status": STATUS_PARTIAL,
        "reason": "partial_measured_coverage",
        "required_unknown": {"net_income": 12},
    },
    "AMD": {
        "cik": "0000002488",
        "sec_name": "ADVANCED MICRO DEVICES INC",
        "how": "symbol+name",
        "history_relpath": "out/amd_validated_history.json",
        "history_sha256": "f4bc53878699bb27732f31d4486cbf01ff4e257227503382374b7e4f79ec4881",
        "history_bytes": 162226,
        "submissions_sha256": "52cdbe2a661456d66d72c69bee5104e7ca19bf1317044cf8924f715686827874",
        "submissions_bytes": 162078,
        "member_sha256": "dcde3491321ccee802ee64ede0c7253ea4f7e4708709122b685ba2a1d7488be8",
        "member_bytes": 3733700,
        "receipt_count": 72,
        "direct_count": 33,
        "derived_count": 24,
        "margin_count": 12,
        "status": STATUS_PARTIAL,
        "reason": "partial_measured_coverage",
        "required_conflict": {
            "operating_cash_flow": (
                "2025-12-27",
                "2025-09-27",
                "2025-06-28",
            )
        },
    },
}

GLOBAL_CAVEATS: tuple[str, ...] = (
    "Latest-vintage SEC companyfacts archive is not a certified point-in-time dataset.",
    "Ticker-to-CIK identity is the latest-known compact map, not a historical point-in-time identity.",
    "This candidate adapter serves only the five independently reviewed report106 names.",
    "Missing values, unit conflicts, and alias conflicts stay unknown. Missing is not zero.",
    "CAT and AVGO net income remain unknown on all twelve reviewed quarters.",
    "AMD operating cash flow remains unknown on the three alias-conflict quarters.",
    "No vendor consensus, price recommendation, tradable valuation, or alpha claim.",
    "This adapter is not mounted on the current 3-name production route.",
)


def research_candidate_company_operating_history_contract() -> dict[str, Any]:
    """Host-facing contract. No I/O."""
    return {
        "schema_id": SCHEMA_ID,
        "adapter": "research_candidate_company_operating_history",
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


def assemble_candidate_company_operating_history(
    ticker: str,
    as_of: str | date | datetime,
    audience: str = AUDIENCE_TENANT,
) -> dict[str, Any]:
    """Return the reviewed candidate history. Tenant callers never read disk."""
    started = time.perf_counter()
    role = str(audience or "").strip().lower()
    symbol = str(ticker or "").strip().upper()
    safe_ticker = symbol if symbol and TICKER_RE.fullmatch(symbol) else None
    if role not in ALLOWED_AUDIENCES:
        return _closed_payload(
            ticker=safe_ticker,
            as_of=None,
            audience=None,
            reason="invalid_audience",
            started=started,
        )
    if role != AUDIENCE_OPERATOR:
        return _closed_payload(
            ticker=safe_ticker,
            as_of=None,
            audience=role,
            reason="tenant_local_reads_forbidden",
            started=started,
        )
    cutoff = parse_iso_as_of(as_of)
    if cutoff is None:
        return _invalid_payload(safe_ticker, None, "invalid_as_of", role, started)
    if cutoff.isoformat() != REVIEWED_AS_OF:
        return _invalid_payload(
            safe_ticker, None, "as_of_not_reviewed_cutoff", role, started
        )
    if safe_ticker is None:
        return _rejected_payload(None, cutoff, "invalid_ticker", role, started)
    if safe_ticker not in REVIEWED_TICKERS:
        reason = (
            "candidate_excluded_from_reviewed_set"
            if safe_ticker in EXCLUDED_TICKERS
            else "ticker_not_reviewed"
        )
        return _rejected_payload(safe_ticker, cutoff, reason, role, started)

    pin = REVIEWED_PINS[safe_ticker]
    pin_error = _verify_global_pins()
    if pin_error:
        return _unavailable(safe_ticker, cutoff, role, pin_error, started)
    identity, identity_error = _load_pinned_identity(safe_ticker, pin)
    if identity_error:
        return _unavailable(safe_ticker, cutoff, role, identity_error, started)
    source_error, provenance = _verify_source_pins(safe_ticker, pin)
    if source_error:
        payload = _unavailable(safe_ticker, cutoff, role, source_error, started)
        payload["identity"] = identity
        payload["provenance"].update(provenance)
        return payload
    history, history_error = _load_pinned_history(safe_ticker, pin)
    if history_error:
        payload = _unavailable(safe_ticker, cutoff, role, history_error, started)
        payload["identity"] = identity
        payload["provenance"].update(provenance)
        return payload
    assert history is not None  # a missing payload always carries history_error
    shape_error = _verify_history_shape(safe_ticker, pin, history)
    if shape_error:
        payload = _unavailable(safe_ticker, cutoff, role, shape_error, started)
        payload["identity"] = identity
        payload["provenance"].update(provenance)
        return payload

    quarters = history["quarters"]
    receipts = history["receipts"]
    warnings = [
        "candidate_reviewed_quarantine",
        "derived_quarters_present",
    ]
    if pin["status"] == STATUS_PARTIAL:
        warnings.append("partial_metrics_remain_unknown")
    if safe_ticker == "AMD":
        warnings.append("amd_operating_cash_flow_alias_conflict_unknown")
    if safe_ticker in {"CAT", "AVGO"}:
        warnings.append("net_income_unknown_all_twelve_quarters")

    return {
        "schema_id": SCHEMA_ID,
        "audience": role,
        "as_of": REVIEWED_AS_OF,
        "status": pin["status"],
        "reason": pin["reason"],
        "ok": True,
        "authorized": True,
        "authorization": "canonical_quarantine",
        "ticker": safe_ticker,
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
            "source_id": "candidate_quarantine_reviewed_artifacts",
            "abspath_omitted": True,
            "filed_cutoff": REVIEWED_AS_OF,
            "taxonomy": "us-gaap",
            "original_print_preferred": True,
            "later_restatement_leakage": False,
            "availability_clock": "filingDate_date_only_and_acceptanceDateTime_intraday",
            "pit_eligible": False,
            "backtest_eligible": False,
            "report106_review": "independent_raw_reviewer_approved",
            **provenance,
        },
        "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 3),
    }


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

    quarantine = _contained_root(QUARANTINE_ROOT)
    if quarantine is None:
        return "quarantine_root_unsafe"
    out_dir = _safe_join(quarantine, "out")
    if out_dir is None or not out_dir.is_dir():
        return "quarantine_root_unsafe"
    coverage = _safe_join(out_dir, "coverage.json")
    submissions_dir = _safe_join(out_dir, "sec_submissions")
    if coverage is None or submissions_dir is None or not submissions_dir.is_dir():
        return "quarantine_root_unsafe"
    manifest = _safe_join(submissions_dir, "manifest.json")
    if manifest is None:
        return "manifest_pin_mismatch"
    coverage_raw, coverage_error = _read_exact_file(
        coverage, expected_bytes=COVERAGE_BYTES, max_bytes=MAX_PIN_JSON_BYTES
    )
    if coverage_error or coverage_raw is None:
        return "coverage_pin_mismatch"
    if _sha256_bytes(coverage_raw) != COVERAGE_SHA256:
        return "coverage_pin_mismatch"
    manifest_raw, manifest_error = _read_exact_file(
        manifest, expected_bytes=MANIFEST_BYTES, max_bytes=MAX_PIN_JSON_BYTES
    )
    if manifest_error or manifest_raw is None:
        return "manifest_pin_mismatch"
    if _sha256_bytes(manifest_raw) != MANIFEST_SHA256:
        return "manifest_pin_mismatch"
    return None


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
    return (
        {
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
        },
        None,
    )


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
    quarantine = _contained_root(QUARANTINE_ROOT)
    if quarantine is None:
        return "quarantine_root_unsafe", provenance
    submissions_dir = _safe_join(quarantine, "out", "sec_submissions")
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
    quarantine = _contained_root(QUARANTINE_ROOT)
    if quarantine is None:
        return None, "quarantine_root_unsafe"
    relpath = str(pin["history_relpath"])
    parts = tuple(relpath.replace("\\", "/").split("/"))
    path = _safe_join(quarantine, *parts)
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
    identity: Any = (
        history.get("identity") if isinstance(history.get("identity"), dict) else {}
    )
    if (
        identity.get("cik") != pin["cik"]
        or identity.get("how") != pin["how"]
        or identity.get("sec_name") != pin["sec_name"]
    ):
        return "history_identity_mismatch"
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
    conflict_ends: dict[str, list[str]] = {key: [] for key in MONEY_KEYS}
    for row in quarters:
        if not isinstance(row, dict):
            return "quarter_shape_mismatch"
        end = str(row.get("end") or "")
        if not ISO_DATE_RE.fullmatch(end):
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
                if field.get("raw") is not None or field.get("value") is not None:
                    return "unknown_metric_silently_filled"
                if key in unknown_counts:
                    unknown_counts[key] += 1
                if status == "conflict" and key in conflict_ends:
                    conflict_ends[key].append(end)
    if (
        direct != pin["direct_count"]
        or derived != pin["derived_count"]
        or margins != pin["margin_count"]
    ):
        return "driver_count_mismatch"
    required_unknown = pin.get("required_unknown") or {}
    for key, count in required_unknown.items():
        if unknown_counts.get(key) != count:
            return "required_unknown_gap_mismatch"
        for row in quarters:
            field = row.get(key) or {}
            if field.get("status") == "measured":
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
    if ticker in {"MSFT", "AMZN"}:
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
        return None
    if field.get("raw_unit") != "USD" or str(provenance.get("unit") or "") != "USD":
        return "measured_unit_not_usd"
    if field.get("raw") is None or field.get("value") is None:
        return "measured_value_missing"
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
