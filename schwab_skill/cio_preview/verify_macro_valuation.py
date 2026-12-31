"""First-expansion 44-route parity plus labor, CPI, and valuation mounts. Direct ASGI."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import test_preview as tp

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_research_expansion_consolidated_20261230")
LABOR = Path(r"D:/TradingBot_cio_labor_macro_guarded_20261230")
CPI = Path(r"D:/TradingBot_cio_inflation_mount_20261230")
VAL = Path(r"D:/TradingBot_cio_valuation_scope_corrected_20261230")
OUT = ROOT / "out" / "macro_valuation"
PARENT_ROUTES = OUT / "parent_routes"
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
        return {key: drop(value, keys) for key, value in payload.items() if key not in keys}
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
        "aa1053b584fe966bc461fb296d5e05021069a17aec2f2729374bcd48b442f11e"
    ):
        raise SystemExit("first expansion report changed")
    if sha(PARENT / "SOURCE_MANIFEST.json") != (
        "170fd66d324db5b79c0e6ace56f3a16a6c86979413f0a523c9c2b2c87333c77e"
    ):
        raise SystemExit("first expansion manifest changed")
    if sha(LABOR / "RELEASE_REPORT.md") != (
        "f0584e9601bdb78687af62c1a7395faf0501e31b3b5e135eed68b71e95838ad6"
    ):
        raise SystemExit("labor guarded report changed")
    if sha(CPI / "RELEASE_REPORT.md") != (
        "f5d70dc6f3771e83d15422398dad0783642b3bb0ef0c33f03d451f4e6b3ee7b5"
    ):
        raise SystemExit("cpi report changed")
    if sha(VAL / "RELEASE_REPORT.md") != (
        "4ea75ec61e6d9027171b25087de729509584d46f11fc6a7cfa4dd0f01c22e9e2"
    ):
        raise SystemExit("valuation report changed")
    if sha(VAL / "out" / "valuation_scope.json") != (
        "744a250b159bda687509c634250ab7886911cf4ef850ce0357cfd4230b7fe21b"
    ):
        raise SystemExit("valuation payload changed")

    live_urls = first_expansion_urls()
    if len(live_urls) != 44:
        raise SystemExit(f"expected 44 routes, got {len(live_urls)}")
    if not PARENT_ROUTES.exists():
        raise SystemExit("parent route dump missing")
    mismatches = []
    compared = 0
    for url in live_urls:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        parent = json.loads((PARENT_ROUTES / route_name(url)).read_text(encoding="utf-8"))
        compared += 1
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)

    new_urls = [
        f"/api/research-desk/labor-macro?as_of={ASOF}",
        f"/api/research-desk/inflation-cpi?as_of={ASOF}",
        f"/api/research-desk/valuation-scope?as_of={ASOF}",
        f"/api/research-desk/rate-driver?as_of={ASOF}",
        f"/api/research-desk/spread-2s10s?as_of={ASOF}",
        f"/api/research-desk/fundamentals-comparison?as_of={ASOF}",
    ]
    sizes = {}
    first = {}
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

    labor = tp.asgi_json("GET", f"/api/research-desk/labor-macro?as_of={ASOF}")[1]
    cpi = tp.asgi_json("GET", f"/api/research-desk/inflation-cpi?as_of={ASOF}")[1]
    val = tp.asgi_json("GET", f"/api/research-desk/valuation-scope?as_of={ASOF}")[1]
    fund = tp.asgi_json("GET", f"/api/research-desk/fundamentals-comparison?as_of={ASOF}")[1]
    rate = tp.asgi_json("GET", f"/api/research-desk/rate-driver?as_of={ASOF}")[1]
    spread = tp.asgi_json("GET", f"/api/research-desk/spread-2s10s?as_of={ASOF}")[1]
    lead = tp.asgi_json("GET", f"/api/research-desk/cached-screener-leadership?as_of={ASOF}")[1]
    aapl = tp.asgi_json("GET", f"/api/research-desk/company-profit-bridge?ticker=AAPL&as_of={ASOF}")[1]
    assert labor["data"]["unemployment_pct"] == "4.0"
    assert labor["data"]["participation_pct"] == "61.8"
    assert labor["data"]["signed_unemployment_mom_pp"] == "-0.1 pp"
    assert labor["data"]["signed_participation_yoy_pp"] == "-0.7 pp"
    assert labor["data"]["paired_numeric_months"] == 22
    assert cpi["data"]["latest"]["all_items_index"] == "337.196"
    assert cpi["data"]["latest"]["core_index"] == "340.732"
    assert val["data"]["payload_digest"] == "3f0aae7718c510d252b18e055c302cf407873e3fe0db781c13792cb093832da6"
    assert val["data"]["cards"][0]["approximate_trailing_earnings_multiple"]["display"] == "37.756x"
    assert val["data"]["cards"][1]["approximate_trailing_earnings_multiple"]["display"] == "14.862x"
    assert fund["data"]["receipt_count"] == 135
    assert rate["data"]["n"] == 77
    assert spread["data"]["signed_spread"] == "+19 bp"
    assert lead["data"]["counts"]["accepted_rows"] == 1469
    assert aapl["data"]["pair_count"] == 8

    (OUT / "labor-macro.json").write_text(json.dumps(labor) + "\n", encoding="utf-8")
    (ROOT / "out" / "inflation_cpi").mkdir(parents=True, exist_ok=True)
    (ROOT / "out" / "inflation_cpi" / "inflation-cpi.json").write_text(
        json.dumps(cpi) + "\n", encoding="utf-8"
    )
    (OUT / "valuation-scope.json").write_text(json.dumps(val) + "\n", encoding="utf-8")
    result = {
        "prior_routes": compared,
        "route_mismatches": mismatches,
        "labor_unemployment": labor["data"]["unemployment_pct"],
        "labor_participation": labor["data"]["participation_pct"],
        "cpi_all_items": cpi["data"]["latest"]["all_items_index"],
        "cpi_core": cpi["data"]["latest"]["core_index"],
        "valuation_digest": val["data"]["payload_digest"],
        "comparison_receipts": fund["data"]["receipt_count"],
        "rate_driver_n": rate["data"]["n"],
        "spread": spread["data"]["signed_spread"],
        "payload_bytes": sizes,
        "first_response_ms": first,
        "live_ports_called": False,
        "cvx_mount_included": False,
    }
    (OUT / "verify.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    print("PASS macro valuation", compared, "prior routes")


if __name__ == "__main__":
    main()
