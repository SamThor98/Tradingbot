"""Descriptive pairwise return relationships from local compact split-adjusted closes.

Research-only. Reads dated ``close`` bars for an operator-requested subset of
the fixed liquid-issuer allowlist plus SPY. Never fetches, never opens a
broker session, never reads ``.env`` or secrets, and never defaults to
operator disk. Tenant callers fail closed with no local reads.

Metrics are contemporaneous and descriptive: raw Pearson daily-return
correlation, residual correlation after OLS against same-session SPY
returns, and down-market correlation on SPY<0 sessions. Pairwise samples
use matched valid consecutive sessions only. Missing sessions are not
filled. Constant series fail closed. Missing is not zero. This module
does not rank trades, claim causality, or promote a strategy.
"""

from __future__ import annotations

import csv
import hashlib
import logging
import math
import os
import re
import stat
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

from core import research_compact_price_pins as price_pins

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_relationship_study_v1"
RENDERER_SCHEMA_ID = "research_relationship_study_renderer_v1"
AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_UNAVAILABLE = "unavailable"
STATUS_INVALID = "invalid"
STATUS_REJECTED = "rejected"

CELL_MEASURED = "measured"
CELL_UNMEASURED = "unmeasured"
CELL_INSUFFICIENT = "insufficient_sample"
CELL_CONSTANT = "constant_series"
CELL_UNAVAILABLE = "unavailable"

COMPACT_RELATIVE = Path("data") / "eodhd" / "compact"
ALLOWED_SCOPE_KEYS = frozenset({"compact_dir"})
PRICE_FOLDERS = ("eod", "eod_extra")
PRICE_FIELD = "close"
PRICE_BASIS = "split_adjusted_close"
BENCHMARK = "SPY"
FIXED_AS_OF = "2026-12-29"
LOOKBACK_SESSIONS = 252
MIN_RAW_N = 60
MIN_RESIDUAL_N = 60
MIN_DOWN_N = 20
MAX_TICKERS = 12
MAX_PRICE_ROWS = 20_000
MAX_PRICE_FILE_BYTES = 2_000_000
MAX_FLAGGED_BYTES = 16_384
MAX_CIK_BYTES = 1_000_000
MAX_CIK_ROWS = 20_000
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
VARIANCE_SUMSQ_TOL = 1e-16
REPO_ROOT = Path(__file__).resolve().parents[2]
TRUSTED_COMPACT_ROOT = (REPO_ROOT / COMPACT_RELATIVE).resolve()
FLAGGED_FILE = "price_jump_flagged.txt"
CIK_MAP_FILE = "cik_map.csv"
STRONG_IDENTITY_HOW = frozenset({"symbol+name", "name_exact"})
MASTER_FLAG_TRUE = "true"
MASTER_FLAG_FALSE = "false"
REVIEWED_FLAGGED_SHA256 = "f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9"
REVIEWED_CIK_SHA256 = "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953"
REVIEWED_FLAGGED_BYTES = 277
REVIEWED_CIK_BYTES = 246697
REVIEWED_SOURCE_SHA256: dict[str, str] = {
    "AAPL": "314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93",
    "NVDA": "8b2f2c10db9651d4e7f20621cb6bd7ed7f2bf825d9e472180572d2cd2291d4d7",
    "CVX": "e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7",
    "CAT": "c9ccbb878df2b90307e639df36fff903357505de39c18540d0e07c5a346ceaa8",
    "WMT": "c853356e138cb868644aa8ec2a33c897f314da5ee0ce1a56506afa3e3159c01f",
    "SPY": "f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94",
}
REVIEWED_SOURCE_BYTES: dict[str, int] = {
    "AAPL": 248554,
    "NVDA": 231807,
    "CVX": 174602,
    "CAT": 188439,
    "WMT": 231606,
    "SPY": 184996,
}

# Same 40 liquid issuers as core.driver_study_sources.LIQUID_TICKERS.
LIQUID_ISSUERS: tuple[str, ...] = (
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
ALLOWLIST: tuple[str, ...] = LIQUID_ISSUERS + (BENCHMARK,)
FIVE_NAME_STUDY: tuple[str, ...] = ("AAPL", "NVDA", "CVX", "CAT", "WMT")
STUDY_UNIVERSE: tuple[str, ...] = FIVE_NAME_STUDY + (BENCHMARK,)

TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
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

METRIC_DEFINITIONS: dict[str, str] = {
    "raw_pearson": (
        "Pearson correlation of pairwise matched daily simple returns on "
        "valid consecutive SPY sessions. Contemporaneous, not a forecast."
    ),
    "residual_pearson": (
        "Pearson correlation of OLS residuals after each name is residualized "
        "against the same-session SPY return on the pairwise matched sample. "
        "Aligned contemporaneous regression, not a prediction."
    ),
    "down_market_pearson": (
        "Pearson correlation of pairwise matched daily simple returns on "
        "sessions where the matched SPY return is strictly negative."
    ),
    "daily_return": "close_t / close_prev_spy_session - 1, only when both closes exist.",
}

CAVEATS: tuple[str, ...] = (
    "Descriptive contemporaneous relationships only. Not a forecast, trade rank, or causal claim.",
    "Latest-known liquid-issuer list is disclosure only. Accepted study names are AAPL, NVDA, CVX, CAT, WMT, and SPY.",
    "Issuer identity uses the latest-known CIK map. Weak, ambiguous, flagged, or inactive names are quarantined.",
    "Compact close is split-adjusted price, not certified total return.",
    "Missing sessions are not forward-filled. Missing correlation is not zero.",
    "Constant series and samples below the floor fail closed.",
    "Residual OLS uses same-session SPY returns. It is not a lead-lag or prediction model.",
    "Down-market uses SPY return strictly less than zero. Zero SPY sessions are excluded from that subset.",
    "Promotion stays false. This adapter does not place orders.",
)

UI_STATUSES: tuple[str, ...] = (
    CELL_MEASURED,
    CELL_UNMEASURED,
    CELL_INSUFFICIENT,
    CELL_CONSTANT,
    CELL_UNAVAILABLE,
    STATUS_OK,
    STATUS_PARTIAL,
    STATUS_UNAVAILABLE,
    STATUS_INVALID,
    STATUS_REJECTED,
)


def research_relationship_study_contract() -> dict[str, Any]:
    """Host-facing contract. No I/O."""
    return {
        "schema_id": SCHEMA_ID,
        "renderer_schema_id": RENDERER_SCHEMA_ID,
        "audience_default": AUDIENCE_TENANT,
        "tenant_reads_disk": False,
        "fixed_as_of": FIXED_AS_OF,
        "as_of_pinned": True,
        "allowlist": list(ALLOWLIST),
        "accepted_universe": list(STUDY_UNIVERSE),
        "liquid_issuers": list(LIQUID_ISSUERS),
        "five_name_study": list(FIVE_NAME_STUDY),
        "identity_required": True,
        "flag_file_required": True,
        "variance_sumsq_tol": VARIANCE_SUMSQ_TOL,
        "benchmark": BENCHMARK,
        "price_field": PRICE_FIELD,
        "price_basis": PRICE_BASIS,
        "lookback_sessions": LOOKBACK_SESSIONS,
        "min_raw_n": MIN_RAW_N,
        "min_residual_n": MIN_RESIDUAL_N,
        "min_down_n": MIN_DOWN_N,
        "max_tickers": MAX_TICKERS,
        "forward_fill": False,
        "fabricated_zero": False,
        "promotion": False,
        "places_order": False,
        "trade_rank": False,
        "causal_claim": False,
        "alias_guessing": False,
        "trusted_compact_root": TRUSTED_COMPACT_ROOT.as_posix(),
        "reject_reparse": True,
        "metric_definitions": dict(METRIC_DEFINITIONS),
        "ui_statuses": list(UI_STATUSES),
        "caveats": list(CAVEATS),
        "exports": {
            "assemble_relationship_study": {
                "args": ["tickers", "as_of", "scope", "audience"],
                "audience_default": AUDIENCE_TENANT,
            },
            "relationship_study_renderer_view": {
                "args": ["payload"],
                "io": False,
            },
        },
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


def assemble_relationship_study(
    tickers: Sequence[str] | None,
    as_of: str | date | datetime | None,
    scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
) -> dict[str, Any]:
    """Return a descriptive pairwise relationship matrix from injected compact bars."""
    role = _audience(audience)
    envelope = _envelope(audience=role, as_of=as_of)
    if role not in ALLOWED_AUDIENCES:
        return _closed(envelope, status=STATUS_INVALID, reason="invalid_audience")
    if role != AUDIENCE_OPERATOR:
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="tenant_local_reads_forbidden")
    cutoff = parse_iso_as_of(as_of)
    if cutoff is None:
        return _closed(
            {**envelope, "as_of": as_of if isinstance(as_of, str) else None},
            status=STATUS_INVALID,
            reason="invalid_as_of",
            authorized=True,
        )
    if cutoff.isoformat() != FIXED_AS_OF:
        return _closed(
            {**envelope, "as_of": cutoff.isoformat()},
            status=STATUS_INVALID,
            reason="as_of_must_be_fixed_cutoff",
            authorized=True,
        )
    envelope = _envelope(audience=role, as_of=cutoff.isoformat())
    requested, request_error = _normalize_request(tickers)
    if request_error:
        return _closed(envelope, status=STATUS_REJECTED, reason=request_error, authorized=True)
    compact_dir, scope_error = _resolve_scope(scope)
    if compact_dir is None:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=scope_error or "data_scope_required",
            authorized=False,
        )

    masters, master_error = _load_masters(compact_dir)
    if masters is None:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE
            if master_error in {"flagged_file_missing", "cik_map_missing"}
            else STATUS_REJECTED,
            reason=master_error or "masters_unavailable",
            authorized=True,
        )

    spy = _load_series(compact_dir, BENCHMARK, cutoff)
    if spy.get("status") != STATUS_OK:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=spy.get("reason") or "spy_unavailable",
            authorized=True,
        )
    pin_check = _trusted_source_pin_check(compact_dir, BENCHMARK, spy)
    if pin_check is not None and not pin_check.ok:
        return _closed_pin(envelope, pin_check)
    spy_dates = list(spy["dates"])
    if len(spy_dates) < 2:
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="spy_sessions_insufficient", authorized=True)
    window_dates = spy_dates[-(LOOKBACK_SESSIONS + 1) :]
    spy_returns = _consecutive_returns(spy["closes"], window_dates)
    spy_last = spy.get("close_date")
    benchmark_stale = bool(spy_last and str(spy_last) < cutoff.isoformat())
    if BENCHMARK in masters["flagged"]:
        return _closed(envelope, status=STATUS_REJECTED, reason="spy_flagged", authorized=True)

    series_rows: list[dict[str, Any]] = []
    loaded: dict[str, dict[str, Any]] = {}
    for ticker in requested:
        gate = _series_gate(ticker, masters)
        if gate:
            series = {
                "ticker": ticker,
                "status": STATUS_REJECTED,
                "reason": gate,
                "dates": [],
                "closes": {},
                "close": None,
                "close_date": None,
                "provenance": None,
                "future_excluded": 0,
            }
        else:
            series = spy if ticker == BENCHMARK else _load_series(compact_dir, ticker, cutoff)
            pin_check = _trusted_source_pin_check(compact_dir, ticker, series)
            if pin_check is not None and not pin_check.ok:
                return _closed_pin(envelope, pin_check)
            series = _mark_stale(series, cutoff=cutoff, spy_last=str(spy_last) if spy_last else None)
        loaded[ticker] = series
        series_rows.append(_series_summary(series, window_dates, spy_returns))

    pairs: list[dict[str, Any]] = []
    n = len(requested)
    raw_m = [[None for _ in range(n)] for _ in range(n)]
    residual_m = [[None for _ in range(n)] for _ in range(n)]
    down_m = [[None for _ in range(n)] for _ in range(n)]
    raw_n = [[0 for _ in range(n)] for _ in range(n)]
    residual_n = [[0 for _ in range(n)] for _ in range(n)]
    down_n = [[0 for _ in range(n)] for _ in range(n)]
    raw_status = [[CELL_UNAVAILABLE for _ in range(n)] for _ in range(n)]
    residual_status = [[CELL_UNAVAILABLE for _ in range(n)] for _ in range(n)]
    down_status = [[CELL_UNAVAILABLE for _ in range(n)] for _ in range(n)]

    measured_pairs = 0
    unmeasured_pairs = 0
    for i, left in enumerate(requested):
        for j, right in enumerate(requested):
            cell = _pair_metrics(
                left,
                right,
                loaded[left],
                loaded[right],
                window_dates=window_dates,
                spy_returns=spy_returns,
            )
            raw_m[i][j] = cell["raw"]["value"]
            residual_m[i][j] = cell["residual"]["value"]
            down_m[i][j] = cell["down_market"]["value"]
            raw_n[i][j] = cell["raw"]["n"]
            residual_n[i][j] = cell["residual"]["n"]
            down_n[i][j] = cell["down_market"]["n"]
            raw_status[i][j] = cell["raw"]["status"]
            residual_status[i][j] = cell["residual"]["status"]
            down_status[i][j] = cell["down_market"]["status"]
            if i < j:
                pairs.append(cell)
                if cell["raw"]["status"] == CELL_MEASURED:
                    measured_pairs += 1
                else:
                    unmeasured_pairs += 1

    missing_series = [row["ticker"] for row in series_rows if row["status"] != STATUS_OK]
    stale_series = [row["ticker"] for row in series_rows if row.get("stale") is True]
    pair_count = n * (n - 1) // 2
    residual_measured = sum(1 for pair in pairs if pair["residual"]["status"] == CELL_MEASURED)
    down_measured = sum(1 for pair in pairs if pair["down_market"]["status"] == CELL_MEASURED)
    complete = (
        not missing_series
        and not stale_series
        and not benchmark_stale
        and unmeasured_pairs == 0
        and measured_pairs == pair_count
        and residual_measured == pair_count
        and down_measured == pair_count
        and n >= 2
    )
    if n < 2:
        status = STATUS_UNAVAILABLE
        reason = "pair_required"
    elif missing_series and measured_pairs == 0:
        status = STATUS_UNAVAILABLE
        reason = "no_measured_pairs"
    elif complete:
        status = STATUS_OK
        reason = None
    else:
        status = STATUS_PARTIAL
        reason = "partial_coverage_or_unmeasured_pairs"

    payload = {
        **envelope,
        "status": status,
        "reason": reason,
        "authorized": True,
        "tickers": requested,
        "count": n,
        "universe": {
            "kind": "constrained_five_name_study",
            "historical_qualification": False,
            "present_certified_membership": False,
            "selection": "operator_requested_subset_of_constrained_five_name_universe",
            "allowlist": list(ALLOWLIST),
            "accepted_universe": list(STUDY_UNIVERSE),
            "liquid_issuers": list(LIQUID_ISSUERS),
            "requested": requested,
            "benchmark": BENCHMARK,
            "five_name_study": list(FIVE_NAME_STUDY),
            "identity_basis": "latest_known_cik_map",
            "flag_file": FLAGGED_FILE,
            "not_a_trade_rank": True,
        },
        "masters": {
            "flagged_sha256": masters.get("flagged_sha256"),
            "cik_map_sha256": masters.get("cik_map_sha256"),
            "flagged_bytes": masters.get("flagged_bytes"),
            "cik_map_bytes": masters.get("cik_map_bytes"),
        },
        "window": {
            "lookback_sessions_requested": LOOKBACK_SESSIONS,
            "spy_sessions_available": len(spy_dates),
            "spy_sessions_in_window": len(window_dates),
            "spy_return_slots": max(len(window_dates) - 1, 0),
            "window_start": window_dates[0] if window_dates else None,
            "window_end": window_dates[-1] if window_dates else None,
            "return_start": window_dates[1] if len(window_dates) > 1 else None,
        },
        "coverage": {
            "spy_sessions_available": len(spy_dates),
            "spy_sessions_in_window": len(window_dates),
            "spy_return_slots": max(len(window_dates) - 1, 0),
            "spy_returns_measured": len(spy_returns),
            "requested": n,
            "series_ok": n - len(missing_series),
            "series_missing": len(missing_series),
            "missing_tickers": missing_series,
            "stale_tickers": stale_series,
            "pair_count": pair_count,
            "pairs_raw_measured": measured_pairs,
            "pairs_raw_unmeasured": unmeasured_pairs,
            "pairs_residual_measured": residual_measured,
            "pairs_down_market_measured": down_measured,
            "min_raw_n": MIN_RAW_N,
            "min_residual_n": MIN_RESIDUAL_N,
            "min_down_n": MIN_DOWN_N,
            "forward_fill": False,
        },
        "benchmark": {
            "ticker": BENCHMARK,
            "status": spy.get("status"),
            "reason": spy.get("reason"),
            "close_date": spy_last,
            "stale": benchmark_stale,
            "price_field": PRICE_FIELD,
            "price_basis": PRICE_BASIS,
            "future_excluded": spy.get("future_excluded"),
            "provenance": spy.get("provenance"),
        },
        "series": series_rows,
        "matrix": {
            "tickers": requested,
            "raw": raw_m,
            "residual": residual_m,
            "down_market": down_m,
            "raw_n": raw_n,
            "residual_n": residual_n,
            "down_market_n": down_n,
            "raw_status": raw_status,
            "residual_status": residual_status,
            "down_market_status": down_status,
            "diagonal_is_self": True,
            "missing_is_null": True,
        },
        "pairs": pairs,
        "metric_definitions": dict(METRIC_DEFINITIONS),
        "price_field": PRICE_FIELD,
        "price_basis": PRICE_BASIS,
        "forward_fill": False,
        "fabricated_zero": False,
        "promotion": False,
        "places_order": False,
        "trade_rank": False,
        "causal_claim": False,
        "caveats": list(CAVEATS),
        "abspath_omitted": True,
    }
    payload.update(_pin_ok_fields(compact_dir))
    payload["renderer"] = relationship_study_renderer_view(payload)
    return payload


def relationship_study_renderer_view(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    """Pure renderer contract. No I/O. Missing stays unmeasured, never zero."""
    closed = {
        "schema_id": RENDERER_SCHEMA_ID,
        "status": STATUS_UNAVAILABLE,
        "reason": "payload_required",
        "ui_status": STATUS_UNAVAILABLE,
        "as_of": None,
        "tickers": [],
        "cells": [],
        "pairs": [],
        "coverage": {},
        "provenance": {},
        "honest_missing": True,
        "fabricated_zero": False,
        "promotion": False,
        "trade_rank": False,
        "causal_claim": False,
        "caveats": list(CAVEATS),
    }
    if not isinstance(payload, Mapping):
        return closed
    if payload.get("promotion") is True or payload.get("trade_rank") is True or payload.get("causal_claim") is True:
        return {**closed, "status": STATUS_REJECTED, "reason": "dishonest_claim_flags", "ui_status": STATUS_REJECTED}
    status = str(payload.get("status") or STATUS_UNAVAILABLE)
    matrix = payload.get("matrix") if isinstance(payload.get("matrix"), Mapping) else {}
    tickers = list(matrix.get("tickers") or payload.get("tickers") or [])
    cells: list[dict[str, Any]] = []
    raw = matrix.get("raw") if isinstance(matrix.get("raw"), list) else []
    residual = matrix.get("residual") if isinstance(matrix.get("residual"), list) else []
    down = matrix.get("down_market") if isinstance(matrix.get("down_market"), list) else []
    raw_status = matrix.get("raw_status") if isinstance(matrix.get("raw_status"), list) else []
    residual_status = matrix.get("residual_status") if isinstance(matrix.get("residual_status"), list) else []
    down_status = matrix.get("down_market_status") if isinstance(matrix.get("down_market_status"), list) else []
    raw_n = matrix.get("raw_n") if isinstance(matrix.get("raw_n"), list) else []
    residual_n = matrix.get("residual_n") if isinstance(matrix.get("residual_n"), list) else []
    down_n = matrix.get("down_market_n") if isinstance(matrix.get("down_market_n"), list) else []
    for i, left in enumerate(tickers):
        for j, right in enumerate(tickers):
            cells.append(
                {
                    "left": left,
                    "right": right,
                    "raw": _ui_cell(_matrix_at(raw, i, j), _matrix_at(raw_status, i, j), _matrix_at(raw_n, i, j)),
                    "residual": _ui_cell(
                        _matrix_at(residual, i, j),
                        _matrix_at(residual_status, i, j),
                        _matrix_at(residual_n, i, j),
                    ),
                    "down_market": _ui_cell(
                        _matrix_at(down, i, j),
                        _matrix_at(down_status, i, j),
                        _matrix_at(down_n, i, j),
                    ),
                }
            )
    pair_views = []
    for pair in payload.get("pairs") or []:
        if not isinstance(pair, Mapping):
            continue
        pair_views.append(
            {
                "left": pair.get("left"),
                "right": pair.get("right"),
                "raw": _ui_metric(pair.get("raw")),
                "residual": _ui_metric(pair.get("residual")),
                "down_market": _ui_metric(pair.get("down_market")),
                "coverage": pair.get("coverage") if isinstance(pair.get("coverage"), Mapping) else {},
            }
        )
    series_prov = []
    for row in payload.get("series") or []:
        if isinstance(row, Mapping):
            series_prov.append(
                {
                    "ticker": row.get("ticker"),
                    "status": row.get("status"),
                    "reason": row.get("reason"),
                    "close_date": row.get("close_date"),
                    "provenance": row.get("provenance"),
                }
            )
    benchmark = payload.get("benchmark") if isinstance(payload.get("benchmark"), Mapping) else {}
    ui_status = (
        status
        if status in {STATUS_OK, STATUS_PARTIAL, STATUS_UNAVAILABLE, STATUS_INVALID, STATUS_REJECTED}
        else STATUS_UNAVAILABLE
    )
    return {
        "schema_id": RENDERER_SCHEMA_ID,
        "status": status,
        "reason": payload.get("reason"),
        "ui_status": ui_status,
        "as_of": payload.get("as_of"),
        "audience": payload.get("audience"),
        "authorized": payload.get("authorized") is True,
        "tickers": tickers,
        "window": payload.get("window") if isinstance(payload.get("window"), Mapping) else {},
        "coverage": payload.get("coverage") if isinstance(payload.get("coverage"), Mapping) else {},
        "universe": payload.get("universe") if isinstance(payload.get("universe"), Mapping) else {},
        "cells": cells,
        "pairs": pair_views,
        "metric_definitions": dict(METRIC_DEFINITIONS),
        "price_basis": PRICE_BASIS,
        "price_field": PRICE_FIELD,
        "provenance": {
            "benchmark": benchmark.get("provenance"),
            "series": series_prov,
            "source": "eodhd_compact_local",
            "abspath_omitted": True,
        },
        "honest_missing": True,
        "fabricated_zero": False,
        "forward_fill": False,
        "promotion": False,
        "places_order": False,
        "trade_rank": False,
        "causal_claim": False,
        "caveats": list(payload.get("caveats") or CAVEATS),
        "display_rules": {
            "null_is_unmeasured": True,
            "zero_is_measured_zero": True,
            "negative_kept_signed": True,
            "do_not_rank": True,
            "do_not_imply_cause": True,
        },
    }


def _ui_metric(metric: Any) -> dict[str, Any]:
    if not isinstance(metric, Mapping):
        return {"value": None, "status": CELL_UNMEASURED, "n": 0, "display": "unmeasured"}
    return _ui_cell(metric.get("value"), metric.get("status"), metric.get("n"))


def _ui_cell(value: Any, status: Any, n: Any) -> dict[str, Any]:
    cell_status = str(status or CELL_UNMEASURED)
    count = int(n) if isinstance(n, int) else 0
    if cell_status == CELL_MEASURED and isinstance(value, (int, float)) and math.isfinite(float(value)):
        number = float(value)
        return {
            "value": number,
            "status": CELL_MEASURED,
            "n": count,
            "display": f"{number:.6f}",
        }
    label = cell_status if cell_status in UI_STATUSES else CELL_UNMEASURED
    return {"value": None, "status": label, "n": count, "display": label}


def _matrix_at(matrix: Any, i: int, j: int) -> Any:
    if not isinstance(matrix, list) or i >= len(matrix):
        return None
    row = matrix[i]
    if not isinstance(row, list) or j >= len(row):
        return None
    return row[j]


def _pair_metrics(
    left: str,
    right: str,
    left_series: Mapping[str, Any],
    right_series: Mapping[str, Any],
    *,
    window_dates: Sequence[str],
    spy_returns: Mapping[str, float],
) -> dict[str, Any]:
    coverage = {
        "spy_sessions_in_window": len(window_dates),
        "spy_return_slots": max(len(window_dates) - 1, 0),
        "left_consecutive_returns": 0,
        "right_consecutive_returns": 0,
        "pairwise_matched_returns": 0,
        "pairwise_matched_with_spy": 0,
        "down_market_matched": 0,
        "left_missing_vs_spy_slots": 0,
        "right_missing_vs_spy_slots": 0,
        "min_raw_n": MIN_RAW_N,
        "min_residual_n": MIN_RESIDUAL_N,
        "min_down_n": MIN_DOWN_N,
    }
    empty_metric = {"value": None, "n": 0, "status": CELL_UNAVAILABLE, "reason": "series_unavailable"}
    base = {
        "left": left,
        "right": right,
        "raw": dict(empty_metric),
        "residual": dict(empty_metric),
        "down_market": dict(empty_metric),
        "coverage": coverage,
        "ols": None,
    }
    if left_series.get("status") != STATUS_OK or right_series.get("status") != STATUS_OK:
        reason = "series_unavailable"
        if left_series.get("status") != STATUS_OK:
            reason = str(left_series.get("reason") or reason)
        elif right_series.get("status") != STATUS_OK:
            reason = str(right_series.get("reason") or reason)
        for key in ("raw", "residual", "down_market"):
            base[key] = {"value": None, "n": 0, "status": CELL_UNAVAILABLE, "reason": reason}
        return base

    left_rets = _consecutive_returns(left_series["closes"], window_dates)
    right_rets = _consecutive_returns(right_series["closes"], window_dates)
    slots = [window_dates[idx] for idx in range(1, len(window_dates))]
    coverage["left_consecutive_returns"] = len(left_rets)
    coverage["right_consecutive_returns"] = len(right_rets)
    coverage["left_missing_vs_spy_slots"] = sum(1 for stamp in slots if stamp not in left_rets)
    coverage["right_missing_vs_spy_slots"] = sum(1 for stamp in slots if stamp not in right_rets)
    matched_dates = [stamp for stamp in slots if stamp in left_rets and stamp in right_rets]
    spy_matched = [stamp for stamp in matched_dates if stamp in spy_returns]
    down_dates = [stamp for stamp in spy_matched if spy_returns[stamp] < 0]
    coverage["pairwise_matched_returns"] = len(matched_dates)
    coverage["pairwise_matched_with_spy"] = len(spy_matched)
    coverage["down_market_matched"] = len(down_dates)

    left_raw = [left_rets[stamp] for stamp in matched_dates]
    right_raw = [right_rets[stamp] for stamp in matched_dates]
    raw = _correlation_metric(left_raw, right_raw, floor=MIN_RAW_N, sample="pairwise_matched_returns")

    left_spy = [left_rets[stamp] for stamp in spy_matched]
    right_spy = [right_rets[stamp] for stamp in spy_matched]
    spy_sample = [spy_returns[stamp] for stamp in spy_matched]
    left_fit = _ols_residual(left_spy, spy_sample)
    right_fit = _ols_residual(right_spy, spy_sample)
    ols = {
        "aligned": "contemporaneous_spy_return",
        "prediction": False,
        "n": len(spy_matched),
        "left": _ols_public(left_fit),
        "right": _ols_public(right_fit),
    }
    if left_fit["status"] != CELL_MEASURED or right_fit["status"] != CELL_MEASURED:
        residual_reason = left_fit.get("reason") or right_fit.get("reason") or "ols_unavailable"
        residual_status = CELL_CONSTANT if "constant" in str(residual_reason) else CELL_UNAVAILABLE
        if len(spy_matched) < MIN_RESIDUAL_N:
            residual_status = CELL_INSUFFICIENT
            residual_reason = "insufficient_sample"
        residual = {"value": None, "n": len(spy_matched), "status": residual_status, "reason": residual_reason}
    else:
        residual = _correlation_metric(
            left_fit["residuals"],
            right_fit["residuals"],
            floor=MIN_RESIDUAL_N,
            sample="pairwise_matched_with_spy",
        )

    left_down = [left_rets[stamp] for stamp in down_dates]
    right_down = [right_rets[stamp] for stamp in down_dates]
    down = _correlation_metric(left_down, right_down, floor=MIN_DOWN_N, sample="down_market_matched")
    return {
        "left": left,
        "right": right,
        "raw": raw,
        "residual": residual,
        "down_market": down,
        "coverage": coverage,
        "ols": ols,
    }


def _correlation_metric(xs: Sequence[float], ys: Sequence[float], *, floor: int, sample: str) -> dict[str, Any]:
    n = min(len(xs), len(ys))
    if n < floor:
        return {"value": None, "n": n, "status": CELL_INSUFFICIENT, "reason": "insufficient_sample", "sample": sample}
    value, reason = _pearson(xs[:n], ys[:n])
    if value is None:
        status = CELL_CONSTANT if reason == "constant_series" else CELL_UNMEASURED
        return {"value": None, "n": n, "status": status, "reason": reason, "sample": sample}
    return {"value": value, "n": n, "status": CELL_MEASURED, "reason": None, "sample": sample}


def _pearson(xs: Sequence[float], ys: Sequence[float]) -> tuple[float | None, str | None]:
    n = len(xs)
    if n != len(ys) or n < 2:
        return None, "insufficient_sample"
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = 0.0
    dx = 0.0
    dy = 0.0
    for x_val, y_val in zip(xs, ys, strict=True):
        if not math.isfinite(x_val) or not math.isfinite(y_val):
            return None, "non_finite_return"
        xd = x_val - mean_x
        yd = y_val - mean_y
        num += xd * yd
        dx += xd * xd
        dy += yd * yd
    if dx <= VARIANCE_SUMSQ_TOL or dy <= VARIANCE_SUMSQ_TOL:
        return None, "constant_series"
    den = math.sqrt(dx * dy)
    if den <= 0.0 or not math.isfinite(den):
        return None, "constant_series"
    value = num / den
    if not math.isfinite(value):
        return None, "non_finite_correlation"
    if value > 1.0:
        value = 1.0
    elif value < -1.0:
        value = -1.0
    return value, None


def _ols_residual(ys: Sequence[float], xs: Sequence[float]) -> dict[str, Any]:
    n = len(ys)
    if n != len(xs) or n < 2:
        return {
            "status": CELL_INSUFFICIENT,
            "reason": "insufficient_sample",
            "residuals": [],
            "alpha": None,
            "beta": None,
        }
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    var_x = 0.0
    cov = 0.0
    for x_val, y_val in zip(xs, ys, strict=True):
        if not math.isfinite(x_val) or not math.isfinite(y_val):
            return {
                "status": CELL_UNMEASURED,
                "reason": "non_finite_return",
                "residuals": [],
                "alpha": None,
                "beta": None,
            }
        xd = x_val - mean_x
        var_x += xd * xd
        cov += xd * (y_val - mean_y)
    if var_x <= VARIANCE_SUMSQ_TOL:
        return {"status": CELL_CONSTANT, "reason": "constant_benchmark", "residuals": [], "alpha": None, "beta": None}
    beta = cov / var_x
    alpha = mean_y - beta * mean_x
    residuals = [y_val - alpha - beta * x_val for x_val, y_val in zip(xs, ys, strict=True)]
    var_y = sum((y_val - mean_y) ** 2 for y_val in ys)
    var_resid = sum(value * value for value in residuals)
    if var_y <= VARIANCE_SUMSQ_TOL:
        return {
            "status": CELL_CONSTANT,
            "reason": "constant_series",
            "residuals": residuals,
            "alpha": alpha,
            "beta": beta,
        }
    if var_resid <= VARIANCE_SUMSQ_TOL:
        return {
            "status": CELL_CONSTANT,
            "reason": "near_constant_residual",
            "residuals": residuals,
            "alpha": alpha,
            "beta": beta,
            "n": n,
        }
    return {"status": CELL_MEASURED, "reason": None, "residuals": residuals, "alpha": alpha, "beta": beta, "n": n}


def _ols_public(fit: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "status": fit.get("status"),
        "reason": fit.get("reason"),
        "alpha": fit.get("alpha"),
        "beta": fit.get("beta"),
        "n": fit.get("n") or len(fit.get("residuals") or []),
    }


def _consecutive_returns(closes: Mapping[str, float], calendar: Sequence[str]) -> dict[str, float]:
    returns: dict[str, float] = {}
    for idx in range(1, len(calendar)):
        prev = calendar[idx - 1]
        cur = calendar[idx]
        if prev not in closes or cur not in closes:
            continue
        start = closes[prev]
        end = closes[cur]
        if start <= 0 or end <= 0:
            continue
        value = end / start - 1.0
        if math.isfinite(value):
            returns[cur] = value
    return returns


def _series_summary(
    series: Mapping[str, Any],
    window_dates: Sequence[str],
    spy_returns: Mapping[str, float],
) -> dict[str, Any]:
    closes = series.get("closes") if isinstance(series.get("closes"), Mapping) else {}
    rets = _consecutive_returns(closes, window_dates) if series.get("status") == STATUS_OK else {}
    slots = max(len(window_dates) - 1, 0)
    return {
        "ticker": series.get("ticker"),
        "status": series.get("status"),
        "reason": series.get("reason"),
        "close_date": series.get("close_date"),
        "stale": series.get("stale") is True,
        "bars_on_or_before_as_of": len(series.get("dates") or []),
        "window_closes": sum(1 for stamp in window_dates if stamp in closes),
        "consecutive_returns": len(rets),
        "missing_return_slots": slots - len(rets),
        "spy_returns_measured": len(spy_returns),
        "future_excluded": series.get("future_excluded") or 0,
        "forward_fill": False,
        "price_field": PRICE_FIELD,
        "price_basis": PRICE_BASIS,
        "provenance": series.get("provenance"),
    }


def _audience(audience: str) -> str:
    text = str(audience or AUDIENCE_TENANT).strip().lower()
    return text if text in ALLOWED_AUDIENCES else "invalid"


def _envelope(*, audience: str, as_of: Any) -> dict[str, Any]:
    cutoff = parse_iso_as_of(as_of) if not isinstance(as_of, date) or isinstance(as_of, datetime) else as_of
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience if audience in ALLOWED_AUDIENCES else AUDIENCE_TENANT,
        "authorized": False,
        "as_of": cutoff.isoformat() if isinstance(cutoff, date) else (as_of if isinstance(as_of, str) else None),
        "status": STATUS_UNAVAILABLE,
        "reason": None,
        "promotion": False,
        "places_order": False,
        "trade_rank": False,
        "causal_claim": False,
        "price_only": True,
        "forward_fill": False,
    }


def _closed(
    envelope: Mapping[str, Any],
    *,
    status: str,
    reason: str,
    authorized: bool = False,
) -> dict[str, Any]:
    payload = {
        **dict(envelope),
        "status": status,
        "reason": reason,
        "authorized": authorized,
        "reverify_required": False,
        "pin_state": "ok",
        "tickers": [],
        "count": 0,
        "universe": {
            "kind": "constrained_five_name_study",
            "historical_qualification": False,
            "allowlist": list(ALLOWLIST),
            "accepted_universe": list(STUDY_UNIVERSE),
            "requested": [],
            "benchmark": BENCHMARK,
        },
        "window": {},
        "coverage": {},
        "benchmark": None,
        "series": [],
        "matrix": {
            "tickers": [],
            "raw": [],
            "residual": [],
            "down_market": [],
            "missing_is_null": True,
        },
        "pairs": [],
        "metric_definitions": dict(METRIC_DEFINITIONS),
        "caveats": list(CAVEATS),
        "abspath_omitted": True,
    }
    payload["renderer"] = relationship_study_renderer_view(payload)
    return payload


def _load_masters(compact_dir: Path) -> tuple[dict[str, Any] | None, str | None]:
    flagged_path = _safe_join(compact_dir, FLAGGED_FILE)
    cik_path = _safe_join(compact_dir, CIK_MAP_FILE)
    if flagged_path is None or not _is_regular_file(flagged_path):
        return None, "flagged_file_missing"
    if cik_path is None or not _is_regular_file(cik_path):
        return None, "cik_map_missing"
    try:
        flagged_bytes = flagged_path.stat().st_size
        cik_bytes = cik_path.stat().st_size
    except OSError:
        return None, "masters_unreadable"
    if flagged_bytes > MAX_FLAGGED_BYTES:
        return None, "flagged_too_large"
    if cik_bytes > MAX_CIK_BYTES:
        return None, "cik_map_too_large"
    flagged_sha = _sha256_file(flagged_path)
    cik_sha = _sha256_file(cik_path)
    if compact_dir == TRUSTED_COMPACT_ROOT:
        if flagged_bytes != REVIEWED_FLAGGED_BYTES or flagged_sha != REVIEWED_FLAGGED_SHA256:
            return None, "flagged_hash_mismatch"
        if cik_bytes != REVIEWED_CIK_BYTES or cik_sha != REVIEWED_CIK_SHA256:
            return None, "cik_map_hash_mismatch"
    flagged, flagged_error = _load_flagged(flagged_path)
    if flagged is None:
        return None, flagged_error or "flagged_unreadable"
    cik_map, cik_error = _load_cik_map(cik_path)
    if cik_map is None:
        return None, cik_error or "cik_map_unreadable"
    return {
        "flagged": flagged,
        "cik_map": cik_map,
        "flagged_sha256": flagged_sha,
        "cik_map_sha256": cik_sha,
        "flagged_bytes": flagged_bytes,
        "cik_map_bytes": cik_bytes,
    }, None


def _load_flagged(path: Path) -> tuple[set[str] | None, str | None]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None, "flagged_unreadable"
    exact: set[str] = set()
    for line in text.splitlines():
        token = line.strip()
        if not token or token.startswith("#"):
            continue
        ticker = _normalize_ticker(token.split()[0])
        if ticker:
            exact.add(ticker)
    return exact, None


def _load_cik_map(path: Path) -> tuple[dict[str, dict[str, str]] | None, str | None]:
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            headers = {str(name or "").strip() for name in (reader.fieldnames or [])}
            required = {"code", "cik", "how", "delisted", "active_now"}
            if not required.issubset(headers):
                return None, "cik_map_schema_invalid"
            out: dict[str, dict[str, str]] = {}
            for idx, raw in enumerate(reader):
                if idx >= MAX_CIK_ROWS:
                    return None, "cik_map_too_large"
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


def _series_gate(ticker: str, masters: Mapping[str, Any]) -> str | None:
    flagged = masters.get("flagged") if isinstance(masters.get("flagged"), set) else set()
    if ticker in flagged:
        return "flagged_price_jump"
    if ticker == BENCHMARK:
        return None
    cik_map = masters.get("cik_map") if isinstance(masters.get("cik_map"), Mapping) else {}
    return _identity_reason(ticker, cik_map)


def _trusted_source_pin_check(
    compact_dir: Path, ticker: str, series: Mapping[str, Any]
) -> price_pins.PinCheck | None:
    """Check a trusted-root price file against the active versioned pin manifest.

    Returns None when the scope is not the trusted compact root (fixture scopes
    are not pinned). A missing file is reported as missing, not as a refresh.
    """
    if compact_dir != TRUSTED_COMPACT_ROOT:
        return None
    provenance = series.get("provenance") if isinstance(series.get("provenance"), Mapping) else None
    return price_pins.check_price_pin(
        ticker,
        provenance,
        series_reason=str(series.get("reason") or "") or None,
        compact_dir=compact_dir,
    )


def _closed_pin(envelope: Mapping[str, Any], check: price_pins.PinCheck) -> dict[str, Any]:
    missing = check.state in {price_pins.PIN_MISSING, "price_file_unavailable"}
    status = STATUS_UNAVAILABLE if missing else STATUS_REJECTED
    payload = _closed(envelope, status=status, reason=price_pins.closed_reason_for(check), authorized=True)
    payload.update(price_pins.pin_fields(check))
    payload["renderer"] = relationship_study_renderer_view(payload)
    return payload


def _pin_ok_fields(compact_dir: Path) -> dict[str, Any]:
    if compact_dir != TRUSTED_COMPACT_ROOT:
        return {"pin_state": "not_pinned_fixture_scope", "reverify_required": False}
    return {"pin_state": "ok", "reverify_required": False, **price_pins.manifest_summary()}


def _mark_stale(series: Mapping[str, Any], *, cutoff: date, spy_last: str | None) -> dict[str, Any]:
    payload = dict(series)
    close_date = str(payload.get("close_date") or "")
    stale = False
    if payload.get("status") == STATUS_OK and close_date:
        if close_date < cutoff.isoformat():
            stale = True
            payload["reason"] = "stale_versus_cutoff"
        elif spy_last and close_date < spy_last:
            stale = True
            payload["reason"] = "stale_versus_cached_spy"
    payload["stale"] = stale
    return payload


def _normalize_ticker(value: Any) -> str:
    if not isinstance(value, str) and not isinstance(value, int):
        return ""
    symbol = str(value).strip().upper()
    return symbol if TICKER_RE.fullmatch(symbol) else ""


def _normalize_request(tickers: Sequence[str] | None) -> tuple[list[str], str | None]:
    if tickers is None:
        return [], "tickers_required"
    if isinstance(tickers, (str, bytes)) or not isinstance(tickers, Sequence):
        return [], "tickers_must_be_a_list"
    ordered: list[str] = []
    seen: set[str] = set()
    for item in tickers:
        symbol = _normalize_ticker(item)
        if not symbol:
            return [], "invalid_ticker"
        if symbol not in STUDY_UNIVERSE:
            return [], "ticker_not_in_study_universe"
        if symbol in seen:
            continue
        seen.add(symbol)
        ordered.append(symbol)
    if not ordered:
        return [], "tickers_required"
    if len(ordered) > MAX_TICKERS:
        return [], "ticker_cap_exceeded"
    return ordered, None


def _path_forbidden(path: Path) -> bool:
    lowered = str(path).replace("\\", "/").lower()
    return any(token in lowered for token in FORBIDDEN_PATH_TOKENS)


def _resolve_scope(scope: Mapping[str, Any] | None) -> tuple[Path | None, str | None]:
    if not isinstance(scope, Mapping) or not scope:
        return None, "data_scope_required"
    extra = set(scope) - ALLOWED_SCOPE_KEYS
    if extra:
        return None, "invalid_scope"
    raw = scope.get("compact_dir")
    if raw in (None, ""):
        return None, "data_scope_required"
    compact_dir = Path(str(raw))
    if not compact_dir.is_absolute() or ".." in compact_dir.parts:
        return None, "invalid_scope"
    if _path_forbidden(compact_dir) or _is_reparse_or_symlink(compact_dir):
        return None, "invalid_scope"
    try:
        resolved = compact_dir.resolve()
    except OSError:
        return None, "invalid_scope"
    if not resolved.is_dir() or _path_forbidden(resolved) or _is_reparse_or_symlink(resolved):
        return None, "invalid_scope"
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
        if _is_reparse_or_symlink(candidate):
            return None
        resolved = candidate.resolve()
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        LOG.warning("Rejected path outside injected compact root")
        return None
    if _path_forbidden(candidate) or _path_forbidden(resolved) or _is_reparse_or_symlink(resolved):
        return None
    if candidate.name != parts[-1]:
        return None
    return candidate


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
    if _is_reparse_or_symlink(folder) or not folder.is_dir():
        return None
    try:
        names = os.listdir(folder)
    except OSError:
        return None
    if filename not in names:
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


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


def _finite_close(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def _load_price_rows(path: Path) -> list[tuple[date, float]] | None:
    suffix = path.suffix.lower()
    rows: list[tuple[Any, Any]] = []
    try:
        if path.stat().st_size > MAX_PRICE_FILE_BYTES:
            return None
        if suffix == ".csv":
            with path.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                fieldnames = [str(name) for name in (reader.fieldnames or [])]
                close_name = PRICE_FIELD if PRICE_FIELD in fieldnames else "Close" if "Close" in fieldnames else None
                if close_name is None:
                    return None
                date_name = "date" if "date" in fieldnames else "Date" if "Date" in fieldnames else None
                if date_name is None:
                    return None
                for idx, row in enumerate(reader):
                    if idx >= MAX_PRICE_ROWS:
                        return None
                    rows.append((row.get(date_name), row.get(close_name)))
        elif suffix == ".parquet":
            import pandas as pd

            frame = pd.read_parquet(path)
            if len(frame) > MAX_PRICE_ROWS:
                return None
            if "date" not in frame.columns and "Date" not in frame.columns:
                frame = frame.reset_index()
            date_col = "date" if "date" in frame.columns else "Date" if "Date" in frame.columns else None
            close_col = PRICE_FIELD if PRICE_FIELD in frame.columns else "Close" if "Close" in frame.columns else None
            if date_col is None or close_col is None:
                return None
            rows = list(zip(frame[date_col].tolist(), frame[close_col].tolist(), strict=False))
        else:
            return None
    except Exception as exc:
        LOG.warning("Unreadable price cache %s: %s", path.name, exc)
        return None
    parsed: list[tuple[date, float]] = []
    seen: set[str] = set()
    for stamp_raw, close_raw in rows:
        stamp = _parse_bar_date(stamp_raw)
        close = _finite_close(close_raw)
        if stamp is None or close is None:
            return None
        key = stamp.isoformat()
        if key in seen:
            return None
        seen.add(key)
        parsed.append((stamp, close))
    parsed.sort(key=lambda item: item[0])
    return parsed


def _load_series(compact_dir: Path, ticker: str, cutoff: date) -> dict[str, Any]:
    path, reason = resolve_ticker_path(compact_dir, ticker)
    empty = {
        "ticker": ticker,
        "status": STATUS_UNAVAILABLE,
        "reason": reason or "price_file_missing",
        "dates": [],
        "closes": {},
        "close": None,
        "close_date": None,
        "provenance": None,
        "future_excluded": 0,
    }
    if path is None:
        return empty
    loaded = _load_price_rows(path)
    if loaded is None:
        empty["reason"] = "price_file_unreadable_or_close_missing"
        empty["status"] = STATUS_INVALID
        return empty
    usable = [(stamp, close) for stamp, close in loaded if stamp <= cutoff]
    future_excluded = sum(1 for stamp, _close in loaded if stamp > cutoff)
    if not usable:
        empty["reason"] = "price_unavailable_on_or_before_cutoff"
        empty["provenance"] = _provenance(compact_dir, path)
        empty["future_excluded"] = future_excluded
        return empty
    closes = {stamp.isoformat(): close for stamp, close in usable}
    last_date, last_close = usable[-1]
    return {
        "ticker": ticker,
        "status": STATUS_OK,
        "reason": None,
        "dates": [stamp.isoformat() for stamp, _close in usable],
        "closes": closes,
        "close": last_close,
        "close_date": last_date.isoformat(),
        "provenance": _provenance(compact_dir, path),
        "future_excluded": future_excluded,
    }


def _provenance(compact_dir: Path, path: Path) -> dict[str, Any]:
    relpath = path.relative_to(compact_dir).as_posix()
    return {
        "relpath": relpath,
        "sha256": _sha256_file(path),
        "bytes": path.stat().st_size,
        "field": PRICE_FIELD,
        "price_basis": PRICE_BASIS,
        "corporate_action_equivalence_certified": False,
        "abspath_omitted": True,
        "source": "eodhd_compact_local",
    }
