"""Direct ASGI joint 23-registry + nav candidate verification. No live bind."""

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
CANDIDATE = Path(r"D:/TradingBot_cio_registry23_five_mount_candidate_20261230")
FOUNDATION = Path(r"D:/TradingBot_cio_five_mounts_on18_20261230")
REGISTRY23 = Path(r"D:/TradingBot_cio_registry_23_final_20261230")
NAV = Path(r"D:/TradingBot_cio_four_mount_operator_nav_fixed_20261230")
VOLATILE = {"audited_at", "checked_at", "elapsed_ms", "elapsed_sec", "last_check", "session_clock_now_et"}
REGISTRY_SHA = "0404fe77cac9b67f5823eb3c3d57673d4c6698372825096c48a2b579fc13ca2d"
REGISTRY_DIGEST = "6fe795ac8ab0267bcb280e01e02c98a10da64f22576ac95d6c2792f5872ce491"
OLD18_SHA = "dfeccfae84151cc195227933977ab79f61c896a39d1e5044be4508aaa789807b"
JOLTS_SHA = "8f13840728ade394626c4706c5805d89f1d73fc7de93315201a62d601ee49215"
JOLTS_DIGEST = "30485e45326c7583fe03f843f42989960e38a5a3d26fb047a48bc59553583779"
REGISTRY_URL = "/api/research-desk/source-registry"
RUNTIME = (
    "out/source_registry.json",
    "researchSourceRegistry.js",
    "sourceRegistryCanonical.js",
    "source_registry_route.py",
    "source_registry_static.py",
)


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
        REGISTRY_URL,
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
    unchanged = [url for url in urls if url != REGISTRY_URL]
    mismatches = [url for url in unchanged if old[url] != result[url]]
    if mismatches:
        raise SystemExit(str([(url, old[url], result[url]) for url in mismatches]))
    if result[REGISTRY_URL] == old[REGISTRY_URL]:
        raise SystemExit("registry route did not expand")

    registry_bytes = (ROOT / "out" / "source_registry.json").read_bytes()
    if hashlib.sha256(registry_bytes).hexdigest() != REGISTRY_SHA or len(registry_bytes) != 31630:
        raise SystemExit("registry pin")
    registry = json.loads(registry_bytes)
    old18 = json.loads((FOUNDATION / "out" / "source_registry.json").read_bytes())
    if hashlib.sha256((FOUNDATION / "out" / "source_registry.json").read_bytes()).hexdigest() != OLD18_SHA:
        raise SystemExit("foundation registry pin")
    if registry["sources"][:18] != old18["sources"]:
        raise SystemExit("prior 18 row objects changed")
    if registry["existing_catalog_sources"] != 16 or old18["existing_catalog_sources"] != 16:
        raise SystemExit("catalog16")
    if registry["catalog_checked_at"] != "2026-12-30T18:52:58Z":
        raise SystemExit("catalog clock")
    if registry["registered_rows"] != 23 or registry["payload_digest"] != REGISTRY_DIGEST:
        raise SystemExit("registry digest/rows")
    route = tp.asgi_json("GET", REGISTRY_URL)[1]
    if route["data"] != registry:
        raise SystemExit("registry route payload")

    for rel in RUNTIME:
        if (ROOT / rel).read_bytes() != (REGISTRY23 / rel).read_bytes():
            raise SystemExit(f"registry runtime drift {rel}")
        if (ROOT / rel).read_bytes() != (CANDIDATE / rel).read_bytes():
            raise SystemExit(f"candidate registry drift {rel}")
    if (ROOT / "researchSourceRegistry.css").read_bytes() != (REGISTRY23 / "researchSourceRegistry.css").read_bytes():
        raise SystemExit("registry css drift")
    if (ROOT / "launch_preview.py").read_bytes() != (CANDIDATE / "launch_preview.py").read_bytes():
        raise SystemExit("launcher drift")
    if sha(NAV / "NAV_ONLY.patch") != (
        "64d1fc398ea32ae24a6b2dd6fcc5d5e89aa68fdf8224b39a55fc425d590259f8",
        13604,
    ):
        raise SystemExit("nav patch pin")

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
        elif json.loads(denied["body"])["data"].get("authorized") is not False:
            raise SystemExit(f"caller auth {url}")
        negative += 1

    import preview_app
    from preview_app import (
        preview_bea_pce,
        preview_fed_g17,
        preview_jolts,
        preview_msft_annual_cash,
        preview_source_registry,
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
        elif denied.data.get("authorized") is not False:
            raise SystemExit(f"{kind} peer")
        negative += 1

    jolts_status, jolts_body = tp.asgi_json("GET", "/api/research-desk/jolts?as_of=2026-12-29")
    if jolts_status != 200 or jolts_body["data"].get("payload_digest") != JOLTS_DIGEST:
        raise SystemExit("jolts digest")
    if hashlib.sha256((ROOT / "jolts" / "out" / "jolts.json").read_bytes()).hexdigest() != JOLTS_SHA:
        raise SystemExit("jolts pin")

    sys.path.insert(0, str(ROOT / "jolts"))
    import jolts_static
    from jolts_route import research_jolts

    import source_registry_static as registry_static
    from source_registry_route import research_source_registry

    class Params:
        def __init__(self, query: str):
            self._pairs = []
            if query:
                for part in query.split("&"):
                    key, _, value = part.partition("=")
                    self._pairs.append((key, value))

        def keys(self):
            return [key for key, _ in self._pairs]

        def multi_items(self):
            return list(self._pairs)

        def getlist(self, key):
            return [value for item, value in self._pairs if item == key]

        def get(self, key):
            values = self.getlist(key)
            return values[0] if values else None

    class Req:
        def __init__(self, query: str):
            self.query_params = Params(query)

    with patch.object(jolts_static, "load", side_effect=AssertionError("must not read")):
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
        if denied["data"].get("authorized") is not False:
            raise SystemExit(f"asgi query {query}")
        negative += 1

    for path in (
        "/jolts/out/jolts.json",
        "/jolts/out/raw_bls_jolts_response.json",
        "/out/jolts.json",
        "/api/tenant/research-desk/jolts",
        "/jolts/jolts_static.py",
        "/jolts/jolts_route.py",
        "/out/source_registry.json",
        "/api/tenant/research-desk/source-registry",
        "/source_registry_static.py",
        "/source_registry_route.py",
    ):
        if tp.asgi_request("GET", path)["status"] != 404:
            raise SystemExit(f"exposed {path}")
        negative += 1

    registry_negative = 0
    if tp.asgi_request("POST", REGISTRY_URL)["status"] != 405:
        raise SystemExit("registry method")
    if tp.asgi_request("GET", REGISTRY_URL, [(b"host", b"evil.com")])["status"] != 403:
        raise SystemExit("registry host")
    if tp.asgi_request("GET", REGISTRY_URL, [(b"host", b"127.0.0.1:8183"), (b"origin", b"https://evil.com")])["status"] != 403:
        raise SystemExit("registry origin")
    registry_negative += 3
    for query in (
        "?as_of=",
        "?as_of=2026-12-29",
        "?path=../x",
        "?x=1&x=2",
        "?all_five_hosts_verified=true",
        "?all_four_hosts_verified=true",
        "?operator_authorized=true",
    ):
        denied = tp.asgi_json("GET", REGISTRY_URL + query)[1]
        if denied["data"].get("authorized") is not False or denied["data"].get("reason") != "unexpected_query_parameter":
            raise SystemExit(f"registry query {query}")
        registry_negative += 1

    peer = Request(
        {
            "type": "http",
            "method": "GET",
            "path": REGISTRY_URL,
            "query_string": b"",
            "headers": [],
            "client": ("192.0.2.1", 1),
        }
    )
    if json.loads(preview_source_registry(peer).body)["data"].get("authorized") is not False:
        raise SystemExit("registry peer")
    registry_negative += 1

    with patch.object(registry_static, "bounded_read", side_effect=AssertionError("must not read")):
        for key in ("operator_authorized", "all_four_hosts_verified", "all_five_hosts_verified"):
            for value in (False, None, 1, "true"):
                opts = {
                    "operator_authorized": True,
                    "all_four_hosts_verified": True,
                    "all_five_hosts_verified": True,
                }
                opts[key] = value
                denied = json.loads(research_source_registry(Req(""), **opts).body)["data"]
                if denied.get("authorized") is not False:
                    raise SystemExit(f"registry gate {key}={value}")
                registry_negative += 1

    security = 0
    reads: list[str] = []
    real_match = preview_app._bounded_mount_pin_match

    def spy_match(rel: str, digest: str, size: int) -> bool:
        reads.append(rel)
        return real_match(rel, digest, size)

    def deny_request(query: bytes, client: tuple[str, int], headers: list[tuple[bytes, bytes]] | None = None):
        req = Request(
            {
                "type": "http",
                "method": "GET",
                "path": REGISTRY_URL,
                "query_string": query,
                "headers": headers or [],
                "client": client,
            }
        )
        return json.loads(preview_source_registry(req).body)["data"]

    with patch.object(preview_app, "_bounded_mount_pin_match", side_effect=spy_match):
        reads.clear()
        denied = deny_request(b"x=1", ("127.0.0.1", 1))
        if denied.get("reason") != "unexpected_query_parameter" or reads:
            raise SystemExit(f"query disk read {reads} {denied}")
        security += 1
        reads.clear()
        denied = deny_request(b"", ("192.0.2.1", 1))
        if denied.get("authorized") is not False or reads:
            raise SystemExit(f"peer disk read {reads}")
        security += 1
        reads.clear()
        denied = deny_request(b"all_five_hosts_verified=true", ("192.0.2.1", 1))
        if reads:
            raise SystemExit(f"forged flags disk read {reads}")
        security += 1
        reads.clear()
        ok = deny_request(b"", ("127.0.0.1", 1))
        if ok.get("authorized") is not True or len(reads) != 5:
            raise SystemExit(f"five once {reads} {ok.get('authorized')}")
        security += 1

    if tp.asgi_request("GET", REGISTRY_URL, [(b"host", b"evil.com")])["status"] != 403:
        raise SystemExit("malformed host")
    security += 1

    jolts_rel, jolts_digest, jolts_size = preview_app._FIVE_MOUNT_SOURCE_PINS[4]
    opened = {"count": 0}
    real_open = Path.open

    def spy_open(self, *args, **kwargs):
        opened["count"] += 1
        return real_open(self, *args, **kwargs)

    real_stat = Path.stat

    class Oversize:
        def __init__(self, info):
            self.st_size = jolts_size + 1
            self.st_mode = info.st_mode

    def oversize_stat(self, *args, **kwargs):
        info = real_stat(self, *args, **kwargs)
        if self.name == "jolts.json":
            return Oversize(info)
        return info

    with patch.object(Path, "stat", oversize_stat), patch.object(Path, "open", spy_open):
        if preview_app._bounded_mount_pin_match(jolts_rel, jolts_digest, jolts_size) is not False:
            raise SystemExit("oversize accepted")
        if opened["count"] != 0:
            raise SystemExit("oversize opened")
    security += 1

    with patch.object(preview_app, "_reparse_or_symlink", return_value=True):
        if preview_app._canonical_mount_file(jolts_rel) is not None:
            raise SystemExit("reparse accepted")
        four, five = preview_app._mounted_five_source_pins()
        if four or five:
            raise SystemExit("reparse pins")
    security += 1

    class TamperHandle:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, n: int) -> bytes:
            return b"x" * jolts_size

    def tamper_open(self, *args, **kwargs):
        if self.name == "jolts.json":
            return TamperHandle()
        return real_open(self, *args, **kwargs)

    with patch.object(Path, "open", tamper_open):
        if preview_app._bounded_mount_pin_match(jolts_rel, jolts_digest, jolts_size) is not False:
            raise SystemExit("tamper accepted")
        four, five = preview_app._mounted_five_source_pins()
        if five:
            raise SystemExit("tamper five")
    security += 1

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
    for rel in ("researchSourceRegistry.js", "sourceRegistryCanonical.js", "researchSourceRegistry.css"):
        response = tp.asgi_request("GET", "/" + rel)
        if int(response["status"]) != 200 or response["body"] != (ROOT / rel).read_bytes():
            raise SystemExit(f"registry asset {rel}")

    for name in (
        "launch_preview.py",
        "researchBeaPce.mjs",
        "researchFedG17.mjs",
        "researchMsftAnnualCash.js",
        "researchTreasuryCurve.mjs",
        "treasury_curve.json",
        "bea_evidence/data/bea_pce_payload.json",
        "g17_evidence/data/fed_g17_payload.json",
        "out/msft_annual_cash.json",
        "jolts/out/jolts.json",
    ):
        if (ROOT / name).read_bytes() != (CANDIDATE / name).read_bytes():
            raise SystemExit(f"changed candidate asset {name}")

    report = {
        "prior_cases": 56,
        "unchanged_prior_semantic_matches": 55,
        "registry_intended_expansion": True,
        "volatile_keys": sorted(VOLATILE),
        "new_exact_payloads": exact,
        "prior_negative_checks": negative,
        "registry_negative_checks": registry_negative,
        "security_guards": security,
        "static_assets_exact": len(assets) + 3,
        "registry_rows": 23,
        "prior18_objects_preserved": True,
        "catalog16_preserved": True,
        "live_ports_called": False,
        "status": "JOINT_HOLD_NO_ACTIVATION",
        "prior_hashes": result,
    }
    dest = ROOT / "REGISTRY23_NAV_COMBINED_ASGI.json"
    with dest.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(
        "PASS 55 unchanged prior semantic digests, registry expansion,",
        negative,
        "prior negatives,",
        registry_negative,
        "registry guards,",
        security,
        "security guards, 5 exact routes, 16 static assets",
    )


if __name__ == "__main__":
    main()
