"""Direct ASGI five-mount verification. No live bind."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch

from starlette.requests import Request

import test_preview as tp
from dump_parent_49 import prior_urls

ROOT = Path(__file__).resolve().parent
UNION = Path(r"D:/TradingBot_cio_five_mount_union_20261230")
PARENT = Path(r"D:/TradingBot_cio_four_mount_registry_combined_20261230")
JOLTS_HOST = Path(r"D:/TradingBot_cio_jolts_host_20261230")
VOLATILE = {"audited_at", "checked_at", "elapsed_ms", "elapsed_sec", "last_check", "session_clock_now_et"}
JOLTS_SHA = "8f13840728ade394626c4706c5805d89f1d73fc7de93315201a62d601ee49215"
JOLTS_DIGEST = "30485e45326c7583fe03f843f42989960e38a5a3d26fb047a48bc59553583779"
RAW_SHA = "532a9c4f788cce6425b1ef1eff43da81ce511079a23932f70e6e082fb962d2c3"
REGISTRY_SHA = "dfeccfae84151cc195227933977ab79f61c896a39d1e5044be4508aaa789807b"
PUBLIC_RAW = {
    "data/bls/receipt/recovered/bls_timeseries_raw.bin": (
        "7374f5a7db1b6f3120fa54718b8f43a6cedd7f992c24ca6365264a9c3412a1fa",
        6503,
    ),
    "data/bls/receipt/transported/bls_timeseries_raw.bin": (
        "c18174666bc7657d5218fa52ff59f168e6e167c8cf44766ff3e7e7a9f6061682",
        6507,
    ),
    "data/bls_ppi/bls_timeseries_raw.bin": (
        "6aa9b8091356283cdfab60666bd9ac6639e2273be8eebbf17949312a64c47879",
        7338,
    ),
    "data/census_retail/adv44X72.raw.bin": (
        "99d36a31d52401e0da311bdf780155db0680f11228031b1552673ae90f596eec",
        9345,
    ),
    "data/labor_macro/raw_response.bin": (
        "685ca8bdef48ec91a8bde839ce51ac4d6a45b1385bb3e6d3c136e5e3a51fa4e5",
        4562,
    ),
    "receipts/nyse_2026_yearly_trading_calendar.pdf": (
        "70f5577eb43e60a9dbbecaae3cec23d0f02028c05c7f175013bb3e97816d394f",
        232670,
    ),
}


def drop(value):
    if isinstance(value, dict):
        return {key: drop(item) for key, item in value.items() if key not in VOLATILE}
    if isinstance(value, list):
        return [drop(item) for item in value]
    return value


def sha(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def main() -> None:
    urls = prior_urls() + [
        "/api/research-desk/ppi-macro?as_of=2026-12-29",
        "/api/research-desk/annual-cash-conversion?as_of=2026-12-29",
        "/api/research-desk/source-registry",
        "/api/research-desk/weekly-stage-context?as_of=2026-12-29",
        "/api/research-desk/current-sector-breadth?as_of=2026-12-29",
        "/api/research-desk/cvx-annual-cash?ticker=CVX&as_of=2026-12-29",
        "/api/research-desk/housing-rendered",
    ]
    if len(urls) != 56:
        raise SystemExit(f"expected 56 prior routes, got {len(urls)}")
    result = {}
    for url in urls:
        response = tp.asgi_request("GET", url)
        if int(response["status"]) != 200:
            raise SystemExit(f"host route failed {url}")
        payload = (
            response["body"]
            if ("weekly-stage-context?" in url or "current-sector-breadth?" in url)
            else json.dumps(drop(json.loads(response["body"])), sort_keys=True, separators=(",", ":")).encode()
        )
        result[url] = {
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
            "status": response["status"],
        }
        print("prior", url, "OK", flush=True)
    old = json.loads((ROOT / "parent56_semantic.json").read_bytes())
    if result != old:
        raise SystemExit(str([(key, old[key], result[key]) for key in result if old[key] != result[key]]))

    new = [
        ("/api/research-desk/bea-pce-release", "bea_evidence/data/bea_pce_payload.json", False),
        ("/api/research-desk/fed-g17-table11", "g17_evidence/data/fed_g17_payload.json", False),
        ("/api/research-desk/msft-annual-cash?ticker=MSFT&as_of=2026-12-29", "out/msft_annual_cash.json", False),
        ("/api/research-desk/treasury-curve?as_of=2026-12-29", "treasury_curve.json", True),
        ("/api/research-desk/jolts?as_of=2026-12-29", "jolts/out/jolts.json", False),
    ]
    exact = {}
    negative = 0
    for url, rel, raw in new:
        response = tp.asgi_request("GET", url)
        expected = (ROOT / rel).read_bytes()
        if int(response["status"]) != 200:
            raise SystemExit(f"new route failed {url}")
        if raw:
            if response["body"] != expected:
                raise SystemExit(f"raw payload mismatch {url}")
        elif json.loads(response["body"])["data"] != json.loads(expected):
            raise SystemExit(f"payload mismatch {url}")
        exact[url] = hashlib.sha256(expected).hexdigest()
        path = url.split("?")[0]
        if tp.asgi_request("POST", url)["status"] != 405:
            raise SystemExit(f"method {url}")
        if tp.asgi_request("GET", url, [(b"host", b"evil.com")])["status"] != 403:
            raise SystemExit(f"host {url}")
        if tp.asgi_request("GET", url, [(b"host", b"127.0.0.1:8183"), (b"origin", b"https://evil.com")])["status"] != 403:
            raise SystemExit(f"origin {url}")
        if tp.asgi_request("GET", path.replace("/api/", "/api/tenant/"))["status"] != 404:
            raise SystemExit(f"tenant path {url}")
        if tp.asgi_request("GET", "/" + rel)["status"] != 404:
            raise SystemExit(f"raw path {rel}")
        negative += 5
        extra = url + ("&" if "?" in url else "?") + "operator_authorized=true"
        denied = tp.asgi_request("GET", extra)
        if raw:
            if int(denied["status"]) != 400:
                raise SystemExit(f"caller auth {url}")
        else:
            body = json.loads(denied["body"])
            if body["data"].get("authorized") is not False:
                raise SystemExit(f"caller auth {url}")
        negative += 1

    from preview_app import (
        preview_bea_pce,
        preview_fed_g17,
        preview_jolts,
        preview_msft_annual_cash,
        preview_treasury_curve,
    )

    for func, url, kind in [
        (preview_bea_pce, new[0][0], "bea"),
        (preview_fed_g17, new[1][0], "g17"),
        (preview_msft_annual_cash, new[2][0], "msft"),
        (preview_treasury_curve, new[3][0], "treasury"),
        (preview_jolts, new[4][0], "jolts"),
    ]:
        path, _, query = url.partition("?")
        req = Request(
            {
                "type": "http",
                "method": "GET",
                "path": path,
                "query_string": query.encode(),
                "headers": [],
                "client": ("192.0.2.1", 1),
            }
        )
        denied = func(req)
        if kind == "treasury":
            if denied.status_code != 403:
                raise SystemExit("treasury peer")
        elif kind == "jolts":
            if denied.data.get("authorized") is not False:
                raise SystemExit("jolts peer")
        elif denied.data.get("authorized") is not False:
            raise SystemExit(f"{kind} peer")
        negative += 1

    jolts_status, jolts_body = tp.asgi_json("GET", "/api/research-desk/jolts?as_of=2026-12-29")
    payload_bytes = (ROOT / "jolts" / "out" / "jolts.json").read_bytes()
    if jolts_status != 200 or jolts_body.get("ok") is not True:
        raise SystemExit("jolts route failed")
    if hashlib.sha256(payload_bytes).hexdigest() != JOLTS_SHA:
        raise SystemExit("jolts payload pin")
    if jolts_body["data"].get("payload_digest") != JOLTS_DIGEST:
        raise SystemExit("jolts digest")
    if jolts_body["data"].get("raw_values") != 204 or jolts_body["data"].get("derived_comparisons") != 330:
        raise SystemExit("jolts counts")

    sys.path.insert(0, str(ROOT / "jolts"))
    import jolts_static as static
    from jolts_route import research_jolts

    class Params:
        def __init__(self, query: str):
            self._pairs = []
            if query:
                for part in query.split("&"):
                    key, _, value = part.partition("=")
                    self._pairs.append((key, value))

        def keys(self):
            return [key for key, _ in self._pairs]

        def getlist(self, key):
            return [value for item, value in self._pairs if item == key]

        def get(self, key):
            values = self.getlist(key)
            return values[0] if values else None

    class Req:
        def __init__(self, query: str):
            self.query_params = Params(query)

    with patch.object(static, "load", side_effect=AssertionError("must not read")):
        for query in (
            "as_of=",
            "as_of=2026-12-30",
            "as_of=2026-12-29&as_of=2026-12-29",
            "as_of=2026-12-29&tenant=1",
            "as_of=2026-12-29&path=../x",
        ):
            denied = research_jolts(Req(query), True, "operator")
            if denied["data"]["reason"] != "unexpected_query_parameter":
                raise SystemExit(f"query guard {query}")
            negative += 1
        if research_jolts(Req("as_of=2026-12-29"), True, "tenant")["data"]["reason"] != "tenant_forbidden":
            raise SystemExit("tenant guard")
        if research_jolts(Req("as_of=2026-12-29"), True, "guest")["data"]["reason"] != "audience_forbidden":
            raise SystemExit("guest guard")
        if research_jolts(Req("as_of=2026-12-29"), False, "operator")["data"]["reason"] != "operator_authorization_required":
            raise SystemExit("operator guard")
        negative += 3

    for query in (
        "?as_of=",
        "?as_of=2026-12-30",
        "?as_of=2026-12-29&as_of=2026-12-29",
        "?as_of=2026-12-29&tenant=1",
        "?as_of=2026-12-29&path=../x",
        "?operator_authorized=true",
    ):
        denied = tp.asgi_json("GET", "/api/research-desk/jolts" + query)[1]
        if denied["data"].get("authorized") is not False or denied["data"].get("status") not in {"invalid", "unavailable"}:
            raise SystemExit(f"asgi query {query}")
        negative += 1

    for path in (
        "/jolts/out/jolts.json",
        "/jolts/out/raw_bls_jolts_response.json",
        "/out/jolts.json",
        "/api/tenant/research-desk/jolts",
        "/jolts/jolts_static.py",
        "/jolts/jolts_route.py",
    ):
        if tp.asgi_request("GET", path)["status"] != 404:
            raise SystemExit(f"exposed {path}")
        negative += 1

    assets = [
        "researchBeaPce.mjs",
        "beaPceCanonical.mjs",
        "researchBeaPce.css",
        "researchFedG17.mjs",
        "fedG17Canonical.mjs",
        "researchFedG17.css",
        "researchMsftAnnualCash.js",
        "researchMsftAnnualCash.css",
        "researchTreasuryCurve.mjs",
        "researchTreasuryCurve.css",
        "jolts/researchJolts.js",
        "jolts/joltsCanonical.js",
        "jolts/researchJolts.css",
    ]
    for rel in assets:
        response = tp.asgi_request("GET", "/" + rel)
        if int(response["status"]) != 200 or response["body"] != (ROOT / rel).read_bytes():
            raise SystemExit(f"asset {rel}")
        if not str(response["headers"]["content-type"]).startswith("text/"):
            raise SystemExit(f"asset type {rel}")

    registry_bytes = (ROOT / "out" / "source_registry.json").read_bytes()
    if hashlib.sha256(registry_bytes).hexdigest() != REGISTRY_SHA or len(registry_bytes) != 21070:
        raise SystemExit("registry pin")
    if json.loads(registry_bytes)["registered_rows"] != 18:
        raise SystemExit("registry rows")
    if registry_bytes != (PARENT / "out" / "source_registry.json").read_bytes():
        raise SystemExit("registry parent bytes")
    if registry_bytes != (UNION / "out" / "source_registry.json").read_bytes():
        raise SystemExit("registry union bytes")
    registry = tp.asgi_json("GET", "/api/research-desk/source-registry")[1]
    if registry["data"]["registered_rows"] != 18:
        raise SystemExit("registry route rows")

    for rel, pin in PUBLIC_RAW.items():
        if sha(ROOT / rel) != pin:
            raise SystemExit(f"public raw {rel}")
        if sha(UNION / rel) != pin or sha(PARENT / rel) != pin:
            raise SystemExit(f"public raw source {rel}")

    for name in (
        "preview.css",
        "launch_preview.py",
        "researchSourceRegistry.js",
        "sourceRegistryCanonical.js",
        "source_registry_route.py",
        "source_registry_static.py",
        "researchBeaPce.mjs",
        "researchFedG17.mjs",
        "researchMsftAnnualCash.js",
        "researchTreasuryCurve.mjs",
        "treasury_curve.json",
        "bea_evidence/data/bea_pce_payload.json",
        "g17_evidence/data/fed_g17_payload.json",
        "out/msft_annual_cash.json",
    ):
        if (ROOT / name).read_bytes() != (UNION / name).read_bytes():
            raise SystemExit(f"changed union asset {name}")

    for rel, pin in {
        "jolts/out/raw_bls_jolts_response.json": (RAW_SHA, 18271),
        "jolts/out/jolts.json": (JOLTS_SHA, 89421),
        "jolts/researchJolts.js": sha(JOLTS_HOST / "jolts" / "researchJolts.js"),
        "jolts/joltsCanonical.js": sha(JOLTS_HOST / "jolts" / "joltsCanonical.js"),
        "jolts/researchJolts.css": sha(JOLTS_HOST / "jolts" / "researchJolts.css"),
        "jolts/jolts_static.py": sha(JOLTS_HOST / "jolts" / "jolts_static.py"),
        "jolts/jolts_route.py": sha(JOLTS_HOST / "jolts" / "jolts_route.py"),
    }.items():
        if sha(ROOT / rel) != pin:
            raise SystemExit(f"namespace pin {rel}")

    report = {
        "prior_cases": 56,
        "exact_prior_semantic_matches": 56,
        "volatile_keys": sorted(VOLATILE),
        "new_exact_payloads": exact,
        "negative_checks": negative,
        "static_assets_exact": len(assets),
        "registry18_unchanged": True,
        "public_raw_receipts": 6,
        "live_ports_called": False,
        "status": "PROVISIONAL_FIVE_MOUNTS_ONLY",
        "prior_hashes": result,
    }
    dest = ROOT / "PROVISIONAL_FIVE_MOUNTS_ASGI.json"
    with dest.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(
        "PASS 56 exact prior semantic digests, 5 new exact payloads,",
        negative,
        "negative probes and",
        len(assets),
        "exact static assets",
    )


if __name__ == "__main__":
    main()
