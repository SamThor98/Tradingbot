"""Thirty-nine prior route parity plus company profit-bridge checks. Direct ASGI."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_profit_bridge_verified_20261230")
SCOPE = Path(r"D:/TradingBot_cio_profit_bridge_scope_20261230")
OUT = ROOT / "out" / "company_profit_bridge"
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


def main() -> None:
    if sha(PARENT / "RELEASE_REPORT.md") != (
        "65af6a61df290ad2002f8d0f4c0d0afaa9ac3bc9d1eff1dce45924bdbcd2360c"
    ):
        raise SystemExit("verified report changed")
    if sha(PARENT / "SOURCE_MANIFEST.json") != (
        "a32595d4981f2b8f323fd22e9a912cc9feb04d51ee7f0b4a8417c115cac70da0"
    ):
        raise SystemExit("verified manifest changed")
    if sha(SCOPE / "RELEASE_REPORT.md") != (
        "8dce544d1cad0b8f504c493d393095cc8f9e0d3df2aa17c3c1d8536fc264c6ac"
    ):
        raise SystemExit("scope report changed")
    if sha(SCOPE / "SOURCE_MANIFEST.json") != (
        "110de068bf61e63b206270c7cef13a044733247b76a6ad1e9b659f53b057d4d4"
    ):
        raise SystemExit("scope manifest changed")
    if sha(SCOPE / "company_profit_bridge.py") != (
        "0ee7910c1ad339699a9928684f03f06c2162c871004d355fffe1d94e50210c6b"
    ):
        raise SystemExit("scope loader changed")
    urls = []
    for path in sorted(PARENT_ROUTES.glob("*.json")):
        urls.append(path.name)
    if len(urls) != 39:
        raise SystemExit(f"expected 39 parent dumps, got {len(urls)}")
    mismatches = []
    compared = 0
    # Reconstruct URLs from dump names is fragile; re-hit the same 39 URLs used at dump time.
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
    for url in live_urls:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        parent = json.loads((PARENT_ROUTES / route_name(url)).read_text(encoding="utf-8"))
        compared += 1
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)
    goog_status, goog = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of={ASOF}",
    )
    rate_status, rate = tp.asgi_json("GET", f"/api/research-desk/rate-driver?as_of={ASOF}")
    spread_status, spread = tp.asgi_json("GET", f"/api/research-desk/spread-2s10s?as_of={ASOF}")
    aapl_status, aapl = tp.asgi_json(
        "GET",
        f"/api/research-desk/company-profit-bridge?ticker=AAPL&as_of={ASOF}",
    )
    nvda_status, nvda = tp.asgi_json(
        "GET",
        f"/api/research-desk/company-profit-bridge?ticker=NVDA&as_of={ASOF}",
    )
    cvx_status, cvx = tp.asgi_json(
        "GET",
        f"/api/research-desk/company-profit-bridge?ticker=CVX&as_of={ASOF}",
    )
    alphabet_status, alphabet = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-profit-bridge?ticker=GOOGL&as_of={ASOF}",
    )
    assert goog_status == 200 and goog["data"]["receipt_count"] == 78
    assert rate_status == 200 and rate["data"]["n"] == 77
    assert spread_status == 200 and spread["data"]["signed_spread"] == "+19 bp"
    assert aapl_status == 200 and aapl["data"]["pair_count"] == 8
    assert nvda_status == 200 and nvda["data"]["pair_count"] == 8
    assert cvx_status == 200 and cvx["data"]["status"] == "unknown"
    assert alphabet_status == 200 and alphabet["data"]["identity"]["share_class"] == "Class A"
    result = {
        "prior_routes": compared,
        "route_mismatches": mismatches,
        "alphabet_receipts": goog["data"]["receipt_count"],
        "rate_driver_n": rate["data"]["n"],
        "spread": spread["data"]["signed_spread"],
        "aapl_digest": aapl["data"]["payload_digest"],
        "nvda_digest": nvda["data"]["payload_digest"],
        "cvx_status": cvx["data"]["status"],
        "live_ports_called": False,
    }
    (OUT / "verify.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    print("PASS company profit bridge", compared, "prior routes")


if __name__ == "__main__":
    main()
