"""Sibling-local CIO leadership overlay on the pinned cached S&P 1500 screen.

Research-only. Reads the existing reviewed compact closes and the pinned
2026-12-29 screener snapshot. Does not fetch, fill, retune, or promote.
Missing metrics stay unknown. 252-session high uses CLOSE, never high.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import sys
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

PREVIEW_ROOT = Path(__file__).resolve().parent
SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.research_cached_screener import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    BENCHMARK,
    FIXED_AS_OF,
    PRICE_BASIS,
    PRICE_FIELD,
    REVIEWED_CIK_BYTES,
    REVIEWED_CIK_SHA256,
    REVIEWED_FLAGGED_BYTES,
    REVIEWED_FLAGGED_SHA256,
    REVIEWED_MEMBERSHIP_BYTES,
    REVIEWED_MEMBERSHIP_SHA256,
    REVIEWED_METADATA_BYTES,
    REVIEWED_METADATA_SHA256,
    REVIEWED_SNAPSHOT_BYTES,
    REVIEWED_SNAPSHOT_SHA256,
    REVIEWED_SPY_BYTES,
    REVIEWED_SPY_SHA256,
    TRUSTED_COMPACT_ROOT,
    TRUSTED_SNAPSHOT_ROOT,
    _as_float,
    _has_reparse_ancestor,
    _is_regular_file,
    _is_reparse_or_symlink,
    _load_bars,
    _simple_return_pct,
    load_cached_screener_snapshot,
    parse_iso_as_of,
)

SCHEMA_ID = "research_cached_screener_leadership_v1"
SNAPSHOT_SCHEMA_ID = "cio_cached_screener_leadership_20261229_v1"
LEADERSHIP_ROOT = PREVIEW_ROOT / "out" / "screener_leadership"
SNAPSHOT_FILE = "snapshot.json"
METADATA_FILE = "metadata.json"
MAX_SNAPSHOT_BYTES = 4_000_000
MAX_METADATA_BYTES = 64_000
REVIEWED_LEADERSHIP_SNAPSHOT_SHA256 = "c9b7412ba64f6ef74591d79055e81bc5b7c1b46c777e62f055eb3c53733b996c"
REVIEWED_LEADERSHIP_SNAPSHOT_BYTES = 1620019
REVIEWED_LEADERSHIP_METADATA_SHA256 = "70500e81e3673f733bbf29012a2c9f6c1c8332ed5dba06326c64d05702ff2528"
REVIEWED_LEADERSHIP_METADATA_BYTES = 5031
ACCEPTED_ROWS = 1469
REJECTED_ROWS = 28
CURRENT_UNIQUE = 1497
SPY_CALENDAR_SESSIONS = 4020
START_DATE_63 = "2026-09-29"
START_DATE_126 = "2026-06-30"
START_DATE_252 = "2025-12-29"
EXPECTED_MEASURED = {
    "ret_63": 1467,
    "ret_126": 1466,
    "vs_spy_63": 1467,
    "vs_spy_126": 1466,
    "dist_252_close_high_pct": 1461,
}
EXPECTED_UNKNOWN = {
    "ret_63": 2,
    "ret_126": 3,
    "vs_spy_63": 2,
    "vs_spy_126": 3,
    "dist_252_close_high_pct": 8,
}
HORIZONS = (63, 126)
CLOSE_HIGH_SESSIONS = 252
SAMPLE_TICKERS = ("A", "AA", "AAPL", "NVDA", "CVX")
METRIC_FIELDS: tuple[str, ...] = (
    "ret_63",
    "ret_126",
    "vs_spy_63",
    "vs_spy_126",
    "dist_252_close_high_pct",
)
ROW_KEYS: tuple[str, ...] = (
    "ticker",
    "close_date",
    "close",
    "start_date_63",
    "start_close_63",
    "end_close_63",
    "start_date_126",
    "start_close_126",
    "end_close_126",
    "spy_start_close_63",
    "spy_end_close_63",
    "spy_start_close_126",
    "spy_end_close_126",
    "ret_63",
    "ret_126",
    "vs_spy_63",
    "vs_spy_126",
    "dist_252_close_high_pct",
    "close_high_252",
    "close_high_252_date",
    "slots_required_63",
    "slots_present_63",
    "slots_required_126",
    "slots_present_126",
    "slots_required_252",
    "slots_present_252",
    "observed_bar_count",
    "full_calendar_63",
    "full_calendar_126",
    "full_calendar_252",
    "unknown_metrics",
    "status",
    "price_basis",
    "provenance",
)
CAVEATS: tuple[str, ...] = (
    "Separate leadership snapshot. Not a point-in-time historical screen.",
    "Split-adjusted compact close only. Not a dividend-adjusted total return.",
    "Relative return uses exact approved SPY closes on the same endpoints.",
    "No independent benchmark, alpha, or promotion claim.",
    "All adjacent SPY trading slots are required. Missing slots stay unknown.",
    "252-session high is a CLOSE high, not an intraday high.",
    "Missing metrics stay unknown and are never stored as zero.",
    "Promotion stays false. This adapter does not place orders.",
)


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_json_bytes(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _finite(value: Any) -> float | None:
    number = _as_float(value)
    return number if number is not None and math.isfinite(number) else None


def _closed(*, audience: str, as_of: Any, status: str, reason: str, authorized: bool = False) -> dict[str, Any]:
    cutoff = parse_iso_as_of(as_of) if not isinstance(as_of, date) or isinstance(as_of, datetime) else as_of
    return {
        "schema_id": SCHEMA_ID,
        "snapshot_schema_id": SNAPSHOT_SCHEMA_ID,
        "audience": audience if audience in {AUDIENCE_OPERATOR, AUDIENCE_TENANT} else AUDIENCE_TENANT,
        "authorized": authorized,
        "as_of": cutoff.isoformat() if isinstance(cutoff, date) else None,
        "status": status,
        "reason": reason,
        "promotion": False,
        "places_order": False,
        "price_only": True,
        "price_basis": PRICE_BASIS,
        "forward_fill": False,
        "historical_qualification": False,
        "present_certified_membership": False,
        "pit_status": "separate_snapshot_not_pit",
        "rows": [],
        "rejected": [],
        "counts": {},
        "samples": {},
        "calendar": {},
        "caveats": list(CAVEATS),
        "abspath_omitted": True,
    }


def _source_pins() -> dict[str, Any] | None:
    compact = TRUSTED_COMPACT_ROOT
    snapshot_root = TRUSTED_SNAPSHOT_ROOT
    files = {
        "membership": (compact / "membership_sp1500.csv", REVIEWED_MEMBERSHIP_SHA256, REVIEWED_MEMBERSHIP_BYTES),
        "flagged": (compact / "price_jump_flagged.txt", REVIEWED_FLAGGED_SHA256, REVIEWED_FLAGGED_BYTES),
        "cik_map": (compact / "cik_map.csv", REVIEWED_CIK_SHA256, REVIEWED_CIK_BYTES),
        "spy": (compact / "eod_extra" / "SPY.parquet", REVIEWED_SPY_SHA256, REVIEWED_SPY_BYTES),
        "parent_snapshot": (snapshot_root / "snapshot.json", REVIEWED_SNAPSHOT_SHA256, REVIEWED_SNAPSHOT_BYTES),
        "parent_metadata": (snapshot_root / "metadata.json", REVIEWED_METADATA_SHA256, REVIEWED_METADATA_BYTES),
    }
    pins: dict[str, Any] = {}
    for name, (path, expected_sha, expected_bytes) in files.items():
        if not path.is_file() or path.stat().st_size != expected_bytes:
            return None
        actual = _sha256_file(path)
        if actual != expected_sha:
            return None
        pins[name] = {"sha256": actual, "bytes": expected_bytes}
    return pins


def _adjacent_slots(spy_dates: Sequence[str], required: int) -> list[str] | None:
    if required <= 0 or len(spy_dates) < required:
        return None
    slots = list(spy_dates[-required:])
    if slots != list(spy_dates[-required:]):
        return None
    if len(set(slots)) != len(slots):
        return None
    if slots != sorted(slots):
        return None
    return slots


def _slot_closes(closes: Mapping[str, Any], slots: Sequence[str]) -> list[float] | None:
    values: list[float] = []
    for stamp in slots:
        close = _finite(closes.get(stamp))
        if close is None or close <= 0:
            return None
        values.append(close)
    return values


def _present_count(closes: Mapping[str, Any], slots: Sequence[str]) -> int:
    present = 0
    for stamp in slots:
        close = _finite(closes.get(stamp))
        if close is not None and close > 0:
            present += 1
    return present


def measure_leadership_row(
    series: Mapping[str, Any],
    spy: Mapping[str, Any],
    spy_dates: Sequence[str],
) -> dict[str, Any]:
    closes = series.get("closes") if isinstance(series.get("closes"), Mapping) else {}
    spy_closes = spy.get("closes") if isinstance(spy.get("closes"), Mapping) else {}
    last_date = spy_dates[-1] if spy_dates else None
    close = _finite(closes.get(last_date)) if last_date else None
    row: dict[str, Any] = {key: None for key in ROW_KEYS}
    row["ticker"] = series.get("ticker")
    row["close_date"] = last_date
    row["close"] = close
    row["observed_bar_count"] = len(series.get("dates") or [])
    row["price_basis"] = PRICE_BASIS
    row["provenance"] = series.get("provenance")
    unknown: list[str] = []

    for horizon in HORIZONS:
        required = horizon + 1
        slots = _adjacent_slots(spy_dates, required)
        row[f"slots_required_{horizon}"] = required
        row[f"slots_present_{horizon}"] = _present_count(closes, slots) if slots else 0
        stock_closes = _slot_closes(closes, slots) if slots else None
        spy_slot_closes = _slot_closes(spy_closes, slots) if slots else None
        full = stock_closes is not None and spy_slot_closes is not None
        row[f"full_calendar_{horizon}"] = bool(full)
        if slots:
            row[f"start_date_{horizon}"] = slots[0]
        if stock_closes is not None:
            row[f"start_close_{horizon}"] = stock_closes[0]
            row[f"end_close_{horizon}"] = stock_closes[-1]
        ret = None
        spy_ret = None
        if stock_closes is not None:
            ret = _simple_return_pct(stock_closes[0], stock_closes[-1])
        if spy_slot_closes is not None:
            row[f"spy_start_close_{horizon}"] = spy_slot_closes[0]
            row[f"spy_end_close_{horizon}"] = spy_slot_closes[-1]
            spy_ret = _simple_return_pct(spy_slot_closes[0], spy_slot_closes[-1])
        row[f"ret_{horizon}"] = ret
        vs_spy = ret - spy_ret if ret is not None and spy_ret is not None else None
        row[f"vs_spy_{horizon}"] = vs_spy
        if ret is None:
            unknown.append(f"ret_{horizon}")
        if vs_spy is None:
            unknown.append(f"vs_spy_{horizon}")

    high_slots = _adjacent_slots(spy_dates, CLOSE_HIGH_SESSIONS)
    row["slots_required_252"] = CLOSE_HIGH_SESSIONS
    row["slots_present_252"] = _present_count(closes, high_slots) if high_slots else 0
    high_closes = _slot_closes(closes, high_slots) if high_slots else None
    row["full_calendar_252"] = high_closes is not None
    dist = None
    if high_closes is not None and high_slots is not None and close is not None:
        peak = max(high_closes)
        peak_date = None
        for stamp, value in zip(high_slots, high_closes, strict=True):
            if value == peak:
                peak_date = stamp
        if peak > 0:
            dist_value = (close / peak - 1.0) * 100.0
            dist = dist_value if math.isfinite(dist_value) else None
            row["close_high_252"] = peak
            row["close_high_252_date"] = peak_date
    row["dist_252_close_high_pct"] = dist
    if dist is None:
        unknown.append("dist_252_close_high_pct")
    row["unknown_metrics"] = unknown
    row["status"] = "ok" if not unknown else "partial"
    return row


def _coverage(rows: Sequence[Mapping[str, Any]], spy_dates: Sequence[str], rejected_count: int) -> dict[str, Any]:
    accepted = len(rows)
    measured = {field: 0 for field in METRIC_FIELDS}
    unknown = {field: 0 for field in METRIC_FIELDS}
    full = {"63": 0, "126": 0, "252": 0}
    incomplete = {"63": 0, "126": 0, "252": 0}
    for row in rows:
        for field in METRIC_FIELDS:
            if row.get(field) is None:
                unknown[field] += 1
            else:
                measured[field] += 1
        for horizon in ("63", "126", "252"):
            if row.get(f"full_calendar_{horizon}") is True:
                full[horizon] += 1
            else:
                incomplete[horizon] += 1
    return {
        "current_unique_tickers": accepted + rejected_count,
        "accepted_rows": accepted,
        "rejected_rows": rejected_count,
        "spy_calendar_sessions": len(spy_dates),
        "metric_measured": measured,
        "metric_unknown": unknown,
        "metric_denominator": {field: accepted for field in METRIC_FIELDS},
        "full_calendar_rows": full,
        "incomplete_observed_rows": incomplete,
        "partial_metric_rows": sum(1 for row in rows if row.get("status") == "partial"),
        "partial_pit": True,
        "present_certified_membership": False,
        "separate_snapshot_not_pit": True,
    }


def independent_sample(ticker: str, spy: Mapping[str, Any], spy_dates: Sequence[str], cutoff: date) -> dict[str, Any]:
    series = _load_bars(TRUSTED_COMPACT_ROOT, ticker, cutoff)
    measured = measure_leadership_row(series, spy, spy_dates)
    return {
        "ticker": ticker,
        "close_date": measured.get("close_date"),
        "close": measured.get("close"),
        "start_date_63": measured.get("start_date_63"),
        "start_close_63": measured.get("start_close_63"),
        "end_close_63": measured.get("end_close_63"),
        "start_date_126": measured.get("start_date_126"),
        "start_close_126": measured.get("start_close_126"),
        "end_close_126": measured.get("end_close_126"),
        "ret_63": measured.get("ret_63"),
        "ret_126": measured.get("ret_126"),
        "vs_spy_63": measured.get("vs_spy_63"),
        "vs_spy_126": measured.get("vs_spy_126"),
        "dist_252_close_high_pct": measured.get("dist_252_close_high_pct"),
        "close_high_252": measured.get("close_high_252"),
        "close_high_252_date": measured.get("close_high_252_date"),
        "slots_present_63": measured.get("slots_present_63"),
        "slots_present_126": measured.get("slots_present_126"),
        "slots_present_252": measured.get("slots_present_252"),
        "observed_bar_count": measured.get("observed_bar_count"),
        "provenance_sha256": (measured.get("provenance") or {}).get("sha256")
        if isinstance(measured.get("provenance"), Mapping)
        else None,
    }


def build_leadership_snapshot() -> dict[str, Any]:
    pins = _source_pins()
    if pins is None:
        return {"ok": False, "reason": "source_pin_mismatch"}
    cutoff = parse_iso_as_of(FIXED_AS_OF)
    if cutoff is None:
        return {"ok": False, "reason": "cutoff_invalid"}
    parent = load_cached_screener_snapshot(
        {"snapshot_dir": str(TRUSTED_SNAPSHOT_ROOT)},
        audience=AUDIENCE_OPERATOR,
        as_of=FIXED_AS_OF,
    )
    if parent.get("authorized") is not True or not isinstance(parent.get("rows"), list):
        return {"ok": False, "reason": parent.get("reason") or "parent_snapshot_unavailable"}
    if len(parent["rows"]) != 1469 or len(parent.get("rejected") or []) != 28:
        return {"ok": False, "reason": "parent_scope_mismatch"}
    spy = _load_bars(TRUSTED_COMPACT_ROOT, BENCHMARK, cutoff)
    if spy.get("status") != "ok":
        return {"ok": False, "reason": spy.get("reason") or "spy_unavailable"}
    spy_dates = list(spy.get("dates") or [])
    if not spy_dates or spy_dates[-1] != FIXED_AS_OF:
        return {"ok": False, "reason": "spy_cutoff_mismatch"}
    if spy_dates != sorted(spy_dates) or len(set(spy_dates)) != len(spy_dates):
        return {"ok": False, "reason": "spy_calendar_nonconsecutive"}

    rows: list[dict[str, Any]] = []
    for parent_row in parent["rows"]:
        ticker = str(parent_row.get("ticker") or "")
        series = _load_bars(TRUSTED_COMPACT_ROOT, ticker, cutoff)
        measured = measure_leadership_row(series, spy, spy_dates)
        measured["ticker"] = ticker
        if measured.get("close_date") != FIXED_AS_OF:
            measured["close_date"] = parent_row.get("close_date")
        rows.append(measured)
    rows.sort(key=lambda item: str(item["ticker"]))
    rejected = [
        {
            "ticker": row.get("ticker"),
            "reason": row.get("reason"),
            "close_date": row.get("close_date"),
        }
        for row in parent.get("rejected") or []
    ]
    samples = {ticker: independent_sample(ticker, spy, spy_dates, cutoff) for ticker in SAMPLE_TICKERS}
    counts = _coverage(rows, spy_dates, len(rejected))
    calendar = {
        "spy_first_date": spy_dates[0],
        "spy_last_date": spy_dates[-1],
        "spy_calendar_sessions": len(spy_dates),
        "horizon_63_required_slots": 64,
        "horizon_126_required_slots": 127,
        "close_high_252_required_slots": 252,
        "start_date_63": spy_dates[-64] if len(spy_dates) >= 64 else None,
        "start_date_126": spy_dates[-127] if len(spy_dates) >= 127 else None,
        "start_date_252": spy_dates[-252] if len(spy_dates) >= 252 else None,
        "spy_close_end": _finite((spy.get("closes") or {}).get(spy_dates[-1])),
        "spy_close_63": _finite((spy.get("closes") or {}).get(spy_dates[-64])) if len(spy_dates) >= 64 else None,
        "spy_close_126": _finite((spy.get("closes") or {}).get(spy_dates[-127])) if len(spy_dates) >= 127 else None,
        "observed_spy_rows": len(spy.get("dates") or []),
        "future_spy_rows_excluded": int(spy.get("future_excluded") or 0),
    }
    snapshot = {
        "schema_id": SNAPSHOT_SCHEMA_ID,
        "as_of": FIXED_AS_OF,
        "universe_kind": "descriptive_current_membership",
        "historical_qualification": False,
        "present_certified_membership": False,
        "pit_status": "separate_snapshot_not_pit",
        "price_basis": PRICE_BASIS,
        "price_field": PRICE_FIELD,
        "benchmark": BENCHMARK,
        "benchmark_close_date": spy_dates[-1],
        "forward_fill": False,
        "promotion": False,
        "lookahead": False,
        "rows": rows,
        "rejected": rejected,
        "counts": counts,
        "samples": samples,
        "calendar": calendar,
        "source_pins": pins,
        "parent_snapshot_sha256": REVIEWED_SNAPSHOT_SHA256,
        "parent_metadata_sha256": REVIEWED_METADATA_SHA256,
        "caveats": list(CAVEATS),
        "abspath_omitted": True,
    }
    snapshot_bytes = _canonical_json_bytes(snapshot)
    if len(snapshot_bytes) > MAX_SNAPSHOT_BYTES:
        return {"ok": False, "reason": "snapshot_too_large"}
    snapshot_sha = _sha256_bytes(snapshot_bytes)
    metadata = {
        "schema_id": SCHEMA_ID,
        "snapshot_schema_id": SNAPSHOT_SCHEMA_ID,
        "as_of": FIXED_AS_OF,
        "snapshot_file": SNAPSHOT_FILE,
        "snapshot_sha256": snapshot_sha,
        "snapshot_bytes": len(snapshot_bytes),
        "parent_snapshot_sha256": REVIEWED_SNAPSHOT_SHA256,
        "parent_metadata_sha256": REVIEWED_METADATA_SHA256,
        "membership_sha256": REVIEWED_MEMBERSHIP_SHA256,
        "flagged_sha256": REVIEWED_FLAGGED_SHA256,
        "cik_map_sha256": REVIEWED_CIK_SHA256,
        "spy_sha256": REVIEWED_SPY_SHA256,
        "counts": counts,
        "calendar": calendar,
        "samples": samples,
        "abspath_omitted": True,
        "promotion": False,
    }
    metadata_bytes = _canonical_json_bytes(metadata)
    LEADERSHIP_ROOT.mkdir(parents=True, exist_ok=True)
    (LEADERSHIP_ROOT / SNAPSHOT_FILE).write_bytes(snapshot_bytes)
    (LEADERSHIP_ROOT / METADATA_FILE).write_bytes(metadata_bytes)
    return {
        "ok": True,
        "snapshot_sha256": snapshot_sha,
        "snapshot_bytes": len(snapshot_bytes),
        "metadata_sha256": _sha256_bytes(metadata_bytes),
        "metadata_bytes": len(metadata_bytes),
        "counts": counts,
        "calendar": calendar,
        "samples": samples,
    }


def _trusted_leadership_root() -> Path | None:
    root = LEADERSHIP_ROOT
    try:
        if _is_reparse_or_symlink(root) or _has_reparse_ancestor(root):
            return None
        resolved = root.resolve()
    except OSError:
        return None
    expected = (PREVIEW_ROOT / "out" / "screener_leadership").resolve()
    if resolved != expected:
        return None
    if _is_reparse_or_symlink(resolved) or _has_reparse_ancestor(resolved):
        return None
    return resolved


def read_pinned_leadership_bytes(path: Path, expected_sha256: str, expected_bytes: int) -> bytes | None:
    root = _trusted_leadership_root()
    if root is None:
        return None
    if path.name not in {SNAPSHOT_FILE, METADATA_FILE}:
        return None
    try:
        resolved = path.resolve()
    except OSError:
        return None
    if resolved != root / path.name or resolved.parent != root:
        return None
    if not _is_regular_file(path) or _is_reparse_or_symlink(path) or _has_reparse_ancestor(path):
        return None
    try:
        size = path.stat().st_size
    except OSError:
        return None
    if size != expected_bytes:
        return None
    try:
        with path.open("rb") as handle:
            payload = handle.read(expected_bytes + 1)
    except OSError:
        return None
    if len(payload) != expected_bytes:
        return None
    if _sha256_bytes(payload) != expected_sha256:
        return None
    return payload


def _close_enough(left: Any, right: Any) -> bool:
    if left is None and right is None:
        return True
    if left is None or right is None:
        return False
    if isinstance(left, bool) or isinstance(right, bool):
        return False
    try:
        return abs(float(left) - float(right)) <= 1e-9
    except (TypeError, ValueError):
        return False


def _row_math_error(row: Mapping[str, Any]) -> str | None:
    close = _finite(row.get("close"))
    for horizon in HORIZONS:
        start_close = _finite(row.get(f"start_close_{horizon}"))
        end_close = _finite(row.get(f"end_close_{horizon}"))
        spy_start = _finite(row.get(f"spy_start_close_{horizon}"))
        spy_end = _finite(row.get(f"spy_end_close_{horizon}"))
        ret = row.get(f"ret_{horizon}")
        vs_spy = row.get(f"vs_spy_{horizon}")
        expected_ret = _simple_return_pct(start_close, end_close) if start_close and end_close else None
        spy_ret = _simple_return_pct(spy_start, spy_end) if spy_start and spy_end else None
        expected_vs = expected_ret - spy_ret if expected_ret is not None and spy_ret is not None else None
        if ret is None:
            if expected_ret is not None:
                return "leadership_metric_math_mismatch"
        elif not _close_enough(ret, expected_ret):
            return "leadership_metric_math_mismatch"
        if vs_spy is None:
            if expected_vs is not None:
                return "leadership_metric_math_mismatch"
        elif not _close_enough(vs_spy, expected_vs):
            return "leadership_metric_math_mismatch"
        if isinstance(ret, (int, float)) and not isinstance(ret, bool) and ret == 0 and f"ret_{horizon}" in (row.get("unknown_metrics") or []):
            return "leadership_fake_zero"
    peak = _finite(row.get("close_high_252"))
    dist = row.get("dist_252_close_high_pct")
    expected_dist = None
    if close is not None and peak is not None and peak > 0:
        value = (close / peak - 1.0) * 100.0
        expected_dist = value if math.isfinite(value) else None
    if dist is None:
        if expected_dist is not None:
            return "leadership_metric_math_mismatch"
    else:
        if not _close_enough(dist, expected_dist):
            return "leadership_metric_math_mismatch"
        if float(dist) > 0 or float(dist) <= -100:
            return "leadership_metric_range_invalid"
    if isinstance(dist, (int, float)) and not isinstance(dist, bool) and dist == 0 and "dist_252_close_high_pct" in (row.get("unknown_metrics") or []):
        return "leadership_fake_zero"
    unknown = row.get("unknown_metrics") if isinstance(row.get("unknown_metrics"), list) else []
    expected_status = "ok" if not unknown else "partial"
    if row.get("status") != expected_status:
        return "leadership_status_mismatch"
    return None


def _validate_row(row: Mapping[str, Any]) -> str | None:
    if set(row) != set(ROW_KEYS):
        return "leadership_row_schema_mismatch"
    ticker = str(row.get("ticker") or "")
    if not ticker or ticker != row.get("ticker"):
        return "leadership_ticker_invalid"
    if row.get("close_date") != FIXED_AS_OF:
        return "leadership_close_date_invalid"
    if row.get("price_basis") != PRICE_BASIS:
        return "leadership_price_basis_invalid"
    if row.get("status") not in {"ok", "partial"}:
        return "leadership_status_invalid"
    if not isinstance(row.get("unknown_metrics"), list):
        return "leadership_unknown_metrics_invalid"
    for field in METRIC_FIELDS:
        value = row.get(field)
        if value is None:
            if field not in row["unknown_metrics"]:
                return "leadership_unknown_not_listed"
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            return "leadership_metric_invalid"
        if field in row["unknown_metrics"]:
            return "leadership_measured_listed_unknown"
    for key in (
        "close",
        "start_close_63",
        "end_close_63",
        "start_close_126",
        "end_close_126",
        "spy_start_close_63",
        "spy_end_close_63",
        "spy_start_close_126",
        "spy_end_close_126",
        "close_high_252",
    ):
        value = row.get(key)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            return "leadership_raw_value_invalid"
    for key in ("start_date_63", "start_date_126", "close_high_252_date"):
        value = row.get(key)
        if value is None:
            continue
        if parse_iso_as_of(value) is None:
            return "leadership_raw_date_invalid"
    provenance = row.get("provenance")
    if provenance is not None:
        if not isinstance(provenance, Mapping):
            return "leadership_provenance_invalid"
        if provenance.get("abspath_omitted") is not True:
            return "leadership_provenance_invalid"
        if provenance.get("price_basis") != PRICE_BASIS:
            return "leadership_provenance_invalid"
    return _row_math_error(row)


def parsed_leadership_error(
    metadata: Any,
    snapshot: Any,
    metadata_bytes: bytes,
    spy: Mapping[str, Any],
    spy_dates: Sequence[str],
    cutoff: date,
) -> tuple[str, str] | None:
    if not isinstance(metadata, Mapping) or not isinstance(snapshot, Mapping):
        return ("invalid", "leadership_snapshot_unreadable")
    if (
        metadata.get("snapshot_sha256") != REVIEWED_LEADERSHIP_SNAPSHOT_SHA256
        or metadata.get("snapshot_bytes") != REVIEWED_LEADERSHIP_SNAPSHOT_BYTES
        or _sha256_bytes(metadata_bytes) != REVIEWED_LEADERSHIP_METADATA_SHA256
    ):
        return ("rejected", "leadership_snapshot_hash_mismatch")
    if (
        metadata.get("schema_id") != SCHEMA_ID
        or metadata.get("snapshot_schema_id") != SNAPSHOT_SCHEMA_ID
        or snapshot.get("schema_id") != SNAPSHOT_SCHEMA_ID
        or snapshot.get("as_of") != FIXED_AS_OF
        or snapshot.get("parent_snapshot_sha256") != REVIEWED_SNAPSHOT_SHA256
        or snapshot.get("price_basis") != PRICE_BASIS
        or snapshot.get("forward_fill") is not False
        or snapshot.get("promotion") is not False
        or snapshot.get("pit_status") != "separate_snapshot_not_pit"
    ):
        return ("rejected", "leadership_snapshot_identity_mismatch")
    rows = snapshot.get("rows")
    rejected = snapshot.get("rejected")
    if not isinstance(rows, list) or not isinstance(rejected, list):
        return ("invalid", "leadership_snapshot_shape_invalid")
    if len(rows) != ACCEPTED_ROWS or len(rejected) != REJECTED_ROWS:
        return ("rejected", "leadership_scope_mismatch")
    seen: set[str] = set()
    rejected_seen: set[str] = set()
    for row in rejected:
        if not isinstance(row, Mapping):
            return ("rejected", "leadership_rejected_invalid")
        ticker = str(row.get("ticker") or "")
        if not ticker or ticker != row.get("ticker") or ticker in rejected_seen:
            return ("rejected", "leadership_rejected_invalid")
        if not str(row.get("reason") or "").strip():
            return ("rejected", "leadership_rejected_invalid")
        rejected_seen.add(ticker)
    for row in rows:
        if not isinstance(row, Mapping):
            return ("rejected", "leadership_row_invalid")
        error = _validate_row(row)
        if error:
            return ("rejected", error)
        ticker = str(row["ticker"])
        if ticker in seen or ticker in rejected_seen:
            return ("rejected", "leadership_ticker_duplicate")
        seen.add(ticker)
    samples = snapshot.get("samples") if isinstance(snapshot.get("samples"), Mapping) else {}
    for ticker in SAMPLE_TICKERS:
        expected = independent_sample(ticker, spy, spy_dates, cutoff)
        stored = samples.get(ticker)
        row = next((item for item in rows if item.get("ticker") == ticker), None)
        if stored != expected or row is None:
            return ("rejected", "leadership_sample_mismatch")
        for key in (
            "ret_63",
            "ret_126",
            "vs_spy_63",
            "vs_spy_126",
            "dist_252_close_high_pct",
            "start_date_63",
            "start_date_126",
            "close",
        ):
            if row.get(key) != expected.get(key):
                return ("rejected", "leadership_sample_row_mismatch")
    counts = snapshot.get("counts") if isinstance(snapshot.get("counts"), Mapping) else {}
    recounted = _coverage(rows, spy_dates, len(rejected))
    calendar = snapshot.get("calendar") if isinstance(snapshot.get("calendar"), Mapping) else {}
    if (
        counts.get("accepted_rows") != ACCEPTED_ROWS
        or counts.get("rejected_rows") != REJECTED_ROWS
        or counts.get("current_unique_tickers") != CURRENT_UNIQUE
        or counts.get("metric_measured") != EXPECTED_MEASURED
        or counts.get("metric_unknown") != EXPECTED_UNKNOWN
        or counts.get("metric_denominator") != {field: ACCEPTED_ROWS for field in METRIC_FIELDS}
        or recounted.get("metric_measured") != EXPECTED_MEASURED
        or recounted.get("metric_unknown") != EXPECTED_UNKNOWN
        or calendar.get("spy_calendar_sessions") != SPY_CALENDAR_SESSIONS
        or calendar.get("spy_last_date") != FIXED_AS_OF
        or calendar.get("start_date_63") != START_DATE_63
        or calendar.get("start_date_126") != START_DATE_126
        or calendar.get("start_date_252") != START_DATE_252
        or snapshot.get("price_basis") != PRICE_BASIS
        or snapshot.get("benchmark_close_date") != FIXED_AS_OF
    ):
        return ("rejected", "leadership_counts_or_calendar_mismatch")
    return None


def load_leadership_snapshot(
    *,
    audience: str = AUDIENCE_TENANT,
    as_of: str | date | datetime | None = FIXED_AS_OF,
) -> dict[str, Any]:
    role = str(audience or "").strip().lower()
    if role != AUDIENCE_OPERATOR:
        return _closed(
            audience=AUDIENCE_TENANT,
            as_of=as_of,
            status="unavailable",
            reason="tenant_local_reads_forbidden",
        )
    cutoff = parse_iso_as_of(as_of)
    if cutoff is None or cutoff.isoformat() != FIXED_AS_OF:
        return _closed(
            audience=AUDIENCE_OPERATOR,
            as_of=as_of if isinstance(as_of, str) else None,
            status="invalid",
            reason="as_of_must_be_fixed_cutoff",
            authorized=True,
        )
    pins = _source_pins()
    if pins is None:
        return _closed(
            audience=AUDIENCE_OPERATOR,
            as_of=FIXED_AS_OF,
            status="rejected",
            reason="source_pin_mismatch",
            authorized=True,
        )
    root = _trusted_leadership_root()
    if root is None:
        return _closed(
            audience=AUDIENCE_OPERATOR,
            as_of=FIXED_AS_OF,
            status="rejected",
            reason="leadership_root_untrusted",
            authorized=True,
        )
    snapshot_path = root / SNAPSHOT_FILE
    metadata_path = root / METADATA_FILE
    snapshot_bytes = read_pinned_leadership_bytes(
        snapshot_path,
        REVIEWED_LEADERSHIP_SNAPSHOT_SHA256,
        REVIEWED_LEADERSHIP_SNAPSHOT_BYTES,
    )
    metadata_bytes = read_pinned_leadership_bytes(
        metadata_path,
        REVIEWED_LEADERSHIP_METADATA_SHA256,
        REVIEWED_LEADERSHIP_METADATA_BYTES,
    )
    if snapshot_bytes is None or metadata_bytes is None:
        missing = not snapshot_path.is_file() or not metadata_path.is_file()
        return _closed(
            audience=AUDIENCE_OPERATOR,
            as_of=FIXED_AS_OF,
            status="unavailable" if missing else "rejected",
            reason="leadership_snapshot_missing" if missing else "leadership_snapshot_hash_mismatch",
            authorized=True,
        )
    try:
        metadata = json.loads(metadata_bytes.decode("utf-8"))
        snapshot = json.loads(snapshot_bytes.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return _closed(
            audience=AUDIENCE_OPERATOR,
            as_of=FIXED_AS_OF,
            status="invalid",
            reason="leadership_snapshot_unreadable",
            authorized=True,
        )
    spy = _load_bars(TRUSTED_COMPACT_ROOT, BENCHMARK, cutoff)
    spy_dates = list(spy.get("dates") or [])
    parsed_error = parsed_leadership_error(metadata, snapshot, metadata_bytes, spy, spy_dates, cutoff)
    if parsed_error:
        status, reason = parsed_error
        return _closed(
            audience=AUDIENCE_OPERATOR,
            as_of=FIXED_AS_OF,
            status=status,
            reason=reason,
            authorized=True,
        )
    rows = snapshot["rows"]
    rejected = snapshot["rejected"]
    samples = snapshot.get("samples") if isinstance(snapshot.get("samples"), Mapping) else {}
    counts = snapshot.get("counts") if isinstance(snapshot.get("counts"), Mapping) else {}
    status = "partial" if counts.get("partial_metric_rows") else "ok"
    return {
        "schema_id": SCHEMA_ID,
        "snapshot_schema_id": SNAPSHOT_SCHEMA_ID,
        "audience": AUDIENCE_OPERATOR,
        "authorized": True,
        "as_of": FIXED_AS_OF,
        "status": status,
        "reason": None,
        "promotion": False,
        "places_order": False,
        "price_only": True,
        "price_basis": PRICE_BASIS,
        "price_field": PRICE_FIELD,
        "lookahead": False,
        "forward_fill": False,
        "historical_qualification": False,
        "present_certified_membership": False,
        "pit_status": "separate_snapshot_not_pit",
        "universe_kind": "descriptive_current_membership",
        "benchmark": BENCHMARK,
        "benchmark_close_date": snapshot.get("benchmark_close_date"),
        "snapshot_sha256": REVIEWED_LEADERSHIP_SNAPSHOT_SHA256,
        "metadata_sha256": REVIEWED_LEADERSHIP_METADATA_SHA256,
        "parent_snapshot_sha256": REVIEWED_SNAPSHOT_SHA256,
        "parent_metadata_sha256": REVIEWED_METADATA_SHA256,
        "source_pins": pins,
        "counts": dict(counts),
        "calendar": dict(snapshot.get("calendar") or {}),
        "samples": dict(samples),
        "rows": rows,
        "rejected": rejected,
        "caveats": list(snapshot.get("caveats") or CAVEATS),
        "abspath_omitted": True,
        "rescanned": False,
    }
