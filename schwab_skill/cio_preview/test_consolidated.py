"""Consolidated Alphabet + DGS10 + 2s10s checks. Direct ASGI only."""

from __future__ import annotations

import json
from pathlib import Path

import test_preview as tp
from alphabet_issuer_static import CANDIDATE_PINS, bounded_read, load_pinned
from rate_driver import PARITY_BETA_PER_BP, assemble_rate_driver
from spread_2s10s import DATE_DIGEST, assemble_spread_2s10s
from spread_2s10s_route import unexpected_query

ROOT = Path(__file__).resolve().parent
ASOF = "2026-12-29"


class _Query:
    def __init__(self, pairs: list[tuple[str, str]]) -> None:
        self._pairs = pairs

    def keys(self):
        return [key for key, _value in self._pairs]

    def getlist(self, key: str) -> list[str]:
        return [value for item_key, value in self._pairs if item_key == key]


class _Request:
    def __init__(self, pairs: list[tuple[str, str]]) -> None:
        self.query_params = _Query(pairs)


def test_alphabet_bounded_read_and_classes() -> None:
    goog = load_pinned(CANDIDATE_PINS["GOOG"])
    googl = load_pinned(CANDIDATE_PINS["GOOGL"])
    assert goog is not None and googl is not None
    assert goog["receipt_count"] == googl["receipt_count"] == 78
    assert goog["identity"]["share_class"] == "Class C"
    assert googl["identity"]["share_class"] == "Class A"
    for payload in (goog, googl):
        measured_debt = sum(
            1 for row in payload["rows"] if row["debt_status"] == "measured"
        )
        unknown_debt = sum(
            1 for row in payload["rows"] if row["debt_status"] == "unknown"
        )
        assert measured_debt == 8 and unknown_debt == 4
        q4 = next(row for row in payload["rows"] if row["period_end"] == "2025-12-31")
        assert q4["revenue_usd"] == 113828000000
        assert (
            q4["receipts"]["revenue_usd"][0]["receipt_type"]
            == "issuer_8k_ex99_1_unaudited"
        )
    path = ROOT / "out" / "alphabet" / "candidate-GOOG.json"
    data = bounded_read(path, CANDIDATE_PINS["GOOG"]["bytes"])
    assert data is not None and len(data) == CANDIDATE_PINS["GOOG"]["bytes"]
    assert bounded_read(path, CANDIDATE_PINS["GOOG"]["bytes"] - 1) is None


def test_rate_driver_ols_parity() -> None:
    payload = assemble_rate_driver(ASOF)
    assert payload["status"] == "ok"
    assert payload["n"] == 77
    assert payload["authorized"] is True
    by_ticker = {row["ticker"]: row for row in payload["names"]}
    for ticker, (beta, lo, hi) in PARITY_BETA_PER_BP.items():
        row = by_ticker[ticker]
        assert abs(row["beta_per_bp"] - beta) < 5e-10
        assert abs(row["ci95_low_per_bp"] - lo) < 5e-10
        assert abs(row["ci95_high_per_bp"] - hi) < 5e-10
        assert row["beta_per_10bp"] == row["beta_per_bp"] * 10.0
        assert row["ci95_low_per_bp"] <= row["beta_per_bp"] <= row["ci95_high_per_bp"]


def test_spread_recompute() -> None:
    payload = assemble_spread_2s10s(ASOF)
    assert payload["status"] == "ok"
    assert payload["spread_bp"] == 19
    assert payload["signed_spread"] == "+19 bp"
    assert payload["paired_valid"] == 80
    assert payload["consecutive_changes"] == 79
    assert payload["h15_expected_through_cutoff"] == 81
    assert payload["date_digest"] == DATE_DIGEST
    assert payload["tlt_proxy"] is False


def test_new_routes_and_query_reject() -> None:
    status, goog = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of={ASOF}",
    )
    status2, rate = tp.asgi_json("GET", f"/api/research-desk/rate-driver?as_of={ASOF}")
    status3, spread = tp.asgi_json(
        "GET", f"/api/research-desk/spread-2s10s?as_of={ASOF}"
    )
    assert status == 200 and status2 == 200 and status3 == 200
    assert goog["data"]["receipt_count"] == 78
    assert rate["data"]["n"] == 77
    assert spread["data"]["signed_spread"] == "+19 bp"
    status, bad = tp.asgi_json(
        "GET",
        "/api/research-desk/rate-driver?as_of=2026-12-29&tenant=desk",
    )
    assert bad["data"]["status"] == "invalid"
    status, bad2 = tp.asgi_json(
        "GET",
        "/api/research-desk/spread-2s10s?as_of=2026-12-29&tenant=desk",
    )
    assert bad2["data"]["reason"] == "unexpected_query_parameter"
    assert (
        unexpected_query(_Request([("as_of", ASOF), ("as_of", "2026-12-28")])) is True
    )
    dumped = json.dumps(bad2)
    assert "D:/" not in dumped and "TradingBot" not in dumped


def test_parent_driver_coverage_unchanged() -> None:
    status, body = tp.asgi_json(
        "GET", "/api/research-desk/driver-studies?frequency=daily&view=summary"
    )
    assert status == 200 and body["ok"] is True
    gaps = body["data"]["driver_gaps"]
    assert gaps["allowlist_present"] == 22
    assert gaps["allowlist_requested"] == 28
    assert "TLT" in gaps["missing_ids"]
