"""Comprehensive research-complete mount checks. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from cvx_reconciled_static import PIN_BYTES, PIN_SHA256, assemble_cvx_reconciled
from retail_sales import RAW_SHA256, assemble_retail_sales

ROOT = Path(__file__).resolve().parent
ASOF = "2026-12-29"
PARENT = Path(r"D:/TradingBot_cio_macro_valuation_consolidated_20261230")
COMPLETE = Path(r"D:/TradingBot_cio_research_complete_20261230")
VISUAL = Path(r"D:/TradingBot_cio_research_expansion_visual_fixed_20261230")
CVX = Path(r"D:/TradingBot_cio_cvx_mount_mobile_20261230")
RETAIL = Path(r"D:/TradingBot_cio_retail_macro_mount_20261230")
MATRIX = Path(r"D:/TradingBot_cio_operator_matrix_20261230")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_parent_and_approved_delta_seals_unchanged() -> None:
    assert _sha(PARENT / "RELEASE_REPORT.md") == (
        "51e434f3c12dcf76bfdfa3b1af47d1a423c3301dcc464ce99aaa8bc6955d8ab2"
    )
    assert (PARENT / "RELEASE_REPORT.md").stat().st_size == 9172
    assert _sha(PARENT / "SOURCE_MANIFEST.json") == (
        "66009fbda740f0a84cf0ca5cb0a3936b9de1a681e4f18cca07a8abeed652c168"
    )
    assert (PARENT / "SOURCE_MANIFEST.json").stat().st_size == 5275
    assert _sha(VISUAL / "RELEASE_REPORT.md") == (
        "4371332e3bc7c65474614e0d6e7b9bfefe0f8a9fc48bdcf16adf2499729b19cc"
    )
    assert (VISUAL / "RELEASE_REPORT.md").stat().st_size == 6152
    assert _sha(VISUAL / "SOURCE_MANIFEST.json") == (
        "c7bd9dbe9412e4a195431ee95421866d97adce04c96614930f6ce3d90936debf"
    )
    assert (VISUAL / "SOURCE_MANIFEST.json").stat().st_size == 3074
    assert _sha(CVX / "RELEASE_REPORT.md") == (
        "5bc26ad85884d324f6acf87177e895ef349ea26ad5883525f4af42004888796b"
    )
    assert (CVX / "RELEASE_REPORT.md").stat().st_size == 4565
    assert _sha(CVX / "SOURCE_MANIFEST.json") == (
        "1157ebbf73a799cb5c59cf38d9d0fa4e5188d1eaf2d6875dbbc910ff2a9a3831"
    )
    assert (CVX / "SOURCE_MANIFEST.json").stat().st_size == 4747
    assert _sha(RETAIL / "RELEASE_REPORT.md") == (
        "4a431ea0bb23a7cf61cd9a59e7c5202ca50ea5599fc47ed14f70ae72bd4ef8d4"
    )
    assert (RETAIL / "RELEASE_REPORT.md").stat().st_size == 5378
    assert _sha(RETAIL / "SOURCE_MANIFEST.json") == (
        "2ff564cb396454eedcb2b5ccfc5c88a9d5375a01355e0aad20b123cc9ef94758"
    )
    assert (RETAIL / "SOURCE_MANIFEST.json").stat().st_size == 3922
    assert _sha(MATRIX / "RELEASE_REPORT.md") == (
        "7337d7ce83f882b6a6f00df589a37da545d7e453d44da8fd82538c0e6d2903a2"
    )
    assert (MATRIX / "RELEASE_REPORT.md").stat().st_size == 7630
    assert _sha(MATRIX / "SOURCE_MANIFEST.json") == (
        "dcfcf97665ee516dc103adfac2a369c2c7e6866bb3936cf74a21a9349e84768b"
    )
    assert (MATRIX / "SOURCE_MANIFEST.json").stat().st_size == 2545
    assert _sha(PARENT / "preview.js") == (
        "d66ccddd28bbfdc16f693ec0b7d68d45197c4e3d904f33926a890c4498123555"
    )
    assert _sha(PARENT / "preview_app.py") == (
        "e3387d5c965775e6058caf711b55e54ad257ed62aa002428768a99202542eb2d"
    )
    assert _sha(PARENT / "index.html") == (
        "cffaaaee750a4804e10320235e9f475cef5ac9a9a34b462827ac07a21f41290e"
    )
    assert _sha(COMPLETE / "RELEASE_REPORT.md") == (
        "2fc25146542e66d1b09cc04a2b7e2b6aaca429848bd3c93c9980a68f5296ac48"
    )
    assert (COMPLETE / "RELEASE_REPORT.md").stat().st_size == 9474
    assert _sha(COMPLETE / "SOURCE_MANIFEST.json") == (
        "f421630d60f9e056a4c8843e0fd08bbfc0720fe35abad4cdf9c2c8590d49f42c"
    )
    assert (COMPLETE / "SOURCE_MANIFEST.json").stat().st_size == 5400
    assert _sha(ROOT / "preview.js") == _sha(COMPLETE / "preview.js")
    assert _sha(ROOT / "preview_app.py") == _sha(COMPLETE / "preview_app.py")
    assert _sha(ROOT / "index.html") == _sha(COMPLETE / "index.html")


def test_ttm_overlay_and_payload_pins() -> None:
    assert _sha(ROOT / "researchFundamentalsComparison.js") == (
        "6a74d86923388de04a5b209d80035471a2a3b8e72303618df0fb65f3183596f7"
    )
    assert (ROOT / "researchFundamentalsComparison.js").stat().st_size == 139354
    assert _sha(ROOT / "researchFundamentalsComparison.css") == (
        "e5650b493e2e96ab9a42942b8e9c7b79804f86e780caef3f62504ae94e3efea9"
    )
    assert (ROOT / "researchFundamentalsComparison.css").stat().st_size == 4130
    assert _sha(ROOT / "out" / "cvx" / "cvx_reconciled_result.json") == PIN_SHA256
    assert (
        ROOT / "out" / "cvx" / "cvx_reconciled_result.json"
    ).stat().st_size == PIN_BYTES
    assert _sha(ROOT / "data" / "census_retail" / "adv44X72.raw.bin") == RAW_SHA256
    assert _sha(ROOT / "out" / "valuation_scope.json") == (
        "744a250b159bda687509c634250ab7886911cf4ef850ce0357cfd4230b7fe21b"
    )
    assert _sha(CVX / "cvx_reconciled_static.py") == _sha(
        ROOT / "cvx_reconciled_static.py"
    )
    assert _sha(RETAIL / "retail_sales.py") == _sha(ROOT / "retail_sales.py")
    assert _sha(RETAIL / "researchRetailSales.js") == _sha(
        ROOT / "researchRetailSales.js"
    )


def test_cvx_and_retail_routes() -> None:
    cvx = assemble_cvx_reconciled("CVX", ASOF)
    assert cvx["status"] == "ok"
    assert cvx["receipt_count"] == 75
    status, body = tp.asgi_json(
        "GET",
        f"/api/research-desk/reconciled-cvx-operating-history?ticker=CVX&as_of={ASOF}",
    )
    assert status == 200 and body["ok"] is True
    assert body["data"]["receipt_count"] == 75
    dumped = json.dumps(body)
    assert "D:/" not in dumped and "TradingBot" not in dumped
    status, bad = tp.asgi_json(
        "GET",
        "/api/research-desk/reconciled-cvx-operating-history"
        "?ticker=CVX&as_of=2026-12-29&tenant=desk",
    )
    assert bad["data"]["reason"] == "unexpected_query_parameter"

    retail = assemble_retail_sales(ASOF)
    assert retail["status"] == "ok"
    assert retail["latest"]["sales_billions_usd"] == "748.738"
    status, body = tp.asgi_json("GET", f"/api/research-desk/retail-sales?as_of={ASOF}")
    assert status == 200 and body["ok"] is True
    assert body["data"]["latest"]["sales_billions_usd"] == "748.738"
    status, bad = tp.asgi_json(
        "GET",
        "/api/research-desk/retail-sales?as_of=2026-12-29&tenant=desk",
    )
    assert bad["data"]["reason"] == "unexpected_query_parameter"

    status, fund = tp.asgi_json(
        "GET",
        f"/api/research-desk/fundamentals-comparison?as_of={ASOF}",
    )
    assert status == 200 and fund["data"]["receipt_count"] == 135
    status, labor = tp.asgi_json("GET", f"/api/research-desk/labor-macro?as_of={ASOF}")
    assert labor["data"]["unemployment_pct"] == "4.0"
    status, val = tp.asgi_json(
        "GET", f"/api/research-desk/valuation-scope?as_of={ASOF}"
    )
    assert val["data"]["cards"][0]["illustrative_equity_value"]["raw"] == 4990351298800
