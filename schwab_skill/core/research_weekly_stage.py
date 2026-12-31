"""Weekly stage context per watchlist name, from the local daily-bar cache only.

Research-only. Compares each name's last completed weekly close with its
30-week average and that average's four-week slope. Above a rising average is
labelled Stage 2-compatible, below a falling average Stage 4-compatible.
Everything else stays indeterminate: telling Stage 1 from Stage 3 needs base,
distribution, and relative-strength evidence this view does not read.

Never fetches, never opens a broker session, and never feeds the scanner,
scoring, or gates. Missing weeks are not filled.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from core.research_watchlist_market_data import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    BENCHMARK,
    PRICE_BASIS,
    STATUS_INVALID,
    STATUS_OK,
    STATUS_PARTIAL,
    STATUS_REJECTED,
    STATUS_UNAVAILABLE,
    _is_regular_file,
    _load_series,
    _normalize_ticker,
    _resolve_scope,
    _safe_join,
    parse_iso_as_of,
)
from core.tab_agent_book import _nyse_holidays

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_weekly_stage_v1"
MA_WEEKS = 30
SLOPE_WEEKS = 4
WEEK_COUNT = MA_WEEKS + SLOPE_WEEKS
MAX_TICKERS = 60
JUMP_LIST_NAME = "price_jump_flagged.txt"
MAX_JUMP_LIST_BYTES = 64_000

CONTEXT_STAGE2 = "stage2_compatible"
CONTEXT_STAGE4 = "stage4_compatible"
CONTEXT_MIXED = "indeterminate"
CONTEXT_UNKNOWN = "unknown"
CONTEXTS = (CONTEXT_STAGE2, CONTEXT_STAGE4, CONTEXT_MIXED, CONTEXT_UNKNOWN)

CAVEATS: tuple[str, ...] = (
    "Stage-compatible context only. Stage 1 and Stage 3 are not told apart.",
    "Split-adjusted closes at completed week ends. The current partial week is excluded.",
    "Missing week ends are not filled. A name with any gap stays unknown.",
    "Not a trade signal, not point-in-time history, and not alpha evidence.",
)


def nyse_full_closures(year: int) -> frozenset[date]:
    """Scheduled full-day NYSE closures for ``year``.

    The shared calendar moves a Saturday New Year's Day to Friday December 31.
    NYSE does not: December 31 stays a trading day (for example 2021 and 2027).
    """
    return _nyse_holidays(year) - {date(year, 12, 31)}


def last_session_of_week(day: date) -> date:
    """Last scheduled NYSE session in the Monday-to-Friday week holding ``day``."""
    monday = day - timedelta(days=day.weekday())
    for offset in range(4, -1, -1):
        session = monday + timedelta(days=offset)
        if session not in nyse_full_closures(session.year):
            return session
    raise ValueError("week_without_sessions")


def completed_week_endpoints(as_of: date, count: int = WEEK_COUNT) -> list[date]:
    """The last ``count`` week-ending sessions on or before ``as_of``, oldest first."""
    endpoints: list[date] = []
    cursor = as_of
    while len(endpoints) < count:
        endpoint = last_session_of_week(cursor)
        if endpoint <= as_of:
            endpoints.append(endpoint)
        cursor -= timedelta(days=7)
    return endpoints[::-1]


def weekly_stage_metrics(closes: Mapping[str, float], endpoints: Sequence[str]) -> dict[str, Any]:
    """Classify one name. Any missing week end leaves every metric empty."""
    values = [closes.get(stamp) for stamp in endpoints]
    present = [value for value in values if value is not None]
    out: dict[str, Any] = {
        "context": CONTEXT_UNKNOWN,
        "reason": None,
        "weekly_close": values[-1] if values else None,
        "ma30": None,
        "ma30_four_weeks_prior": None,
        "ma30_slope_pct": None,
        "close_vs_ma30_pct": None,
        "present_weeks": len(present),
        "required_weeks": WEEK_COUNT,
    }
    if len(values) != WEEK_COUNT or len(present) != WEEK_COUNT:
        first_bar = min(closes) if closes else None
        short = first_bar is not None and bool(endpoints) and first_bar > endpoints[0]
        out["reason"] = "history_too_short" if short else "missing_week_close"
        return out
    average = math.fsum(present[-MA_WEEKS:]) / MA_WEEKS
    prior = math.fsum(present[:MA_WEEKS]) / MA_WEEKS
    slope = (average / prior - 1.0) * 100.0
    distance = (present[-1] / average - 1.0) * 100.0
    if distance > 0 and slope > 0:
        context = CONTEXT_STAGE2
    elif distance < 0 and slope < 0:
        context = CONTEXT_STAGE4
    else:
        context = CONTEXT_MIXED
    out.update(
        {
            "context": context,
            "ma30": average,
            "ma30_four_weeks_prior": prior,
            "ma30_slope_pct": slope,
            "close_vs_ma30_pct": distance,
        }
    )
    return out


def _load_jump_list(compact_dir: Path) -> tuple[frozenset[str] | None, str | None]:
    """Flagged names, or a problem code.

    ``(None, None)`` means the list is absent. A list that is present but cannot
    be read is not treated as absent: flagged prices would otherwise be scored.
    """
    path = _safe_join(compact_dir, JUMP_LIST_NAME)
    if path is None:
        return None, "price_jump_list_unreadable"
    try:
        present = path.exists()
    except OSError as exc:
        LOG.warning("Price jump list unreadable: %s", exc)
        return None, "price_jump_list_unreadable"
    if not present:
        return None, None
    if not _is_regular_file(path):
        return None, "price_jump_list_unreadable"
    try:
        if path.stat().st_size > MAX_JUMP_LIST_BYTES:
            LOG.warning("Price jump list exceeds %s bytes", MAX_JUMP_LIST_BYTES)
            return None, "price_jump_list_unreadable"
        return frozenset(path.read_text(encoding="utf-8").split()), None
    except (OSError, UnicodeDecodeError) as exc:
        LOG.warning("Price jump list unreadable: %s", exc)
        return None, "price_jump_list_unreadable"


def closed_weekly_stage(
    *,
    reason: str,
    status: str = STATUS_UNAVAILABLE,
    audience: str = AUDIENCE_OPERATOR,
    as_of: str | None = None,
    authorized: bool = False,
    cache_through: str | None = None,
) -> dict[str, Any]:
    """An explicit empty result. Counts are None so a gap never reads as zero."""
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience,
        "authorized": authorized,
        "status": status,
        "reason": reason,
        "as_of": as_of,
        "as_of_source": None,
        "cache_through": cache_through,
        "latest_completed_week_close": None,
        "newer_completed_week_missing": None,
        "price_basis": PRICE_BASIS,
        "price_jump_list": None,
        "count": None,
        "measured_count": None,
        "context_counts": None,
        "rows": [],
        "signal": False,
        "places_order": False,
        "caveats": list(CAVEATS),
    }


def build_weekly_stage(
    tickers: Sequence[str] | None,
    as_of: str | None,
    scope: Mapping[str, Any] | None,
    *,
    today: date,
    audience: str = AUDIENCE_TENANT,
    roles: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Weekly stage context for ``tickers``.

    ``as_of`` may be omitted, which uses the latest cached SPY session. A date
    the cache does not reach is unavailable, not silently rolled back.
    """
    if audience != AUDIENCE_OPERATOR:
        return closed_weekly_stage(reason="tenant_local_reads_forbidden", audience=AUDIENCE_TENANT)

    requested_as_of: date | None = None
    if as_of is not None:
        requested_as_of = parse_iso_as_of(as_of)
        if requested_as_of is None:
            return closed_weekly_stage(reason="invalid_as_of", status=STATUS_INVALID, authorized=True)
        if requested_as_of > today:
            return closed_weekly_stage(
                reason="as_of_in_future",
                status=STATUS_INVALID,
                as_of=requested_as_of.isoformat(),
                authorized=True,
            )
    echoed = requested_as_of.isoformat() if requested_as_of else None

    names: list[str] = []
    for item in tickers or ():
        symbol = _normalize_ticker(item)
        if not symbol:
            return closed_weekly_stage(reason="invalid_ticker", status=STATUS_REJECTED, as_of=echoed, authorized=True)
        if symbol not in names:
            names.append(symbol)
    if not names:
        return closed_weekly_stage(reason="watchlist_empty", as_of=echoed, authorized=True)
    if len(names) > MAX_TICKERS:
        return closed_weekly_stage(reason="ticker_cap_exceeded", status=STATUS_REJECTED, as_of=echoed, authorized=True)

    compact_dir, scope_error = _resolve_scope(scope)
    if compact_dir is None:
        return closed_weekly_stage(reason=scope_error or "data_scope_required", as_of=echoed)

    benchmark = _load_series(compact_dir, BENCHMARK, requested_as_of or today)
    cache_through = benchmark.get("close_date")
    if benchmark.get("status") != STATUS_OK or not cache_through:
        LOG.warning("Weekly stage benchmark unavailable: %s", benchmark.get("reason"))
        return closed_weekly_stage(reason="benchmark_unavailable", as_of=echoed, authorized=True)

    cutoff = requested_as_of or date.fromisoformat(cache_through)
    endpoints = [day.isoformat() for day in completed_week_endpoints(cutoff)]
    benchmark_closes: Mapping[str, float] = benchmark.get("closes") or {}
    if any(stamp not in benchmark_closes for stamp in endpoints):
        reason = "cache_behind_as_of" if endpoints[-1] > cache_through else "benchmark_week_gap"
        return closed_weekly_stage(
            reason=reason, as_of=cutoff.isoformat(), authorized=True, cache_through=cache_through
        )

    flagged, jump_problem = _load_jump_list(compact_dir)
    if jump_problem:
        return closed_weekly_stage(
            reason=jump_problem, as_of=cutoff.isoformat(), authorized=True, cache_through=cache_through
        )
    rows: list[dict[str, Any]] = []
    for symbol in names:
        series = _load_series(compact_dir, symbol, cutoff)
        closes: Mapping[str, float] = series.get("closes") or {}
        row = weekly_stage_metrics(closes, endpoints)
        if series.get("status") != STATUS_OK:
            row["reason"] = series.get("reason") or "price_file_missing"
        elif flagged is not None and symbol in flagged:
            row = weekly_stage_metrics({}, endpoints) | {"reason": "price_jump_flagged"}
        rows.append(
            {
                "ticker": symbol,
                "role": (roles or {}).get(symbol),
                **row,
                "last_bar": series.get("close_date"),
                "provenance": series.get("provenance"),
            }
        )

    counts = {context: sum(1 for row in rows if row["context"] == context) for context in CONTEXTS}
    measured = len(rows) - counts[CONTEXT_UNKNOWN]
    if not measured:
        status, status_reason = STATUS_UNAVAILABLE, "no_measured_names"
    elif measured < len(rows):
        status, status_reason = STATUS_PARTIAL, "some_names_unmeasured"
    elif flagged is None:
        status, status_reason = STATUS_PARTIAL, "price_jump_list_missing"
    else:
        status, status_reason = STATUS_OK, None
    # Strictly before today: a week that ends today may not be cached until tonight.
    newest_expected = completed_week_endpoints(today - timedelta(days=1), 1)[0].isoformat()
    return {
        **closed_weekly_stage(reason="", authorized=True),
        "status": status,
        "reason": status_reason,
        "as_of": cutoff.isoformat(),
        "as_of_source": "request" if requested_as_of else "latest_cached_benchmark_session",
        "cache_through": cache_through,
        "latest_completed_week_close": endpoints[-1],
        "newer_completed_week_missing": requested_as_of is None and newest_expected > endpoints[-1],
        "price_jump_list": "applied" if flagged is not None else "missing",
        "count": len(rows),
        "measured_count": measured,
        "context_counts": counts,
        "rows": rows,
    }
