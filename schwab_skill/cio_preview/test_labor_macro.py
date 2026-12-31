"""Pinned BLS labor-macro checks on the consolidated sibling. Direct ASGI only."""

from __future__ import annotations

import json
from pathlib import Path

import test_preview as tp
from labor_macro import (
    ATTEMPT_BYTES,
    ATTEMPT_SHA256,
    RAW_BYTES,
    RAW_SHA256,
    RETRIEVAL_UTC,
    assemble_labor_macro,
    bounded_read,
    canonical_file,
)
from labor_macro_route import unexpected_query
from rate_driver import assemble_rate_driver
from spread_2s10s import assemble_spread_2s10s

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


def test_labor_macro_independent_parse() -> None:
    payload = assemble_labor_macro(ASOF)
    assert payload["status"] == "ok"
    assert payload["unemployment_pct"] == "4.0"
    assert payload["participation_pct"] == "61.8"
    assert payload["signed_unemployment_mom_pp"] == "-0.1 pp"
    assert payload["signed_unemployment_yoy_pp"] == "-0.5 pp"
    assert payload["signed_participation_mom_pp"] == "-0.1 pp"
    assert payload["signed_participation_yoy_pp"] == "-0.7 pp"
    assert payload["paired_numeric_months"] == 22
    assert payload["observed_eligible_months"] == 23
    assert payload["october_2025_missing_both"] is True
    assert payload["december_2026_absent"] is True
    assert payload["forward_fill"] is False
    assert payload["latest_vintage_not_pit"] is True
    assert payload["publication_clock"] == "unknown"
    assert payload["revision_clock"] == "unknown"
    assert payload["retrieval_utc"] == RETRIEVAL_UTC
    oct_row = next(row for row in payload["rows"] if row["period"] == "2025-10")
    assert oct_row["unemployment_pct"] is None
    path = canonical_file("raw_response.bin")
    assert path is not None
    data = bounded_read(path, RAW_BYTES)
    assert data is not None and len(data) == RAW_BYTES
    assert payload["pins"]["raw_sha256"] == RAW_SHA256
    assert payload["pins"]["attempt_sha256"] == ATTEMPT_SHA256
    assert payload["pins"]["attempt_bytes"] == ATTEMPT_BYTES


def test_labor_macro_route_and_query_reject() -> None:
    status, body = tp.asgi_json("GET", f"/api/research-desk/labor-macro?as_of={ASOF}")
    assert status == 200 and body["ok"] is True
    assert body["data"]["status"] == "ok"
    status, bad = tp.asgi_json(
        "GET",
        "/api/research-desk/labor-macro?as_of=2026-12-29&tenant=desk",
    )
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    assert unexpected_query(_Request([("as_of", ASOF), ("as_of", "2026-12-28")])) is True
    dumped = json.dumps(bad)
    assert "D:/" not in dumped and "TradingBot" not in dumped
    status, mismatch = tp.asgi_json("GET", "/api/research-desk/labor-macro?as_of=2026-12-28")
    assert mismatch["data"]["reason"] == "cutoff_mismatch"


def test_prior_rate_and_spread_preserved() -> None:
    status, rate = tp.asgi_json("GET", f"/api/research-desk/rate-driver?as_of={ASOF}")
    status2, spread = tp.asgi_json("GET", f"/api/research-desk/spread-2s10s?as_of={ASOF}")
    assert status == 200 and rate["data"]["n"] == 77
    assert status2 == 200 and spread["data"]["signed_spread"] == "+19 bp"
    assert assemble_rate_driver(ASOF)["n"] == 77
    assert assemble_spread_2s10s(ASOF)["spread_bp"] == 19
    api_paths = [
        item
        for item in tp.preview_app.SAFE_GET_PATHS
        if item.startswith("/api/research-desk/")
    ]
    assert "/api/research-desk/labor-macro" in api_paths
    assert "/api/research-desk/fundamentals-comparison" in api_paths
    assert "/api/research-desk/reconciled-cvx-operating-history" in api_paths
    assert "/api/research-desk/retail-sales" in api_paths
    assert len(api_paths) == 35
