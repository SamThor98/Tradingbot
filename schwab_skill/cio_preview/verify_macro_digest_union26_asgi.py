"""Direct ASGI union26 verification: exact 64 final26 cases plus two diagnostic routes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from starlette.requests import Request

import test_preview as tp
from dump_parent_49 import prior_urls

ROOT = Path(__file__).resolve().parent
PARENT23 = Path(r"D:/TradingBot_cio_registry23_nav_combined_20261230")
FOUNDATION = Path(r"D:/TradingBot_cio_five_mounts_on18_20261230")
VOLATILE = {"audited_at", "checked_at", "elapsed_ms", "elapsed_sec", "last_check", "session_clock_now_et"}
OLD18_SHA = "dfeccfae84151cc195227933977ab79f61c896a39d1e5044be4508aaa789807b"
REGISTRY23_SHA = "0404fe77cac9b67f5823eb3c3d57673d4c6698372825096c48a2b579fc13ca2d"
REGISTRY_URL = "/api/research-desk/source-registry"
PARENT_JS = (
    "ad4e3f8b4afd8593e4702fbe2995d3f5d832b33d85e96bb6c3ec59ab806dab7a",
    215351,
)
PARENT_APP = (
    "c144ea5c9bd6bd5b273e5b31a80100a6372166cde1450a48c58e4c426b71d8cf",
    57831,
)
SNAPSHOT_JS = (
    "1f143ce72fbeb03116cb9dcb73c227b0c6b2cbd07ce4a4334aede57c4ee9aadc",
    215225,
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


def semantic(response: dict, url: str) -> bytes:
    if "weekly-stage-context?" in url or "current-sector-breadth?" in url:
        return response["body"]
    return json.dumps(drop(json.loads(response["body"])), sort_keys=True, separators=(",", ":")).encode()


def main() -> None:
    if sha(PARENT23 / "preview.js") != PARENT_JS:
        raise SystemExit("current23 preview.js is not the latest accepted snapshot")
    if sha(PARENT23 / "preview_app.py") != PARENT_APP:
        raise SystemExit("current23 backend changed")
    if sha(PARENT23 / "REGISTRY23_NAV_COMBINED.md") != (
        "2300e80216120c2a75c68e051f6dab21d1d9138c84403965f47af8e8b2474ccf",
        5502,
    ):
        raise SystemExit("current23 report pin")
    if sha(PARENT23 / "REGISTRY23_NAV_COMBINED_MANIFEST.json") != (
        "f1bee17abc72f110699797d63886e53d3fbdc4518e1cab3383037b1399a3dbd6",
        13245,
    ):
        raise SystemExit("current23 manifest pin")
    if sha(ROOT / "pins" / "snapshot_preview.js") != SNAPSHOT_JS:
        raise SystemExit("preserved snapshot missing")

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
        payload = semantic(response, url)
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

    registry23 = json.loads((PARENT23 / "out" / "source_registry.json").read_bytes())
    if sha(PARENT23 / "out" / "source_registry.json") != (REGISTRY23_SHA, 31630):
        raise SystemExit("parent 23 registry pin")
    registry_bytes = (ROOT / "out" / "source_registry.json").read_bytes()
    registry = json.loads(registry_bytes)
    old18 = json.loads((FOUNDATION / "out" / "source_registry.json").read_bytes())
    if sha(FOUNDATION / "out" / "source_registry.json")[0] != OLD18_SHA:
        raise SystemExit("foundation registry pin")
    if registry["sources"][:23] != registry23["sources"]:
        raise SystemExit("prior 23 row objects changed")
    if registry["sources"][:18] != old18["sources"]:
        raise SystemExit("prior 18 row objects changed")
    if registry["existing_catalog_sources"] != 16 or registry23["existing_catalog_sources"] != 16:
        raise SystemExit("catalog16")
    if registry["catalog_checked_at"] != "2026-12-30T18:52:58Z":
        raise SystemExit("catalog clock")
    if registry["registered_rows"] != 26 or registry["activation_approved"] is not False:
        raise SystemExit("registry digest/rows")
    if registry["current23_deployment_verified"] is not True:
        raise SystemExit("current23 deployment not verified")
    if registry["activation_approved"] is not False or registry["promotion"] is not False:
        raise SystemExit("activation or promotion claimed")
    new_ids = [row["id"] for row in registry["sources"][23:]]
    if new_ids != ["bea_gdp_release", "bls_eci_table_a", "fed_g19_release"]:
        raise SystemExit("new ids")
    for row in registry["sources"][23:]:
        if row.get("navigation_enabled") is not True or row.get("status") != "partial":
            raise SystemExit(f"new row not truthful {row['id']}")
        if row.get("live_availability_claim") is not False or row.get("promotion") is not False:
            raise SystemExit(f"new row claim {row['id']}")
    route = tp.asgi_json("GET", REGISTRY_URL)[1]
    if route["data"] != registry:
        raise SystemExit("registry route payload")

    five = [
        ("/api/research-desk/bea-pce-release", "bea_evidence/data/bea_pce_payload.json", False),
        ("/api/research-desk/fed-g17-table11", "g17_evidence/data/fed_g17_payload.json", False),
        ("/api/research-desk/msft-annual-cash?ticker=MSFT&as_of=2026-12-29", "out/msft_annual_cash.json", False),
        ("/api/research-desk/treasury-curve?as_of=2026-12-29", "treasury_curve.json", True),
        ("/api/research-desk/jolts?as_of=2026-12-29", "jolts/out/jolts.json", False),
    ]
    three = [
        ("/api/research-desk/bea-gdp-release", "data/bea_gdp_payload.json", False),
        ("/api/research-desk/bls-eci-table-a", "eci_evidence/data/eci_payload.json", False),
        ("/api/research-desk/fed-g19-release", "g19_evidence/data/g19_payload.json", False),
    ]
    exact = {}
    negative = 0
    for url, rel, raw in five + three:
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
        preview_bea_gdp,
        preview_eci,
        preview_g19,
        preview_source_registry,
    )

    for func, url in (
        (preview_bea_gdp, three[0][0]),
        (preview_eci, three[1][0]),
        (preview_g19, three[2][0]),
    ):
        req = Request(
            {
                "type": "http",
                "method": "GET",
                "path": url,
                "query_string": b"",
                "headers": [],
                "client": ("192.0.2.1", 1),
            }
        )
        denied = func(req)
        if denied.data.get("authorized") is not False:
            raise SystemExit(f"peer {url}")
        negative += 1

    import bea_gdp_static
    import source_registry_static as registry_static
    from bea_gdp_route import research_bea_gdp
    from eci_evidence import eci_static
    from eci_evidence.eci_route import research_eci
    from g19_evidence import g19_static
    from g19_evidence.g19_route import research_g19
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

    for module, handler in (
        (bea_gdp_static, research_bea_gdp),
        (eci_static, research_eci),
        (g19_static, research_g19),
    ):
        with patch.object(module, "assemble", side_effect=AssertionError("must not read")):
            denied = handler(Req("x=1"), operator_authorized=True)
            if denied["data"].get("authorized") is not False:
                raise SystemExit("query pre-io")
            denied = handler(Req(""), operator_authorized=False)
            if denied["data"].get("authorized") is not False:
                raise SystemExit("operator pre-io")
            negative += 2

    for path in (
        "/data/bea_gdp_payload.json",
        "/eci_evidence/data/eci_payload.json",
        "/g19_evidence/data/g19_payload.json",
        "/bea_gdp_static.py",
        "/eci_evidence/eci_static.py",
        "/g19_evidence/g19_static.py",
        "/out/source_registry.json",
        "/api/tenant/research-desk/source-registry",
        "/api/tenant/research-desk/bea-gdp-release",
        "/api/tenant/research-desk/bls-eci-table-a",
        "/api/tenant/research-desk/fed-g19-release",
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
        "?all_three_hosts_verified=true",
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
        for key in (
            "operator_authorized",
            "all_four_hosts_verified",
            "all_five_hosts_verified",
            "all_three_hosts_verified",
        ):
            for value in (False, None, 1, "true"):
                opts = {
                    "operator_authorized": True,
                    "all_four_hosts_verified": True,
                    "all_five_hosts_verified": True,
                    "all_three_hosts_verified": True,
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
        denied = deny_request(b"all_three_hosts_verified=true", ("192.0.2.1", 1))
        if reads:
            raise SystemExit(f"forged flags disk read {reads}")
        security += 1
        reads.clear()
        ok = deny_request(b"", ("127.0.0.1", 1))
        if ok.get("authorized") is not True or len(reads) != 8:
            raise SystemExit(f"eight once {reads} {ok.get('authorized')}")
        security += 1

    gdp_rel, gdp_digest, gdp_size = preview_app._THREE_MOUNT_SOURCE_PINS[0]
    opened = {"count": 0}
    real_open = Path.open

    def spy_open(self, *args, **kwargs):
        opened["count"] += 1
        return real_open(self, *args, **kwargs)

    real_stat = Path.stat

    class Oversize:
        def __init__(self, info):
            self.st_size = gdp_size + 1
            self.st_mode = info.st_mode

    def oversize_stat(self, *args, **kwargs):
        info = real_stat(self, *args, **kwargs)
        if self.name == "bea_gdp_payload.json":
            return Oversize(info)
        return info

    with patch.object(Path, "stat", oversize_stat), patch.object(Path, "open", spy_open):
        if preview_app._bounded_mount_pin_match(gdp_rel, gdp_digest, gdp_size) is not False:
            raise SystemExit("oversize accepted")
        if opened["count"] != 0:
            raise SystemExit("oversize opened")
    security += 1

    with patch.object(preview_app, "_reparse_or_symlink", return_value=True):
        if preview_app._canonical_mount_file(gdp_rel) is not None:
            raise SystemExit("reparse accepted")
        if preview_app._mounted_three_source_pins():
            raise SystemExit("reparse pins")
    security += 1

    class TamperHandle:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, n: int) -> bytes:
            return b"x" * gdp_size

    def tamper_open(self, *args, **kwargs):
        if self.name == "bea_gdp_payload.json":
            return TamperHandle()
        return real_open(self, *args, **kwargs)

    with patch.object(Path, "open", tamper_open):
        if preview_app._bounded_mount_pin_match(gdp_rel, gdp_digest, gdp_size) is not False:
            raise SystemExit("tamper accepted")
        if preview_app._mounted_three_source_pins():
            raise SystemExit("tamper three")
    security += 1

    assets = [
        "researchBeaGdp.mjs",
        "beaGdpCanonical.mjs",
        "researchBeaGdp.css",
        "researchEci.mjs",
        "eciCanonical.mjs",
        "researchEci.css",
        "researchG19.mjs",
        "g19Canonical.mjs",
        "researchG19.css",
        "researchSourceRegistry.js",
        "sourceRegistryCanonical.js",
        "researchSourceRegistry.css",
        "researchMacroOverview.js",
        "researchMacroOverview.css",
        "qualificationDigest.js",
        "qualificationDigest.css",
    ]
    for rel in assets:
        response = tp.asgi_request("GET", "/" + rel)
        if int(response["status"]) != 200 or response["body"] != (ROOT / rel).read_bytes():
            raise SystemExit(f"asset {rel}")

    final26 = Path(r"D:/TradingBot_cio_registry26_joint_final_20261230")
    union = Path(r"D:/TradingBot_cio_macro_digest_union_20261230")
    if sha(final26 / "RELEASE_REPORT.md") != (
        "8106f1f53fa68d876f2b73659409b86fb759e1ec67d000e25c5aacda508d303a",
        2903,
    ):
        raise SystemExit("final26 report pin")
    if sha(final26 / "SOURCE_MANIFEST.json") != (
        "52411c28b0a8522e15249e3ecff5deebd97c583885d2601ab9219da8382d073c",
        3985,
    ):
        raise SystemExit("final26 manifest pin")
    if sha(final26 / "preview.js") != (
        "055e5469d75c27de7ad05bee461651c8c2a62069b77d9fd623826e1dd1de9db1",
        225335,
    ):
        raise SystemExit("final26 js pin")
    if sha(union / "RELEASE_REPORT.md") != (
        "680b175003b479935cc04438db411743077a0d1e1f8fc26c10fddf9625e933b0",
        5441,
    ):
        raise SystemExit("union report pin")
    if sha(union / "SOURCE_MANIFEST.json") != (
        "c46bca8eb759a1c9ebbac244ac2e08bc8fdaa9933b6eb8801b7810f2fcea04a0",
        5512,
    ):
        raise SystemExit("union manifest pin")
    if sha(union / "MERGE_PATCH.diff") != (
        "30a751818823aadde84d49679f7ed24291e109638c29acf304c3eb1fa4959840",
        12887,
    ):
        raise SystemExit("union patch pin")
    for rel in (
        "researchBeaGdp.mjs",
        "researchEci.mjs",
        "researchG19.mjs",
        "researchSourceRegistry.js",
        "preview.css",
        "out/source_registry.json",
    ):
        if (ROOT / rel).read_bytes() != (final26 / rel).read_bytes():
            raise SystemExit(f"final26 asset drift {rel}")
    for rel in (
        "researchMacroOverview.js",
        "researchMacroOverview.css",
        "MACRO_BRIEF_PUBLIC.json",
        "qualificationDigest.js",
        "qualificationDigest.css",
        "out/qualification_digest.json",
    ):
        if (ROOT / rel).read_bytes() != (union / rel).read_bytes():
            raise SystemExit(f"union additive drift {rel}")
    if (ROOT / "preview.js").read_bytes() == (final26 / "preview.js").read_bytes():
        raise SystemExit("preview.js was not incrementally patched")
    if (ROOT / "preview.js").read_bytes() == (union / "preview.js").read_bytes():
        raise SystemExit("preview.js wholesale union replace")
    js = (ROOT / "preview.js").read_text(encoding="utf-8")
    if js.count('notifyMacroOverviewTab("overlay");') != 3:
        raise SystemExit("overlay notify count")
    if js.count("clearQualificationDigestHost();") < 4:
        raise SystemExit("digest clear count")
    if "disposeJoint26Hosts();" not in js:
        raise SystemExit("joint26 dispose lost")
    if '"/api/research-desk/fed-g19-release"' not in js:
        raise SystemExit("g19 allowlist lost")

    macro_url = "/MACRO_BRIEF_PUBLIC.json"
    digest_url = "/api/research-desk/alpha-qualification-digest"
    macro = tp.asgi_request("GET", macro_url)
    if int(macro["status"]) != 200 or macro["body"] != (ROOT / "MACRO_BRIEF_PUBLIC.json").read_bytes():
        raise SystemExit("macro route")
    digest = tp.asgi_request("GET", digest_url)
    if int(digest["status"]) != 200 or digest["body"] != (ROOT / "out" / "qualification_digest.json").read_bytes():
        raise SystemExit("digest route")
    payload = json.loads(digest["body"])
    if payload.get("alpha_claim") is not False or payload.get("promotion") is not False:
        raise SystemExit("alpha claim")
    import macro_brief_public_static as brief
    import qualification_digest_static as digest_static
    from test_macro_brief_public_route import asgi as macro_asgi

    with patch.object(brief, "read_verified_payload", side_effect=AssertionError("macro I/O")):
        if tp.asgi_request("GET", macro_url + "?x=1")["status"] != 400:
            raise SystemExit("macro query")
        if macro_asgi(macro_url + "?")["status"] != 400:
            raise SystemExit("macro empty query")
    with patch.object(digest_static, "bounded_read", side_effect=AssertionError("digest I/O")):
        if int(tp.asgi_request("GET", digest_url + "?audience=operator")["status"]) != 400:
            raise SystemExit("digest query")
    if tp.asgi_request("POST", macro_url)["status"] != 405:
        raise SystemExit("macro method")
    if tp.asgi_request("POST", digest_url)["status"] != 405:
        raise SystemExit("digest method")
    if tp.asgi_request("GET", "/out/qualification_digest.json")["status"] != 404:
        raise SystemExit("digest raw exposed")

    report = {
        "prior_cases": 56,
        "unchanged_prior_semantic_matches": 55,
        "five_mount_exact": 5,
        "previous_61_except_registry_expansion": True,
        "registry_intended_expansion": True,
        "new_exact_payloads": exact,
        "prior_and_new_negative_checks": negative,
        "registry_negative_checks": registry_negative,
        "security_guards": security,
        "static_assets_exact": len(assets),
        "registry_rows": 26,
        "prior23_objects_preserved": True,
        "catalog16_preserved": True,
        "live_ports_called": False,
        "browser_156_ran": False,
        "asgi_route_backed": True,
        "api_cases": 64,
        "diagnostic_routes": 2,
        "new_source_count": 0,
        "status": "FUTURE_UNION26_HOLD_NO_ACTIVATION",
        "current23_deployment_verified": True,
        "activation_approved": False,
        "parent_js": {"sha256": PARENT_JS[0], "bytes": PARENT_JS[1]},
        "parent_backend": {"sha256": PARENT_APP[0], "bytes": PARENT_APP[1]},
        "preserved_snapshot_js": {"sha256": SNAPSHOT_JS[0], "bytes": SNAPSHOT_JS[1]},
        "prior_hashes": result,
        "registry_sha256": hashlib.sha256(registry_bytes).hexdigest(),
        "registry_bytes": len(registry_bytes),
        "registry_digest": registry["payload_digest"],
    }
    dest = ROOT / "MACRO_DIGEST_UNION26_ASGI.json"
    dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        "PASS 64 final26 cases, 55 unchanged prior semantic digests, registry expansion, 5+3 exact routes, diagnostic macro+digest,",
        negative,
        "negatives,",
        registry_negative,
        "registry guards,",
        security,
        "security guards",
    )


if __name__ == "__main__":
    main()
