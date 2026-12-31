"""Rate-driver contract tests. Direct ASGI only. No live sockets."""

from __future__ import annotations

import math
from pathlib import Path

import test_preview as tp
from rate_driver import (
    EXPECTED_MISSING_YIELDS,
    FRED_RETRIEVAL_CLOCK,
    PAIR_END_SHA256,
    PARITY_BETA_PER_BP,
    assemble_rate_driver,
    closed_payload,
)
from rate_driver_route import research_rate_driver

ROOT = Path(__file__).resolve().parent


def test_trusted_recompute_matches_reviewer_parity() -> None:
    payload = assemble_rate_driver("2026-12-29")
    assert payload["status"] == "ok"
    assert payload["n"] == 77
    assert payload["rank"] == 3
    assert payload["df"] == 74
    assert payload["official_sessions"] == 83
    assert payload["numeric_yields"] == 80
    assert payload["missing_yield_dates"] == list(EXPECTED_MISSING_YIELDS)
    assert payload["pair_end_sha256"] == PAIR_END_SHA256
    assert payload["source_clock"] == FRED_RETRIEVAL_CLOCK
    assert payload["driver"] == "DGS10"
    assert payload["tlt_proxy"] is False
    assert payload["forward_fill"] is False
    assert payload["promotion"] is False
    assert payload["etf_coverage_unchanged"] == {"allowlist_present": 22, "allowlist_requested": 28}
    by_ticker = {row["ticker"]: row for row in payload["names"]}
    for ticker, (beta, lo, hi) in PARITY_BETA_PER_BP.items():
        row = by_ticker[ticker]
        assert abs(row["beta_per_bp"] - beta) < 5e-10
        assert abs(row["ci95_low_per_bp"] - lo) < 5e-10
        assert abs(row["ci95_high_per_bp"] - hi) < 5e-10
        assert abs(row["beta_per_10bp"] - beta * 10.0) < 5e-9
        assert math.isfinite(row["beta_per_10bp"])


def test_wrong_as_of_fails_closed() -> None:
    payload = assemble_rate_driver("2026-12-30")
    assert payload["status"] == "invalid"
    assert payload["names"] == []
    assert payload["authorized"] is False


def test_closed_payload_omits_abspath() -> None:
    payload = closed_payload(status="unavailable", reason="x")
    blob = str(payload)
    assert "D:\\TradingBot" not in blob
    assert payload["abspath_omitted"] is True


def test_asgi_rate_driver_ok() -> None:
    status, body = tp.asgi_json("GET", "/api/research-desk/rate-driver?as_of=2026-12-29")
    assert status == 200
    assert body["ok"] is True
    data = body["data"]
    assert data["status"] == "ok"
    assert data["n"] == 77
    assert [row["ticker"] for row in data["names"]] == ["AAPL", "NVDA", "CVX", "CAT", "WMT"]


def test_asgi_rejects_caller_provenance_and_tickers() -> None:
    status, body = tp.asgi_json(
        "GET",
        "/api/research-desk/rate-driver?as_of=2026-12-29&sha256=deadbeef&tickers=TLT",
    )
    assert status == 200
    assert body["ok"] is True
    assert body["data"]["status"] == "invalid"
    assert body["data"]["reason"] == "unexpected_query_parameter"
    assert body["data"]["names"] == []


def test_asgi_parent_driver_coverage_unchanged() -> None:
    status, body = tp.asgi_json("GET", "/api/research-desk/driver-studies?frequency=daily&view=summary")
    assert status == 200 and body["ok"] is True
    gaps = body["data"]["driver_gaps"]
    assert gaps["allowlist_present"] == 22
    assert gaps["allowlist_requested"] == 28
    assert "TLT" in gaps["missing_ids"]


def test_route_module_does_not_accept_scope() -> None:
    assert "scope" not in research_rate_driver.__code__.co_varnames
    source = (ROOT / "rate_driver.py").read_text(encoding="utf-8")
    assert "TLT.parquet" not in source
    assert "data/sharadar" not in source.lower()
    assert "sharadar/" not in source.lower()
