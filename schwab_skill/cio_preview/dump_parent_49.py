"""Dump the 49 nav-fixed parent Direct ASGI routes. No live bind."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

PARENT = Path(r"D:/TradingBot_cio_research_complete_nav_fixed_20261230")
OUT = Path(__file__).resolve().parent / "out" / "macro_cash" / "parent_routes"
ASOF = "2026-12-29"


def route_name(url: str) -> str:
    stem = url.split("?")[0].split("/")[-1]
    query = url.split("?", 1)[1] if "?" in url else ""
    safe = query.replace("&", "_").replace("=", "-").replace(",", "-")
    return f"{stem}__{safe}.json" if safe else f"{stem}.json"


def prior_urls() -> list[str]:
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
            f"/api/research-desk/labor-macro?as_of={ASOF}",
            f"/api/research-desk/inflation-cpi?as_of={ASOF}",
            f"/api/research-desk/valuation-scope?as_of={ASOF}",
            f"/api/research-desk/reconciled-cvx-operating-history?ticker=CVX&as_of={ASOF}",
            f"/api/research-desk/retail-sales?as_of={ASOF}",
        ]
    )
    return live_urls


def main() -> None:
    os.chdir(PARENT)
    sys.path.insert(0, str(PARENT))
    import test_preview as tp

    urls = prior_urls()
    if len(urls) != 49:
        raise SystemExit(f"expected 49 routes, got {len(urls)}")
    OUT.mkdir(parents=True, exist_ok=True)
    for url in urls:
        status, body = tp.asgi_json("GET", url)
        if status != 200 or body.get("ok") is not True:
            raise SystemExit(f"parent route failed {url}")
        (OUT / route_name(url)).write_text(json.dumps(body) + "\n", encoding="utf-8")
    print("DUMPED", len(urls), "parent routes")


if __name__ == "__main__":
    main()
