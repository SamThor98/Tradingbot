"""Static TTM comparison mount checks. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from fundamentals_comparison_static import (
    PAYLOAD_BYTES,
    PAYLOAD_DIGEST,
    PAYLOAD_SHA256,
    assemble_fundamentals_comparison,
    canonical_allowlisted,
    load_canonical_payload,
)

ROOT = Path(__file__).resolve().parent
ASOF = "2026-12-29"
PARENT = Path(r"D:/TradingBot_cio_profit_bridge_verified_20261230")
SCOPE = Path(r"D:/TradingBot_cio_profit_bridge_scope_guarded_20261230")
LEAD = Path(r"D:/TradingBot_cio_screener_leadership_guarded_20261230")
FUND = Path(r"D:/TradingBot_cio_fundamentals_comparison_20261230")


def test_parent_and_approved_delta_seals_unchanged() -> None:
    assert hashlib.sha256((PARENT / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "65af6a61df290ad2002f8d0f4c0d0afaa9ac3bc9d1eff1dce45924bdbcd2360c"
    )
    assert hashlib.sha256((PARENT / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "a32595d4981f2b8f323fd22e9a912cc9feb04d51ee7f0b4a8417c115cac70da0"
    )
    assert hashlib.sha256((SCOPE / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "e7688f61bf1e5915b523298db6b491f272c4f96d1d1317db13265e2dd588edea"
    )
    assert hashlib.sha256((SCOPE / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "f13d140429f6ed3ff98f21fee3c957b4332dc6779c62697fe4d022f38143d290"
    )
    assert hashlib.sha256((LEAD / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "5486200dd6395899c308597a5fc516cd77caf0f1349e493aa34d6342c794864c"
    )
    assert hashlib.sha256((LEAD / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "2ed88d00550a6a731075037099f7aa76875f1fecc02ce76de301b6caeda0e311"
    )
    assert hashlib.sha256((FUND / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "69619a39c21ee118710a50af06aafe5d91d51432befd247b0c0111dc1b26b282"
    )
    assert hashlib.sha256((FUND / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "b6de8317b30f46d4c84cea6101e8d3e7a74f486c96704832da45708c63c35610"
    )
    raw = (ROOT / "out" / "fundamentals_comparison.json").read_bytes()
    assert len(raw) == PAYLOAD_BYTES
    assert hashlib.sha256(raw).hexdigest() == PAYLOAD_SHA256
    assert hashlib.sha256((FUND / "out" / "fundamentals_comparison.json").read_bytes()).hexdigest() == PAYLOAD_SHA256


def test_static_loader_serves_exact_canonical() -> None:
    path = canonical_allowlisted("fundamentals_comparison.json")
    assert path is not None
    assert canonical_allowlisted("../fundamentals_comparison.json") is None
    payload = load_canonical_payload()
    assert payload is not None
    assert payload["payload_digest"] == PAYLOAD_DIGEST
    assert payload["receipt_count"] == 135
    aapl, nvda, alphabet = payload["rows"]
    assert aapl["current_ttm"]["revenue"]["raw"] == 478834000000
    assert aapl["current_ttm"]["operating_income"]["raw"] == 158063000000
    assert aapl["current_ttm"]["operating_margin"]["display"] == "+33.010%"
    assert nvda["current_ttm"]["revenue"]["raw"] == 361807000000
    assert nvda["current_ttm"]["operating_income"]["raw"] == 239089000000
    assert nvda["current_ttm"]["operating_margin"]["display"] == "+66.082%"
    assert alphabet["current_ttm"]["revenue"]["raw"] == 471097000000
    assert alphabet["current_ttm"]["operating_income"]["raw"] == 156976000000
    assert alphabet["current_ttm"]["operating_margin"]["display"] == "+33.321%"
    assert alphabet["current_ttm"]["days"] == 365
    assert alphabet["previous_ttm"]["revenue"]["status"] == "unknown"
    assert alphabet["yoy_ttm_revenue"]["status"] == "unknown"
    assert alphabet["operating_margin_delta"]["status"] == "unknown"
    assert alphabet["current_ttm"]["revenue"]["reason"] == "direct_unaudited_8k_ex99_1"
    served = assemble_fundamentals_comparison(as_of=ASOF)
    assert served == payload


def test_route_and_scope_and_no_path_leak() -> None:
    status, body = tp.asgi_json(
        "GET",
        f"/api/research-desk/fundamentals-comparison?as_of={ASOF}",
    )
    assert status == 200 and body["ok"] is True
    assert body["data"]["receipt_count"] == 135
    assert body["data"]["rows"][0]["current_ttm"]["revenue"]["display"] == "+478.834"
    dumped = json.dumps(body)
    assert "D:/" not in dumped and "TradingBot" not in dumped
    status, goog = tp.asgi_json(
        "GET",
        f"/api/research-desk/fundamentals-comparison?as_of={ASOF}&ticker=GOOG",
    )
    assert status == 200 and goog["data"]["payload_digest"] == PAYLOAD_DIGEST
    status, cvx = tp.asgi_json(
        "GET",
        f"/api/research-desk/fundamentals-comparison?as_of={ASOF}&ticker=CVX",
    )
    assert cvx["data"]["reason"] == "ticker_outside_scope"
    assert cvx["data"]["outside_scope_label"] == "Unknown"
    status, bad = tp.asgi_json(
        "GET",
        f"/api/research-desk/fundamentals-comparison?as_of={ASOF}&tenant=desk",
    )
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    status, lead = tp.asgi_json(
        "GET",
        f"/api/research-desk/cached-screener-leadership?as_of={ASOF}",
    )
    assert status == 200 and lead["data"]["status"] in {"ok", "partial"}
    assert lead["data"]["counts"]["accepted_rows"] == 1469
    assert lead["data"]["counts"]["rejected_rows"] == 28
