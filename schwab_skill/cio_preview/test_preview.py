"""Isolated preview tests. Direct ASGI only; no live sockets to 8182."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

LOOP = asyncio.new_event_loop()
asyncio.set_event_loop(LOOP)

PREVIEW_ROOT = Path(__file__).resolve().parent
if str(PREVIEW_ROOT) not in sys.path:
    sys.path.insert(0, str(PREVIEW_ROOT))

import preview_app  # noqa: E402
from guards import PreviewGuardError, _audit_hook  # noqa: E402

AS_OF = "2026-12-29"
WRITE_PROBE = r"D:\TradingBot\cio_preview_write_probe_do_not_create.txt"
DEFAULT_HEADERS = [
    (b"host", b"127.0.0.1:8183"),
    (b"accept", b"*/*"),
]


def _header_map(raw_headers: list[tuple[bytes, bytes]]) -> dict[str, str]:
    return {key.decode("latin1").lower(): value.decode("latin1") for key, value in raw_headers}


async def _asgi_request(
    method: str,
    url: str,
    headers: list[tuple[bytes, bytes]] | None = None,
) -> dict[str, object]:
    parsed = urlsplit(url)
    request_headers = list(headers or DEFAULT_HEADERS)
    messages: list[dict[str, object]] = []

    async def receive() -> dict[str, object]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, object]) -> None:
        messages.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": parsed.path or "/",
        "raw_path": (parsed.path or "/").encode("ascii"),
        "query_string": parsed.query.encode("ascii"),
        "headers": request_headers,
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8183),
    }
    await preview_app.app(scope, receive, send)
    start = next(item for item in messages if item.get("type") == "http.response.start")
    body = b"".join(item.get("body", b"") for item in messages if item.get("type") == "http.response.body")
    return {
        "status": start.get("status"),
        "headers": _header_map(list(start.get("headers") or [])),
        "body": body,
        "text": body.decode("utf-8"),
    }


def asgi_request(method: str, url: str, headers: list[tuple[bytes, bytes]] | None = None) -> dict[str, object]:
    return LOOP.run_until_complete(_asgi_request(method, url, headers))


def asgi_json(method: str, url: str) -> tuple[int, dict[str, object]]:
    response = asgi_request(method, url)
    payload = json.loads(str(response["text"]))
    return int(response["status"]), payload


def _expect_guard(event: str, args: tuple[object, ...]) -> None:
    try:
        _audit_hook(event, args)
    except PreviewGuardError:
        return
    raise AssertionError(f"{event} should be denied by the preview audit hook")


def test_preview_js_and_index_exist() -> None:
    assert (PREVIEW_ROOT / "preview.js").is_file()
    assert (PREVIEW_ROOT / "launch_preview.py").is_file()
    html = (PREVIEW_ROOT / "index.html").read_text(encoding="utf-8")
    js = (PREVIEW_ROOT / "preview.js").read_text(encoding="utf-8")
    assert "Research-only cache preview" in html
    assert 'id="mainContent"' in html
    assert "style-src-attr 'unsafe-inline'" in html
    assert "script-src 'self'" in html
    assert "connect-src 'self'" in html
    assert "app.js" not in html
    assert "clearPrefillIfDraftChanged" in js
    assert "prefill-field" in js


def test_index_and_static_allowlist() -> None:
    home = asgi_request("GET", "/")
    assert home["status"] == 200
    assert "Research-only cache preview" in str(home["text"])
    assert "Not live" in str(home["text"])
    csp = str(home["headers"].get("content-security-policy", ""))
    assert "style-src-attr 'unsafe-inline'" in csp
    assert "script-src 'self'" in csp
    assert "connect-src 'self'" in csp
    js = asgi_request("GET", "/preview.js")
    assert js["status"] == 200
    assert "apiGet" in str(js["text"])
    css = asgi_request("GET", "/static/driverStudies.css")
    assert css["status"] == 200
    assert asgi_request("GET", "/static/app.js")["status"] == 404
    assert asgi_request("GET", "/static/../webapp/main.py")["status"] == 404
    assert asgi_request("GET", "/static/%2e%2e/webapp/main.py")["status"] == 404


def test_host_origin_and_mutating_methods_fail_closed() -> None:
    bad_host = asgi_request("GET", "/", headers=[(b"host", b"evil.example:8183")])
    assert bad_host["status"] == 403
    bad_origin = asgi_request(
        "GET",
        "/",
        headers=[(b"host", b"127.0.0.1:8183"), (b"origin", b"http://evil.example")],
    )
    assert bad_origin["status"] == 403
    assert asgi_request("POST", "/api/research-desk/foundations")["status"] == 405
    assert asgi_request("GET", "/api/research-desk/notes")["status"] == 404
    assert asgi_request("GET", "/docs")["status"] == 404
    assert asgi_request("GET", "/openapi.json")["status"] == 404
    assert asgi_request("GET", "/api/research-desk/library")["status"] == 404
    assert asgi_request("GET", "/api/portfolio")["status"] == 404


def test_six_cache_routes_return_measured_payloads() -> None:
    status, drivers = asgi_json("GET", "/api/research-desk/driver-studies?frequency=daily&view=summary")
    assert status == 200
    assert drivers["ok"] is True
    assert isinstance(drivers["data"], dict) and drivers["data"]

    status, industry = asgi_json("GET", "/api/research-desk/industry-study?view=summary")
    assert status == 200
    assert industry["ok"] is True
    assert isinstance(industry["data"], dict) and industry["data"]

    status, foundations = asgi_json("GET", "/api/research-desk/foundations")
    assert status == 200
    assert foundations["ok"] is True
    assert foundations["data"]["schema_id"] == "research_foundations_v1"
    assert foundations["data"]["audience"] == "operator"
    assert foundations["data"]["places_order"] is False

    status, sources = asgi_json("GET", "/api/research-desk/source-coverage")
    assert status == 200
    assert sources["ok"] is True
    assert sources["data"]["schema_id"] == "research_source_coverage_v1"
    assert sources["data"]["network"] is False
    assert sources["data"]["live_api"] is False

    status, terrain = asgi_json("GET", f"/api/research-desk/market-terrain?horizon=1&as_of={AS_OF}")
    assert status == 200
    assert terrain["ok"] is True
    assert terrain["data"]["schema_id"] == "market_terrain_v1"
    assert terrain["data"]["horizon_sessions"] == 1

    status, prefill = asgi_json("GET", f"/api/research-desk/valuation-prefill?ticker=AAPL&as_of={AS_OF}")
    assert status == 200
    assert prefill["ok"] is True
    assert prefill["data"]["schema_id"] == "valuation_workbook_sources_v1"
    assert prefill["data"]["ticker"] == "AAPL"
    assert prefill["data"]["as_of"] == AS_OF

    dumped = json.dumps([drivers, industry, foundations, sources, terrain, prefill])
    assert ".env" not in dumped
    assert "D:/TradingBot" not in dumped
    assert "D:\\\\TradingBot" not in dumped


def test_audit_hook_denies_secret_paths_writes_network_and_process() -> None:
    _expect_guard("open", (str(PREVIEW_ROOT / ".env"), "r", None))
    _expect_guard("open", (str(PREVIEW_ROOT / ".env.local"), "r", None))
    _expect_guard("open", (WRITE_PROBE, "w", None))
    _expect_guard("os.remove", (WRITE_PROBE,))
    _expect_guard("socket.bind", (type("Sock", (), {"family": 2})(), ("127.0.0.1", 8183)))
    _expect_guard("socket.connect", (None, ("127.0.0.1", 8182)))
    _expect_guard("socket.connect", (None, ("127.0.0.1", 8183)))
    _expect_guard("socket.getaddrinfo", ("example.com", 443, 0, 0, 0))
    _expect_guard("socket.getaddrinfo", ("127.0.0.1", 8182, 0, 0, 0))
    _expect_guard("subprocess.Popen", ("echo", ["echo", "blocked"], None, None))
    _expect_guard("os.system", ("echo blocked",))
    assert not Path(WRITE_PROBE).exists()
    assert not (PREVIEW_ROOT / ".env").exists()


def test_sensitive_imports_denied() -> None:
    for name in ("webapp.main", "execution", "schwab_auth"):
        try:
            __import__(name)
            raise AssertionError(f"{name} import should be blocked")
        except PreviewGuardError:
            pass


def test_symlink_index_helper_requires_regular_preview_file() -> None:
    path = preview_app.preview_index_file()
    assert path is not None
    assert path == (PREVIEW_ROOT / "index.html").resolve()
    assert not path.is_symlink()
    escaped = preview_app._regular_file_inside(Path(r"D:\TradingBot\schwab_skill\webapp\main.py"), PREVIEW_ROOT)
    assert escaped is None
