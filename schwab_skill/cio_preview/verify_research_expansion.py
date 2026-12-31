"""Prior 39-route parity plus new consolidated routes. Direct ASGI."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import test_preview as tp

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_profit_bridge_verified_20261230")
SCOPE = Path(r"D:/TradingBot_cio_profit_bridge_scope_guarded_20261230")
OUT = ROOT / "out" / "research_expansion"
PARENT_ROUTES = SCOPE / "out" / "company_profit_bridge" / "parent_routes"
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


def main() -> None:
    if sha(PARENT / "RELEASE_REPORT.md") != (
        "65af6a61df290ad2002f8d0f4c0d0afaa9ac3bc9d1eff1dce45924bdbcd2360c"
    ):
        raise SystemExit("verified report changed")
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
        ]
    )
    if len(live_urls) != 39:
        raise SystemExit(f"expected 39 routes, got {len(live_urls)}")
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
        f"/api/research-desk/company-profit-bridge?ticker=AAPL&as_of={ASOF}",
        f"/api/research-desk/company-profit-bridge?ticker=NVDA&as_of={ASOF}",
        f"/api/research-desk/company-profit-bridge?ticker=CVX&as_of={ASOF}",
        f"/api/research-desk/alphabet-profit-bridge?ticker=GOOGL&as_of={ASOF}",
        f"/api/research-desk/cached-screener-leadership?as_of={ASOF}",
        f"/api/research-desk/fundamentals-comparison?as_of={ASOF}",
        "/api/research-desk/company-financing?ticker=AAPL",
        f"/api/research-desk/rate-driver?as_of={ASOF}",
        f"/api/research-desk/spread-2s10s?as_of={ASOF}",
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
    aapl = tp.asgi_json("GET", f"/api/research-desk/company-profit-bridge?ticker=AAPL&as_of={ASOF}")[1]
    nvda = tp.asgi_json("GET", f"/api/research-desk/company-profit-bridge?ticker=NVDA&as_of={ASOF}")[1]
    cvx = tp.asgi_json("GET", f"/api/research-desk/company-profit-bridge?ticker=CVX&as_of={ASOF}")[1]
    lead = tp.asgi_json("GET", f"/api/research-desk/cached-screener-leadership?as_of={ASOF}")[1]
    fund = tp.asgi_json("GET", f"/api/research-desk/fundamentals-comparison?as_of={ASOF}")[1]
    goog = tp.asgi_json("GET", f"/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of={ASOF}")[1]
    rate = tp.asgi_json("GET", f"/api/research-desk/rate-driver?as_of={ASOF}")[1]
    spread = tp.asgi_json("GET", f"/api/research-desk/spread-2s10s?as_of={ASOF}")[1]
    assert aapl["data"]["pair_count"] == 8
    assert nvda["data"]["pair_count"] == 8
    assert cvx["data"]["status"] == "unknown"
    assert lead["data"]["counts"]["accepted_rows"] == 1469
    assert lead["data"]["counts"]["rejected_rows"] == 28
    assert fund["data"]["receipt_count"] == 135
    assert goog["data"]["receipt_count"] == 78
    assert rate["data"]["n"] == 77
    assert spread["data"]["signed_spread"] == "+19 bp"
    OUT.mkdir(parents=True, exist_ok=True)
    result = {
        "prior_routes": compared,
        "route_mismatches": mismatches,
        "aapl_digest": aapl["data"]["payload_digest"],
        "nvda_digest": nvda["data"]["payload_digest"],
        "cvx_status": cvx["data"]["status"],
        "leadership_accepted": lead["data"]["counts"]["accepted_rows"],
        "leadership_rejected": lead["data"]["counts"]["rejected_rows"],
        "comparison_receipts": fund["data"]["receipt_count"],
        "alphabet_receipts": goog["data"]["receipt_count"],
        "rate_driver_n": rate["data"]["n"],
        "spread": spread["data"]["signed_spread"],
        "payload_bytes": sizes,
        "first_response_ms": first,
        "live_ports_called": False,
    }
    (OUT / "verify.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    print("PASS research expansion", compared, "prior routes")


if __name__ == "__main__":
    main()
