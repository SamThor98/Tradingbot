"""Session-clock overlay for isolated source coverage.

Keeps the original receipt builder, then reclassifies only the six daily
market-bar rows against one verified calendar loaded per request. Missing,
unavailable, and unchecked rows keep their original status. Unknown
completeness cannot upgrade to OK. Freshness is not qualification.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import date, datetime
from typing import Any

from core.research_source_coverage import (
    SECTIONS,
    STATUS_OK,
    STATUS_PARTIAL,
    STATUS_STALE,
    _count_sources,
    _payload_status,
    _section_from_sources,
    build_research_source_coverage,
)
from webapp.routes.research_desk import operator_research_source_scope

from nyse_session_clock import (
    expected_latest_completed_session,
    is_session,
    load_calendar_or_unverified,
    parse_exact_date,
)

DAILY_BAR_IDS = (
    "eodhd_compact",
    "eodhd_us_all",
    "backtest_price_cache",
    "driver_allowlist",
    "compact_benchmarks",
    "price_cache_spy",
)
PRESERVE_STATUSES = frozenset({"missing", "unavailable", "unchecked"})
CACHE_TTL_SEC = 45.0
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_LOCK = threading.Lock()
BENCHMARK_TICKERS = ("SPY", "QQQ", "IWM")


def _strict_nonneg_int(value: Any) -> int | None:
    if type(value) is not int or value < 0:
        return None
    return value


def _coverage_map(row: dict[str, Any]) -> dict[str, Any] | None:
    coverage = row.get("coverage")
    if not isinstance(coverage, dict):
        return None
    return coverage


def _preserve_original(row: dict[str, Any]) -> bool:
    if row.get("checked") is not True:
        return True
    return row.get("status") in PRESERVE_STATUSES


def _benchmark_underlying_lasts(
    coverage: dict[str, Any],
) -> tuple[list[date], str | None]:
    rows = coverage.get("benchmarks")
    if not isinstance(rows, list) or len(rows) != 3:
        return [], "benchmark_rows_unmeasured"
    lasts: list[date] = []
    seen: set[str] = set()
    for item in rows:
        if not isinstance(item, dict):
            return [], "benchmark_row_malformed"
        ticker = item.get("ticker")
        if ticker not in BENCHMARK_TICKERS or ticker in seen:
            return [], "benchmark_ticker_unmeasured"
        seen.add(str(ticker))
        if item.get("present") is not True:
            return [], "benchmark_ticker_missing"
        parsed = parse_exact_date(item.get("last"))
        if parsed is None:
            return [], "benchmark_last_malformed"
        lasts.append(parsed)
    if seen != set(BENCHMARK_TICKERS):
        return [], "benchmark_ticker_unmeasured"
    return lasts, None


def _coverage_status_after_fresh(
    row: dict[str, Any],
    expected_day: date,
) -> tuple[str, str | None, str | None]:
    source_id = row.get("id")
    coverage = _coverage_map(row)
    original_reason = row.get("reason")
    if coverage is None:
        return STATUS_PARTIAL, "coverage_unmeasured", None
    if source_id == "eodhd_compact":
        missing_export = _strict_nonneg_int(coverage.get("export_missing"))
        failures = _strict_nonneg_int(coverage.get("failures_count"))
        stale_active = _strict_nonneg_int(coverage.get("stale_active"))
        if missing_export is None or failures is None or stale_active is None:
            return STATUS_PARTIAL, "compact_counts_unmeasured", None
        if missing_export or failures or stale_active:
            return STATUS_PARTIAL, "export_or_refresh_incomplete", None
        return STATUS_OK, "coverage_complete_for_expected_session", None
    if source_id == "eodhd_us_all":
        files = _strict_nonneg_int(coverage.get("files"))
        sample_last = parse_exact_date(coverage.get("sample_last"))
        if files is None or files == 0 or sample_last is None:
            return STATUS_PARTIAL, "us_all_files_unmeasured", None
        if sample_last != expected_day:
            return STATUS_STALE, "us_all_sample_last_mismatch", None
        return STATUS_OK, "sampled_last_bar_matches_expected_session", None
    if source_id == "backtest_price_cache":
        measured = parse_exact_date(coverage.get("measured_spy_last"))
        meta_last = coverage.get("meta_spy_last")
        if measured is None:
            return STATUS_PARTIAL, "price_cache_measured_unmeasured", None
        if measured != expected_day:
            return STATUS_STALE, "price_cache_measured_mismatch", None
        if meta_last not in (None, "") and parse_exact_date(meta_last) is None:
            return STATUS_PARTIAL, "price_cache_meta_malformed", None
        if (
            isinstance(meta_last, str)
            and parse_exact_date(meta_last) is not None
            and meta_last != measured.isoformat()
        ):
            return STATUS_PARTIAL, "price_cache_meta_mismatch", None
        return STATUS_OK, "measured_spy_matches_expected_session", None
    if source_id == "driver_allowlist":
        missing = _strict_nonneg_int(coverage.get("missing"))
        present = _strict_nonneg_int(coverage.get("present"))
        requested = _strict_nonneg_int(coverage.get("requested"))
        if missing is None or present is None or requested is None:
            return STATUS_PARTIAL, "driver_counts_unmeasured", None
        if present + missing != requested:
            return STATUS_PARTIAL, "driver_counts_inconsistent", None
        if missing:
            return (
                STATUS_PARTIAL,
                f"driver_allowlist_present_{present}_of_{requested}",
                None,
            )
        return STATUS_OK, "driver_allowlist_complete", None
    if source_id == "compact_benchmarks":
        missing = coverage.get("missing")
        present = _strict_nonneg_int(coverage.get("present"))
        if not isinstance(missing, list) or present is None:
            return (
                STATUS_PARTIAL,
                "compact_benchmarks_unmeasured",
                "coverage_only_not_qualification",
            )
        lasts, error = _benchmark_underlying_lasts(coverage)
        if error:
            return STATUS_PARTIAL, error, "coverage_only_not_qualification"
        if any(day > expected_day for day in lasts):
            return (
                STATUS_STALE,
                "future_bar_rejected",
                "coverage_only_not_qualification",
            )
        if any(day < expected_day for day in lasts):
            return (
                STATUS_STALE,
                "benchmark_underlying_last_before_expected_session",
                "coverage_only_not_qualification",
            )
        if missing or present != 3:
            return (
                STATUS_PARTIAL,
                "compact_benchmarks_incomplete",
                "coverage_only_not_total_return",
            )
        return (
            STATUS_OK,
            "compact_benchmarks_price_only_3_of_3",
            "coverage_only_not_qualification",
        )
    if source_id == "price_cache_spy":
        present = coverage.get("present")
        last = parse_exact_date(coverage.get("last"))
        if present is not True or last is None:
            return (
                STATUS_PARTIAL,
                "price_cache_spy_unmeasured",
                "coverage_only_not_qualification",
            )
        if last != expected_day:
            return (
                STATUS_STALE,
                "price_cache_spy_last_mismatch",
                "coverage_only_not_qualification",
            )
        return (
            STATUS_OK,
            "price_cache_spy_matches_expected_session",
            "coverage_only_not_qualification",
        )
    return row.get("status") or STATUS_PARTIAL, original_reason, None


def apply_session_clock(
    payload: dict[str, Any],
    *,
    now: datetime | None = None,
    calendar: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cal = calendar or load_calendar_or_unverified()
    clock = expected_latest_completed_session(now, calendar=cal)
    payload = json.loads(json.dumps(payload, default=str))
    payload["expected_latest_completed_session"] = clock[
        "expected_latest_completed_session"
    ]
    payload["calendar_source"] = clock["calendar_source"]
    payload["calendar_version"] = clock["calendar_version"]
    payload["calendar_signature"] = clock["calendar_signature"]
    payload["calendar_verified"] = clock["verified"]
    payload["session_clock_now_et"] = clock["now_et"]
    payload["coverage_not_qualification"] = True
    payload["promotion"] = False
    if not clock["verified"]:
        payload["calendar_clarification"] = (
            "Older than calendar as-of. Session calendar is unverified; "
            "legacy wall-date stale classification is unchanged. "
            "Daily bars, SEC filings, and earnings keep separate source policies."
        )
        for row in payload.get("sources") or []:
            if row.get("id") in DAILY_BAR_IDS:
                row["calendar_verified"] = False
                row["freshness_policy"] = "legacy_wall_date"
                row["coverage_reason"] = row.get("reason")
                row["qualification_reason"] = "not_a_qualification"
        return payload

    expected = clock["expected_latest_completed_session"]
    expected_day = date.fromisoformat(expected)
    payload["calendar_clarification"] = (
        f"Daily market bars use expected completed session {expected}. "
        "Wall-clock as-of is unchanged. Session freshness is coverage only, "
        "not full data, PIT, benchmark, or alpha qualification."
    )
    sources = []
    for row in payload.get("sources") or []:
        row = dict(row)
        row["original_status"] = row.get("status")
        row["original_reason"] = row.get("reason")
        row["expected_latest_completed_session"] = expected
        row["calendar_source"] = clock["calendar_source"]
        row["calendar_version"] = clock["calendar_version"]
        if row.get("id") not in DAILY_BAR_IDS:
            row["freshness_policy"] = "wall_date"
            sources.append(row)
            continue
        row["freshness_policy"] = "expected_completed_session"
        row["qualification_reason"] = (
            "coverage_only_not_qualification"
            if row.get("id") in {"compact_benchmarks", "price_cache_spy"}
            else "not_a_qualification"
        )
        if _preserve_original(row):
            row["coverage_reason"] = row.get("reason") or row.get("status")
            sources.append(row)
            continue
        last_bar = row.get("last_bar")
        if last_bar in (None, ""):
            row["status"] = STATUS_STALE
            row["stale"] = True
            row["reason"] = "unknown_bar_rejected"
            row["coverage_reason"] = "unknown_bar_rejected"
            sources.append(row)
            continue
        bar = parse_exact_date(last_bar)
        if bar is None or is_session(bar, cal) is not True:
            row["status"] = STATUS_STALE
            row["stale"] = True
            row["reason"] = "unknown_bar_rejected"
            row["coverage_reason"] = "unknown_bar_rejected"
            sources.append(row)
            continue
        if bar > expected_day:
            row["status"] = STATUS_STALE
            row["stale"] = True
            row["reason"] = "future_bar_rejected"
            row["coverage_reason"] = "future_bar_rejected"
            sources.append(row)
            continue
        if bar < expected_day:
            row["status"] = STATUS_STALE
            row["stale"] = True
            row["reason"] = "last_bar_before_expected_session"
            row["coverage_reason"] = "last_bar_before_expected_session"
            sources.append(row)
            continue
        status, coverage_reason, qualification_reason = _coverage_status_after_fresh(
            row, expected_day
        )
        row["status"] = status
        row["stale"] = status == STATUS_STALE
        if row.get("original_reason") and status == STATUS_PARTIAL:
            row["reason"] = row["original_reason"]
        else:
            row["reason"] = coverage_reason
        row["coverage_reason"] = coverage_reason
        if qualification_reason:
            row["qualification_reason"] = qualification_reason
        sources.append(row)

    payload["sources"] = sources
    payload["counts"] = _count_sources(sources)
    payload["status"] = _payload_status(payload["counts"])
    payload["sections"] = {
        key: _section_from_sources(
            key, [row for row in sources if row.get("section") == key]
        )
        for key in SECTIONS
    }
    return payload


def build_session_source_coverage(
    *,
    as_of: str,
    now: datetime | None = None,
    calendar: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cal = calendar or load_calendar_or_unverified()
    scope = operator_research_source_scope()
    base = build_research_source_coverage(
        data_scope=scope,
        audience="operator",
        as_of=as_of,
    )
    return apply_session_clock(base, now=now, calendar=cal)


def cached_session_source_coverage(
    *,
    as_of: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    calendar = load_calendar_or_unverified()
    clock = expected_latest_completed_session(now, calendar=calendar)
    scope = operator_research_source_scope()
    cache_key = "::".join(
        [
            as_of,
            json.dumps(scope, sort_keys=True),
            str(clock.get("calendar_signature")),
            str(clock.get("expected_latest_completed_session")),
            str(clock.get("verified")),
        ]
    )
    with _LOCK:
        hit = _CACHE.get(cache_key)
        if hit is not None:
            stored_at, payload = hit
            if time.time() - stored_at <= CACHE_TTL_SEC:
                return payload
        payload = build_session_source_coverage(as_of=as_of, now=now, calendar=calendar)
        encoded = json.loads(json.dumps(payload, default=str))
        _CACHE[cache_key] = (time.time(), encoded)
        if len(_CACHE) > 8:
            oldest = min(_CACHE.items(), key=lambda item: item[1][0])[0]
            if oldest != cache_key:
                _CACHE.pop(oldest, None)
        return encoded
