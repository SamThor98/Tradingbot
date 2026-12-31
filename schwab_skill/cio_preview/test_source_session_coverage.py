"""Session-clock source coverage overlay tests. Isolated sibling only."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import test_preview
from nyse_session_clock import expected_latest_completed_session, unverified_calendar
from research_source_coverage_session import (
    DAILY_BAR_IDS,
    apply_session_clock,
    build_session_source_coverage,
)
from test_preview_driver_cache import ROUTES

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parent
ORIGINAL = json.loads(
    (ROOT / "receipts" / "original_source_coverage.json").read_text(encoding="utf-8")
)
PARENT = Path(r"D:/TradingBot_cio_operator_brief_mobile_final_20261230")
ROUTE_FILES = {
    "/api/research-desk/driver-studies?frequency=daily&view=summary": "driver-studies.json",
    "/api/research-desk/industry-study?dataset=local_sector_etf_proxy&view=summary": "industry-study.json",
    "/api/research-desk/foundations": "foundations.json",
    "/api/research-desk/source-coverage": "source-coverage.json",
    "/api/research-desk/market-terrain?horizon=1": "market-terrain.json",
    "/api/research-desk/valuation-prefill?ticker=AAPL&as_of=2026-12-29": "valuation-prefill.json",
    "/api/research-desk/industry-total-return-evidence": "industry-total-return-evidence.json",
    "/api/research-desk/data-repair-readiness": "data-repair-readiness.json",
    "/api/research-desk/prospective-readiness-audit": "prospective-readiness-audit.json",
    "/api/research-desk/watchlist-market-data?tickers=AAPL,NVDA&as_of=2026-12-29": "watchlist-market-data.json",
    "/api/research-desk/macro-sources?as_of=2026-12-29": "macro-sources.json",
    "/api/research-desk/cached-screener?as_of=2026-12-29": "cached-screener.json",
    "/api/research-desk/relationship-study?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29": "relationship-study.json",
    "/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29": "company-operating-history.json",
    "/api/research-desk/tail-risk-evidence?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29": "tail-risk-evidence.json",
    "/api/research-desk/benchmark-qualification-evidence?as_of=2026-12-29": "benchmark-qualification-evidence.json",
    "/api/research-desk/candidate-company-operating-history?ticker=MSFT&as_of=2026-12-29": "candidate-company-operating-history.json",
    "/api/research-desk/alpha-disposition-evidence": "alpha-disposition-evidence.json",
    "/api/research-desk/reconciled-net-income-operating-history?ticker=CAT&as_of=2026-12-29": "reconciled-net-income-operating-history.json",
    "/api/research-desk/reconciled-wmt-operating-history?ticker=WMT&as_of=2026-12-29": "reconciled-wmt-operating-history.json",
}


def _et(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp).replace(tzinfo=ET)


VOLATILE_KEYS = frozenset({"elapsed_ms", "elapsed_sec", "audited_at"})


def _drop_elapsed(payload: object) -> object:
    if isinstance(payload, dict):
        return {
            key: _drop_elapsed(value)
            for key, value in payload.items()
            if key not in VOLATILE_KEYS
        }
    if isinstance(payload, list):
        return [_drop_elapsed(item) for item in payload]
    return payload


def _row(payload: dict, source_id: str) -> dict:
    return next(item for item in payload["sources"] if item["id"] == source_id)


def test_original_receipt_preserved() -> None:
    original = ORIGINAL["data"]
    assert original["as_of"] == "2026-12-30"
    assert original["counts"] == {
        "sources": 16,
        "checked": 16,
        "unchecked": 0,
        "stale": 8,
        "missing": 0,
        "unavailable": 0,
        "partial": 7,
        "ok": 1,
    }
    assert _row(original, "eodhd_compact")["status"] == "stale"
    assert (ROOT / "out" / "combined_asgi" / "source-coverage.json").read_bytes() == (
        ROOT / "receipts" / "original_source_coverage.json"
    ).read_bytes()


def test_dec30_preopen_actual_sixteen_rows() -> None:
    payload = apply_session_clock(
        deepcopy(ORIGINAL["data"]), now=_et("2026-12-30T07:50:00")
    )
    assert payload["as_of"] == "2026-12-30"
    assert payload["checked_at"] == ORIGINAL["data"]["checked_at"]
    assert payload["expected_latest_completed_session"] == "2026-12-29"
    assert payload["calendar_verified"] is True
    assert payload["promotion"] is False
    compact = _row(payload, "eodhd_compact")
    driver = _row(payload, "driver_allowlist")
    benches = _row(payload, "compact_benchmarks")
    assert compact["status"] == "partial"
    assert compact["stale"] is False
    assert compact["coverage"]["export_missing"] == 14
    assert compact["coverage"]["stale_active"] == 1
    assert compact["last_bar"] == "2026-12-29"
    assert driver["status"] == "partial"
    assert driver["coverage"]["present"] == 22
    assert driver["coverage"]["requested"] == 28
    assert benches["status"] == "ok"
    assert benches["qualification_reason"] == "coverage_only_not_qualification"
    assert benches["coverage"]["present"] == 3
    assert _row(payload, "eodhd_us_all")["status"] == "stale"
    assert _row(payload, "eodhd_us_all")["last_bar"] == "2026-12-18"
    assert _row(payload, "backtest_price_cache")["status"] == "stale"
    assert _row(payload, "backtest_price_cache")["last_bar"] == "2026-12-24"
    assert _row(payload, "price_cache_spy")["status"] == "stale"
    assert _row(payload, "price_cache_spy")["last_bar"] == "2026-12-24"
    assert _row(payload, "sec_xbrl_facts")["status"] == "stale"
    assert _row(payload, "sec_xbrl_facts")["last_bar"] == "2026-12-18"
    assert _row(payload, "earnings_cache")["status"] == "stale"
    assert payload["counts"]["stale"] == 5
    assert payload["counts"]["partial"] == 9
    assert payload["counts"]["ok"] == 2
    assert payload["counts"]["sources"] == 16
    assert payload["status"] == "stale"


def test_after_close_requires_dec30_bar() -> None:
    payload = apply_session_clock(
        deepcopy(ORIGINAL["data"]), now=_et("2026-12-30T16:05:00")
    )
    assert payload["expected_latest_completed_session"] == "2026-12-30"
    assert _row(payload, "eodhd_compact")["status"] == "stale"
    assert _row(payload, "driver_allowlist")["status"] == "stale"
    assert _row(payload, "compact_benchmarks")["status"] == "stale"


def test_future_and_unknown_bars_rejected() -> None:
    future = deepcopy(ORIGINAL["data"])
    _row(future, "eodhd_compact")["last_bar"] = "2026-12-31"
    unknown = deepcopy(ORIGINAL["data"])
    _row(unknown, "driver_allowlist")["last_bar"] = "not-a-date"
    weekend = deepcopy(ORIGINAL["data"])
    _row(weekend, "compact_benchmarks")["last_bar"] = "2026-12-26"
    future_out = apply_session_clock(future, now=_et("2026-12-30T07:50:00"))
    unknown_out = apply_session_clock(unknown, now=_et("2026-12-30T07:50:00"))
    weekend_out = apply_session_clock(weekend, now=_et("2026-12-30T07:50:00"))
    assert _row(future_out, "eodhd_compact")["reason"] == "future_bar_rejected"
    assert _row(unknown_out, "driver_allowlist")["reason"] == "unknown_bar_rejected"
    assert _row(weekend_out, "compact_benchmarks")["reason"] == "unknown_bar_rejected"


def test_unverified_calendar_keeps_legacy_stale() -> None:
    payload = apply_session_clock(
        deepcopy(ORIGINAL["data"]),
        now=_et("2026-12-30T07:50:00"),
    )
    # Force unverified by applying with a 2028 clock.
    unverified = apply_session_clock(
        deepcopy(ORIGINAL["data"]), now=_et("2028-01-03T10:00:00")
    )
    assert unverified["calendar_verified"] is False
    assert "Older than calendar as-of" in unverified["calendar_clarification"]
    assert _row(unverified, "eodhd_compact")["status"] == "stale"
    assert unverified["counts"] == ORIGINAL["data"]["counts"]
    assert payload["calendar_verified"] is True


def test_live_builder_and_route_match_preopen_when_clock_allows() -> None:
    clock = expected_latest_completed_session()
    status, body = test_preview.asgi_json("GET", "/api/research-desk/source-coverage")
    assert status == 200
    data = body["data"]
    assert data["schema_id"] == "research_source_coverage_v1"
    assert data["as_of"]
    assert data["checked_at"]
    assert data["calendar_signature"]
    assert data["counts"]["sources"] == 16
    js = test_preview.asgi_request("GET", "/static/modules/researchSourceCoverage.js")
    assert js["status"] == 200
    assert "expected completed session" in str(js["text"])
    brief = (ROOT / "operatorBrief.js").read_text(encoding="utf-8")
    assert "Expected completed session" in brief
    if clock["verified"] and clock["expected_latest_completed_session"] == "2026-12-29":
        live = build_session_source_coverage(as_of=data["as_of"])
        assert live["counts"]["stale"] == 5
        assert live["counts"]["partial"] == 9
        assert live["counts"]["ok"] == 2
        assert _row(data, "eodhd_compact")["status"] == "partial"
        assert _row(data, "driver_allowlist")["status"] == "partial"
        assert _row(data, "compact_benchmarks")["status"] == "ok"


def test_twenty_routes_exact_except_source_coverage() -> None:
    parent_routes = json.loads(
        (ROOT / "out" / "parent_candidate_routes.json").read_text(encoding="utf-8")
    )
    mismatches = []
    for url in ROUTES:
        status, body = test_preview.asgi_json("GET", url)
        assert status == 200
        assert body["ok"] is True
        if url == "/api/research-desk/source-coverage":
            assert body["data"]["schema_id"] == "research_source_coverage_v1"
            assert len(body["data"]["sources"]) == 16
            continue
        parent = parent_routes[url]
        assert parent["status"] == 200
        if _drop_elapsed(body) != _drop_elapsed(parent["body"]):
            mismatches.append(url)
    assert mismatches == []


def test_cache_key_includes_calendar_and_expected_session() -> None:
    src = (ROOT / "research_source_coverage_session.py").read_text(encoding="utf-8")
    assert "calendar_signature" in src
    assert "expected_latest_completed_session" in src
    assert "CACHE_TTL_SEC = 45.0" in src
    assert set(DAILY_BAR_IDS) == {
        "eodhd_compact",
        "eodhd_us_all",
        "backtest_price_cache",
        "driver_allowlist",
        "compact_benchmarks",
        "price_cache_spy",
    }
    unused = unverified_calendar
    assert unused("x")["verified"] is False
