"""Alphabet YoY operating-income bridge checks. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from pathlib import Path

import test_preview as tp
from alphabet_issuer_static import CANDIDATE_PINS, ISSUER_PIN, load_pinned
from profit_bridge import PAIR_ORDER, assemble_profit_bridge, digest_pairs
from profit_bridge_route import unexpected_query
from rate_driver import assemble_rate_driver
from spread_2s10s import assemble_spread_2s10s

ROOT = Path(__file__).resolve().parent
ASOF = "2026-12-29"
PARENT = Path(r"D:/TradingBot_cio_data_consolidated_20261230")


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


def test_parent_seal_and_pins_unchanged() -> None:
    hold = Path(r"D:/TradingBot_cio_profit_bridge_20261230")
    assert hashlib.sha256((PARENT / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "466975b48bc712d513f7a929b38213120177c6b44598591c9ae6afeebf3101bb"
    )
    assert hashlib.sha256((hold / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "b7c2f6b803282c0dd9e31ef998c959d2495cd808e8cf704d90b085fd32666f4a"
    )
    assert hashlib.sha256((hold / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "edd20b159856cd0211fada3fdd331d9f50e607d1ed71ab4f71aa239c8daf6186"
    )
    goog = load_pinned(CANDIDATE_PINS["GOOG"])
    googl = load_pinned(CANDIDATE_PINS["GOOGL"])
    issuer = load_pinned(ISSUER_PIN)
    assert goog is not None and googl is not None and issuer is not None
    assert goog["rows"] == googl["rows"]
    assert goog["receipt_count"] == 78


def test_eight_pair_identity_and_headline_rounding() -> None:
    payload = assemble_profit_bridge("GOOG", ASOF)
    assert payload["status"] == "ok"
    assert payload["authorized"] is True
    assert payload["pair_count"] == 8
    assert payload["issuer_financials_shared"] is True
    assert [row["fiscal_period"] for row in payload["pairs"]] == [item[0] for item in PAIR_ORDER]
    latest = payload["pairs"][0]
    assert latest["delta_operating_income_usd"] == 9348000000
    assert latest["display"]["delta_operating_income_usd_bn"] == "+9.348"
    assert latest["display"]["revenue_effect_usd_bn"] == "+7.69853"
    assert latest["display"]["margin_effect_usd_bn"] == "+1.64947"
    assert latest["display"]["yoy_revenue_pct"] == "+24.653"
    assert latest["display"]["yoy_operating_income_pct"] == "+29.935"
    assert latest["display"]["margin_change_bp"] == "+129.29"
    q2 = payload["pairs"][1]
    assert q2["delta_operating_income_usd"] == 9499000000
    assert q2["display"]["delta_operating_income_usd_bn"] == "+9.499"
    assert q2["display"]["revenue_effect_usd_bn"] == "+7.57810"
    assert q2["display"]["margin_effect_usd_bn"] == "+1.92090"
    q1 = payload["pairs"][2]
    assert q1["delta_operating_income_usd"] == 9090000000
    assert q1["display"]["delta_operating_income_usd_bn"] == "+9.090"
    assert q1["display"]["revenue_effect_usd_bn"] == "+6.66905"
    assert q1["display"]["margin_effect_usd_bn"] == "+2.42095"
    q4 = payload["pairs"][3]
    assert q4["delta_operating_income_usd"] == 4962000000
    assert q4["display"]["delta_operating_income_usd_bn"] == "+4.962"
    assert q4["display"]["revenue_effect_usd_bn"] == "+5.57322"
    assert q4["display"]["margin_effect_usd_bn"] == "-0.61122"
    assert q4["unaudited_2025q4_revenue"] is True
    assert payload["measured_quarters"] == 12
    for row in payload["pairs"]:
        revenue = Fraction(
            row["revenue_effect_usd"]["numerator"],
            row["revenue_effect_usd"]["denominator"],
        )
        margin = Fraction(
            row["margin_effect_usd"]["numerator"],
            row["margin_effect_usd"]["denominator"],
        )
        assert revenue + margin == row["delta_operating_income_usd"]
        assert row["revenue_current_usd"] > 0 and row["revenue_prior_usd"] > 0
        receipts = row["receipts"]
        assert receipts["current_revenue"] and receipts["prior_revenue"]
        assert receipts["current_operating_income"] and receipts["prior_operating_income"]
    googl = assemble_profit_bridge("GOOGL", ASOF)
    assert googl["payload_digest"] == payload["payload_digest"] == digest_pairs(payload["pairs"])
    assert googl["identity"]["share_class"] == "Class A"
    assert payload["identity"]["share_class"] == "Class C"


def test_rejects_wrong_ticker_date_and_query() -> None:
    assert assemble_profit_bridge("AAPL", ASOF)["reason"] == "ticker_not_reviewed"
    assert assemble_profit_bridge("GOOG", "2026-12-28")["reason"] == "cutoff_mismatch"
    status, body = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-profit-bridge?ticker=GOOG&as_of={ASOF}",
    )
    assert status == 200 and body["data"]["status"] == "ok"
    status, bad = tp.asgi_json(
        "GET",
        "/api/research-desk/alphabet-profit-bridge?ticker=GOOG&as_of=2026-12-29&tenant=desk",
    )
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    assert unexpected_query(_Request([("ticker", "GOOG"), ("ticker", "GOOGL")])) is True
    dumped = json.dumps(bad)
    assert "D:/" not in dumped and "TradingBot" not in dumped


def test_existing_routes_unchanged() -> None:
    status, goog = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of={ASOF}",
    )
    status2, rate = tp.asgi_json("GET", f"/api/research-desk/rate-driver?as_of={ASOF}")
    status3, spread = tp.asgi_json("GET", f"/api/research-desk/spread-2s10s?as_of={ASOF}")
    status4, finance = tp.asgi_json(
        "GET",
        f"/api/research-desk/company-financing?ticker=AAPL&as_of={ASOF}",
    )
    assert status == 200 and goog["data"]["receipt_count"] == 78
    assert status2 == 200 and rate["data"]["n"] == 77
    assert status3 == 200 and spread["data"]["signed_spread"] == "+19 bp"
    assert status4 == 200 and finance["ok"] is True
    assert assemble_rate_driver(ASOF)["n"] == 77
    assert assemble_spread_2s10s(ASOF)["spread_bp"] == 19
