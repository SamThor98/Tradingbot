"""49-route parity plus PPI and annual-cash mounts. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from dump_parent_49 import prior_urls, route_name

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_research_complete_nav_fixed_20261230")
PPI = Path(r"D:/TradingBot_cio_ppi_macro_mount_20261230")
CASH = Path(r"D:/TradingBot_cio_annual_cash_mount_20261230")
OUT = ROOT / "out" / "macro_cash"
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
        return {
            key: drop(value, keys) for key, value in payload.items() if key not in keys
        }
    if isinstance(payload, list):
        return [drop(item, keys) for item in payload]
    return payload


def main() -> None:
    if sha(PARENT / "RELEASE_REPORT.md") != (
        "a3d5560711f6270a6948f08e2ca4ef5f00500fd6b5fc3807a298a3dd0c252e4e"
    ):
        raise SystemExit("nav-fixed report changed")
    if sha(PARENT / "SOURCE_MANIFEST.json") != (
        "362dd4fb522f63f9b545335f7bf05a6e1977002889314bd8a0b03c1db51e3f06"
    ):
        raise SystemExit("nav-fixed manifest changed")
    if sha(PPI / "RELEASE_REPORT.md") != (
        "e3acba2fc76e0d7188361383c30340ac15150b3feb45c214a46f30f8ff1304b5"
    ):
        raise SystemExit("ppi report changed")
    if sha(CASH / "RELEASE_REPORT.md") != (
        "821e8995730e0fcb4f4ac5ca4c7d5d38bff8b7cd50f4f46f49fdcb5c93986f0b"
    ):
        raise SystemExit("annual cash report changed")
    if sha(ROOT / "preview.css") != sha(PARENT / "preview.css"):
        raise SystemExit("preview.css changed")
    if sha(ROOT / "researchOperatorNavigation.css") != sha(
        PARENT / "researchOperatorNavigation.css"
    ):
        raise SystemExit("nav css changed")
    if sha(ROOT / "researchCvxReconciledHistory.css") != sha(
        PARENT / "researchCvxReconciledHistory.css"
    ):
        raise SystemExit("cvx css changed")

    live_urls = prior_urls()
    if len(live_urls) != 49:
        raise SystemExit(f"expected 49 routes, got {len(live_urls)}")
    if not PARENT_ROUTES.exists():
        raise SystemExit("parent route dump missing")
    mismatches = []
    original_39 = live_urls[:39]
    for url in live_urls:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        parent = json.loads(
            (PARENT_ROUTES / route_name(url)).read_text(encoding="utf-8")
        )
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)

    ppi = tp.asgi_json("GET", f"/api/research-desk/ppi-macro?as_of={ASOF}")[1]
    cash = tp.asgi_json(
        "GET", f"/api/research-desk/annual-cash-conversion?as_of={ASOF}"
    )[1]
    labor = tp.asgi_json("GET", f"/api/research-desk/labor-macro?as_of={ASOF}")[1]
    cpi = tp.asgi_json("GET", f"/api/research-desk/inflation-cpi?as_of={ASOF}")[1]
    retail = tp.asgi_json("GET", f"/api/research-desk/retail-sales?as_of={ASOF}")[1]
    cvx = tp.asgi_json(
        "GET",
        f"/api/research-desk/reconciled-cvx-operating-history?ticker=CVX&as_of={ASOF}",
    )[1]
    fund = tp.asgi_json(
        "GET", f"/api/research-desk/fundamentals-comparison?as_of={ASOF}"
    )[1]
    lead = tp.asgi_json(
        "GET", f"/api/research-desk/cached-screener-leadership?as_of={ASOF}"
    )[1]
    assert ppi["data"]["latest"]["final_demand_index"] == "159.731"
    assert ppi["data"]["latest"]["core_index"] == "145.355"
    assert cash["data"]["payload_digest"] == (
        "eeee01fae70dfdc9f456568338b07d809dcd7ad56bd6fabf71afaea115155b85"
    )
    assert labor["data"]["unemployment_pct"] == "4.0"
    assert cpi["data"]["latest"]["all_items_index"] == "337.196"
    assert retail["data"]["latest"]["sales_billions_usd"] == "748.738"
    assert cvx["data"]["receipt_count"] == 75
    assert fund["data"]["receipt_count"] == 135
    assert lead["data"]["counts"]["accepted_rows"] == 1469
    for body in (ppi, cash):
        dumped = json.dumps(body)
        if "D:/" in dumped or "TradingBot" in dumped:
            raise SystemExit("path leaked")

    OUT.mkdir(parents=True, exist_ok=True)
    result = {
        "prior_routes": 49,
        "original_39": len(original_39),
        "route_mismatches": mismatches,
        "ppi_final_demand": ppi["data"]["latest"]["final_demand_index"],
        "ppi_core": ppi["data"]["latest"]["core_index"],
        "annual_digest": cash["data"]["payload_digest"],
        "labor_unemployment": labor["data"]["unemployment_pct"],
        "cpi_all_items": cpi["data"]["latest"]["all_items_index"],
        "retail_sales_billions": retail["data"]["latest"]["sales_billions_usd"],
        "cvx_receipts": cvx["data"]["receipt_count"],
        "comparison_receipts": fund["data"]["receipt_count"],
        "leadership_rows": lead["data"]["counts"]["accepted_rows"],
        "live_ports_called": False,
        "source_registry_included": False,
    }
    (OUT / "verify.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    print("PASS macro cash complete", 49, "prior routes")


if __name__ == "__main__":
    main()
