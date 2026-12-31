"""Union host tests for the sealed qualification digest. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

import test_preview as tp
from qualification_digest_static import PAYLOAD_BYTES, PAYLOAD_SHA256

ROOT = Path(__file__).resolve().parent
FINAL26 = Path(r"D:/TradingBot_cio_registry26_joint_final_20261230")
UNION = Path(r"D:/TradingBot_cio_macro_digest_union_20261230")
DIGEST_HOST = Path(r"D:/TradingBot_cio_alpha_qualification_digest_host_fixed_20261230")
DIGEST = Path(r"D:/TradingBot_cio_alpha_qualification_digest_fixed_20261230")
RAW = (ROOT / "out" / "qualification_digest.json").read_bytes()
ROUTE = "/api/research-desk/alpha-qualification-digest"
CSP = (
    "default-src 'self'; "
    "connect-src 'self'; "
    "img-src 'self' data:; "
    "style-src 'self'; "
    "style-src-attr 'unsafe-inline'; "
    "script-src 'self'; "
    "font-src 'self'; "
    "object-src 'none'; "
    "worker-src 'none'; "
    "base-uri 'none'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def _asgi_client(url: str, client: tuple[str, int]) -> dict[str, object]:
    parsed = urlsplit(url)
    messages: list[dict[str, object]] = []

    async def receive() -> dict[str, object]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, object]) -> None:
        messages.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": parsed.path or "/",
        "raw_path": (parsed.path or "/").encode("ascii"),
        "query_string": parsed.query.encode("ascii"),
        "headers": list(tp.DEFAULT_HEADERS),
        "client": client,
        "server": ("127.0.0.1", 8183),
    }
    await tp.preview_app.app(scope, receive, send)
    start = next(item for item in messages if item.get("type") == "http.response.start")
    body = b"".join(item.get("body", b"") for item in messages if item.get("type") == "http.response.body")
    headers = {
        key.decode("latin1").lower(): value.decode("latin1")
        for key, value in list(start.get("headers") or [])
    }
    return {"status": start.get("status"), "headers": headers, "body": body}


def asgi_client(url: str, client: tuple[str, int]) -> dict[str, object]:
    return tp.LOOP.run_until_complete(_asgi_client(url, client))


def test_parent_and_digest_seals_unchanged() -> None:
    assert sha(FINAL26 / "RELEASE_REPORT.md") == (
        "8106f1f53fa68d876f2b73659409b86fb759e1ec67d000e25c5aacda508d303a"
    )
    assert (FINAL26 / "RELEASE_REPORT.md").stat().st_size == 2903
    assert sha(FINAL26 / "SOURCE_MANIFEST.json") == (
        "52411c28b0a8522e15249e3ecff5deebd97c583885d2601ab9219da8382d073c"
    )
    assert (FINAL26 / "SOURCE_MANIFEST.json").stat().st_size == 3985
    assert sha(FINAL26 / "preview.js") == (
        "055e5469d75c27de7ad05bee461651c8c2a62069b77d9fd623826e1dd1de9db1"
    )
    assert (FINAL26 / "preview.js").stat().st_size == 225335
    assert sha(UNION / "RELEASE_REPORT.md") == (
        "680b175003b479935cc04438db411743077a0d1e1f8fc26c10fddf9625e933b0"
    )
    assert (UNION / "RELEASE_REPORT.md").stat().st_size == 5441
    assert sha(UNION / "SOURCE_MANIFEST.json") == (
        "c46bca8eb759a1c9ebbac244ac2e08bc8fdaa9933b6eb8801b7810f2fcea04a0"
    )
    assert (UNION / "SOURCE_MANIFEST.json").stat().st_size == 5512
    assert sha(UNION / "MERGE_PATCH.diff") == (
        "30a751818823aadde84d49679f7ed24291e109638c29acf304c3eb1fa4959840"
    )
    assert (UNION / "MERGE_PATCH.diff").stat().st_size == 12887
    assert sha(DIGEST_HOST / "RELEASE_REPORT.md") == (
        "a6ad2118c0e737a44457daad62b5c783a71aabf85707c5147f0ce763e9f7f85d"
    )
    assert (DIGEST_HOST / "RELEASE_REPORT.md").stat().st_size == 2477
    assert sha(DIGEST_HOST / "SOURCE_MANIFEST.json") == (
        "18e8624e35e4c3b67ab6e2284c6a5818f082937045addb284c713e960cd9ec00"
    )
    assert (DIGEST_HOST / "SOURCE_MANIFEST.json").stat().st_size == 6522
    assert sha(DIGEST / "out" / "qualification_digest.json") == PAYLOAD_SHA256
    assert (DIGEST / "out" / "qualification_digest.json").stat().st_size == PAYLOAD_BYTES
    assert RAW == (DIGEST / "out" / "qualification_digest.json").read_bytes()
    assert RAW == (DIGEST_HOST / "out" / "qualification_digest.json").read_bytes()


def test_operator_get_returns_exact_digest_bytes() -> None:
    response = tp.asgi_request("GET", ROUTE)
    assert response["status"] == 200
    assert response["body"] == RAW
    assert hashlib.sha256(response["body"]).hexdigest() == PAYLOAD_SHA256
    assert "application/json" in str(response["headers"].get("content-type", ""))
    payload = json.loads(RAW.decode("utf-8"))
    e1 = next(row for row in payload["unmeasured"] if row["id"] == "e1_m1")
    e2 = next(row for row in payload["unmeasured"] if row["id"] == "e2")
    assert e1["value"] == "136 consensus snapshots / 0 real events"
    assert e2["value"] == (
        "16 synthetic scenarios (5 schema-only, 11 UNMEASURED); 0 real events; capture unauthorized"
    )
    assert payload["promotion"] is False
    assert payload["qualification"] is False
    assert payload["alpha_claim"] is False


def test_query_and_nonpeer_reject_before_io(monkeypatch) -> None:
    import qualification_digest_static as static

    def boom(*_args: object, **_kwargs: object) -> bytes:
        raise AssertionError("I/O happened before query/nonpeer rejection")

    monkeypatch.setattr(static, "bounded_read", boom)
    monkeypatch.setattr(static, "canonical_allowlisted", boom)
    query = tp.asgi_request("GET", ROUTE + "?audience=operator")
    assert query["status"] == 400
    query_body = json.loads(query["body"].decode("utf-8"))
    assert query_body["authorized"] is False
    assert query_body["reason"] == "query_rejected"
    peer = asgi_client(ROUTE, ("10.0.0.8", 50000))
    assert peer["status"] == 403
    peer_body = json.loads(peer["body"].decode("utf-8"))
    assert peer_body["authorized"] is False
    assert peer_body["reason"] == "operator_peer_required"


def test_tenant_closed_and_static_mime() -> None:
    assert tp.asgi_request("GET", "/api/tenant/research-desk/alpha-qualification-digest")["status"] == 404
    assert tp.asgi_request("GET", "/out/qualification_digest.json")["status"] == 404
    js = tp.asgi_request("GET", "/qualificationDigest.js")
    css = tp.asgi_request("GET", "/qualificationDigest.css")
    assert js["status"] == 200
    assert css["status"] == 200
    assert js["body"] == (DIGEST_HOST / "qualificationDigest.js").read_bytes()
    assert css["body"] == (DIGEST_HOST / "qualificationDigest.css").read_bytes()
    assert js["headers"].get("content-type") == "text/javascript; charset=utf-8"
    assert css["headers"].get("content-type") == "text/css; charset=utf-8"
    home = tp.asgi_request("GET", "/")
    assert home["headers"].get("content-security-policy") == CSP
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert "style-src-attr 'unsafe-inline'" in html
    parent_html = (FINAL26 / "index.html").read_text(encoding="utf-8")
    parent_csp = next(line for line in parent_html.splitlines() if "default-src" in line)
    host_csp = next(line for line in html.splitlines() if "default-src" in line)
    assert parent_csp == host_csp
    assert 'id="researchAlphaQualificationDigestHost"' in html
    assert html.count("researchAlphaQualificationDigestHost") == 1
    registry = tp.asgi_json("GET", "/api/research-desk/source-registry")[1]
    assert registry["data"]["registered_rows"] == 26
    assert registry["data"]["existing_catalog_sources"] == 16
    assert [row["id"] for row in registry["data"]["sources"][23:]] == [
        "bea_gdp_release",
        "bls_eci_table_a",
        "fed_g19_release",
    ]


def test_host_header_and_post_closed() -> None:
    assert tp.asgi_request("GET", ROUTE, [(b"host", b"evil.com")])["status"] == 403
    assert tp.asgi_request("POST", ROUTE)["status"] == 405


def test_union_lifecycle_guards() -> None:
    js = (ROOT / "preview.js").read_text(encoding="utf-8")
    assert 'if (key !== "foundations") clearQualificationDigestHost();' in js
    assert "function qualificationDigestCommitAllowed(hostEl)" in js
    assert 'if (_previewActiveTab !== "foundations") return false;' in js
    assert "qualificationDigestOverlayOpen()" in js
    assert "hostEl !== qualificationDigestHost()" in js
    assert 'panel.classList.contains("research-tab-hidden")' in js
    assert js.count("clearQualificationDigestHost();") >= 4
    assert js.count('notifyMacroOverviewTab("overlay");') == 3
    assert "bindMacroOverviewHost(host(\"macroOverviewMount\"));" in js
    assert "void loadQualificationDigest();" in js
    assert "disposeJoint26Hosts();" in js
    assert '"/api/research-desk/fed-g19-release"' in js
    backup = ROOT / "_backup_before_union26_20261230" / "preview.js"
    assert sha(backup) == "055e5469d75c27de7ad05bee461651c8c2a62069b77d9fd623826e1dd1de9db1"
    assert backup.stat().st_size == 225335
