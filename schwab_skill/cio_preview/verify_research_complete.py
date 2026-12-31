"""44-route parity plus labor, CPI, valuation, CVX, and retail. Direct ASGI."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import test_preview as tp

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_macro_valuation_consolidated_20261230")
COMPLETE = Path(r"D:/TradingBot_cio_research_complete_20261230")
VISUAL = Path(r"D:/TradingBot_cio_research_expansion_visual_fixed_20261230")
CVX = Path(r"D:/TradingBot_cio_cvx_mount_mobile_20261230")
RETAIL = Path(r"D:/TradingBot_cio_retail_macro_mount_20261230")
MATRIX = Path(r"D:/TradingBot_cio_operator_matrix_20261230")
OUT = ROOT / "out" / "research_complete"
PARENT_ROUTES = ROOT / "out" / "macro_valuation" / "parent_routes"
ASOF = "2026-12-29"
VOLATILE = frozenset(
    {
        "elapsed_ms",
        "elapsed_sec",
        "audited_at",
        "checked_at",
        "last_check",
        "session_clock_now_et",
    }
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def drop(payload: object, keys: frozenset[str]) -> object:
    if isinstance(payload, dict):
        return {
            key: drop(value, keys) for key, value in payload.items() if key not in keys
        }
    if isinstance(payload, list):
        return [drop(item, keys) for item in payload]
    return payload


def route_name(url: str) -> str:
    stem = url.split("?")[0].split("/")[-1]
    query = url.split("?", 1)[1] if "?" in url else ""
    safe = query.replace("&", "_").replace("=", "-").replace(",", "-")
    return f"{stem}__{safe}.json" if safe else f"{stem}.json"


def first_expansion_urls() -> list[str]:
    from test_preview_driver_cache import ROUTES
    from verify_alphabet_mount import FINANCING, SEMICAP

    live_urls = list(ROUTES)
    live_urls.append("/api/research-desk/earnings-calendar")
    for name in SEMICAP:
        live_urls.append(
            "/api/research-desk/candidate-company-operating-history"
            f"?ticker={name}&as_of={ASOF}"
        )
    for ticker in FINANCING:
        live_urls.append(f"/api/research-desk/company-financing?ticker={ticker}")
    live_urls.extend(
        [
            f"/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of={ASOF}",
            f"/api/research-desk/alphabet-issuer-financing?ticker=GOOGL&as_of={ASOF}",
            f"/api/research-desk/rate-driver?as_of={ASOF}",
            f"/api/research-desk/spread-2s10s?as_of={ASOF}",
            f"/api/research-desk/alphabet-profit-bridge?ticker=GOOG&as_of={ASOF}",
            f"/api/research-desk/company-profit-bridge?ticker=AAPL&as_of={ASOF}",
            f"/api/research-desk/company-profit-bridge?ticker=NVDA&as_of={ASOF}",
            f"/api/research-desk/company-profit-bridge?ticker=CVX&as_of={ASOF}",
            f"/api/research-desk/cached-screener-leadership?as_of={ASOF}",
            f"/api/research-desk/fundamentals-comparison?as_of={ASOF}",
        ]
    )
    return live_urls


def main() -> None:
    if sha(PARENT / "RELEASE_REPORT.md") != (
        "51e434f3c12dcf76bfdfa3b1af47d1a423c3301dcc464ce99aaa8bc6955d8ab2"
    ):
        raise SystemExit("macro valuation report changed")
    if sha(PARENT / "SOURCE_MANIFEST.json") != (
        "66009fbda740f0a84cf0ca5cb0a3936b9de1a681e4f18cca07a8abeed652c168"
    ):
        raise SystemExit("macro valuation manifest changed")
    if sha(COMPLETE / "RELEASE_REPORT.md") != (
        "2fc25146542e66d1b09cc04a2b7e2b6aaca429848bd3c93c9980a68f5296ac48"
    ):
        raise SystemExit("comprehensive report changed")
    if sha(COMPLETE / "SOURCE_MANIFEST.json") != (
        "f421630d60f9e056a4c8843e0fd08bbfc0720fe35abad4cdf9c2c8590d49f42c"
    ):
        raise SystemExit("comprehensive manifest changed")
    if sha(ROOT / "preview.js") != sha(COMPLETE / "preview.js"):
        raise SystemExit("preview.js changed")
    if sha(ROOT / "preview_app.py") != sha(COMPLETE / "preview_app.py"):
        raise SystemExit("preview_app.py changed")
    if sha(ROOT / "index.html") != sha(COMPLETE / "index.html"):
        raise SystemExit("index.html changed")
    if sha(VISUAL / "RELEASE_REPORT.md") != (
        "4371332e3bc7c65474614e0d6e7b9bfefe0f8a9fc48bdcf16adf2499729b19cc"
    ):
        raise SystemExit("visual-fixed report changed")
    if sha(CVX / "RELEASE_REPORT.md") != (
        "5bc26ad85884d324f6acf87177e895ef349ea26ad5883525f4af42004888796b"
    ):
        raise SystemExit("cvx mobile report changed")
    if sha(RETAIL / "RELEASE_REPORT.md") != (
        "4a431ea0bb23a7cf61cd9a59e7c5202ca50ea5599fc47ed14f70ae72bd4ef8d4"
    ):
        raise SystemExit("retail report changed")
    if sha(MATRIX / "RELEASE_REPORT.md") != (
        "7337d7ce83f882b6a6f00df589a37da545d7e453d44da8fd82538c0e6d2903a2"
    ):
        raise SystemExit("operator matrix report changed")
    if sha(ROOT / "researchFundamentalsComparison.js") != (
        "6a74d86923388de04a5b209d80035471a2a3b8e72303618df0fb65f3183596f7"
    ):
        raise SystemExit("ttm js overlay mismatch")
    if sha(ROOT / "researchFundamentalsComparison.css") != (
        "e5650b493e2e96ab9a42942b8e9c7b79804f86e780caef3f62504ae94e3efea9"
    ):
        raise SystemExit("ttm css overlay mismatch")

    live_urls = first_expansion_urls()
    if len(live_urls) != 44:
        raise SystemExit(f"expected 44 routes, got {len(live_urls)}")
    if not PARENT_ROUTES.exists():
        raise SystemExit("parent route dump missing")
    mismatches = []
    compared = 0
    original_39 = live_urls[:39]
    for url in live_urls:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        parent = json.loads(
            (PARENT_ROUTES / route_name(url)).read_text(encoding="utf-8")
        )
        compared += 1
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)

    new_urls = [
        f"/api/research-desk/labor-macro?as_of={ASOF}",
        f"/api/research-desk/inflation-cpi?as_of={ASOF}",
        f"/api/research-desk/valuation-scope?as_of={ASOF}",
        f"/api/research-desk/reconciled-cvx-operating-history?ticker=CVX&as_of={ASOF}",
        f"/api/research-desk/retail-sales?as_of={ASOF}",
        f"/api/research-desk/rate-driver?as_of={ASOF}",
        f"/api/research-desk/spread-2s10s?as_of={ASOF}",
        f"/api/research-desk/fundamentals-comparison?as_of={ASOF}",
    ]
    sizes = {}
    first = {}
    OUT.mkdir(parents=True, exist_ok=True)
    for url in new_urls:
        started = time.perf_counter()
        status, body = tp.asgi_json("GET", url)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
        assert status == 200 and body["ok"] is True, url
        encoded = json.dumps(body, separators=(",", ":")).encode("utf-8")
        sizes[url] = len(encoded)
        first[url] = elapsed_ms
        dumped = json.dumps(body)
        if "D:/" in dumped or "TradingBot" in dumped:
            raise SystemExit(f"path leaked {url}")
        (OUT / route_name(url)).write_text(json.dumps(body) + "\n", encoding="utf-8")

    labor = tp.asgi_json("GET", f"/api/research-desk/labor-macro?as_of={ASOF}")[1]
    cpi = tp.asgi_json("GET", f"/api/research-desk/inflation-cpi?as_of={ASOF}")[1]
    val = tp.asgi_json("GET", f"/api/research-desk/valuation-scope?as_of={ASOF}")[1]
    fund = tp.asgi_json(
        "GET", f"/api/research-desk/fundamentals-comparison?as_of={ASOF}"
    )[1]
    rate = tp.asgi_json("GET", f"/api/research-desk/rate-driver?as_of={ASOF}")[1]
    spread = tp.asgi_json("GET", f"/api/research-desk/spread-2s10s?as_of={ASOF}")[1]
    lead = tp.asgi_json(
        "GET", f"/api/research-desk/cached-screener-leadership?as_of={ASOF}"
    )[1]
    aapl = tp.asgi_json(
        "GET", f"/api/research-desk/company-profit-bridge?ticker=AAPL&as_of={ASOF}"
    )[1]
    cvx = tp.asgi_json(
        "GET",
        f"/api/research-desk/reconciled-cvx-operating-history?ticker=CVX&as_of={ASOF}",
    )[1]
    retail = tp.asgi_json("GET", f"/api/research-desk/retail-sales?as_of={ASOF}")[1]
    assert labor["data"]["unemployment_pct"] == "4.0"
    assert labor["data"]["participation_pct"] == "61.8"
    assert cpi["data"]["latest"]["all_items_index"] == "337.196"
    assert cpi["data"]["latest"]["core_index"] == "340.732"
    assert (
        val["data"]["payload_digest"]
        == "3f0aae7718c510d252b18e055c302cf407873e3fe0db781c13792cb093832da6"
    )
    assert (
        val["data"]["cards"][0]["approximate_trailing_earnings_multiple"]["display"]
        == "37.756x"
    )
    assert (
        val["data"]["cards"][1]["approximate_trailing_earnings_multiple"]["display"]
        == "14.862x"
    )
    assert fund["data"]["receipt_count"] == 135
    assert rate["data"]["n"] == 77
    assert spread["data"]["signed_spread"] == "+19 bp"
    assert lead["data"]["counts"]["accepted_rows"] == 1469
    assert aapl["data"]["pair_count"] == 8
    assert cvx["data"]["receipt_count"] == 75
    assert retail["data"]["latest"]["sales_billions_usd"] == "748.738"

    result = {
        "prior_routes": compared,
        "original_39": len(original_39),
        "route_mismatches": mismatches,
        "labor_unemployment": labor["data"]["unemployment_pct"],
        "labor_participation": labor["data"]["participation_pct"],
        "cpi_all_items": cpi["data"]["latest"]["all_items_index"],
        "cpi_core": cpi["data"]["latest"]["core_index"],
        "valuation_digest": val["data"]["payload_digest"],
        "comparison_receipts": fund["data"]["receipt_count"],
        "cvx_receipts": cvx["data"]["receipt_count"],
        "retail_sales_billions": retail["data"]["latest"]["sales_billions_usd"],
        "rate_driver_n": rate["data"]["n"],
        "spread": spread["data"]["signed_spread"],
        "leadership_rows": lead["data"]["counts"]["accepted_rows"],
        "payload_bytes": sizes,
        "first_response_ms": first,
        "live_ports_called": False,
        "ppi_included": False,
    }
    (OUT / "verify.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    print("PASS research complete", compared, "prior routes")


if __name__ == "__main__":
    main()
