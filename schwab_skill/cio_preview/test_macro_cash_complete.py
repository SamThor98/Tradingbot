"""PPI and annual-cash consolidation checks. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import annual_cash_conversion_static as annual_static
import test_preview as tp
from annual_cash_conversion_route import unexpected_query as annual_unexpected_query
from ppi_macro import RAW_SHA256, RECEIPT_SHA256, assemble_ppi_macro, load_all_pins
from ppi_macro_route import unexpected_query as ppi_unexpected_query

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_research_complete_nav_fixed_20261230")
PPI = Path(r"D:/TradingBot_cio_ppi_macro_mount_20261230")
CASH = Path(r"D:/TradingBot_cio_annual_cash_mount_20261230")
ASOF = "2026-12-29"
DATA = ROOT / "data" / "bls_ppi"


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


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_parent_and_delta_seals_unchanged() -> None:
    assert _sha(PARENT / "RELEASE_REPORT.md") == (
        "a3d5560711f6270a6948f08e2ca4ef5f00500fd6b5fc3807a298a3dd0c252e4e"
    )
    assert (PARENT / "RELEASE_REPORT.md").stat().st_size == 5622
    assert _sha(PARENT / "SOURCE_MANIFEST.json") == (
        "362dd4fb522f63f9b545335f7bf05a6e1977002889314bd8a0b03c1db51e3f06"
    )
    assert (PARENT / "SOURCE_MANIFEST.json").stat().st_size == 2990
    assert _sha(PPI / "RELEASE_REPORT.md") == (
        "e3acba2fc76e0d7188361383c30340ac15150b3feb45c214a46f30f8ff1304b5"
    )
    assert (PPI / "RELEASE_REPORT.md").stat().st_size == 5646
    assert _sha(PPI / "SOURCE_MANIFEST.json") == (
        "c0720b06ce43e881ad848e3d81984be37445535de9faa3c03b402afb5f3d6caf"
    )
    assert (PPI / "SOURCE_MANIFEST.json").stat().st_size == 3932
    assert _sha(CASH / "RELEASE_REPORT.md") == (
        "821e8995730e0fcb4f4ac5ca4c7d5d38bff8b7cd50f4f46f49fdcb5c93986f0b"
    )
    assert (CASH / "RELEASE_REPORT.md").stat().st_size == 4007
    assert _sha(CASH / "SOURCE_MANIFEST.json") == (
        "eba9acde674c895ea094f1df160fa472b3ecb387fc69919691545361c45b9189"
    )
    assert (CASH / "SOURCE_MANIFEST.json").stat().st_size == 2766
    assert _sha(ROOT / "preview.css") == _sha(PARENT / "preview.css")
    assert _sha(ROOT / "researchOperatorNavigation.css") == _sha(
        PARENT / "researchOperatorNavigation.css"
    )
    assert _sha(ROOT / "researchCvxReconciledHistory.css") == _sha(
        PARENT / "researchCvxReconciledHistory.css"
    )
    assert _sha(ROOT / "researchFundamentalsComparison.js") == _sha(
        PARENT / "researchFundamentalsComparison.js"
    )


def test_ppi_originals_and_route() -> None:
    assert load_all_pins() is not None
    assert sorted(path.name for path in DATA.iterdir()) == [
        "PUBLIC_RECEIPT.json",
        "bls_timeseries_raw.bin",
    ]
    assert _sha(DATA / "bls_timeseries_raw.bin") == RAW_SHA256
    assert (DATA / "bls_timeseries_raw.bin").stat().st_size == 7338
    assert _sha(DATA / "PUBLIC_RECEIPT.json") == RECEIPT_SHA256
    payload = assemble_ppi_macro(ASOF)
    assert payload["status"] == "ok"
    assert payload["latest"]["final_demand_index"] == "159.731"
    assert payload["latest"]["core_index"] == "145.355"
    assert payload["latest"]["final_demand_mom_pct"] == "-0.12505393"
    assert payload["latest"]["core_mom_pct"] == "+0.35625764"
    assert payload["latest"]["final_demand_sa_yoy_pct"] == "+5.74430336"
    assert payload["latest"]["core_sa_yoy_pct"] == "+4.89341435"
    assert payload["bases_differ"] is True
    assert payload["computed_sa_yoy_not_published_nsa_yoy"] is True
    dumped = json.dumps(payload)
    assert "cookie" not in dumped.lower()
    assert "D:/" not in dumped and "TradingBot" not in dumped
    status, body = tp.asgi_json("GET", f"/api/research-desk/ppi-macro?as_of={ASOF}")
    assert status == 200 and body["ok"] is True
    assert body["data"]["payload_digest"] == (
        "0c48610f218e5c12965687a3114c1e5eabdc3655065c47ed6ca6810a531ffffe"
    )
    status, bad = tp.asgi_json(
        "GET", "/api/research-desk/ppi-macro?as_of=2026-12-29&tenant=desk"
    )
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    status, dup = tp.asgi_json(
        "GET", "/api/research-desk/ppi-macro?as_of=2026-12-29&as_of=2026-12-29"
    )
    assert dup["data"]["reason"] == "unexpected_query_parameter"
    assert ppi_unexpected_query(_Request([("as_of", ASOF), ("tenant", "desk")])) is True


def test_annual_cash_route_and_receipts() -> None:
    raw = (ROOT / "out" / "annual_cash_conversion.json").read_bytes()
    assert (
        _sha(ROOT / "out" / "annual_cash_conversion.json")
        == annual_static.PAYLOAD_SHA256
    )
    assert len(raw) == annual_static.PAYLOAD_BYTES
    payload = json.loads(raw.decode("utf-8"))
    receipts = 0

    def walk(value: object) -> None:
        nonlocal receipts
        if isinstance(value, dict):
            if "accn" in value and "filed" in value:
                receipts += 1
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(payload)
    assert receipts == 24
    status, body = tp.asgi_json(
        "GET", f"/api/research-desk/annual-cash-conversion?as_of={ASOF}"
    )
    assert status == 200 and body["ok"] is True
    assert body["data"]["payload_digest"] == annual_static.PAYLOAD_DIGEST
    assert body["data"]["issuers"][1]["current"]["capex"]["tag"] == (
        "PaymentsToAcquireProductiveAssets"
    )
    assert body["data"]["issuers"][2]["comparison"]["reason"] == "fy_duration_mismatch"
    status, missing = tp.asgi_json("GET", "/api/research-desk/annual-cash-conversion")
    assert missing["data"]["reason"] == "unexpected_query_parameter"
    status, extra = tp.asgi_json(
        "GET",
        "/api/research-desk/annual-cash-conversion?as_of=2026-12-29&tenant=desk",
    )
    assert extra["data"]["reason"] == "unexpected_query_parameter"
    status, outside = tp.asgi_json(
        "GET",
        "/api/research-desk/annual-cash-conversion?as_of=2026-12-29&ticker=MSFT",
    )
    assert outside["data"]["status"] == "unavailable"
    assert outside["data"]["outside_scope_label"] == "Unknown"
    assert annual_unexpected_query(_Request([])) is True
    dumped = json.dumps(body)
    assert "D:/" not in dumped and "TradingBot" not in dumped


def test_static_allowlist_and_path_tamper() -> None:
    for path in (
        "/researchPpiMacro.js",
        "/researchPpiMacro.css",
        "/ppiMacroCanonical.js",
        "/researchAnnualCashConversion.js",
        "/researchAnnualCashConversion.css",
        "/annualCashConversionCanonical.js",
    ):
        response = tp.asgi_request("GET", path)
        assert response["status"] == 200, path
        disk = (ROOT / path.lstrip("/")).read_bytes().replace(b"\r\n", b"\n")
        served = bytes(response["body"]).replace(b"\r\n", b"\n")
        assert served == disk, path
    assert (
        tp.asgi_request("GET", "/data/bls_ppi/bls_timeseries_raw.bin")["status"] == 404
    )
    assert tp.asgi_request("GET", "/../preview.js")["status"] == 404
    assert (
        tp.asgi_request("GET", "/researchPpiMacro.js/../preview_app.py")["status"]
        == 404
    )
    api_paths = [
        item
        for item in tp.preview_app.SAFE_GET_PATHS
        if item.startswith("/api/research-desk/")
    ]
    assert "/api/research-desk/ppi-macro" in api_paths
    assert "/api/research-desk/annual-cash-conversion" in api_paths
    assert "/api/research-desk/source-registry" in api_paths
    assert len(api_paths) == 38
