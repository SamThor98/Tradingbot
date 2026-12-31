"""Public FRED macro context from an injected evidence directory.

Research-only. Reads allowlisted DGS10, DGS2, DCOILWTICO, and DTWEXBGS
CSV receipts. Never fetches, never opens a broker session, never reads
``.env`` or secrets, and never defaults to operator disk. Tenant callers
fail closed with no local reads. Latest-vintage FRED prints are not
point-in-time. Missing dates are not imputed. Rates change in basis
points. Oil and the broad dollar change in percent over actual observed
sessions. WTI is not USO, DGS10 is not TLT, and DTWEXBGS is not UUP.
No alpha, causal forecast, or promotion.

Operator reads fail closed unless metadata, the retrieval clock, and
every CSV/HTML receipt match the reviewed FRED artifact pins.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import os
import re
import stat
from collections.abc import Mapping
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from core.point_in_time import knowable_day

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_macro_sources_v1"
METADATA_SCHEMA_ID = "macro_evidence_fred_20261229_v1"
AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_UNAVAILABLE = "unavailable"
STATUS_INVALID = "invalid"
STATUS_REJECTED = "rejected"

KIND_YIELD = "treasury_yield"
KIND_OIL = "wti_cushing_spot"
KIND_DOLLAR = "broad_dollar_index"

CHANGE_BP = "basis_points"
CHANGE_PCT = "percent"

VINTAGE = "latest_vintage_non_pit"
LICENSE_TAG = "public domain: citation requested"
LICENSE_URL = "https://fred.stlouisfed.org/legal/#copyright-public-domain"
FRED_HOST = "fred.stlouisfed.org"
FRED_CSV_PATH = "/graph/fredgraph.csv"
WINDOW_COSD = "2026-09-01"
WINDOW_COED = "2026-12-29"
REVIEWED_CLOCK = "2026-12-30T03:36:56.907914Z"
REVIEWED_METADATA_SHA256 = "3138a78f0c034c40c6d36ace6526d676acf890c75047a3ed7cbb4fc5a73f9285"
REVIEWED_METADATA_BYTES = 5647

ALLOWED_SCOPE_KEYS = frozenset({"evidence_dir", "fixture_mode"})
REVIEWED_EVIDENCE_ROOT = Path(os.environ.get("TRADINGBOT_CIO_MACRO_EVIDENCE_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "macro_evidence"))
FIXTURE_MODE_KEY = "fixture_mode"
CSV_DIRNAME = "csv"
SERIES_DIRNAME = "series"
METADATA_NAME = "metadata.json"
HORIZONS = (1, 5, 20)

MAX_CSV_BYTES = 256_000
MAX_CSV_ROWS = 5_000
MAX_JSON_BYTES = 256_000
MAX_HTML_BYTES = 400_000

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
AWARE_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
MISSING_TOKENS = frozenset({"", ".", "na", "n/a", "nan", "null", "none"})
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

SERIES_IDS: tuple[str, ...] = ("DGS10", "DGS2", "DCOILWTICO", "DTWEXBGS")

REVIEWED_FILES: dict[str, dict[str, Any]] = {
    "csv/DGS10.csv": {
        "bytes": 1363,
        "sha256": "015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531",
        "kind": "csv",
        "series_id": "DGS10",
        "content_type": "application/csv",
    },
    "csv/DGS2.csv": {
        "bytes": 1362,
        "sha256": "821b8e86cb4a40ae6f56c2febf0936bd6d34ff76f518370389c21bf398cba2f7",
        "kind": "csv",
        "series_id": "DGS2",
        "content_type": "application/csv",
    },
    "csv/DCOILWTICO.csv": {
        "bytes": 1415,
        "sha256": "1b4db0c0625f92c0de1962c032c6eb731e10eaf769d8448a936f136dbb9c77ff",
        "kind": "csv",
        "series_id": "DCOILWTICO",
        "content_type": "application/csv",
    },
    "csv/DTWEXBGS.csv": {
        "bytes": 1654,
        "sha256": "ad8ee2432a4d5b1c81def1b571d2d7707114e5469ac6ec082214f98d9067fff1",
        "kind": "csv",
        "series_id": "DTWEXBGS",
        "content_type": "application/csv",
    },
    "series/DGS10.html": {
        "bytes": 87113,
        "sha256": "ae4c3a1a16f5e5969323c773ce414a0eeeea99f6e0d58f8724d2ad24f879cc7a",
        "kind": "series_page",
        "series_id": "DGS10",
        "content_type": "text/html; charset=UTF-8",
    },
    "series/DGS2.html": {
        "bytes": 79718,
        "sha256": "9b1425a98a586f30697415fedfe254d96be76042bc1340b9c4540973cd3e5025",
        "kind": "series_page",
        "series_id": "DGS2",
        "content_type": "text/html; charset=UTF-8",
    },
    "series/DCOILWTICO.html": {
        "bytes": 79489,
        "sha256": "a5be5018479de9c78077c230d34359aa0018276ba1ca21640167be1455615e7e",
        "kind": "series_page",
        "series_id": "DCOILWTICO",
        "content_type": "text/html; charset=UTF-8",
    },
    "series/DTWEXBGS.html": {
        "bytes": 79204,
        "sha256": "c4e1717f88ec9e96a036bc502b20e0d23ad36b1fb206347e139d33db37dd06c4",
        "kind": "series_page",
        "series_id": "DTWEXBGS",
        "content_type": "text/html; charset=UTF-8",
    },
}

SERIES_META: dict[str, dict[str, Any]] = {
    "DGS10": {
        "label": "10-year Treasury constant-maturity yield",
        "kind": KIND_YIELD,
        "unit": "percent",
        "change_basis": CHANGE_BP,
        "source_agency": "Board of Governors of the Federal Reserve System (US)",
        "not_equivalent_to": ("TLT",),
        "citation": (
            "Board of Governors of the Federal Reserve System (US), "
            "Market Yield on U.S. Treasury Securities at 10-Year Constant Maturity, "
            "Quoted on an Investment Basis [DGS10], retrieved from FRED, "
            "Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/DGS10"
        ),
        "allow_nonpositive": True,
    },
    "DGS2": {
        "label": "2-year Treasury constant-maturity yield",
        "kind": KIND_YIELD,
        "unit": "percent",
        "change_basis": CHANGE_BP,
        "source_agency": "Board of Governors of the Federal Reserve System (US)",
        "not_equivalent_to": ("TLT",),
        "citation": (
            "Board of Governors of the Federal Reserve System (US), "
            "Market Yield on U.S. Treasury Securities at 2-Year Constant Maturity, "
            "Quoted on an Investment Basis [DGS2], retrieved from FRED, "
            "Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/DGS2"
        ),
        "allow_nonpositive": True,
    },
    "DCOILWTICO": {
        "label": "WTI crude oil spot, Cushing Oklahoma",
        "kind": KIND_OIL,
        "unit": "usd_per_barrel",
        "change_basis": CHANGE_PCT,
        "source_agency": "U.S. Energy Information Administration",
        "not_equivalent_to": ("USO", "XLE"),
        "citation": (
            "U.S. Energy Information Administration, "
            "Crude Oil Prices: West Texas Intermediate (WTI) - Cushing, Oklahoma [DCOILWTICO], "
            "retrieved from FRED, Federal Reserve Bank of St. Louis; "
            "https://fred.stlouisfed.org/series/DCOILWTICO"
        ),
        "allow_nonpositive": False,
    },
    "DTWEXBGS": {
        "label": "Nominal broad U.S. dollar index",
        "kind": KIND_DOLLAR,
        "unit": "index_jan_2006_100",
        "change_basis": CHANGE_PCT,
        "source_agency": "Board of Governors of the Federal Reserve System (US)",
        "not_equivalent_to": ("UUP",),
        "citation": (
            "Board of Governors of the Federal Reserve System (US), "
            "Nominal Broad U.S. Dollar Index [DTWEXBGS], retrieved from FRED, "
            "Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/DTWEXBGS"
        ),
        "allow_nonpositive": False,
    },
}

CAVEATS: tuple[str, ...] = (
    "Descriptive latest-vintage FRED prints only. Not a point-in-time reconstruction.",
    "Observation date is the dated FRED print. Retrieval date is when the CSV bytes were saved.",
    "Blank or missing dates are counted and not imputed, forward-filled, or interpolated.",
    "Rate changes are basis points. Oil and the broad dollar index change in percent.",
    "Horizon windows use actual observed sessions of that series, not a shared equity calendar.",
    "WTI Cushing spot is not USO. DGS10 is not TLT. The broad dollar index is not UUP.",
    "No alpha, causal forecast, trading decision, or promotion input.",
    "Public domain: citation requested. ICE and CBOE copyrighted series are not loaded.",
)


def research_macro_sources_contract() -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "audience_default": AUDIENCE_TENANT,
        "tenant_reads_disk": False,
        "cutoff": "exact YYYY-MM-DD",
        "retrieval_clock": "exact timezone-aware ISO-8601",
        "vintage": VINTAGE,
        "series": list(SERIES_IDS),
        "horizons": list(HORIZONS),
        "rate_change_basis": CHANGE_BP,
        "oil_dollar_change_basis": CHANGE_PCT,
        "missing_imputed": False,
        "fetches": False,
        "promotion": False,
        "places_order": False,
        "causal_claim": False,
        "alpha_claim": False,
        "license_tag": LICENSE_TAG,
        "reviewed_metadata_sha256": REVIEWED_METADATA_SHA256,
        "reviewed_clock": REVIEWED_CLOCK,
        "receipt_host": FRED_HOST,
        "fixture_mode_default": False,
        "caveats": list(CAVEATS),
    }


def parse_iso_as_of(value: str | date | datetime | None) -> date | None:
    """Parse an exact YYYY-MM-DD cutoff. Datetimes and trailing junk are rejected."""
    if isinstance(value, datetime) or value is None:
        return None
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not ISO_DATE_RE.fullmatch(text):
        return None
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == text else None


def parse_aware_retrieval_clock(value: Any) -> datetime | None:
    """Parse an exact timezone-aware retrieval ISO timestamp. Junk suffixes fail closed."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not AWARE_ISO_RE.fullmatch(text):
        return None
    try:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        return None
    return stamp.astimezone(timezone.utc)


def expected_csv_url(series_id: str) -> str:
    return f"https://{FRED_HOST}{FRED_CSV_PATH}?id={series_id}&cosd={WINDOW_COSD}&coed={WINDOW_COED}"


def expected_series_url(series_id: str) -> str:
    return f"https://{FRED_HOST}/series/{series_id}"


def build_research_macro_sources(
    as_of: str | date | datetime | None,
    evidence_scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
) -> dict[str, Any]:
    """Assemble dated FRED macro context from an injected evidence directory."""
    role = _audience(audience)
    envelope = _envelope(audience=role, as_of=as_of)
    if role not in ALLOWED_AUDIENCES:
        return _closed(envelope, status=STATUS_INVALID, reason="invalid_audience")
    if role != AUDIENCE_OPERATOR:
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="tenant_local_reads_forbidden")
    cutoff = parse_iso_as_of(as_of)
    if cutoff is None:
        return _closed(
            {**envelope, "as_of": as_of},
            status=STATUS_INVALID,
            reason="invalid_as_of",
            authorized=True,
        )
    envelope = _envelope(audience=role, as_of=cutoff.isoformat())
    evidence_dir, fixture_mode, scope_error = _resolve_scope(evidence_scope)
    if evidence_dir is None:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=scope_error or "evidence_scope_required",
            authorized=True,
        )

    metadata, metadata_error = _load_metadata(evidence_dir)
    if metadata_error or metadata is None:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=metadata_error or "metadata_missing",
            authorized=True,
        )
    schema_error = _validate_metadata_schema(metadata, require_reviewed_clock=not fixture_mode)
    if schema_error:
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason=schema_error, authorized=True)
    retrieved_at = str(metadata.get("retrieved_clock_utc") or "").strip()
    clock = parse_aware_retrieval_clock(retrieved_at)
    if clock is None:
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="invalid_retrieval_clock", authorized=True)
    retrieval_date = clock.date()
    # These series are revised in place and carry no release dates. The download
    # day is the first day this copy is known to have been public.
    if (knowable_day(clock) or "9999") > cutoff.isoformat():
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="vintage_retrieved_after_as_of", authorized=True)
    artifact_error = (
        _validate_fixture_artifact(evidence_dir, metadata)
        if fixture_mode
        else _validate_reviewed_artifact(evidence_dir, metadata)
    )
    if artifact_error:
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason=artifact_error, authorized=True)

    series_rows = [
        _measure_series(
            evidence_dir,
            series_id,
            cutoff,
            metadata=metadata,
            retrieved_at=retrieved_at,
            retrieval_date=retrieval_date,
            fixture_mode=fixture_mode,
        )
        for series_id in SERIES_IDS
    ]
    measured = sum(1 for row in series_rows if row.get("level") is not None)
    if measured == len(SERIES_IDS):
        status = STATUS_OK
        reason = None
    elif measured:
        status = STATUS_PARTIAL
        reason = "partial_macro_series"
    else:
        status = STATUS_UNAVAILABLE
        reason = "no_measured_macro_series"
    stale_ids = [row["id"] for row in series_rows if row.get("stale") is True]
    return {
        **envelope,
        "status": status,
        "reason": reason,
        "authorized": True,
        "vintage": VINTAGE,
        "retrieved_at": retrieved_at,
        "retrieval_date": retrieval_date.isoformat(),
        "observation_vs_retrieval": (
            "Latest FRED vintage as of retrieval. Observation dates are the dated prints, "
            "not the download clock, and are not a point-in-time vintage."
        ),
        "license_tag": LICENSE_TAG,
        "license_url": LICENSE_URL,
        "series": series_rows,
        "measured_count": measured,
        "series_count": len(SERIES_IDS),
        "stale_series": stale_ids,
        "missing_imputed": False,
        "fetches": False,
        "abspath_omitted": True,
        "caveats": list(CAVEATS),
        "not_equivalent_to": {"DCOILWTICO": ["USO", "XLE"], "DGS10": ["TLT"], "DTWEXBGS": ["UUP"]},
    }


def _audience(audience: str) -> str:
    return str(audience or AUDIENCE_TENANT).strip().lower() or AUDIENCE_TENANT


def _envelope(*, audience: str, as_of: Any) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience,
        "as_of": as_of if isinstance(as_of, str) else as_of,
        "vintage": VINTAGE,
        "promotion": False,
        "places_order": False,
        "causal_claim": False,
        "alpha_claim": False,
        "missing_imputed": False,
        "fetches": False,
    }


def _closed(
    envelope: Mapping[str, Any],
    *,
    status: str,
    reason: str,
    authorized: bool = False,
) -> dict[str, Any]:
    return {
        **dict(envelope),
        "status": status,
        "reason": reason,
        "authorized": authorized,
        "retrieved_at": None,
        "retrieval_date": None,
        "series": [],
        "measured_count": 0,
        "series_count": len(SERIES_IDS),
        "stale_series": [],
        "abspath_omitted": True,
        "caveats": list(CAVEATS),
        "license_tag": LICENSE_TAG,
        "license_url": LICENSE_URL,
    }


def _path_forbidden(path: Path) -> bool:
    lowered = str(path).replace("\\", "/").lower()
    return any(token in lowered for token in FORBIDDEN_PATH_TOKENS)


def _resolve_scope(scope: Mapping[str, Any] | None) -> tuple[Path | None, bool, str | None]:
    if not isinstance(scope, Mapping) or not scope:
        return None, False, "evidence_scope_required"
    extra = set(scope) - ALLOWED_SCOPE_KEYS
    if extra:
        return None, False, "invalid_scope"
    fixture_mode = False
    if FIXTURE_MODE_KEY in scope:
        if scope.get(FIXTURE_MODE_KEY) is not True:
            return None, False, "invalid_scope"
        fixture_mode = True
    raw = scope.get("evidence_dir")
    if raw in (None, ""):
        return None, False, "evidence_scope_required"
    evidence_dir = Path(str(raw))
    if _path_forbidden(evidence_dir):
        return None, False, "invalid_scope"
    try:
        resolved = evidence_dir.resolve()
    except OSError:
        return None, False, "invalid_scope"
    if not resolved.is_dir() or _path_forbidden(resolved):
        return None, False, "invalid_scope"
    if fixture_mode:
        try:
            if resolved == REVIEWED_EVIDENCE_ROOT.resolve():
                return None, False, "fixture_mode_forbidden"
        except OSError:
            return None, False, "invalid_scope"
    return resolved, fixture_mode, None


def _safe_join(root: Path, *parts: str) -> Path | None:
    for part in parts:
        text = str(part)
        if not text or text in {".", ".."} or "/" in text or "\\" in text or ":" in text:
            return None
    try:
        candidate = root.joinpath(*parts)
        resolved = candidate.resolve()
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        LOG.warning("Rejected path outside injected evidence root")
        return None
    if _path_forbidden(resolved):
        return None
    return resolved


def _is_regular_file(path: Path) -> bool:
    try:
        if path.is_symlink():
            return False
        mode = path.stat().st_mode
    except OSError:
        return False
    return stat.S_ISREG(mode)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_metadata(evidence_dir: Path) -> tuple[dict[str, Any] | None, str | None]:
    path = _safe_join(evidence_dir, METADATA_NAME)
    if path is None or not path.exists():
        return None, "metadata_missing"
    if not _is_regular_file(path):
        return None, "metadata_not_regular"
    try:
        size = path.stat().st_size
    except OSError:
        return None, "metadata_unreadable"
    if size <= 0 or size > MAX_JSON_BYTES:
        return None, "metadata_size_invalid"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None, "metadata_unreadable"
    if not isinstance(payload, dict):
        return None, "metadata_invalid"
    return payload, None


def _validate_metadata_schema(metadata: Mapping[str, Any], *, require_reviewed_clock: bool) -> str | None:
    if metadata.get("schema_id") != METADATA_SCHEMA_ID:
        return "metadata_schema_invalid"
    if metadata.get("allowed_host") != FRED_HOST:
        return "metadata_host_invalid"
    window = metadata.get("window")
    if not isinstance(window, Mapping):
        return "metadata_window_invalid"
    if window.get("cosd") != WINDOW_COSD or window.get("coed") != WINDOW_COED:
        return "metadata_window_invalid"
    series = metadata.get("series")
    if series != list(SERIES_IDS):
        return "metadata_series_invalid"
    downloads = metadata.get("downloads")
    if not isinstance(downloads, list) or len(downloads) != len(REVIEWED_FILES):
        return "metadata_receipts_invalid"
    clock = metadata.get("retrieved_clock_utc")
    if parse_aware_retrieval_clock(clock) is None:
        return "invalid_retrieval_clock"
    if require_reviewed_clock and str(clock).strip() != REVIEWED_CLOCK:
        return "invalid_retrieval_clock"
    return None


def _receipt_url_ok(url: Any, *, series_id: str, kind: str) -> bool:
    if not isinstance(url, str) or not url:
        return False
    expected = expected_csv_url(series_id) if kind == "csv" else expected_series_url(series_id)
    if url != expected:
        return False
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != FRED_HOST:
        return False
    if parsed.username or parsed.password or parsed.fragment:
        return False
    if kind == "csv":
        return parsed.path == FRED_CSV_PATH and parsed.query == f"id={series_id}&cosd={WINDOW_COSD}&coed={WINDOW_COED}"
    return parsed.path == f"/series/{series_id}" and parsed.query == ""


def _saved_as_ok(saved_as: Any, expected: str) -> bool:
    if not isinstance(saved_as, str) or saved_as != expected:
        return False
    if saved_as.startswith(("/", "\\")) or ":" in saved_as or ".." in saved_as:
        return False
    if "\\" in saved_as:
        return False
    return True


def _index_receipts(metadata: Mapping[str, Any]) -> dict[tuple[str, str], dict[str, Any]] | None:
    downloads = metadata.get("downloads")
    if not isinstance(downloads, list):
        return None
    indexed: dict[tuple[str, str], dict[str, Any]] = {}
    for row in downloads:
        if not isinstance(row, Mapping):
            return None
        series_id = row.get("series_id")
        kind = row.get("kind")
        if series_id not in SERIES_IDS or kind not in {"csv", "series_page"}:
            return None
        key = (str(series_id), str(kind))
        if key in indexed:
            return None
        indexed[key] = dict(row)
    expected_keys = {(series_id, "csv") for series_id in SERIES_IDS} | {
        (series_id, "series_page") for series_id in SERIES_IDS
    }
    if set(indexed) != expected_keys:
        return None
    return indexed


def _validate_reviewed_artifact(evidence_dir: Path, metadata: Mapping[str, Any]) -> str | None:
    meta_path = _safe_join(evidence_dir, METADATA_NAME)
    if meta_path is None or not _is_regular_file(meta_path):
        return "metadata_missing"
    try:
        meta_size = meta_path.stat().st_size
    except OSError:
        return "metadata_unreadable"
    if meta_size != REVIEWED_METADATA_BYTES:
        return "metadata_hash_mismatch"
    if _sha256_file(meta_path) != REVIEWED_METADATA_SHA256:
        return "metadata_hash_mismatch"
    receipts = _index_receipts(metadata)
    if receipts is None:
        return "receipt_missing"
    for relpath, pin in REVIEWED_FILES.items():
        series_id = str(pin["series_id"])
        kind = str(pin["kind"])
        receipt = receipts.get((series_id, kind))
        if receipt is None:
            return "receipt_missing"
        if not _receipt_url_ok(receipt.get("url"), series_id=series_id, kind=kind):
            return "receipt_url_invalid"
        if receipt.get("final_url") != receipt.get("url"):
            return "receipt_url_invalid"
        if receipt.get("ok") is not True or receipt.get("status") != 200:
            return "receipt_status_invalid"
        if receipt.get("content_type") != pin["content_type"]:
            return "receipt_content_type_invalid"
        if receipt.get("bytes") != pin["bytes"]:
            return "receipt_bytes_mismatch"
        digest = str(receipt.get("sha256") or "").strip().lower()
        if digest != pin["sha256"] or not SHA256_RE.fullmatch(digest):
            return "receipt_hash_mismatch"
        if parse_aware_retrieval_clock(receipt.get("retrieved_at")) is None:
            return "invalid_retrieval_clock"
        if not _saved_as_ok(receipt.get("saved_as"), relpath):
            return "receipt_path_invalid"
        dirname, filename = relpath.split("/", 1)
        path = _safe_join(evidence_dir, dirname, filename)
        if path is None or not path.exists():
            return "receipt_file_missing"
        if not _is_regular_file(path):
            return "receipt_file_invalid"
        try:
            size = path.stat().st_size
        except OSError:
            return "receipt_file_unreadable"
        if size != pin["bytes"]:
            return "receipt_bytes_mismatch"
        if _sha256_file(path) != pin["sha256"]:
            return "receipt_hash_mismatch"
    return None


def _validate_fixture_artifact(evidence_dir: Path, metadata: Mapping[str, Any]) -> str | None:
    receipts = _index_receipts(metadata)
    if receipts is None:
        return "receipt_missing"
    expected_types = {"csv": "application/csv", "series_page": "text/html; charset=UTF-8"}
    for series_id in SERIES_IDS:
        for kind, dirname in (("csv", CSV_DIRNAME), ("series_page", SERIES_DIRNAME)):
            relpath = f"{dirname}/{series_id}.{'csv' if kind == 'csv' else 'html'}"
            receipt = receipts.get((series_id, kind))
            if receipt is None:
                return "receipt_missing"
            if not _receipt_url_ok(receipt.get("url"), series_id=series_id, kind=kind):
                return "receipt_url_invalid"
            if receipt.get("final_url") != receipt.get("url"):
                return "receipt_url_invalid"
            if receipt.get("ok") is not True or receipt.get("status") != 200:
                return "receipt_status_invalid"
            if receipt.get("content_type") != expected_types[kind]:
                return "receipt_content_type_invalid"
            digest = str(receipt.get("sha256") or "").strip().lower()
            if not SHA256_RE.fullmatch(digest):
                return "receipt_hash_mismatch"
            if parse_aware_retrieval_clock(receipt.get("retrieved_at")) is None:
                return "invalid_retrieval_clock"
            if not _saved_as_ok(receipt.get("saved_as"), relpath):
                return "receipt_path_invalid"
            path = _safe_join(evidence_dir, dirname, f"{series_id}.{'csv' if kind == 'csv' else 'html'}")
            if path is None or not path.exists():
                return "receipt_file_missing"
            if not _is_regular_file(path):
                return "receipt_file_invalid"
            try:
                size = path.stat().st_size
            except OSError:
                return "receipt_file_unreadable"
            if receipt.get("bytes") != size:
                return "receipt_bytes_mismatch"
            if _sha256_file(path) != digest:
                return "receipt_hash_mismatch"
    return None


def _csv_receipt(metadata: Mapping[str, Any] | None, series_id: str) -> dict[str, Any] | None:
    if not metadata:
        return None
    receipts = _index_receipts(metadata)
    if receipts is None:
        return None
    return receipts.get((series_id, "csv"))


def _measure_series(
    evidence_dir: Path,
    series_id: str,
    cutoff: date,
    *,
    metadata: Mapping[str, Any],
    retrieved_at: str,
    retrieval_date: date,
    fixture_mode: bool = False,
) -> dict[str, Any]:
    meta = SERIES_META[series_id]
    payload = _empty_series(series_id, retrieved_at=retrieved_at, retrieval_date=retrieval_date)
    csv_path = _safe_join(evidence_dir, CSV_DIRNAME, f"{series_id}.csv")
    pin = REVIEWED_FILES[f"{CSV_DIRNAME}/{series_id}.csv"]
    if csv_path is None or not csv_path.exists() or not _is_regular_file(csv_path):
        payload["reason"] = "csv_missing"
        return payload
    digest = _sha256_file(csv_path)
    receipt = _csv_receipt(metadata, series_id)
    expected = str((receipt or {}).get("sha256") or "").strip().lower()
    hash_ok = digest == expected and (fixture_mode or digest == pin["sha256"])
    if not hash_ok:
        payload["reason"] = "csv_hash_mismatch"
        payload["sha256"] = digest
        return payload
    parsed, parse_error = _parse_fred_csv(csv_path, series_id, allow_nonpositive=bool(meta["allow_nonpositive"]))
    if parse_error or parsed is None:
        payload["reason"] = parse_error or "csv_invalid"
        payload["sha256"] = digest
        return payload

    future_cutoff = [row for row in parsed["rows"] if row["date"] > cutoff]
    future_retrieval = [row for row in parsed["rows"] if row["date"] > retrieval_date]
    usable = [row for row in parsed["rows"] if row["date"] <= cutoff and row["date"] <= retrieval_date]
    observed = [row for row in usable if row["value"] is not None]
    missing = [row["date"].isoformat() for row in usable if row["value"] is None]
    license_info = _license_from_series_page(evidence_dir, series_id, metadata=metadata, fixture_mode=fixture_mode)
    payload.update(
        {
            "sha256": digest,
            "source_url": expected_series_url(series_id),
            "csv_url": expected_csv_url(series_id),
            "retrieved_at": (receipt or {}).get("retrieved_at") or retrieved_at,
            "n_rows": len(usable),
            "n_observed": len(observed),
            "n_missing": len(missing),
            "missing_dates": missing[:24],
            "future_excluded": len(future_cutoff),
            "future_vs_retrieval_excluded": len(future_retrieval),
            "license_verified": license_info.get("verified"),
            "license_tag_found": license_info.get("tag_found"),
            "provenance": {
                "relpath": f"{CSV_DIRNAME}/{series_id}.csv",
                "sha256": digest,
                "abspath_omitted": True,
            },
        }
    )
    if not observed:
        payload["reason"] = "no_observation_on_or_before_cutoff"
        payload["status"] = STATUS_UNAVAILABLE
        return payload
    latest = observed[-1]
    stale = latest["date"] < cutoff
    horizons = {
        str(horizon): _horizon_change(observed, horizon, change_basis=str(meta["change_basis"])) for horizon in HORIZONS
    }
    payload.update(
        {
            "status": STATUS_OK,
            "reason": None,
            "observation_date": latest["date"].isoformat(),
            "level": latest["value"],
            "stale": stale,
            "horizons": horizons,
        }
    )
    return payload


def _empty_series(
    series_id: str,
    *,
    retrieved_at: str | None,
    retrieval_date: date | None,
) -> dict[str, Any]:
    meta = SERIES_META[series_id]
    return {
        "id": series_id,
        "label": meta["label"],
        "kind": meta["kind"],
        "unit": meta["unit"],
        "change_basis": meta["change_basis"],
        "source_agency": meta["source_agency"],
        "citation": meta["citation"],
        "license_tag": LICENSE_TAG,
        "license_url": LICENSE_URL,
        "not_equivalent_to": list(meta["not_equivalent_to"]),
        "status": STATUS_UNAVAILABLE,
        "reason": None,
        "observation_date": None,
        "retrieval_date": retrieval_date.isoformat() if retrieval_date else None,
        "retrieved_at": retrieved_at,
        "level": None,
        "stale": None,
        "n_rows": 0,
        "n_observed": 0,
        "n_missing": 0,
        "missing_dates": [],
        "future_excluded": 0,
        "future_vs_retrieval_excluded": 0,
        "horizons": {str(horizon): _empty_horizon(horizon, str(meta["change_basis"])) for horizon in HORIZONS},
        "sha256": None,
        "source_url": expected_series_url(series_id),
        "csv_url": None,
        "license_verified": None,
        "license_tag_found": None,
        "vintage": VINTAGE,
        "missing_imputed": False,
        "provenance": {"relpath": f"{CSV_DIRNAME}/{series_id}.csv", "sha256": None, "abspath_omitted": True},
    }


def _empty_horizon(horizon: int, change_basis: str) -> dict[str, Any]:
    payload = {
        "horizon": horizon,
        "status": STATUS_UNAVAILABLE,
        "reason": None,
        "start_date": None,
        "end_date": None,
        "start_level": None,
        "end_level": None,
        "n_observed_sessions": 0,
        "required_observed": horizon + 1,
        "change_basis": change_basis,
        "change_bp": None,
        "change_pct": None,
        "missing_imputed": False,
    }
    return payload


def _horizon_change(
    observed: list[dict[str, Any]],
    horizon: int,
    *,
    change_basis: str,
) -> dict[str, Any]:
    payload = _empty_horizon(horizon, change_basis)
    if change_basis not in {CHANGE_BP, CHANGE_PCT}:
        payload["reason"] = "unknown_change_basis"
        return payload
    required = horizon + 1
    if len(observed) < required:
        payload["reason"] = "incomplete_observed_history"
        payload["n_observed_sessions"] = max(len(observed) - 1, 0)
        return payload
    start = observed[-required]
    end = observed[-1]
    payload.update(
        {
            "start_date": start["date"].isoformat(),
            "end_date": end["date"].isoformat(),
            "start_level": start["value"],
            "end_level": end["value"],
            "n_observed_sessions": horizon,
        }
    )
    if change_basis == CHANGE_BP:
        change = (end["value"] - start["value"]) * 100.0
        if not math.isfinite(change):
            payload["reason"] = "nonfinite_change"
            return payload
        payload["change_bp"] = round(change, 6)
    elif change_basis == CHANGE_PCT:
        if start["value"] <= 0:
            payload["reason"] = "nonpositive_start_level"
            return payload
        change = (end["value"] / start["value"] - 1.0) * 100.0
        if not math.isfinite(change):
            payload["reason"] = "nonfinite_change"
            return payload
        payload["change_pct"] = round(change, 8)
    else:
        payload["reason"] = "unknown_change_basis"
        return payload
    payload["status"] = STATUS_OK
    payload["reason"] = None
    return payload


def _parse_fred_csv(
    path: Path,
    series_id: str,
    *,
    allow_nonpositive: bool,
) -> tuple[dict[str, Any] | None, str | None]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None, "csv_unreadable"
    lines = text.splitlines()
    if not lines:
        return None, "csv_empty"
    reader = csv.reader(lines)
    try:
        header = next(reader)
    except StopIteration:
        return None, "csv_empty"
    if len(header) < 2:
        return None, "csv_header_invalid"
    date_name = header[0].strip().lower()
    value_name = header[1].strip().upper()
    if date_name not in {"observation_date", "date"}:
        return None, "csv_header_invalid"
    if value_name != series_id:
        return None, "csv_series_mismatch"
    rows: list[dict[str, Any]] = []
    seen: set[date] = set()
    for index, raw in enumerate(reader, start=2):
        if index > MAX_CSV_ROWS + 1:
            return None, "csv_too_many_rows"
        if not raw or all(not str(cell).strip() for cell in raw):
            continue
        stamp = parse_iso_as_of(str(raw[0]).strip() if raw else "")
        if stamp is None:
            return None, "csv_date_invalid"
        if stamp in seen:
            return None, "csv_duplicate_date"
        seen.add(stamp)
        token = str(raw[1]).strip() if len(raw) > 1 else ""
        value = _parse_level(token, allow_nonpositive=allow_nonpositive)
        if token and token.lower() not in MISSING_TOKENS and value is None:
            return None, "csv_value_invalid"
        rows.append({"date": stamp, "value": value})
    rows.sort(key=lambda item: item["date"])
    return {"rows": rows}, None


def _parse_level(token: str, *, allow_nonpositive: bool) -> float | None:
    if token.lower() in MISSING_TOKENS:
        return None
    try:
        number = float(token)
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    if not allow_nonpositive and number <= 0:
        return None
    return number


def _license_from_series_page(
    evidence_dir: Path,
    series_id: str,
    *,
    metadata: Mapping[str, Any],
    fixture_mode: bool = False,
) -> dict[str, Any]:
    pin = REVIEWED_FILES[f"{SERIES_DIRNAME}/{series_id}.html"]
    path = _safe_join(evidence_dir, SERIES_DIRNAME, f"{series_id}.html")
    if path is None or not path.exists() or not _is_regular_file(path):
        return {"verified": False, "tag_found": False}
    try:
        size = path.stat().st_size
    except OSError:
        return {"verified": False, "tag_found": False}
    if size <= 0 or size > MAX_HTML_BYTES:
        return {"verified": False, "tag_found": False}
    if not fixture_mode and size != pin["bytes"]:
        return {"verified": False, "tag_found": False}
    digest = _sha256_file(path)
    receipts = _index_receipts(metadata)
    receipt = (receipts or {}).get((series_id, "series_page"))
    expected = str((receipt or {}).get("sha256") or "").strip().lower()
    hash_ok = digest == expected and (fixture_mode or digest == pin["sha256"])
    if not hash_ok:
        return {"verified": False, "tag_found": False}
    try:
        text = path.read_text(encoding="utf-8", errors="replace").lower()
    except OSError:
        return {"verified": False, "tag_found": False}
    tag_found = LICENSE_TAG in text
    copyrighted = "copyrighted: citation required" in text or "copyrighted: pre-approval required" in text
    verified = bool(tag_found and not copyrighted)
    return {"verified": verified, "tag_found": tag_found}
