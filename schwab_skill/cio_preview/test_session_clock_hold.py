"""HOLD probes for pinned calendar, completeness, and fail-closed clocks."""

from __future__ import annotations

import json
import shutil
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from nyse_session_clock import (
    PINNED_CALENDAR_SHA256,
    expected_latest_completed_session,
    load_calendar_or_unverified,
    load_verified_calendar,
)
from research_source_coverage_session import apply_session_clock

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parent
ORIGINAL = json.loads(
    (ROOT / "receipts" / "original_source_coverage.json").read_text(encoding="utf-8")
)


def _et(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp).replace(tzinfo=ET)


def _row(payload: dict, source_id: str) -> dict:
    return next(item for item in payload["sources"] if item["id"] == source_id)


def _copy_calendar_tree(tmp_path: Path) -> Path:
    shutil.copy2(ROOT / "official_nyse_calendar_2026_2027.json", tmp_path)
    shutil.copytree(ROOT / "receipts", tmp_path / "receipts")
    return tmp_path


def test_pinned_calendar_sha_and_receipts() -> None:
    cal = load_verified_calendar()
    assert cal["signature"] == PINNED_CALENDAR_SHA256
    assert PINNED_CALENDAR_SHA256 == (
        "7c274411714d4e448908d3200e4d0ccf429eb27946003166accf4f96bbebe9de"
    )


def test_altered_calendar_fails_closed(tmp_path: Path) -> None:
    tree = _copy_calendar_tree(tmp_path)
    path = tree / "official_nyse_calendar_2026_2027.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["holidays"]["2026"] = raw["holidays"]["2026"][:-1]
    path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    cal = load_calendar_or_unverified(tree)
    assert cal["verified"] is False
    clock = expected_latest_completed_session(_et("2026-12-30T07:50:00"), calendar=cal)
    assert clock["verified"] is False


def test_altered_receipt_fails_closed(tmp_path: Path) -> None:
    tree = _copy_calendar_tree(tmp_path)
    receipt = tree / "receipts" / "nyse_hours_calendars.html"
    receipt.write_bytes(receipt.read_bytes() + b"\n")
    cal = load_calendar_or_unverified(tree)
    assert cal["verified"] is False


def test_matching_altered_calendar_and_receipts_fail_closed(tmp_path: Path) -> None:
    tree = _copy_calendar_tree(tmp_path)
    receipt = tree / "receipts" / "ice_nyse_holiday_calendar_2026_2028.html"
    altered = receipt.read_bytes() + b" "
    receipt.write_bytes(altered)
    path = tree / "official_nyse_calendar_2026_2027.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    import hashlib

    raw["sources"][0]["sha256"] = hashlib.sha256(altered).hexdigest()
    raw["sources"][0]["bytes"] = len(altered)
    path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    cal = load_calendar_or_unverified(tree)
    assert cal["verified"] is False


def test_naive_time_rejected() -> None:
    clock = expected_latest_completed_session(
        datetime(2026, 12, 30, 7, 50, 0)  # noqa: DTZ001
    )
    assert clock["verified"] is False
    assert clock["reason"] == "naive_time_rejected"
    payload = apply_session_clock(
        deepcopy(ORIGINAL["data"]),
        now=datetime(2026, 12, 30, 7, 50, 0),  # noqa: DTZ001
    )
    assert payload["calendar_verified"] is False
    assert _row(payload, "eodhd_compact")["status"] == "stale"


def test_missing_unavailable_unchecked_preserved_before_bar_rejection() -> None:
    payload = deepcopy(ORIGINAL["data"])
    compact = _row(payload, "eodhd_compact")
    compact["status"] = "missing"
    compact["stale"] = False
    compact["checked"] = True
    compact["last_bar"] = None
    compact["reason"] = "compact_dir_missing"
    driver = _row(payload, "driver_allowlist")
    driver["status"] = "unavailable"
    driver["stale"] = False
    driver["last_bar"] = "bad"
    driver["reason"] = "driver_unreadable"
    spy = _row(payload, "price_cache_spy")
    spy["status"] = "unchecked"
    spy["checked"] = False
    spy["stale"] = False
    spy["last_bar"] = None
    out = apply_session_clock(payload, now=_et("2026-12-30T07:50:00"))
    assert _row(out, "eodhd_compact")["status"] == "missing"
    assert _row(out, "eodhd_compact")["reason"] == "compact_dir_missing"
    assert _row(out, "driver_allowlist")["status"] == "unavailable"
    assert _row(out, "price_cache_spy")["status"] == "unchecked"


def test_null_or_invalid_counts_cannot_upgrade_to_ok() -> None:
    payload = deepcopy(ORIGINAL["data"])
    compact = _row(payload, "compact_benchmarks")
    compact["coverage"]["present"] = None
    compact["coverage"]["missing"] = None
    driver = _row(payload, "driver_allowlist")
    driver["coverage"]["missing"] = None
    driver["coverage"]["present"] = 28
    out = apply_session_clock(payload, now=_et("2026-12-30T07:50:00"))
    assert _row(out, "compact_benchmarks")["status"] != "ok"
    assert _row(out, "driver_allowlist")["status"] != "ok"


def test_benchmark_mixed_latest_dates_not_masked_by_aggregate_max() -> None:
    payload = deepcopy(ORIGINAL["data"])
    benches = _row(payload, "compact_benchmarks")
    benches["last_bar"] = "2026-12-29"
    benches["coverage"]["benchmarks"][1]["last"] = "2026-12-24"
    out = apply_session_clock(payload, now=_et("2026-12-30T07:50:00"))
    row = _row(out, "compact_benchmarks")
    assert row["status"] == "stale"
    assert row["coverage_reason"] == "benchmark_underlying_last_before_expected_session"
    assert row["status"] != "ok"


def test_malformed_exact_date_strings_fail_closed() -> None:
    payload = deepcopy(ORIGINAL["data"])
    _row(payload, "eodhd_compact")["last_bar"] = "2026-12-29T00:00:00"
    out = apply_session_clock(payload, now=_et("2026-12-30T07:50:00"))
    assert _row(out, "eodhd_compact")["status"] == "stale"
    assert _row(out, "eodhd_compact")["reason"] == "unknown_bar_rejected"


def test_outside_range_keeps_legacy_counts() -> None:
    out = apply_session_clock(
        deepcopy(ORIGINAL["data"]), now=_et("2028-01-03T10:00:00")
    )
    assert out["calendar_verified"] is False
    assert out["counts"] == ORIGINAL["data"]["counts"]
