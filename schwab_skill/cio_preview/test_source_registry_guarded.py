"""Final registry consolidation checks. Direct ASGI only."""

from __future__ import annotations

import hashlib
from pathlib import Path

import test_preview as tp
from source_registry_static import (
    PAYLOAD_BYTES,
    PAYLOAD_DIGEST,
    PAYLOAD_SHA256,
    assemble_source_registry,
)

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_macro_cash_complete_20261230")
GUARDED = Path(r"D:/TradingBot_cio_source_registry_guarded_20261230")
ASOF = "2026-12-29"
SOURCE_HASHES = {
    "out/company_profit_bridge/parent_routes/source-coverage.json": (
        "c1c8ac43ca078c165d8c87ec698a599baa7b793068762f8c3c0f3edb97947d9e"
    ),
    "out/screener_leadership/snapshot.json": (
        "c9b7412ba64f6ef74591d79055e81bc5b7c1b46c777e62f055eb3c53733b996c"
    ),
    "out/fundamentals_comparison.json": (
        "dd52bdabf06c3abf08f719ec8519fc7bdd3f6381d0ee53d5f783ea0337022977"
    ),
    "out/macro_valuation/labor-macro.json": (
        "a239df72548221a5643057a34a0f7240e6fd90c67d99d5b8c1ac72743bb91139"
    ),
    "out/inflation_cpi/inflation-cpi.json": (
        "a02857f48bff65d6abac3269f0f5f11866a1598667b4014ff82a01560e3c4555"
    ),
    "out/retail_sales/retail-sales.json": (
        "0bda920c0279041429e7c921453fee1e0c402d505144a3a795f3fa7cce165a3a"
    ),
    "out/valuation_scope.json": (
        "744a250b159bda687509c634250ab7886911cf4ef850ce0357cfd4230b7fe21b"
    ),
    "out/cvx_mount/reconciled-cvx-operating-history.json": (
        "df64d1f086911b541350f59b27360d12b31f7fbdf11515397c8c2ca4b7c58600"
    ),
    "out/ppi_macro/ppi-macro.json": (
        "013297eb9077e659cb26d100b3aa4e8cd4b3d5bdd967a1149c841c49a75efb78"
    ),
    "out/annual_cash_conversion.json": (
        "716fb63dec57495dbc1dd7118c408d5425ba2a6202c043c777fcb119e365674c"
    ),
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_parent_and_guarded_pins_unchanged() -> None:
    assert sha(PARENT / "RELEASE_REPORT.md") == (
        "c28c74a02582834faa422a08be5da808af69c1bc36d0872b58c8e6f1773bab0d"
    )
    assert (PARENT / "RELEASE_REPORT.md").stat().st_size == 7291
    assert sha(PARENT / "SOURCE_MANIFEST.json") == (
        "10becaff0240699543552b759b689634785ceeb139c422a867270bcc42be0666"
    )
    assert (PARENT / "SOURCE_MANIFEST.json").stat().st_size == 3510
    assert sha(GUARDED / "RELEASE_REPORT.md") == (
        "9322b821f02fc86073b15001103db839e4b7e95e25264d48df8e95f336d95ca5"
    )
    assert (GUARDED / "RELEASE_REPORT.md").stat().st_size == 9281
    assert sha(GUARDED / "SOURCE_MANIFEST.json") == (
        "9dc0b0a6ed416075f18169ad20f41b3271508f462639bce7f1e80a62d628662b"
    )
    assert (GUARDED / "SOURCE_MANIFEST.json").stat().st_size == 3414
    assert sha(ROOT / "preview.css") == sha(PARENT / "preview.css")
    assert sha(ROOT / "launch_preview.py") == sha(PARENT / "launch_preview.py")
    assert sha(ROOT / "researchSourceCoverage.js") == sha(PARENT / "researchSourceCoverage.js")
    for relpath, digest in SOURCE_HASHES.items():
        assert sha(ROOT / relpath) == digest
        assert sha(PARENT / relpath) == digest


def test_registry_pin_and_required_labels() -> None:
    raw = (ROOT / "out" / "source_registry.json").read_bytes()
    assert len(raw) == PAYLOAD_BYTES
    assert hashlib.sha256(raw).hexdigest() == PAYLOAD_SHA256
    payload = assemble_source_registry()
    assert payload["schema_id"] == "research_source_registry_v1"
    assert payload["payload_digest"] == PAYLOAD_DIGEST
    assert payload["registered_rows"] == 14
    assert payload["catalog_checked_at"] == "2026-12-30T18:52:58Z"
    assert payload["sources"][0]["retrieval_date"] == "Unknown"
    assert payload["sources"][0]["pit_status"] == (
        "partial historical membership, not PIT certified"
    )
    assert payload["sources"][1]["retrieval_date"] == "Unknown"
    assert payload["sources"][1]["pit_status"] == "partial_membership_not_pit_certified"
    assert payload["sources"][2]["coverage_label"] == "60 input receipts · 8 measured pairs"
    assert payload["sources"][3]["coverage_label"] == "71 input receipts · 8 measured pairs"
    assert payload["sources"][4]["coverage_label"] == "45 input receipts · 0 measured pairs"
    assert payload["sources"][5]["coverage_label"] == (
        "78 input receipts · 12 measured quarters · 8 pairs"
    )
    assert payload["ttm_unique_receipts"] == 135
    assert payload["ttm_receipts_additive"] is False
    assert payload["annual_receipts_additive"] is False
    assert payload["sources"][7]["coverage_label"] == "22 / 23 paired months"
    assert payload["sources"][8]["coverage_label"] == "34 / 35 valid paired months"
    assert payload["sources"][9]["coverage_label"] == "35 / 35 matched months"
    assert payload["sources"][12]["coverage_label"] == "35 / 35 matched months · both series"
    assert payload["sources"][12]["retrieval_date"] == "2026-12-30T19:52:55.719Z"
    assert payload["sources"][13]["coverage_label"] == (
        "3 issuers · 6 full FY rows · 24 original receipts"
    )
    assert payload["ppi_included"] is True
    assert payload["annual_included"] is True
    assert "not presently deployed" not in payload["sources"][7]["note"].lower()
    assert "not on this candidate" not in " ".join(payload["caveats"]).lower()


def test_registry_route_query_and_static() -> None:
    status, body = tp.asgi_json("GET", "/api/research-desk/source-registry")
    assert status == 200 and body["ok"] is True
    assert body["data"]["registered_rows"] == 14
    status, bad = tp.asgi_json("GET", "/api/research-desk/source-registry?as_of=2026-12-29")
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    assert bad["data"]["registered_rows"] == 0
    assert tp.asgi_request("GET", "/researchSourceRegistry.js")["status"] == 200
    assert tp.asgi_request("GET", "/researchSourceRegistry.css")["status"] == 200
    assert tp.asgi_request("GET", "/sourceRegistryCanonical.js")["status"] == 200


def test_comprehensive_routes_unchanged() -> None:
    checks = [
        ("/api/research-desk/source-coverage", lambda data: data["counts"]["sources"] == 16),
        (
            f"/api/research-desk/cached-screener-leadership?as_of={ASOF}",
            lambda data: data["counts"]["accepted_rows"] == 1469,
        ),
        (
            f"/api/research-desk/fundamentals-comparison?as_of={ASOF}",
            lambda data: data["receipt_count"] == 135,
        ),
        (
            f"/api/research-desk/labor-macro?as_of={ASOF}",
            lambda data: data["paired_numeric_months"] == 22,
        ),
        (
            f"/api/research-desk/inflation-cpi?as_of={ASOF}",
            lambda data: data["valid_paired_months"] == 34,
        ),
        (
            f"/api/research-desk/retail-sales?as_of={ASOF}",
            lambda data: data["matched_months"] == 35,
        ),
        (
            f"/api/research-desk/valuation-scope?as_of={ASOF}",
            lambda data: len(data["cards"]) == 2,
        ),
        (
            f"/api/research-desk/reconciled-cvx-operating-history?ticker=CVX&as_of={ASOF}",
            lambda data: data["receipt_count"] == 75,
        ),
        (
            f"/api/research-desk/company-profit-bridge?ticker=AAPL&as_of={ASOF}",
            lambda data: data["pair_count"] == 8,
        ),
        (
            f"/api/research-desk/alphabet-profit-bridge?ticker=GOOG&as_of={ASOF}",
            lambda data: data["pair_count"] == 8,
        ),
        (
            f"/api/research-desk/ppi-macro?as_of={ASOF}",
            lambda data: data["matched_months"] == 35,
        ),
        (
            f"/api/research-desk/annual-cash-conversion?as_of={ASOF}",
            lambda data: data["payload_digest"]
            == "eeee01fae70dfdc9f456568338b07d809dcd7ad56bd6fabf71afaea115155b85",
        ),
    ]
    for url, pred in checks:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        assert pred(body["data"]), url
