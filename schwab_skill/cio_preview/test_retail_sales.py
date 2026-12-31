"""Pinned Census retail-sales mount checks. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from retail_sales import (
    ATTEMPT_SHA256,
    RAW_SHA256,
    RECEIPT_SHA256,
    assemble_retail_sales,
    load_all_pins,
    parse_sales_section,
)
from retail_sales_route import unexpected_query

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_profit_bridge_verified_20261230")
ASOF = "2026-12-29"
DATA = ROOT / "data" / "census_retail"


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


def test_parent_preview_pins_unchanged() -> None:
    assert hashlib.sha256((PARENT / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "65af6a61df290ad2002f8d0f4c0d0afaa9ac3bc9d1eff1dce45924bdbcd2360c"
    )
    assert (PARENT / "RELEASE_REPORT.md").stat().st_size == 5952
    assert hashlib.sha256((PARENT / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "a32595d4981f2b8f323fd22e9a912cc9feb04d51ee7f0b4a8417c115cac70da0"
    )
    assert (PARENT / "SOURCE_MANIFEST.json").stat().st_size == 4067
    assert hashlib.sha256((PARENT / "preview.js").read_bytes()).hexdigest() == (
        "8912f5acc524038b23033fffb412f7f9b357774a0de12bd8862f4eac64051053"
    )
    assert hashlib.sha256((PARENT / "preview_app.py").read_bytes()).hexdigest() == (
        "2b6cf1ad14ddd905b9504d9541fbb2f82f397b893c9f3d82918e8f2df0556450"
    )
    assert hashlib.sha256((PARENT / "index.html").read_bytes()).hexdigest() == (
        "8d48401e15fa053f5667187c7c7989f815c6a1f0d7929422d803040984d2579e"
    )


def test_allowlisted_originals_pinned() -> None:
    loaded = load_all_pins()
    assert loaded is not None
    raw = (DATA / "adv44X72.raw.bin").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == RAW_SHA256
    assert len(raw) == 9345
    assert hashlib.sha256((DATA / "attempt.marker.json").read_bytes()).hexdigest() == ATTEMPT_SHA256
    assert hashlib.sha256((DATA / "receipt.json").read_bytes()).hexdigest() == RECEIPT_SHA256
    assert not (ROOT / "parse.js").exists()
    assert not (DATA / "parse.js").exists()


def test_independent_parse_and_headline_changes() -> None:
    raw = (DATA / "adv44X72.raw.bin").read_bytes()
    parsed = parse_sales_section(raw)
    assert parsed is not None
    assert len(parsed["months"]) == 35
    assert parsed["december_2026_present"] is False
    assert parsed["seasonal_factors_parsed"] is False
    payload = assemble_retail_sales(ASOF)
    assert payload["status"] == "ok"
    latest = payload["latest"]
    assert latest["sales_billions_usd"] == "748.738"
    assert latest["prior_sales_billions_usd"] == "748.693"
    assert latest["year_ago_sales_billions_usd"] == "704.706"
    assert latest["mom_pct"] == "+0.00601047"
    assert latest["yoy_pct"] == "+6.24827942"
    assert payload["matched_months"] == 35
    assert payload["december_2026_present"] is False
    assert payload["raw_header_states_sa_or_units"] is False
    assert payload["parent_table_semantics_verified"] is True
    assert payload["nominal_not_real"] is True
    assert payload["publication_revision"] == "unknown"
    assert payload["retrieval_utc"] == "2026-12-30T19:27:18.433Z"
    assert payload["pit_certified"] is False
    assert payload["promotion"] is False
    assert payload["full_transfer_test_bundle_verified"] is False
    assert len(payload["omitted_synthetic_fixtures"]) == 5
    dumped = json.dumps(payload)
    assert "D:/" not in dumped and "TradingBot" not in dumped


def test_fail_closed_on_cutoff_and_query() -> None:
    assert assemble_retail_sales("2026-12-28")["reason"] == "cutoff_mismatch"
    assert unexpected_query(_Request([("as_of", ASOF), ("as_of", ASOF)])) is True


def test_asgi_route_and_query_reject() -> None:
    status, body = tp.asgi_json("GET", f"/api/research-desk/retail-sales?as_of={ASOF}")
    assert status == 200
    assert body["ok"] is True
    assert body["data"]["status"] == "ok"
    assert body["data"]["latest"]["sales_billions_usd"] == "748.738"
    status, bad = tp.asgi_json("GET", "/api/research-desk/retail-sales?as_of=2026-12-29&tenant=desk")
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    status, spread = tp.asgi_json("GET", f"/api/research-desk/spread-2s10s?as_of={ASOF}")
    assert status == 200 and spread["data"]["signed_spread"] == "+19 bp"
    status, rate = tp.asgi_json("GET", f"/api/research-desk/rate-driver?as_of={ASOF}")
    assert status == 200 and rate["data"]["n"] == 77
