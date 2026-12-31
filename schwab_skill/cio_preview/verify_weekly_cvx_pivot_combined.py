"""51 prior route parity plus weekly and CVX annual GETs. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from starlette.requests import Request

import test_preview as tp
from dump_parent_49 import prior_urls, route_name
from weekly_stage_route import weekly_stage_get

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_final_registry_complete_20261230")
OUT = ROOT / "out" / "combined"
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
WEEKLY_SHA = "c86d44effaf94f8808c5b2839f6af2f9acbb0335eb4f285c0ea36168d8cc7794"
WEEKLY_BYTES = 922377
CVX_SHA = "4bf311ae8ee0cfc6374d432e6e08437d7e5f0e8b1a1e28872e594be3086eeeb2"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def drop(payload: object, keys: frozenset[str]) -> object:
    if isinstance(payload, dict):
        return {key: drop(value, keys) for key, value in payload.items() if key not in keys}
    if isinstance(payload, list):
        return [drop(item, keys) for item in payload]
    return payload


def request(query: bytes) -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/research-desk/weekly-stage-context",
            "query_string": query,
            "headers": [],
        }
    )


def main() -> None:
    if sha(PARENT / "RELEASE_REPORT.md") != (
        "2d4da6431dd7cd02c64b57bf617961b111afabf084656b9f507a89bf5c7ededa"
    ):
        raise SystemExit("deployed parent report changed")
    if sha(PARENT / "SOURCE_MANIFEST.json") != (
        "f7a869afdb9f8f798d0b64e3ee218bc47a8b323ad17a1abc0dd05b952051a54d"
    ):
        raise SystemExit("deployed parent manifest changed")
    if sha(ROOT / "preview.css") != sha(PARENT / "preview.css"):
        raise SystemExit("preview.css changed")
    if sha(ROOT / "launch_preview.py") != sha(PARENT / "launch_preview.py"):
        raise SystemExit("launcher changed")
    if sha(ROOT / "researchCachedScreener.js") != sha(PARENT / "researchCachedScreener.js"):
        raise SystemExit("screener QA overlay leaked into this lane")
    if sha(ROOT / "sourceRegistryCanonical.js") != sha(PARENT / "sourceRegistryCanonical.js"):
        raise SystemExit("registry canonical changed")
    if sha(ROOT / "out" / "source_registry.json") != sha(PARENT / "out" / "source_registry.json"):
        raise SystemExit("registry payload changed")
    if sha(ROOT / "snapshot.json") != WEEKLY_SHA or (ROOT / "snapshot.json").stat().st_size != WEEKLY_BYTES:
        raise SystemExit("weekly snapshot pin changed")
    if sha(ROOT / "out" / "cvx_annual_cash.json") != CVX_SHA:
        raise SystemExit("cvx annual payload pin changed")

    live_urls = prior_urls()
    if len(live_urls) != 49:
        raise SystemExit(f"expected 49 routes, got {len(live_urls)}")
    if not PARENT_ROUTES.exists():
        raise SystemExit("parent route dump missing")
    mismatches = []
    compared = 0
    for url in live_urls:
        status, body = tp.asgi_json("GET", url)
        if status != 200 or body.get("ok") is not True:
            raise SystemExit(f"route failed {url}")
        if url == "/api/research-desk/source-coverage":
            parent = json.loads((ROOT / "out" / "combined_parent_source_coverage.json").read_text(encoding="utf-8"))
        else:
            parent = json.loads((PARENT_ROUTES / route_name(url)).read_text(encoding="utf-8"))
        compared += 1
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)

    extra_urls = [
        f"/api/research-desk/ppi-macro?as_of={ASOF}",
        f"/api/research-desk/annual-cash-conversion?as_of={ASOF}",
    ]
    parent_payloads = {
        extra_urls[0]: json.loads((ROOT / "out" / "ppi_macro" / "ppi-macro.json").read_text(encoding="utf-8")),
        extra_urls[1]: {
            "ok": True,
            "data": json.loads((ROOT / "out" / "annual_cash_conversion.json").read_text(encoding="utf-8")),
            "error": None,
        },
    }
    for url in extra_urls:
        status, body = tp.asgi_json("GET", url)
        if status != 200 or body.get("ok") is not True:
            raise SystemExit(f"extra route failed {url}")
        compared += 1
        if drop(body, VOLATILE) != drop(parent_payloads[url], VOLATILE):
            mismatches.append(url)

    status, registry = tp.asgi_json("GET", "/api/research-desk/source-registry")
    if status != 200 or registry["data"]["registered_rows"] != 14:
        raise SystemExit("registry rows changed")
    status, bad = tp.asgi_json("GET", "/api/research-desk/source-registry?x=1")
    if bad["data"]["reason"] != "unexpected_query_parameter":
        raise SystemExit("registry query guard failed")

    weekly = tp.asgi_request("GET", f"/api/research-desk/weekly-stage-context?as_of={ASOF}")
    weekly_body = weekly["body"]
    if int(weekly["status"]) != 200 or len(weekly_body) != WEEKLY_BYTES:
        raise SystemExit("weekly exact bytes failed")
    if hashlib.sha256(weekly_body).hexdigest() != WEEKLY_SHA:
        raise SystemExit("weekly exact hash failed")
    weekly_json = json.loads(weekly_body)
    counts = weekly_json["counts"]
    if (
        counts["measured"] != 1462
        or counts["unknown"] != 7
        or counts["context"]["stage2_compatible"] != 541
        or counts["context"]["stage4_compatible"] != 668
        or counts["context"]["mixed_or_flat_indeterminate"] != 253
        or weekly_json["latest_completed_week_close"] != "2026-12-24"
        or weekly_json["signal"] is not False
    ):
        raise SystemExit("weekly counts or signal flag failed")
    for query in (
        "",
        "as_of=2026-12-30",
        "as_of=2026-12-29&as_of=2026-12-29",
        "as_of=2026-12-29&path=evil",
        "as_of=2026-12-29&tenant=1",
    ):
        denied = tp.asgi_request("GET", f"/api/research-desk/weekly-stage-context?{query}" if query else "/api/research-desk/weekly-stage-context")
        if int(denied["status"]) != 400:
            raise SystemExit(f"weekly query guard failed {query}")
    if weekly_stage_get(request(b"as_of=2026-12-29"), audience="tenant").status_code != 403:
        raise SystemExit("weekly tenant guard failed")

    status, cvx = tp.asgi_json("GET", f"/api/research-desk/cvx-annual-cash?ticker=CVX&as_of={ASOF}")
    if status != 200 or cvx["data"]["payload_digest"] != "22c312deff773d576fd72a9558e205ab9bb64b433b95da9b74037c61121dae55":
        raise SystemExit("cvx annual payload failed")
    if cvx["data"]["rows"][0]["simple_cfo_minus_tagged_productive_asset_payments_usd"] != 16592000000:
        raise SystemExit("cvx FY2025 surplus failed")
    if cvx["data"]["rows"][1]["simple_cfo_minus_tagged_productive_asset_payments_usd"] != 15044000000:
        raise SystemExit("cvx FY2024 surplus failed")
    for query in (
        "ticker=CVX",
        "ticker=CVX&as_of=2026-12-29&ticker=CVX",
        "ticker=AAPL&as_of=2026-12-29",
        "ticker=CVX&as_of=2026-12-29&x=1",
    ):
        status, denied = tp.asgi_json("GET", f"/api/research-desk/cvx-annual-cash?{query}")
        if status != 200 or denied["data"]["status"] not in {"invalid", "unavailable"}:
            raise SystemExit(f"cvx query guard failed {query}")

    lead = tp.asgi_json("GET", f"/api/research-desk/cached-screener-leadership?as_of={ASOF}")[1]
    if lead["data"]["counts"]["accepted_rows"] != 1469:
        raise SystemExit("leadership accepted count changed")

    OUT.mkdir(parents=True, exist_ok=True)
    result = {
        "prior_routes": compared,
        "route_mismatches": mismatches,
        "registry_rows": 14,
        "weekly_bytes": WEEKLY_BYTES,
        "weekly_sha256": WEEKLY_SHA,
        "cvx_annual": True,
        "live_ports_called": False,
        "preview_css_unchanged": True,
        "launcher_unchanged": True,
        "screener_qa_excluded": True,
    }
    (OUT / "verify.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    print("PASS combined", compared, "prior routes + registry + weekly + cvx annual")


if __name__ == "__main__":
    main()
