from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import test_preview as tp
from test_preview_driver_cache import ROUTES
from verify_alphabet_mount import FINANCING, SEMICAP

OUT = Path(__file__).resolve().parent / "parent_routes"
OUT.mkdir(parents=True, exist_ok=True)
ASOF = "2026-12-29"


def save(name: str, body: object) -> None:
    (OUT / name).write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    urls = list(ROUTES)
    urls.append("/api/research-desk/earnings-calendar")
    for name in SEMICAP:
        urls.append(
            "/api/research-desk/candidate-company-operating-history"
            f"?ticker={name}&as_of={ASOF}"
        )
    for ticker in FINANCING:
        urls.append(f"/api/research-desk/company-financing?ticker={ticker}")
    urls.extend(
        [
            f"/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of={ASOF}",
            f"/api/research-desk/alphabet-issuer-financing?ticker=GOOGL&as_of={ASOF}",
            f"/api/research-desk/rate-driver?as_of={ASOF}",
            f"/api/research-desk/spread-2s10s?as_of={ASOF}",
            f"/api/research-desk/alphabet-profit-bridge?ticker=GOOG&as_of={ASOF}",
        ]
    )
    print("route_count", len(urls))
    for url in urls:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        stem = url.split("?")[0].split("/")[-1]
        query = url.split("?", 1)[1] if "?" in url else ""
        safe = query.replace("&", "_").replace("=", "-").replace(",", "-")
        name = f"{stem}__{safe}.json" if safe else f"{stem}.json"
        save(name, body)
        print("ok", name)
    print("PASS dumped", len(urls))


if __name__ == "__main__":
    main()
