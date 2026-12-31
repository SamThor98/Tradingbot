"""Static valuation-scope mount checks. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from valuation_scope_static import (
    PAYLOAD_BYTES,
    PAYLOAD_DIGEST,
    PAYLOAD_SHA256,
    assemble_valuation_scope,
    canonical_allowlisted,
    load_canonical_payload,
)

ROOT = Path(__file__).resolve().parent
ASOF = "2026-12-29"
PARENT = Path(r"D:/TradingBot_cio_research_expansion_consolidated_20261230")
LABOR = Path(r"D:/TradingBot_cio_labor_macro_guarded_20261230")
CPI = Path(r"D:/TradingBot_cio_inflation_mount_20261230")
VAL = Path(r"D:/TradingBot_cio_valuation_scope_corrected_20261230")


def test_parent_and_approved_delta_seals_unchanged() -> None:
    assert hashlib.sha256((PARENT / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "aa1053b584fe966bc461fb296d5e05021069a17aec2f2729374bcd48b442f11e"
    )
    assert hashlib.sha256((PARENT / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "170fd66d324db5b79c0e6ace56f3a16a6c86979413f0a523c9c2b2c87333c77e"
    )
    assert hashlib.sha256((LABOR / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "f0584e9601bdb78687af62c1a7395faf0501e31b3b5e135eed68b71e95838ad6"
    )
    assert hashlib.sha256((LABOR / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "8a6759306387db68d93e850a267f09b73ccb2ce08d9069ba4fdbe4de0bb7044f"
    )
    assert hashlib.sha256((CPI / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "f5d70dc6f3771e83d15422398dad0783642b3bb0ef0c33f03d451f4e6b3ee7b5"
    )
    assert hashlib.sha256((CPI / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "8518f550f438c393ae4abb039925bbe30d3a8b39f3429b4aa7519d1a07341121"
    )
    assert hashlib.sha256((VAL / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "4ea75ec61e6d9027171b25087de729509584d46f11fc6a7cfa4dd0f01c22e9e2"
    )
    assert hashlib.sha256((VAL / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "2d8589d3528c937bf0cb13cae3ce321cce138c5a692224be9c28f496b434a381"
    )


def test_canonical_payload_hardpin() -> None:
    raw = (ROOT / "out" / "valuation_scope.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PAYLOAD_SHA256
    assert len(raw) == PAYLOAD_BYTES
    payload = load_canonical_payload()
    assert payload is not None
    assert payload["payload_digest"] == PAYLOAD_DIGEST
    assert payload["cards"][0]["illustrative_equity_value"]["raw"] == 4990351298800
    assert payload["cards"][0]["approximate_trailing_earnings_multiple"]["display"] == "37.756x"
    assert payload["cards"][1]["illustrative_equity_value"]["raw"] == 3362640000000
    assert payload["cards"][1]["approximate_trailing_earnings_multiple"]["display"] == "14.862x"
    assert payload["cards"][0]["enterprise_value_estimate"]["reason"] == (
        "cash_debt_clock_mismatch_vs_shares_date"
    )
    assert payload["cards"][0]["historic_equity_value"]["ex_post"] is True
    assert payload["cards"][0]["split_reconciliation"]["empty_export_means"] == "no_splits_detected"
    assert canonical_allowlisted("valuation_scope.json") is not None
    assert canonical_allowlisted("../valuation_scope.json") is None
    assert canonical_allowlisted("fundamentals_comparison.json") is None


def test_route_query_and_scope() -> None:
    status, body = tp.asgi_json("GET", f"/api/research-desk/valuation-scope?as_of={ASOF}")
    assert status == 200 and body["ok"] is True
    assert body["data"]["payload_digest"] == PAYLOAD_DIGEST
    dumped = json.dumps(body)
    assert "D:/" not in dumped and "TradingBot" not in dumped
    status, bad = tp.asgi_json(
        "GET",
        f"/api/research-desk/valuation-scope?as_of={ASOF}&tenant=desk",
    )
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    status, goog = tp.asgi_json(
        "GET",
        f"/api/research-desk/valuation-scope?as_of={ASOF}&ticker=GOOG",
    )
    assert goog["data"]["reason"] == "ticker_outside_scope"
    assert goog["data"]["outside_scope_label"] == "Unknown"
    assert assemble_valuation_scope(as_of="2026-12-28")["reason"] == "as_of_must_be_fixed_cutoff"
    status, prior = tp.asgi_json("GET", f"/api/research-desk/fundamentals-comparison?as_of={ASOF}")
    assert status == 200 and prior["data"]["receipt_count"] == 135
