"""Alphabet issuer mount candidate: static pins, query rejection, identity."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import test_preview as tp
from alphabet_issuer_route import unexpected_query
from alphabet_issuer_static import (
    CANDIDATE_PINS,
    ISSUER_PIN,
    build_alphabet_issuer,
    candidate_schema_ok,
    load_pinned,
)

ROOT = Path(__file__).resolve().parent
ASOF = "2026-12-29"
PARENT = Path(r"D:/TradingBot_cio_operator_final_20261230")
SUPPLEMENT = Path(r"D:/TradingBot_public_alphabet_supplement_20261230")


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


def test_static_pins_and_identity() -> None:
    goog = load_pinned(CANDIDATE_PINS["GOOG"])
    googl = load_pinned(CANDIDATE_PINS["GOOGL"])
    issuer = load_pinned(ISSUER_PIN)
    assert goog is not None and googl is not None and issuer is not None
    assert candidate_schema_ok(goog, "GOOG")
    assert candidate_schema_ok(googl, "GOOGL")
    assert goog["identity"]["share_class"] == "Class C"
    assert googl["identity"]["share_class"] == "Class A"
    assert goog["identity"]["cik"] == googl["identity"]["cik"] == "0001652044"
    served = build_alphabet_issuer("GOOG", ASOF)
    assert served["ticker"] == "GOOG"
    assert served["receipt_count"] == 78
    q4 = next(row for row in served["rows"] if row["period_end"] == "2025-12-31")
    assert q4["revenue_usd"] == 113828000000
    assert q4["receipts"]["revenue_usd"][0]["receipt_type"] == (
        "issuer_8k_ex99_1_unaudited"
    )
    unknown = [row for row in served["rows"] if row["debt_status"] == "unknown"]
    assert len(unknown) == 4
    assert all(row["debt_usd"] is None for row in unknown)


def test_query_rejected_before_disk() -> None:
    assert unexpected_query(_Request([("ticker", "GOOG"), ("tenant", "x")])) is True
    assert unexpected_query(_Request([("ticker", "GOOG"), ("ticker", "GOOGL")])) is True
    assert unexpected_query(_Request([("ticker", "GOOG"), ("as_of", ASOF)])) is False
    status, body = tp.asgi_json(
        "GET",
        "/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&tenant=desk",
    )
    assert status == 200
    assert body["data"]["reason"] == "unexpected_query_parameter"
    assert "out" not in json.dumps(body)
    assert "alphabet" not in json.dumps(body).lower() or body["data"]["rows"] == []
    status, body = tp.asgi_json(
        "GET",
        "/api/research-desk/alphabet-issuer-financing?ticker=GOOG&ticker=GOOGL",
    )
    assert body["data"]["reason"] == "unexpected_query_parameter"


def test_routes_identity_and_closed_inputs() -> None:
    status, goog = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of={ASOF}",
    )
    status2, googl = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-issuer-financing?ticker=GOOGL&as_of={ASOF}",
    )
    assert status == 200 and status2 == 200
    assert goog["data"]["identity"]["share_class"] == "Class C"
    assert googl["data"]["identity"]["share_class"] == "Class A"
    assert goog["data"]["ticker"] != googl["data"]["ticker"]
    assert (
        goog["data"]["rows"][3]["revenue_usd"]
        == googl["data"]["rows"][3]["revenue_usd"]
    )
    status, bad = tp.asgi_json(
        "GET",
        "/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of=2026-12-28",
    )
    assert bad["data"]["reason"] == "cutoff_mismatch"
    status, missing = tp.asgi_json(
        "GET",
        "/api/research-desk/alphabet-issuer-operating-history?ticker=AAPL",
    )
    assert missing["data"]["reason"] == "ticker_not_reviewed"
    dumped = json.dumps(missing)
    assert "D:/" not in dumped and "D:\\" not in dumped
    assert "Traceback" not in dumped


def test_parent_and_supplement_seals_unchanged() -> None:
    import hashlib

    def sha(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    assert sha(PARENT / "RELEASE_REPORT.md") == (
        "5078e89bdba3f052e72a5a756b59c63dcf8063b951df60b2f466f2f509523544"
    )
    assert sha(PARENT / "SOURCE_MANIFEST.json") == (
        "1109c25422a4fbd96f638ccdd6ba8cf32797d30e57f232ccd2162d4bcdbfde3e"
    )
    assert sha(SUPPLEMENT / "RELEASE_REPORT.md") == (
        "37e0ecb92c503c7d1825fe13425e98990bef7506b2e718373a4716d543d87364"
    )
    assert sha(SUPPLEMENT / "SOURCE_MANIFEST.json") == (
        "109bd1178a86928efb147845ed02b8d815b01ae289c9076f56c4fa9f480ab481"
    )
    assert (
        sha(ROOT / "out" / "alphabet" / "candidate-GOOG.json")
        == (CANDIDATE_PINS["GOOG"]["sha256"])
    )
    assert sha(ROOT / "researchCompanyFinancing.js") == sha(
        PARENT / "researchCompanyFinancing.js"
    )


def test_existing_googl_partial_route_unchanged() -> None:
    status, body = tp.asgi_json(
        "GET",
        f"/api/research-desk/candidate-company-operating-history?ticker=GOOGL&as_of={ASOF}",
    )
    assert status == 200 and body["ok"] is True
    assert body["data"]["ticker"] == "GOOGL"
    parent = json.loads(
        (ROOT / "out" / "alphabet_mount" / "parent-googl-candidate.json").read_text(
            encoding="utf-8"
        )
    )
    volatile = {
        "elapsed_ms",
        "elapsed_sec",
        "audited_at",
        "checked_at",
        "last_check",
        "session_clock_now_et",
    }

    def drop(payload: object) -> object:
        if isinstance(payload, dict):
            return {
                key: drop(value)
                for key, value in payload.items()
                if key not in volatile
            }
        if isinstance(payload, list):
            return [drop(item) for item in payload]
        return payload

    assert drop(body) == drop(parent)


def test_unsafe_url_and_static_allowlist() -> None:
    response = tp.asgi_request(
        "GET",
        "/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG/../GOOGL",
    )
    payload = json.loads(str(response["text"]))
    assert payload["data"]["status"] in {"invalid", "unavailable"}
    static = tp.asgi_request("GET", "/out/alphabet/candidate-GOOG.json")
    assert int(static["status"]) == 404
    traversal = tp.asgi_request("GET", "/researchAlphabetIssuer.js/../preview_app.py")
    assert int(traversal["status"]) in {404, 400}


@pytest.mark.parametrize("ticker", ["GOOG", "GOOGL"])
def test_no_cross_class_payload(ticker: str) -> None:
    other = "GOOGL" if ticker == "GOOG" else "GOOG"
    served = build_alphabet_issuer(ticker, ASOF)
    assert served["ticker"] == ticker
    assert served["identity"]["ticker"] == ticker
    assert served["paired_ticker"] == other
    assert served["existing_googl_partial_route_replaced"] is False
