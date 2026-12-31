"""51 prior route cases plus sealed source registry. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from dump_parent_49 import prior_urls, route_name

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_macro_cash_complete_20261230")
GUARDED = Path(r"D:/TradingBot_cio_source_registry_guarded_20261230")
OUT = ROOT / "out" / "final_registry"
PARENT_ROUTES = ROOT / "out" / "macro_cash" / "parent_routes"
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
        "c28c74a02582834faa422a08be5da808af69c1bc36d0872b58c8e6f1773bab0d"
    ):
        raise SystemExit("deployed parent report changed")
    if sha(PARENT / "SOURCE_MANIFEST.json") != (
        "10becaff0240699543552b759b689634785ceeb139c422a867270bcc42be0666"
    ):
        raise SystemExit("deployed parent manifest changed")
    if sha(GUARDED / "RELEASE_REPORT.md") != (
        "9322b821f02fc86073b15001103db839e4b7e95e25264d48df8e95f336d95ca5"
    ):
        raise SystemExit("guarded registry report changed")
    if sha(GUARDED / "SOURCE_MANIFEST.json") != (
        "9dc0b0a6ed416075f18169ad20f41b3271508f462639bce7f1e80a62d628662b"
    ):
        raise SystemExit("guarded registry manifest changed")
    if sha(ROOT / "preview.css") != sha(PARENT / "preview.css"):
        raise SystemExit("preview.css changed")
    if sha(ROOT / "launch_preview.py") != sha(PARENT / "launch_preview.py"):
        raise SystemExit("launcher changed")
    if sha(ROOT / "researchPpiMacro.js") != sha(PARENT / "researchPpiMacro.js"):
        raise SystemExit("ppi renderer changed")
    if sha(ROOT / "researchAnnualCashConversion.js") != sha(
        PARENT / "researchAnnualCashConversion.js"
    ):
        raise SystemExit("annual renderer changed")

    live_urls = prior_urls()
    if len(live_urls) != 49:
        raise SystemExit(f"expected 49 routes, got {len(live_urls)}")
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

    extra_urls = [
        f"/api/research-desk/ppi-macro?as_of={ASOF}",
        f"/api/research-desk/annual-cash-conversion?as_of={ASOF}",
    ]
    parent_payloads = {
        extra_urls[0]: json.loads(
            (PARENT / "out" / "ppi_macro" / "ppi-macro.json").read_text(encoding="utf-8")
        ),
        extra_urls[1]: {
            "ok": True,
            "data": json.loads(
                (PARENT / "out" / "annual_cash_conversion.json").read_text(encoding="utf-8")
            ),
            "error": None,
        },
    }
    for url in extra_urls:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        compared += 1
        parent = parent_payloads[url]
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)

    status, registry = tp.asgi_json("GET", "/api/research-desk/source-registry")
    assert status == 200 and registry["data"]["registered_rows"] == 14
    status, bad = tp.asgi_json("GET", "/api/research-desk/source-registry?x=1")
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    ppi = tp.asgi_json("GET", extra_urls[0])[1]
    cash = tp.asgi_json("GET", extra_urls[1])[1]
    labor = tp.asgi_json("GET", f"/api/research-desk/labor-macro?as_of={ASOF}")[1]
    cpi = tp.asgi_json("GET", f"/api/research-desk/inflation-cpi?as_of={ASOF}")[1]
    retail = tp.asgi_json("GET", f"/api/research-desk/retail-sales?as_of={ASOF}")[1]
    cvx = tp.asgi_json(
        "GET",
        f"/api/research-desk/reconciled-cvx-operating-history?ticker=CVX&as_of={ASOF}",
    )[1]
    lead = tp.asgi_json("GET", f"/api/research-desk/cached-screener-leadership?as_of={ASOF}")[1]
    fund = tp.asgi_json("GET", f"/api/research-desk/fundamentals-comparison?as_of={ASOF}")[1]
    assert ppi["data"]["latest"]["final_demand_index"] == "159.731"
    assert ppi["data"]["latest"]["core_index"] == "145.355"
    assert cash["data"]["payload_digest"] == (
        "eeee01fae70dfdc9f456568338b07d809dcd7ad56bd6fabf71afaea115155b85"
    )
    assert labor["data"]["unemployment_pct"] == "4.0"
    assert cpi["data"]["latest"]["all_items_index"] == "337.196"
    assert retail["data"]["latest"]["sales_billions_usd"] == "748.738"
    assert cvx["data"]["receipt_count"] == 75
    assert lead["data"]["counts"]["accepted_rows"] == 1469
    assert fund["data"]["receipt_count"] == 135
    OUT.mkdir(parents=True, exist_ok=True)
    result = {
        "prior_routes": compared,
        "route_mismatches": mismatches,
        "registry_rows": registry["data"]["registered_rows"],
        "live_ports_called": False,
        "ppi_included": True,
        "annual_included": True,
        "preview_css_unchanged": True,
        "launcher_unchanged": True,
    }
    (OUT / "verify.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    print("PASS final registry complete", compared, "prior routes + registry")


if __name__ == "__main__":
    main()
