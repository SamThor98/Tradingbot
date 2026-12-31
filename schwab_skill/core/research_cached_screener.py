"""Read-only cached S&P 1500 screener snapshot from local compact bars.

Research-only. Builds or reads a dated descriptive membership snapshot.
Never fetches, never opens a broker session, never reads holdings, last
scan, ``.env``, or secrets, and never defaults to operator disk. Tenant
callers fail closed with no local reads. Compact ``close`` is split-
adjusted price, not certified total return. Missing sessions are not
filled. Stage, PEAD, scores, and fundamentals are not invented.
Promotion stays false.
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
import tempfile
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from core import research_compact_price_pins as price_pins

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_cached_screener_v1"
SNAPSHOT_SCHEMA_ID = "cio_cached_screener_snapshot_20261229_v1"
AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_UNAVAILABLE = "unavailable"
STATUS_INVALID = "invalid"
STATUS_REJECTED = "rejected"

FIXED_AS_OF = "2026-12-29"
COMPACT_RELATIVE = Path("data") / "eodhd" / "compact"
ALLOWED_SCOPE_KEYS = frozenset({"compact_dir", "snapshot_dir"})
PRICE_FOLDERS = ("eod", "eod_extra")
PRICE_FIELD = "close"
PRICE_BASIS = "split_adjusted_close"
BENCHMARK = "SPY"
HORIZONS = (5, 20, 60, 252)
MAX_MEMBERSHIP_TICKERS = 1550
MAX_PRICE_ROWS = 20_000
MAX_SNAPSHOT_BYTES = 8_000_000
MAX_MEMBERSHIP_BYTES = 1_000_000
MAX_MEMBERSHIP_ROWS = 10_000
MAX_FLAGGED_BYTES = 16_384
MAX_CIK_BYTES = 1_000_000
MAX_PRICE_FILE_BYTES = 2_000_000
MAX_METADATA_BYTES = 64_000
SMA_WEEKS = 30
HIGH_SESSIONS = 252
VOLUME_SESSIONS = 20
VOL_SESSIONS = 20
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
REPO_ROOT = Path(__file__).resolve().parents[2]
TRUSTED_COMPACT_ROOT = (REPO_ROOT / COMPACT_RELATIVE).resolve()

REVIEWED_MEMBERSHIP_SHA256 = "a1f0ea81d274f5deca30ba7ccc439ee85172b9935db987a6501a1426bf9bd80f"
REVIEWED_FLAGGED_SHA256 = "f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9"
REVIEWED_CIK_SHA256 = "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953"
REVIEWED_SPY_SHA256 = "f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94"
REVIEWED_MEMBERSHIP_BYTES = 98831
REVIEWED_FLAGGED_BYTES = 277
REVIEWED_CIK_BYTES = 246697
REVIEWED_SPY_BYTES = 184996
REVIEWED_SNAPSHOT_SHA256 = "bd070c052af052b51b5543fd99bf8e6d8fbab8f6bede18329c3a6c3f0f765e4f"
REVIEWED_SNAPSHOT_BYTES = 1261532
REVIEWED_METADATA_SHA256 = "22a57c8285ff70d2ca8253e8c9493106f474ed3bfaa44be4723a787bbe2a6e20"
REVIEWED_METADATA_BYTES = 2146
TRUSTED_SNAPSHOT_ROOT = Path(os.environ.get("TRADINGBOT_CIO_SCREENER_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "screener"))
STRONG_IDENTITY_HOW = frozenset({"symbol+name", "name_exact"})
MASTER_FLAG_TRUE = "true"
MASTER_FLAG_FALSE = "false"
_FOLDER_NAME_CACHE: dict[str, frozenset[str]] = {}

TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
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

MEMBERSHIP_FILE = "membership_sp1500.csv"
FLAGGED_FILE = "price_jump_flagged.txt"
CIK_MAP_FILE = "cik_map.csv"
SNAPSHOT_FILE = "snapshot.json"
METADATA_FILE = "metadata.json"

METRIC_FIELDS: tuple[str, ...] = (
    "close",
    "ret_5",
    "ret_20",
    "ret_60",
    "ret_252",
    "vs_spy_5",
    "vs_spy_20",
    "vs_spy_60",
    "vs_spy_252",
    "dist_52w_high_pct",
    "dist_sma_30w_pct",
    "median_dollar_vol_20",
    "realized_vol_20_pct",
)

CAVEATS: tuple[str, ...] = (
    "Descriptive current S&P 1500 membership snapshot. Not historical qualification.",
    "Partial PIT: blank membership starts stay unknown and are reported, not invented.",
    "Price-only cached closes. Not a live quote, trade recommendation, or alpha claim.",
    "Compact close is split-adjusted and is not certified total return.",
    "Missing sessions are not forward-filled. Unknown metrics cannot match a filter.",
    "Stage, PEAD, scan score, and fundamental fields are absent because they are not in this source.",
    "CIK master flags can be stale versus current membership. This snapshot is not present-certified membership.",
    "30-week distance uses the last completed-week close on the last actual SPY session of that week.",
    "Promotion stays false. This adapter does not place orders.",
)


def research_cached_screener_contract() -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "snapshot_schema_id": SNAPSHOT_SCHEMA_ID,
        "audience_default": AUDIENCE_TENANT,
        "tenant_reads_disk": False,
        "fixed_as_of": FIXED_AS_OF,
        "max_membership_tickers": MAX_MEMBERSHIP_TICKERS,
        "compact_relative": COMPACT_RELATIVE.as_posix(),
        "membership_file": MEMBERSHIP_FILE,
        "price_folders": list(PRICE_FOLDERS),
        "price_field": PRICE_FIELD,
        "price_basis": PRICE_BASIS,
        "benchmark": BENCHMARK,
        "horizons": list(HORIZONS),
        "metric_fields": list(METRIC_FIELDS),
        "price_only": True,
        "forward_fill": False,
        "promotion": False,
        "places_order": False,
        "alias_guessing": False,
        "trusted_compact_root": TRUSTED_COMPACT_ROOT.as_posix(),
        "reject_reparse": True,
        "universe_kind": "descriptive_current_membership",
        "historical_qualification": False,
        "present_certified_membership": False,
        "strong_identity_how": sorted(STRONG_IDENTITY_HOW),
        "trusted_snapshot_root": TRUSTED_SNAPSHOT_ROOT.as_posix(),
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


def build_cached_screener_snapshot(
    as_of: str | date | datetime | None,
    scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
) -> dict[str, Any]:
    """One bounded offline pass over current membership. Writes the snapshot."""
    role = _audience(audience)
    envelope = _envelope(audience=role, as_of=as_of)
    if role not in ALLOWED_AUDIENCES:
        return _closed(envelope, status=STATUS_INVALID, reason="invalid_audience")
    if role != AUDIENCE_OPERATOR:
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="tenant_local_reads_forbidden")
    cutoff = parse_iso_as_of(as_of)
    if cutoff is None or cutoff.isoformat() != FIXED_AS_OF:
        return _closed(
            {**envelope, "as_of": as_of if isinstance(as_of, str) else None},
            status=STATUS_INVALID,
            reason="as_of_must_be_fixed_cutoff",
            authorized=True,
        )
    envelope = _envelope(audience=role, as_of=cutoff.isoformat())
    compact_dir, snapshot_dir, scope_error = _resolve_scope(scope, need_snapshot=True)
    if compact_dir is None or snapshot_dir is None:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=scope_error or "data_scope_required",
            authorized=False,
        )
    _reset_folder_cache()

    membership_path = _safe_join(compact_dir, MEMBERSHIP_FILE)
    flagged_path = _safe_join(compact_dir, FLAGGED_FILE)
    cik_path = _safe_join(compact_dir, CIK_MAP_FILE)
    if membership_path is None or not _is_regular_file(membership_path):
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="membership_file_missing", authorized=True)
    if flagged_path is None or not _is_regular_file(flagged_path):
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="flagged_file_missing", authorized=True)
    if cik_path is None or not _is_regular_file(cik_path):
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="cik_map_missing", authorized=True)

    if membership_path.stat().st_size > MAX_MEMBERSHIP_BYTES:
        return _closed(envelope, status=STATUS_REJECTED, reason="membership_too_large", authorized=True)
    if flagged_path.stat().st_size > MAX_FLAGGED_BYTES:
        return _closed(envelope, status=STATUS_REJECTED, reason="flagged_too_large", authorized=True)
    if cik_path.stat().st_size > MAX_CIK_BYTES:
        return _closed(envelope, status=STATUS_REJECTED, reason="cik_map_too_large", authorized=True)
    membership_sha = _sha256_file(membership_path)
    flagged_sha = _sha256_file(flagged_path)
    cik_sha = _sha256_file(cik_path)
    if compact_dir == TRUSTED_COMPACT_ROOT:
        if membership_path.stat().st_size != REVIEWED_MEMBERSHIP_BYTES or membership_sha != REVIEWED_MEMBERSHIP_SHA256:
            return _closed(envelope, status=STATUS_REJECTED, reason="membership_hash_mismatch", authorized=True)
        if flagged_path.stat().st_size != REVIEWED_FLAGGED_BYTES or flagged_sha != REVIEWED_FLAGGED_SHA256:
            return _closed(envelope, status=STATUS_REJECTED, reason="flagged_hash_mismatch", authorized=True)
        if cik_path.stat().st_size != REVIEWED_CIK_BYTES or cik_sha != REVIEWED_CIK_SHA256:
            return _closed(envelope, status=STATUS_REJECTED, reason="cik_map_hash_mismatch", authorized=True)

    membership, membership_error = _load_membership(membership_path, cutoff)
    if membership is None:
        return _closed(
            envelope,
            status=STATUS_INVALID,
            reason=membership_error or "membership_unreadable",
            authorized=True,
        )
    if membership["unique_current"] > MAX_MEMBERSHIP_TICKERS:
        return _closed(
            envelope,
            status=STATUS_REJECTED,
            reason="membership_ticker_cap_exceeded",
            authorized=True,
        )

    flagged, flagged_error = _load_flagged(flagged_path)
    if flagged is None:
        return _closed(envelope, status=STATUS_INVALID, reason=flagged_error or "flagged_unreadable", authorized=True)
    cik_map, cik_error = _load_cik_map(cik_path)
    if cik_map is None:
        return _closed(envelope, status=STATUS_INVALID, reason=cik_error or "cik_map_unreadable", authorized=True)

    if BENCHMARK in flagged["exact"]:
        return _closed(envelope, status=STATUS_REJECTED, reason="spy_flagged", authorized=True)
    spy = _load_bars(compact_dir, BENCHMARK, cutoff)
    if spy.get("status") != STATUS_OK:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=spy.get("reason") or "spy_unavailable",
            authorized=True,
        )
    spy_prov: Any = spy.get("provenance") if isinstance(spy.get("provenance"), Mapping) else {}
    if compact_dir == TRUSTED_COMPACT_ROOT:
        pin_check = price_pins.check_price_pin(
            BENCHMARK,
            spy_prov or None,
            series_reason=str(spy.get("reason") or "") or None,
            compact_dir=compact_dir,
        )
        if not pin_check.ok:
            missing = pin_check.state in {price_pins.PIN_MISSING, "price_file_unavailable"}
            payload = _closed(
                envelope,
                status=STATUS_UNAVAILABLE if missing else STATUS_REJECTED,
                reason=price_pins.closed_reason_for(pin_check),
                authorized=True,
            )
            payload.update(price_pins.pin_fields(pin_check))
            return payload
    spy_dates = list(spy["dates"])
    spy_last = spy.get("close_date")
    if not spy_last or parse_iso_as_of(spy_last) is None:
        return _closed(envelope, status=STATUS_INVALID, reason="spy_dates_invalid", authorized=True)
    if spy_last > cutoff.isoformat():
        return _closed(envelope, status=STATUS_INVALID, reason="spy_dates_invalid", authorized=True)
    benchmark_stale = spy_last < cutoff.isoformat()

    rows: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    rejection_counts: dict[str, int] = {}
    for ticker in membership["tickers"]:
        measured = _measure_member(
            compact_dir,
            ticker,
            cutoff,
            membership=membership["by_ticker"][ticker],
            flagged=flagged["exact"],
            cik_map=cik_map,
            spy=spy,
            spy_dates=spy_dates,
        )
        if measured.get("accepted") is True:
            rows.append(measured["row"])
        else:
            reason = str(measured.get("reason") or "rejected")
            rejection_counts[reason] = rejection_counts.get(reason, 0) + 1
            rejected.append(
                {
                    "ticker": ticker,
                    "reason": reason,
                    "indexes": membership["by_ticker"][ticker]["indexes"],
                    "unknown_start": membership["by_ticker"][ticker]["unknown_start"],
                    "close_date": measured.get("close_date"),
                }
            )

    rows.sort(key=lambda item: item["ticker"])
    rejected.sort(key=lambda item: item["ticker"])
    metric_counts = _metric_counts(rows)
    counts = {
        "membership_spell_rows": membership["spell_rows"],
        "membership_unique_tickers_all_spells": membership["unique_all"],
        "current_spells": membership["current_spells"],
        "current_unique_tickers": membership["unique_current"],
        "unknown_start_tickers": membership["unknown_start_tickers"],
        "blank_end_tickers": membership["blank_end_tickers"],
        "overlapping_index_tickers": membership["overlapping_index_tickers"],
        "historical_invalid_spelling_spells": membership["historical_invalid_spelling_spells"],
        "historical_invalid_spelling_tickers": membership["historical_invalid_spelling_tickers"],
        "invalid_end_before_start_spells": membership["invalid_end_before_start_spells"],
        "invalid_end_before_start_tickers": membership["invalid_end_before_start_tickers"],
        "flagged_historical_alias_count": flagged["historical_alias_count"],
        "flagged_historical_aliases": list(flagged["historical_aliases"]),
        "flagged_exact_current": sorted(ticker for ticker in membership["tickers"] if ticker in flagged["exact"]),
        "accepted_rows": len(rows),
        "partial_metric_rows": sum(1 for row in rows if row.get("status") == STATUS_PARTIAL),
        "present_certified_membership": False,
        "rejected_rows": len(rejected),
        "rejection_counts": dict(sorted(rejection_counts.items())),
        "metric_measured": metric_counts["measured"],
        "metric_unknown": metric_counts["unknown"],
        "partial_pit": True,
        "unknown_starts_reported": membership["unknown_start_tickers"],
    }
    snapshot = {
        "schema_id": SNAPSHOT_SCHEMA_ID,
        "as_of": cutoff.isoformat(),
        "universe_kind": "descriptive_current_membership",
        "historical_qualification": False,
        "present_certified_membership": False,
        "pit_status": "partial_historical_membership",
        "price_basis": PRICE_BASIS,
        "price_field": PRICE_FIELD,
        "benchmark": BENCHMARK,
        "benchmark_close_date": spy_last,
        "benchmark_stale_versus_cutoff": benchmark_stale,
        "forward_fill": False,
        "promotion": False,
        "rows": rows,
        "rejected": rejected,
        "counts": counts,
        "caveats": list(CAVEATS),
    }
    snapshot_bytes = _canonical_json_bytes(snapshot)
    snapshot_sha = hashlib.sha256(snapshot_bytes).hexdigest()
    metadata = {
        "schema_id": SCHEMA_ID,
        "snapshot_schema_id": SNAPSHOT_SCHEMA_ID,
        "as_of": cutoff.isoformat(),
        "snapshot_file": SNAPSHOT_FILE,
        "snapshot_sha256": snapshot_sha,
        "snapshot_bytes": len(snapshot_bytes),
        "membership_sha256": membership_sha,
        "flagged_sha256": flagged_sha,
        "cik_map_sha256": cik_sha,
        "spy_sha256": spy_prov.get("sha256"),
        "spy_relpath": spy_prov.get("relpath"),
        "counts": counts,
        "abspath_omitted": True,
        "promotion": False,
    }
    metadata_bytes = _canonical_json_bytes(metadata)
    try:
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        if _is_reparse_or_symlink(snapshot_dir) or _has_reparse_ancestor(snapshot_dir):
            return _closed(envelope, status=STATUS_REJECTED, reason="invalid_snapshot_dir", authorized=True)
        _write_bytes(snapshot_dir / SNAPSHOT_FILE, snapshot_bytes)
        _write_bytes(snapshot_dir / METADATA_FILE, metadata_bytes)
    except OSError as exc:
        LOG.warning("Snapshot write failed: %s", exc)
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="snapshot_write_failed", authorized=True)

    partial_metrics = any(row.get("status") == STATUS_PARTIAL for row in rows)
    status = STATUS_OK if rows and not rejected and not benchmark_stale and not partial_metrics else STATUS_PARTIAL
    if not rows:
        status = STATUS_UNAVAILABLE
    return {
        **envelope,
        "status": status,
        "reason": None if rows else "no_accepted_rows",
        "authorized": True,
        "snapshot_sha256": snapshot_sha,
        "metadata_sha256": hashlib.sha256(metadata_bytes).hexdigest(),
        "counts": counts,
        "benchmark_close_date": spy_last,
        "benchmark_stale_versus_cutoff": benchmark_stale,
        "row_count": len(rows),
        "rejected_count": len(rejected),
        "abspath_omitted": True,
    }


def load_cached_screener_snapshot(
    scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
    as_of: str | date | datetime | None = FIXED_AS_OF,
) -> dict[str, Any]:
    """Bounded reader for a previously written snapshot. Does not rescan bars."""
    role = _audience(audience)
    envelope = _envelope(audience=role, as_of=as_of)
    if role not in ALLOWED_AUDIENCES:
        return _closed(envelope, status=STATUS_INVALID, reason="invalid_audience")
    if role != AUDIENCE_OPERATOR:
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="tenant_local_reads_forbidden")
    cutoff = parse_iso_as_of(as_of)
    if cutoff is None or cutoff.isoformat() != FIXED_AS_OF:
        return _closed(
            {**envelope, "as_of": as_of if isinstance(as_of, str) else None},
            status=STATUS_INVALID,
            reason="as_of_must_be_fixed_cutoff",
            authorized=True,
        )
    envelope = _envelope(audience=role, as_of=cutoff.isoformat())
    _compact_dir, snapshot_dir, scope_error = _resolve_scope(scope, need_snapshot=True, need_compact=False)
    if snapshot_dir is None:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=scope_error or "data_scope_required",
            authorized=False,
        )
    snapshot_path = snapshot_dir / SNAPSHOT_FILE
    metadata_path = snapshot_dir / METADATA_FILE
    if not _is_regular_file(snapshot_path) or not _is_regular_file(metadata_path):
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="snapshot_missing", authorized=True)
    snapshot_size = snapshot_path.stat().st_size
    metadata_size = metadata_path.stat().st_size
    if snapshot_size > MAX_SNAPSHOT_BYTES or metadata_size > MAX_METADATA_BYTES:
        return _closed(envelope, status=STATUS_REJECTED, reason="snapshot_too_large", authorized=True)
    if snapshot_dir == TRUSTED_SNAPSHOT_ROOT.resolve():
        if snapshot_size != REVIEWED_SNAPSHOT_BYTES or metadata_size != REVIEWED_METADATA_BYTES:
            return _closed(envelope, status=STATUS_REJECTED, reason="snapshot_size_mismatch", authorized=True)
    try:
        snapshot_bytes = snapshot_path.read_bytes()
        metadata_bytes = metadata_path.read_bytes()
        metadata = json.loads(metadata_bytes.decode("utf-8"))
        snapshot = json.loads(snapshot_bytes.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        LOG.warning("Snapshot read failed: %s", exc)
        return _closed(envelope, status=STATUS_INVALID, reason="snapshot_unreadable", authorized=True)
    if not isinstance(metadata, Mapping) or not isinstance(snapshot, Mapping):
        return _closed(envelope, status=STATUS_INVALID, reason="snapshot_unreadable", authorized=True)
    expected = str(metadata.get("snapshot_sha256") or "")
    actual = hashlib.sha256(snapshot_bytes).hexdigest()
    if not SHA256_RE.fullmatch(expected) or expected != actual:
        return _closed(envelope, status=STATUS_REJECTED, reason="snapshot_hash_mismatch", authorized=True)
    if snapshot_dir == TRUSTED_SNAPSHOT_ROOT.resolve():
        metadata_sha = hashlib.sha256(metadata_bytes).hexdigest()
        if actual != REVIEWED_SNAPSHOT_SHA256 or metadata_sha != REVIEWED_METADATA_SHA256:
            return _closed(envelope, status=STATUS_REJECTED, reason="snapshot_hash_mismatch", authorized=True)
    if metadata.get("snapshot_bytes") != snapshot_size or len(snapshot_bytes) != snapshot_size:
        return _closed(envelope, status=STATUS_REJECTED, reason="snapshot_size_mismatch", authorized=True)
    if (
        metadata.get("schema_id") != SCHEMA_ID
        or metadata.get("snapshot_schema_id") != SNAPSHOT_SCHEMA_ID
        or metadata.get("as_of") != cutoff.isoformat()
        or snapshot.get("schema_id") != SNAPSHOT_SCHEMA_ID
        or snapshot.get("as_of") != cutoff.isoformat()
    ):
        return _closed(envelope, status=STATUS_REJECTED, reason="snapshot_identity_mismatch", authorized=True)
    rows = snapshot.get("rows")
    rejected = snapshot.get("rejected")
    if not isinstance(rows, list) or not isinstance(rejected, list):
        return _closed(envelope, status=STATUS_INVALID, reason="snapshot_shape_invalid", authorized=True)
    if len(rows) + len(rejected) > MAX_MEMBERSHIP_TICKERS:
        return _closed(envelope, status=STATUS_REJECTED, reason="membership_ticker_cap_exceeded", authorized=True)
    row_error = _validate_snapshot_rows(rows, rejected, cutoff)
    if row_error:
        return _closed(envelope, status=STATUS_REJECTED, reason=row_error, authorized=True)
    counts: Any = snapshot.get("counts") if isinstance(snapshot.get("counts"), Mapping) else {}
    benchmark_stale = snapshot.get("benchmark_stale_versus_cutoff") is True
    partial_metrics = any(isinstance(row, Mapping) and row.get("status") == STATUS_PARTIAL for row in rows)
    status = STATUS_OK if rows and not rejected and not benchmark_stale and not partial_metrics else STATUS_PARTIAL
    if not rows:
        status = STATUS_UNAVAILABLE
    return {
        **envelope,
        "status": status,
        "reason": None if rows else "no_accepted_rows",
        "authorized": True,
        "snapshot_sha256": actual,
        "metadata_sha256": hashlib.sha256(metadata_bytes).hexdigest(),
        "counts": dict(counts),
        "rows": rows,
        "rejected": rejected,
        "universe_kind": snapshot.get("universe_kind"),
        "historical_qualification": False,
        "present_certified_membership": False,
        "pit_status": snapshot.get("pit_status"),
        "benchmark_close_date": snapshot.get("benchmark_close_date"),
        "benchmark_stale_versus_cutoff": benchmark_stale,
        "price_basis": PRICE_BASIS,
        "forward_fill": False,
        "caveats": list(snapshot.get("caveats") or CAVEATS),
        "abspath_omitted": True,
        "rescanned": False,
    }


def _audience(value: str | None) -> str:
    text = str(value or "").strip().lower()
    return text if text in ALLOWED_AUDIENCES else "invalid"


def _envelope(*, audience: str, as_of: Any) -> dict[str, Any]:
    cutoff = parse_iso_as_of(as_of) if not isinstance(as_of, date) or isinstance(as_of, datetime) else as_of
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience if audience in ALLOWED_AUDIENCES else AUDIENCE_TENANT,
        "authorized": False,
        "as_of": cutoff.isoformat() if isinstance(cutoff, date) else None,
        "status": STATUS_UNAVAILABLE,
        "reason": None,
        "promotion": False,
        "places_order": False,
        "price_only": True,
        "historical_qualification": False,
        "rows": [],
        "rejected": [],
        "counts": {},
    }


def _closed(
    envelope: Mapping[str, Any],
    *,
    status: str,
    reason: str,
    authorized: bool = False,
) -> dict[str, Any]:
    payload = dict(envelope)
    payload.update(
        {
            "status": status,
            "reason": reason,
            "authorized": authorized,
            "rows": [],
            "rejected": [],
            "counts": {},
        }
    )
    return payload


def _path_forbidden(path: Path) -> bool:
    lowered = str(path).replace("\\", "/").lower()
    return any(token in lowered for token in FORBIDDEN_PATH_TOKENS)


def _resolve_scope(
    scope: Mapping[str, Any] | None,
    *,
    need_snapshot: bool,
    need_compact: bool = True,
) -> tuple[Path | None, Path | None, str | None]:
    if not isinstance(scope, Mapping) or not scope:
        return None, None, "data_scope_required"
    extra = set(scope) - ALLOWED_SCOPE_KEYS
    if extra:
        return None, None, "invalid_scope"
    compact_dir = None
    snapshot_dir = None
    if need_compact:
        compact_dir, compact_error = _resolve_dir(scope.get("compact_dir"), require_eod=True)
        if compact_dir is None:
            return None, None, compact_error
    if need_snapshot:
        snapshot_dir, snapshot_error = _resolve_dir(scope.get("snapshot_dir"), require_eod=False, must_exist=False)
        if snapshot_dir is None:
            return None, None, snapshot_error
    return compact_dir, snapshot_dir, None


def _resolve_dir(
    raw: Any,
    *,
    require_eod: bool,
    must_exist: bool = True,
) -> tuple[Path | None, str | None]:
    if raw in (None, ""):
        return None, "data_scope_required"
    path = Path(str(raw))
    if not path.is_absolute() or ".." in path.parts:
        return None, "invalid_scope"
    if _path_forbidden(path) or _is_reparse_or_symlink(path) or _has_reparse_ancestor(path):
        return None, "invalid_scope"
    try:
        resolved = path.resolve()
    except OSError:
        return None, "invalid_scope"
    if _path_forbidden(resolved) or _is_reparse_or_symlink(resolved) or _has_reparse_ancestor(resolved):
        return None, "invalid_scope"
    if must_exist and not resolved.is_dir():
        return None, "invalid_scope"
    if require_eod:
        eod = resolved / "eod"
        if _is_reparse_or_symlink(eod) or not eod.is_dir():
            return None, "compact_eod_missing"
        extra_dir = resolved / "eod_extra"
        if extra_dir.exists() and (_is_reparse_or_symlink(extra_dir) or not extra_dir.is_dir()):
            return None, "invalid_scope"
    return resolved, None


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
    if candidate.exists() and _is_reparse_or_symlink(resolved):
        return None
    if candidate.name != parts[-1]:
        return None
    return candidate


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


def _reset_folder_cache() -> None:
    _FOLDER_NAME_CACHE.clear()


def _folder_names(folder: Path) -> frozenset[str] | None:
    key = str(folder)
    cached = _FOLDER_NAME_CACHE.get(key)
    if cached is not None:
        return cached
    if _is_reparse_or_symlink(folder) or not folder.is_dir():
        return None
    try:
        names = frozenset(os.listdir(folder))
    except OSError:
        return None
    _FOLDER_NAME_CACHE[key] = names
    return names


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


def _exact_child(folder: Path, filename: str) -> Path | None:
    names = _folder_names(folder)
    if names is None or filename not in names:
        return None
    return folder / filename


def resolve_ticker_path(compact_dir: Path, ticker: str) -> tuple[Path | None, str | None]:
    """Return the exact compact file for ``ticker``. No alias guessing."""
    symbol = _normalize_ticker(ticker)
    if not symbol:
        return None, "invalid_ticker"
    matches: list[Path] = []
    for folder_name in PRICE_FOLDERS:
        folder = compact_dir / folder_name
        if folder.exists() and _is_reparse_or_symlink(folder):
            return None, "price_file_symlink"
        for suffix in (".parquet", ".csv"):
            filename = f"{symbol}{suffix}"
            original = _exact_child(folder, filename)
            if original is None:
                continue
            if original.name != filename:
                return None, "price_file_name_mismatch"
            if _is_reparse_or_symlink(original):
                return None, "price_file_symlink"
            candidate = _safe_join(compact_dir, folder_name, filename)
            if candidate is None:
                return None, "price_file_symlink"
            if not _is_regular_file(candidate):
                return None, "price_file_not_regular"
            matches.append(candidate)
    if not matches:
        return None, "price_file_missing"
    if len(matches) > 1:
        return None, "price_file_ambiguous"
    return matches[0], None


def _normalize_ticker(value: Any) -> str:
    text = str(value or "").strip().upper()
    return text if TICKER_RE.fullmatch(text) else ""


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_json_bytes(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _write_bytes(path: Path, payload: bytes) -> None:
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
        tmp.replace(path)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            LOG.warning("Temporary snapshot file cleanup failed")
        raise


def _parse_bar_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if len(text) >= 10 and ISO_DATE_RE.fullmatch(text[:10]) and (len(text) == 10 or text[10] in {" ", "T"}):
        try:
            parsed = date.fromisoformat(text[:10])
        except ValueError:
            return None
        return parsed if parsed.isoformat() == text[:10] else None
    return None


def _finite_positive(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def _finite_non_negative(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _load_membership(path: Path, cutoff: date) -> tuple[dict[str, Any] | None, str | None]:
    if path.stat().st_size > MAX_MEMBERSHIP_BYTES:
        return None, "membership_too_large"
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            headers = {str(name or "").strip() for name in (reader.fieldnames or [])}
            if not {"ticker", "start_date", "end_date", "index"}.issubset(headers):
                return None, "membership_schema_invalid"
            spell_rows = 0
            all_tickers: set[str] = set()
            by_ticker: dict[str, dict[str, Any]] = {}
            current_spells = 0
            unknown_start_tickers = 0
            blank_end_tickers = 0
            overlapping = 0
            historical_invalid_spelling_spells = 0
            historical_invalid_spelling_tickers: set[str] = set()
            invalid_end_before_start_spells = 0
            invalid_end_before_start_tickers: set[str] = set()
            for raw in reader:
                spell_rows += 1
                if spell_rows > MAX_MEMBERSHIP_ROWS:
                    return None, "membership_too_large"
                raw_ticker = str(raw.get("ticker") or "").strip()
                ticker = _normalize_ticker(raw_ticker)
                start_raw = str(raw.get("start_date") or "").strip()
                end_raw = str(raw.get("end_date") or "").strip()
                start = parse_iso_as_of(start_raw) if start_raw else None
                end = parse_iso_as_of(end_raw) if end_raw else None
                if start_raw and start is None:
                    return None, "membership_invalid_start"
                if end_raw and end is None:
                    return None, "membership_invalid_end"
                if start and end and end < start:
                    invalid_end_before_start_spells += 1
                    if raw_ticker:
                        invalid_end_before_start_tickers.add(raw_ticker)
                        all_tickers.add(ticker or raw_ticker)
                    continue
                current = not ((start and start > cutoff) or (end and end < cutoff))
                if not ticker:
                    if current:
                        return None, "membership_invalid_current_ticker"
                    historical_invalid_spelling_spells += 1
                    if raw_ticker:
                        historical_invalid_spelling_tickers.add(raw_ticker)
                        all_tickers.add(raw_ticker)
                    continue
                all_tickers.add(ticker)
                if not current:
                    continue
                current_spells += 1
                index_name = str(raw.get("index") or "").strip().lower()
                slot = by_ticker.setdefault(
                    ticker,
                    {
                        "indexes": [],
                        "unknown_start": False,
                        "blank_end": False,
                        "spell_count": 0,
                    },
                )
                slot["spell_count"] += 1
                if index_name and index_name not in slot["indexes"]:
                    slot["indexes"].append(index_name)
                if not start_raw:
                    slot["unknown_start"] = True
                if not end_raw:
                    slot["blank_end"] = True
            tickers = sorted(by_ticker)
            for ticker in tickers:
                by_ticker[ticker]["indexes"] = sorted(by_ticker[ticker]["indexes"])
                if by_ticker[ticker]["unknown_start"]:
                    unknown_start_tickers += 1
                if by_ticker[ticker]["blank_end"]:
                    blank_end_tickers += 1
                if by_ticker[ticker]["spell_count"] > 1:
                    overlapping += 1
    except OSError:
        return None, "membership_unreadable"
    return {
        "spell_rows": spell_rows,
        "unique_all": len(all_tickers),
        "current_spells": current_spells,
        "unique_current": len(tickers),
        "unknown_start_tickers": unknown_start_tickers,
        "blank_end_tickers": blank_end_tickers,
        "overlapping_index_tickers": overlapping,
        "historical_invalid_spelling_spells": historical_invalid_spelling_spells,
        "historical_invalid_spelling_tickers": len(historical_invalid_spelling_tickers),
        "invalid_end_before_start_spells": invalid_end_before_start_spells,
        "invalid_end_before_start_tickers": sorted(invalid_end_before_start_tickers),
        "tickers": tickers,
        "by_ticker": by_ticker,
    }, None


def _load_flagged(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None, "flagged_unreadable"
    exact: set[str] = set()
    aliases: list[str] = []
    for line in text.splitlines():
        token = line.strip()
        if not token or token.startswith("#"):
            continue
        raw = token.split()[0]
        ticker = _normalize_ticker(raw)
        if ticker:
            exact.add(ticker)
        else:
            aliases.append(raw)
    return {
        "exact": exact,
        "historical_aliases": aliases,
        "historical_alias_count": len(aliases),
    }, None


def _load_cik_map(path: Path) -> tuple[dict[str, dict[str, str]] | None, str | None]:
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            headers = {str(name or "").strip() for name in (reader.fieldnames or [])}
            required = {"code", "cik", "how", "delisted", "active_now"}
            if not required.issubset(headers):
                return None, "cik_map_schema_invalid"
            out: dict[str, dict[str, str]] = {}
            for raw in reader:
                ticker = _normalize_ticker(raw.get("code"))
                if not ticker:
                    continue
                if ticker in out:
                    return None, "cik_map_duplicate"
                out[ticker] = {
                    "cik": str(raw.get("cik") or "").strip(),
                    "how": str(raw.get("how") or "").strip().lower(),
                    "delisted": str(raw.get("delisted") or "").strip(),
                    "active_now": str(raw.get("active_now") or "").strip(),
                }
    except OSError:
        return None, "cik_map_unreadable"
    return out, None


def _load_bars(compact_dir: Path, ticker: str, cutoff: date) -> dict[str, Any]:
    path, reason = resolve_ticker_path(compact_dir, ticker)
    empty: dict[str, Any] = {
        "ticker": ticker,
        "status": STATUS_UNAVAILABLE,
        "reason": reason or "price_file_missing",
        "dates": [],
        "closes": {},
        "highs": {},
        "volumes": {},
        "close": None,
        "close_date": None,
        "provenance": None,
        "future_excluded": 0,
    }
    if path is None:
        return empty
    try:
        if path.stat().st_size > MAX_PRICE_FILE_BYTES:
            empty["reason"] = "price_file_too_large"
            empty["status"] = STATUS_INVALID
            return empty
    except OSError:
        empty["reason"] = "price_file_unreadable"
        return empty
    loaded = _load_price_rows(path)
    if loaded is None:
        empty["reason"] = "price_dates_invalid"
        empty["status"] = STATUS_INVALID
        return empty
    usable = [row for row in loaded if row["date"] <= cutoff]
    future_excluded = sum(1 for row in loaded if row["date"] > cutoff)
    if not usable:
        empty["reason"] = "price_unavailable_on_or_before_cutoff"
        empty["provenance"] = _provenance(compact_dir, path)
        empty["future_excluded"] = future_excluded
        return empty
    last = usable[-1]
    return {
        "ticker": ticker,
        "status": STATUS_OK,
        "reason": None,
        "dates": [row["date"].isoformat() for row in usable],
        "closes": {row["date"].isoformat(): row["close"] for row in usable},
        "highs": {row["date"].isoformat(): row["high"] for row in usable},
        "volumes": {row["date"].isoformat(): row["volume"] for row in usable},
        "close": last["close"],
        "close_date": last["date"].isoformat(),
        "provenance": _provenance(compact_dir, path),
        "future_excluded": future_excluded,
        "bars": usable,
    }


def _load_price_rows(path: Path) -> list[dict[str, Any]] | None:
    suffix = path.suffix.lower()
    raw_rows: list[tuple[Any, Any, Any, Any]] = []
    try:
        if suffix == ".csv":
            with path.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                for idx, row in enumerate(reader):
                    if idx >= MAX_PRICE_ROWS:
                        return None
                    raw_rows.append(
                        (
                            row.get("date") or row.get("Date"),
                            row.get(PRICE_FIELD) or row.get("Close"),
                            row.get("high") or row.get("High"),
                            row.get("volume") or row.get("Volume"),
                        )
                    )
        elif suffix == ".parquet":
            import pandas as pd

            frame = pd.read_parquet(path)
            if len(frame) > MAX_PRICE_ROWS:
                return None
            if "date" not in frame.columns and "Date" not in frame.columns:
                frame = frame.reset_index()
            date_col = "date" if "date" in frame.columns else "Date" if "Date" in frame.columns else frame.columns[0]
            close_col = PRICE_FIELD if PRICE_FIELD in frame.columns else "Close" if "Close" in frame.columns else None
            high_col = "high" if "high" in frame.columns else "High" if "High" in frame.columns else None
            volume_col = "volume" if "volume" in frame.columns else "Volume" if "Volume" in frame.columns else None
            if close_col is None:
                return None
            highs = frame[high_col].tolist() if high_col else [None] * len(frame)
            volumes = frame[volume_col].tolist() if volume_col else [None] * len(frame)
            raw_rows = list(zip(frame[date_col].tolist(), frame[close_col].tolist(), highs, volumes, strict=False))
        else:
            return None
    except Exception as exc:
        LOG.warning("Unreadable price cache %s: %s", path.name, exc)
        return None
    parsed: list[dict[str, Any]] = []
    seen: set[str] = set()
    for stamp_raw, close_raw, high_raw, volume_raw in raw_rows:
        stamp = _parse_bar_date(stamp_raw)
        close = _finite_positive(close_raw)
        if stamp is None or close is None:
            return None
        key = stamp.isoformat()
        if key in seen:
            return None
        seen.add(key)
        parsed.append(
            {
                "date": stamp,
                "close": close,
                "high": _finite_positive(high_raw),
                "volume": _finite_non_negative(volume_raw),
            }
        )
    parsed.sort(key=lambda item: item["date"])
    return parsed


def _provenance(compact_dir: Path, path: Path) -> dict[str, Any]:
    relpath = path.relative_to(compact_dir).as_posix()
    return {
        "relpath": relpath,
        "sha256": _sha256_file(path),
        "field": PRICE_FIELD,
        "price_basis": PRICE_BASIS,
        "corporate_action_equivalence_certified": False,
        "abspath_omitted": True,
    }


def _identity_reason(ticker: str, cik_map: Mapping[str, Mapping[str, str]]) -> str | None:
    record = cik_map.get(ticker)
    if record is None:
        return "identity_cik_row_missing"
    how = str(record.get("how") or "")
    cik = str(record.get("cik") or "")
    active = str(record.get("active_now") or "").strip().lower()
    delisted = str(record.get("delisted") or "").strip().lower()
    if how == "ambiguous":
        return "identity_ambiguous"
    if how == "unmatched" or not cik:
        return "identity_unresolved"
    if how not in STRONG_IDENTITY_HOW:
        return "identity_weak_mapping"
    if active not in {MASTER_FLAG_TRUE, MASTER_FLAG_FALSE} or delisted not in {MASTER_FLAG_TRUE, MASTER_FLAG_FALSE}:
        return "identity_master_flags_invalid"
    if active == MASTER_FLAG_TRUE and delisted == MASTER_FLAG_TRUE:
        return "identity_master_contradiction"
    if active == MASTER_FLAG_FALSE:
        return "identity_master_inactive"
    return None


def _measure_member(
    compact_dir: Path,
    ticker: str,
    cutoff: date,
    *,
    membership: Mapping[str, Any],
    flagged: set[str],
    cik_map: Mapping[str, Mapping[str, str]],
    spy: Mapping[str, Any],
    spy_dates: Sequence[str],
) -> dict[str, Any]:
    if ticker in flagged:
        return {"accepted": False, "reason": "flagged_price_jump"}
    identity = _identity_reason(ticker, cik_map)
    if identity:
        return {"accepted": False, "reason": identity}
    series = _load_bars(compact_dir, ticker, cutoff)
    if series.get("status") != STATUS_OK:
        return {
            "accepted": False,
            "reason": series.get("reason") or "price_unavailable",
            "close_date": series.get("close_date"),
        }
    spy_last = spy.get("close_date")
    close_date = series.get("close_date")
    if not close_date or not spy_last:
        return {"accepted": False, "reason": "price_dates_invalid", "close_date": close_date}
    if str(close_date) < str(spy_last):
        return {"accepted": False, "reason": "stale_versus_cached_spy", "close_date": close_date}
    if str(close_date) > cutoff.isoformat():
        return {"accepted": False, "reason": "price_dates_invalid", "close_date": close_date}
    if str(close_date) != str(spy_last):
        return {"accepted": False, "reason": "close_date_mismatch_versus_spy", "close_date": close_date}

    metrics = _compute_metrics(series, spy, spy_dates)
    unknown_metrics = [field for field in METRIC_FIELDS if metrics.get(field) is None]
    row = {
        "ticker": ticker,
        "indexes": list(membership.get("indexes") or []),
        "unknown_start": bool(membership.get("unknown_start")),
        "blank_end": bool(membership.get("blank_end")),
        "overlapping_index_spells": int(membership.get("spell_count") or 0) > 1,
        "close_date": close_date,
        "status": STATUS_OK if not unknown_metrics else STATUS_PARTIAL,
        "unknown_metrics": unknown_metrics,
        "price_basis": PRICE_BASIS,
        "provenance": series.get("provenance"),
        **metrics,
    }
    return {"accepted": True, "row": row}


def _compute_metrics(
    series: Mapping[str, Any],
    spy: Mapping[str, Any],
    spy_dates: Sequence[str],
) -> dict[str, Any]:
    closes: Any = series.get("closes") if isinstance(series.get("closes"), Mapping) else {}
    highs: Any = series.get("highs") if isinstance(series.get("highs"), Mapping) else {}
    volumes: Any = series.get("volumes") if isinstance(series.get("volumes"), Mapping) else {}
    spy_closes: Any = spy.get("closes") if isinstance(spy.get("closes"), Mapping) else {}
    last_date = spy_dates[-1] if spy_dates else None
    close = closes.get(last_date) if last_date else None
    out: dict[str, Any] = {field: None for field in METRIC_FIELDS}
    out["close"] = close if isinstance(close, float) else None
    for horizon in HORIZONS:
        ret, spy_ret, vs_spy = _horizon_returns(closes, spy_closes, spy_dates, horizon)
        out[f"ret_{horizon}"] = ret
        out[f"vs_spy_{horizon}"] = vs_spy
        if spy_ret is None:
            out[f"vs_spy_{horizon}"] = None
    out["dist_52w_high_pct"] = _high_distance(closes, highs, spy_dates)
    out["dist_sma_30w_pct"] = _sma_30w_distance(series, spy_dates)
    out["median_dollar_vol_20"] = _median_dollar_volume(closes, volumes, spy_dates)
    out["realized_vol_20_pct"] = _realized_vol(closes, spy_dates)
    return out


def _simple_return_pct(start: float | None, end: float | None) -> float | None:
    if start is None or end is None or start <= 0:
        return None
    value = (end / start - 1.0) * 100.0
    return value if math.isfinite(value) else None


def _horizon_returns(
    closes: Mapping[str, Any],
    spy_closes: Mapping[str, Any],
    spy_dates: Sequence[str],
    horizon: int,
) -> tuple[float | None, float | None, float | None]:
    required = horizon + 1
    if len(spy_dates) < required:
        return None, None, None
    start = spy_dates[-required]
    end = spy_dates[-1]
    ret = _simple_return_pct(_as_float(closes.get(start)), _as_float(closes.get(end)))
    spy_ret = _simple_return_pct(_as_float(spy_closes.get(start)), _as_float(spy_closes.get(end)))
    vs_spy = ret - spy_ret if ret is not None and spy_ret is not None else None
    return ret, spy_ret, vs_spy


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _high_distance(
    closes: Mapping[str, Any],
    highs: Mapping[str, Any],
    spy_dates: Sequence[str],
) -> float | None:
    if len(spy_dates) < HIGH_SESSIONS:
        return None
    window = list(spy_dates[-HIGH_SESSIONS:])
    peak = None
    for stamp in window:
        high = _as_float(highs.get(stamp))
        if high is None or high <= 0:
            return None
        peak = high if peak is None else max(peak, high)
    close = _as_float(closes.get(window[-1]))
    if peak is None or close is None or peak <= 0:
        return None
    value = (close / peak - 1.0) * 100.0
    return value if math.isfinite(value) else None


def _week_ending_friday(stamp: date) -> date:
    return stamp + timedelta(days=(4 - stamp.weekday()) % 7)


def _sma_30w_distance(series: Mapping[str, Any], spy_dates: Sequence[str]) -> float | None:
    closes: Any = series.get("closes") if isinstance(series.get("closes"), Mapping) else {}
    if not spy_dates:
        return None
    last_spy = parse_iso_as_of(spy_dates[-1])
    if last_spy is None:
        return None
    last_completed_friday = _week_ending_friday(last_spy)
    if last_completed_friday > last_spy:
        last_completed_friday = last_completed_friday - timedelta(days=7)
    spy_week_session: dict[date, str] = {}
    for stamp_text in spy_dates:
        stamp = parse_iso_as_of(stamp_text)
        if stamp is None:
            return None
        week_end = _week_ending_friday(stamp)
        if week_end > last_completed_friday:
            continue
        spy_week_session[week_end] = stamp_text
    expected = [last_completed_friday - timedelta(days=7 * offset) for offset in range(SMA_WEEKS - 1, -1, -1)]
    weekly_closes: list[float] = []
    for week_end in expected:
        session = spy_week_session.get(week_end)
        if session is None:
            return None
        close = _as_float(closes.get(session))
        if close is None or close <= 0:
            return None
        weekly_closes.append(close)
    sma = sum(weekly_closes) / float(SMA_WEEKS)
    last_weekly = weekly_closes[-1]
    if sma <= 0:
        return None
    value = (last_weekly / sma - 1.0) * 100.0
    return value if math.isfinite(value) else None


def _validate_snapshot_rows(rows: Sequence[Any], rejected: Sequence[Any], cutoff: date) -> str | None:
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, Mapping):
            return "snapshot_row_invalid"
        ticker = _normalize_ticker(row.get("ticker"))
        if not ticker or ticker != row.get("ticker"):
            return "snapshot_ticker_invalid"
        if ticker in seen:
            return "snapshot_ticker_duplicate"
        seen.add(ticker)
        close_date = parse_iso_as_of(row.get("close_date"))
        if close_date is None or close_date > cutoff:
            return "snapshot_close_date_invalid"
        for field in METRIC_FIELDS:
            value = row.get(field)
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                return "snapshot_metric_invalid"
        if not isinstance(row.get("unknown_start"), bool):
            return "snapshot_row_invalid"
    rejected_seen: set[str] = set()
    for row in rejected:
        if not isinstance(row, Mapping):
            return "snapshot_rejected_invalid"
        ticker = _normalize_ticker(row.get("ticker"))
        if not ticker or ticker in seen or ticker in rejected_seen:
            return "snapshot_rejected_invalid"
        rejected_seen.add(ticker)
        if not str(row.get("reason") or "").strip():
            return "snapshot_rejected_invalid"
    return None


def _median_dollar_volume(
    closes: Mapping[str, Any],
    volumes: Mapping[str, Any],
    spy_dates: Sequence[str],
) -> float | None:
    if len(spy_dates) < VOLUME_SESSIONS:
        return None
    window = list(spy_dates[-VOLUME_SESSIONS:])
    values: list[float] = []
    for stamp in window:
        close = _as_float(closes.get(stamp))
        volume = _as_float(volumes.get(stamp))
        if close is None or close <= 0 or volume is None or volume < 0:
            return None
        values.append(close * volume)
    values.sort()
    mid = len(values) // 2
    if len(values) % 2:
        median = values[mid]
    else:
        median = (values[mid - 1] + values[mid]) / 2.0
    return median if math.isfinite(median) else None


def _realized_vol(closes: Mapping[str, Any], spy_dates: Sequence[str]) -> float | None:
    required = VOL_SESSIONS + 1
    if len(spy_dates) < required:
        return None
    window = list(spy_dates[-required:])
    prices: list[float] = []
    for stamp in window:
        close = _as_float(closes.get(stamp))
        if close is None or close <= 0:
            return None
        prices.append(close)
    returns = [(prices[idx] / prices[idx - 1] - 1.0) for idx in range(1, len(prices))]
    if len(returns) != VOL_SESSIONS:
        return None
    mean = sum(returns) / float(len(returns))
    variance = sum((item - mean) ** 2 for item in returns) / float(len(returns) - 1)
    if variance < 0 or not math.isfinite(variance):
        return None
    value = math.sqrt(variance) * math.sqrt(252.0) * 100.0
    return value if math.isfinite(value) else None


def _metric_counts(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, int]]:
    measured = {field: 0 for field in METRIC_FIELDS}
    unknown = {field: 0 for field in METRIC_FIELDS}
    for row in rows:
        for field in METRIC_FIELDS:
            if row.get(field) is None:
                unknown[field] += 1
            else:
                measured[field] += 1
    return {"measured": measured, "unknown": unknown}


def spot_check_rows(payload: Mapping[str, Any], tickers: Sequence[str]) -> dict[str, Any]:
    """Return exact accepted or rejected coverage for selected tickers."""
    wanted = [_normalize_ticker(item) for item in tickers]
    rows = {str(row.get("ticker")): row for row in payload.get("rows") or [] if isinstance(row, Mapping)}
    rejected = {str(row.get("ticker")): row for row in payload.get("rejected") or [] if isinstance(row, Mapping)}
    out: dict[str, Any] = {}
    for ticker in wanted:
        if not ticker:
            continue
        if ticker in rows:
            row = rows[ticker]
            out[ticker] = {
                "accepted": True,
                "reason": None,
                "close": row.get("close"),
                "close_date": row.get("close_date"),
                "ret_5": row.get("ret_5"),
                "ret_20": row.get("ret_20"),
                "ret_60": row.get("ret_60"),
                "ret_252": row.get("ret_252"),
                "vs_spy_20": row.get("vs_spy_20"),
                "dist_52w_high_pct": row.get("dist_52w_high_pct"),
                "dist_sma_30w_pct": row.get("dist_sma_30w_pct"),
                "median_dollar_vol_20": row.get("median_dollar_vol_20"),
                "realized_vol_20_pct": row.get("realized_vol_20_pct"),
                "unknown_metrics": list(row.get("unknown_metrics") or []),
                "unknown_start": row.get("unknown_start"),
            }
        elif ticker in rejected:
            item = rejected[ticker]
            out[ticker] = {
                "accepted": False,
                "reason": item.get("reason"),
                "close_date": item.get("close_date"),
            }
        else:
            out[ticker] = {"accepted": False, "reason": "not_in_current_membership"}
    return out
