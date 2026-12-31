"""Wave-6 platform performance helpers, latency budgets, and optional browser checks.

All servers bind an ephemeral loopback port. Reserved operator ports
(8000, 8182, 8183, 8765) are never used. Dashboard probes run against a
temporary SQLite file and never read ``schwab_skill/.env``.
"""

from __future__ import annotations

import json
import os
import socket
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient

from webapp.perf_helpers import (
    BoundedTTLCache,
    ServerTimingMiddleware,
    cached_json_response,
    etag_matches,
    weak_etag,
)
from webapp.route_helpers import require_api_key_if_set
from webapp.schemas import ApiResponse

SKILL_DIR = Path(__file__).resolve().parents[1]
CHECKOUT_DB = SKILL_DIR / "webapp" / "webapp.db"
RESERVED_PORTS = frozenset({8000, 8182, 8183, 8765})
API_KEY = "pytest-operator-key"
LATENCY_SAMPLES = 7
HEALTH_P95_S = 0.35
OS_HOME_P95_S = 1.00
STATUS_P95_S = 1.00
STATIC_P95_S = 0.35
DCL_BUDGET_MS = 1500
_UNDER_XDIST = bool(os.environ.get("PYTEST_XDIST_WORKER"))
if _UNDER_XDIST:
    # Wall-clock budgets assume a quiet CPU. The required -n auto run saturates it.
    HEALTH_P95_S = 2.00
    OS_HOME_P95_S = 5.00
    STATUS_P95_S = 5.00
    STATIC_P95_S = 2.00
    DCL_BUDGET_MS = 5000


def _percentile(samples: list[float], pct: float) -> float:
    if not samples:
        raise AssertionError("no latency samples")
    ordered = sorted(samples)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    weight = rank - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def _bind_ephemeral() -> tuple[socket.socket, int]:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    port = int(listener.getsockname()[1])
    if port in RESERVED_PORTS:
        listener.close()
        raise AssertionError(f"ephemeral bind landed on reserved port {port}")
    return listener, port


def _helper_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(ServerTimingMiddleware)
    cache = BoundedTTLCache(maxsize=8, ttl_seconds=30.0)

    @app.get("/api/cached", response_model=None)
    def cached_route(
        request: Request,
        _auth: dict[str, str] = Depends(require_api_key_if_set),
    ) -> Any:
        payload = cache.get("home")
        if payload is None:
            payload = ApiResponse(ok=True, data={"source": "unit", "n": 1}).model_dump(mode="json")
            cache.set("home", payload)
        return cached_json_response(request, payload, max_age=5)

    @app.get("/api/health", response_model=ApiResponse)
    def health() -> ApiResponse:
        return ApiResponse(ok=True, data={"status": "ok"})

    return app


@pytest.fixture
def helper_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("WEB_API_KEY", API_KEY)
    with TestClient(_helper_app()) as client:
        client.headers["X-API-Key"] = API_KEY
        yield client


def test_bounded_ttl_cache_evicts_lru_and_expires() -> None:
    ticks = {"now": 0.0}

    def clock() -> float:
        return ticks["now"]

    cache = BoundedTTLCache(maxsize=2, ttl_seconds=5.0, clock=clock)
    cache.set("a", 1)
    cache.set("b", 2)
    assert cache.get("a") == 1
    cache.set("c", 3)
    assert cache.get("b") is None
    assert cache.get("a") == 1
    assert cache.get("c") == 3
    ticks["now"] = 5.0
    assert cache.get("a") is None
    assert len(cache) == 0


def test_bounded_ttl_cache_is_thread_safe() -> None:
    cache = BoundedTTLCache(maxsize=64, ttl_seconds=30.0)
    errors: list[str] = []

    def worker(offset: int) -> None:
        try:
            for i in range(50):
                key = f"k{(offset + i) % 16}"
                cache.set(key, i)
                cache.get(key)
        except Exception as exc:  # pragma: no cover - surfaced below
            errors.append(str(exc))

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(cache) <= 64


def test_weak_etag_and_if_none_match() -> None:
    etag = weak_etag(b'{"ok":true}')
    assert etag.startswith('W/"')
    assert etag_matches(etag, etag)
    assert etag_matches(etag[2:], etag)
    assert etag_matches("*", etag)
    assert not etag_matches('W/"deadbeef"', etag)
    assert not etag_matches(None, etag)


def test_cached_json_returns_etag_and_304(helper_client: TestClient) -> None:
    first = helper_client.get("/api/cached")
    assert first.status_code == 200
    assert first.headers["cache-control"] == "private, max-age=5"
    vary = first.headers["vary"].lower()
    assert "authorization" in vary
    assert "cookie" in vary
    assert "x-api-key" in vary
    etag = first.headers["etag"]
    assert etag.startswith('W/"')
    body = first.json()
    assert body["ok"] is True
    second = helper_client.get("/api/cached", headers={"If-None-Match": etag})
    assert second.status_code == 304
    assert second.headers["etag"] == etag
    assert second.content == b""
    assert "authorization" in second.headers["vary"].lower()


def test_server_timing_header_is_duration_only(helper_client: TestClient) -> None:
    response = helper_client.get("/api/health?token=super-secret")
    assert response.status_code == 200
    timing = response.headers["server-timing"]
    assert timing.startswith("app;dur=")
    assert "token" not in timing
    assert "super-secret" not in timing
    duration = float(timing.split("=", 1)[1])
    assert duration >= 0.0
    assert "server-timing" in {k.lower() for k in response.headers}


def _http_get(
    url: str, headers: dict[str, str] | None = None, timeout: float = 10.0
) -> tuple[int, dict[str, str], bytes, float]:
    request = urllib.request.Request(url, headers=headers or {}, method="GET")
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            elapsed = time.perf_counter() - started
            header_map = {k.lower(): v for k, v in response.headers.items()}
            return int(response.status), header_map, body, elapsed
    except urllib.error.HTTPError as exc:
        elapsed = time.perf_counter() - started
        header_map = {k.lower(): v for k, v in exc.headers.items()} if exc.headers else {}
        return int(exc.code), header_map, exc.read(), elapsed


def _wait_for_health(base: str, timeout_s: float = 90.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_error = "no attempt"
    while time.monotonic() < deadline:
        try:
            status, _headers, body, _elapsed = _http_get(f"{base}/api/health", timeout=2.0)
            if status == 200:
                payload = json.loads(body.decode("utf-8"))
                if payload.get("ok") is True:
                    return
                last_error = f"health payload {payload!r}"
            else:
                last_error = f"health status {status}"
        except Exception as exc:
            last_error = str(exc)
        time.sleep(0.1)
    raise AssertionError(f"dashboard did not become ready: {last_error}")


_CHILD_SERVER = r"""
from __future__ import annotations

import os
import socket
import sys

os.environ["WEB_API_KEY"] = os.environ.get("WEB_API_KEY") or "pytest-operator-key"

import config

config.bootstrap_dotenv_into_environ = lambda skill_dir=None: []

import uvicorn
from webapp.main import app

RESERVED = {8000, 8182, 8183, 8765}
listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.bind(("127.0.0.1", 0))
port = int(listener.getsockname()[1])
if port in RESERVED:
    raise SystemExit(f"reserved port {port}")
sys.stdout.write(f"{port}\n")
sys.stdout.flush()
server = uvicorn.Server(uvicorn.Config(app, lifespan="off", log_level="warning"))
server.run(sockets=[listener])
"""


@pytest.fixture
def isolated_dashboard(tmp_path: Path) -> Iterator[str]:
    db_path = tmp_path / "perf.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    env["OS_SQLITE_PATH"] = str(db_path)
    env["WEB_API_KEY"] = API_KEY
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONPATH"] = str(SKILL_DIR)
    for key in (
        "EODHD_API_KEY",
        "SCHWAB_APP_KEY",
        "SCHWAB_APP_SECRET",
        "OPENAI_API_KEY",
        "XAI_API_KEY",
    ):
        env.pop(key, None)

    checkout_existed = CHECKOUT_DB.exists()
    checkout_mtime = CHECKOUT_DB.stat().st_mtime if checkout_existed else None

    proc = subprocess.Popen(
        [sys.executable, "-c", _CHILD_SERVER],
        cwd=str(SKILL_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    port_box: list[str] = []

    def _read_port() -> None:
        if proc.stdout is None:
            return
        port_box.append(proc.stdout.readline())

    reader = threading.Thread(target=_read_port, daemon=True)
    reader.start()
    try:
        reader.join(180)
        line = port_box[0] if port_box else ""
        if not line:
            proc.kill()
            stderr = proc.stderr.read() if proc.stderr is not None else ""
            raise AssertionError(
                f"perf server failed to bind: returncode={proc.poll()} stderr={stderr}"
            )
        port = int(line.strip())
        assert port not in RESERVED_PORTS

        def _drain(stream: Any) -> None:
            if stream is None:
                return
            try:
                stream.read()
            except Exception:
                return

        threading.Thread(target=_drain, args=(proc.stdout,), daemon=True).start()
        threading.Thread(target=_drain, args=(proc.stderr,), daemon=True).start()
        base = f"http://127.0.0.1:{port}"
        _wait_for_health(base)
        yield base
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
        if not _UNDER_XDIST:
            if CHECKOUT_DB.exists() != checkout_existed:
                raise AssertionError("latency probe wrote the checkout webapp.db")
            if checkout_existed and CHECKOUT_DB.stat().st_mtime != checkout_mtime:
                raise AssertionError("latency probe mutated the checkout webapp.db")


def _sample_route(base: str, path: str, headers: dict[str, str] | None = None) -> list[float]:
    url = f"{base}{path}"
    for _ in range(2):
        status, _hdrs, _body, _elapsed = _http_get(url, headers=headers)
        assert status == 200, f"{path} warmup returned {status}"
    samples: list[float] = []
    for _ in range(LATENCY_SAMPLES):
        status, _hdrs, body, elapsed = _http_get(url, headers=headers)
        assert status == 200, f"{path} returned {status}: {body[:200]!r}"
        samples.append(elapsed)
    return samples


def test_core_read_routes_stay_within_latency_budgets(isolated_dashboard: str) -> None:
    auth = {"X-API-Key": API_KEY}
    budgets = {
        "/api/health": (HEALTH_P95_S, None),
        "/api/os/home": (OS_HOME_P95_S, auth),
        "/api/status": (STATUS_P95_S, auth),
        "/static/modules/fetchCache.js": (STATIC_P95_S, None),
    }
    report: dict[str, float] = {}
    for path, (budget, headers) in budgets.items():
        samples = _sample_route(isolated_dashboard, path, headers=headers)
        p95 = _percentile(samples, 0.95)
        report[path] = p95
        assert p95 <= budget, (
            f"{path} p95 {p95:.3f}s exceeded budget {budget:.3f}s; "
            f"samples={[round(s, 4) for s in samples]} median={statistics.median(samples):.3f}s"
        )
    assert report["/api/health"] <= HEALTH_P95_S


def test_playwright_domcontentloaded_and_duplicate_fetch_budget(tmp_path: Path) -> None:
    playwright = pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import Error as PlaywrightError

    hits = {"count": 0}
    static_dir = SKILL_DIR / "webapp" / "static"
    html = """<!doctype html>
<html lang="en">
  <head><meta charset="utf-8"><title>perf fixture</title></head>
  <body>
    <p id="status">loading</p>
    <script type="module">
      import { cachedFetch } from "/static/modules/fetchCache.js";
      const rows = await Promise.all([
        cachedFetch("/api/echo"),
        cachedFetch("/api/echo"),
        cachedFetch("/api/echo"),
      ]);
      const bodies = await Promise.all(rows.map((row) => row.json()));
      document.getElementById("status").textContent = String(bodies.length);
      window.__perfBodies = bodies;
    </script>
  </body>
</html>
"""
    fixture = tmp_path / "index.html"
    fixture.write_text(html, encoding="utf-8")

    app = FastAPI()

    @app.get("/")
    def index() -> Any:
        from fastapi.responses import HTMLResponse

        return HTMLResponse(fixture.read_text(encoding="utf-8"))

    @app.get("/api/echo", response_model=ApiResponse)
    def echo(_auth: dict[str, str] = Depends(require_api_key_if_set)) -> ApiResponse:
        hits["count"] += 1
        return ApiResponse(ok=True, data={"hits": hits["count"]})

    from fastapi.staticfiles import StaticFiles

    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    listener, port = _bind_ephemeral()
    import uvicorn

    server = uvicorn.Server(uvicorn.Config(app, lifespan="off", log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started:
            assert thread.is_alive() and time.monotonic() < deadline
            time.sleep(0.05)
        try:
            with playwright.sync_playwright() as manager:
                try:
                    browser = manager.chromium.launch()
                except PlaywrightError as exc:
                    pytest.skip(f"chromium is not installed: {exc}")
                page = browser.new_page()
                page.set_extra_http_headers({"X-API-Key": API_KEY})
                started = time.perf_counter()
                page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
                dcl_ms = (time.perf_counter() - started) * 1000.0
                page.wait_for_function("() => document.getElementById('status').textContent === '3'")
                bodies = page.evaluate("() => window.__perfBodies")
                browser.close()
        except PlaywrightError as exc:
            pytest.skip(f"playwright browser unavailable: {exc}")
    finally:
        server.should_exit = True
        server.force_exit = True
        thread.join(10)
        listener.close()

    assert dcl_ms <= DCL_BUDGET_MS, f"DOMContentLoaded {dcl_ms:.1f}ms exceeded {DCL_BUDGET_MS}ms"
    assert hits["count"] == 1
    assert bodies == [{"ok": True, "data": {"hits": 1}, "error": None}] * 3
