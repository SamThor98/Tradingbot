"""Platform smoke: every registered GET route must not return HTTP 500.

Path params come from fixtures. Required query params are filled from the
OpenAPI schema plus a small fixture map. Routes that need live broker, SEC
export, SSE, or Schwab OAuth config are skipped with a reason.
"""

from __future__ import annotations

import re

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.routing import Mount, Route

from webapp.main import app

PATH_FIXTURES = {
    "ticker": "AAPL",
    "ticker_a": "AAPL",
    "ticker_b": "MSFT",
    "name": "missing-artifact.json",
    "task_id": "missing-task",
    "run_id": "missing-run",
    "trade_id": "missing-trade",
    "tab_id": "today",
    "symbol": "AAPL",
}

QUERY_FIXTURES = {
    "ticker": "AAPL",
    "tickers": "AAPL,MSFT",
    "as_of": "2026-12-29",
    "error": "fixture",
    "source": "platform_smoke",
    "ticker_b": "MSFT",
}

# Probe on a fixture env (no Schwab keys, no EDGAR UA) found these 5xx.
SKIP_REASONS = {
    "/api/events": "SSE stream stays open; not a finite GET.",
    "/api/oauth/schwab/callback": "OAuth callback needs a live Schwab redirect.",
    "/api/oauth/schwab/market/callback": "Market OAuth callback needs a live Schwab redirect.",
    "/api/oauth/schwab/start": "OAuth start redirects to Schwab and needs SCHWAB_ACCOUNT_APP_KEY.",
    "/api/oauth/schwab/market/start": "Market OAuth start redirects to Schwab and needs SCHWAB_MARKET_APP_KEY.",
    "/api/oauth/schwab/authorize-url": "Needs SCHWAB_ACCOUNT_APP_KEY; fixture env returns 503.",
    "/api/oauth/schwab/market/authorize-url": "Needs SCHWAB_MARKET_APP_KEY; fixture env returns 503.",
    "/api/book/export": "Needs broker authorization; fixture env returns 500 auth_error.",
    "/api/research/dossier/{ticker}/export": "Needs SEC export config; fixture env returns 500 config_error.",
    "/api/research/dossier/{ticker}/fundamental-workbook": (
        "Needs SEC workbook config; fixture env returns 500 config_error."
    ),
}

_PATH_PARAM = re.compile(r"\{([^}]+)\}")


def _nested_routes(route: object) -> list[object]:
    nested = getattr(route, "routes", None)
    if nested:
        return list(nested)
    original = getattr(route, "original_router", None)
    nested = getattr(original, "routes", None) if original is not None else None
    return list(nested) if nested else []


def _iter_get_routes() -> list[tuple[str, APIRoute | Route]]:
    """Walk top-level routes and FastAPI ``_IncludedRouter`` wrappers."""
    found: list[tuple[str, APIRoute | Route]] = []
    seen: set[str] = set()

    def _walk(routes: list[object]) -> None:
        for route in routes:
            if isinstance(route, Mount):
                continue
            if isinstance(route, APIRoute | Route):
                methods = route.methods or set()
                path = getattr(route, "path", "")
                if "GET" in methods and path and path not in seen:
                    seen.add(path)
                    found.append((path, route))
                continue
            nested = _nested_routes(route)
            if nested:
                _walk(nested)

    _walk(list(app.routes))
    return found


def _fill_path(path: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in PATH_FIXTURES:
            raise AssertionError(f"No path fixture for {{{name}}} in {path}")
        return PATH_FIXTURES[name]

    return _PATH_PARAM.sub(_replace, path)


def _required_query(path: str) -> dict[str, str]:
    schema = app.openapi()
    spec = (schema.get("paths") or {}).get(path) or {}
    get_spec = spec.get("get") or {}
    params: dict[str, str] = {}
    for item in get_spec.get("parameters") or []:
        if item.get("in") != "query" or not item.get("required"):
            continue
        name = str(item.get("name") or "")
        if not name:
            continue
        if name not in QUERY_FIXTURES:
            raise AssertionError(f"No query fixture for required {name} on {path}")
        params[name] = QUERY_FIXTURES[name]
    return params


def _extra_query(path: str) -> dict[str, str]:
    """Query keys some handlers read even when OpenAPI does not mark them required."""
    extras: dict[str, str] = {}
    if path in {"/api/sec/compare", "/sec/compare"}:
        extras["ticker"] = "AAPL"
        extras["ticker_b"] = "MSFT"
    if path == "/api/position-intel/lookup":
        extras["ticker"] = "AAPL"
    if path.startswith("/api/research-desk/reconciled-"):
        extras["ticker"] = "CAT" if "net-income" in path else ("WMT" if "wmt" in path else "CVX")
        extras["as_of"] = "2026-12-29"
    return extras


def test_skip_reasons_are_documented() -> None:
    registered = {path for path, _route in _iter_get_routes()}
    missing = [path for path in SKIP_REASONS if path not in registered]
    assert missing == [], f"Skip list names routes that are not registered: {missing}"
    openapi_gets = {
        path for path, methods in (app.openapi().get("paths") or {}).items() if "get" in (methods or {})
    }
    uncovered = sorted(openapi_gets - registered)
    assert uncovered == [], f"OpenAPI GET routes missing from the smoke walk: {uncovered}"
    empty = [path for path, reason in SKIP_REASONS.items() if not str(reason).strip()]
    assert empty == [], f"Skip reasons must be non-empty: {empty}"


def test_platform_get_routes_do_not_500() -> None:
    failures: list[str] = []
    called = 0
    skipped = 0
    with TestClient(app) as client:
        for path, _route in _iter_get_routes():
            if path in SKIP_REASONS:
                skipped += 1
                continue
            url = _fill_path(path)
            params = _required_query(path)
            params.update(_extra_query(path))
            response = client.get(url, params=params or None)
            called += 1
            if response.status_code >= 500:
                preview = (response.text or "")[:240].replace("\n", " ")
                failures.append(f"{path} -> {response.status_code} {preview}")
    assert called > 0, "No GET routes were called"
    assert skipped == len(SKIP_REASONS)
    assert called + skipped == len(_iter_get_routes())
    assert failures == [], "GET routes returned 5xx:\n" + "\n".join(failures)


@pytest.mark.parametrize("path,reason", sorted(SKIP_REASONS.items()))
def test_live_data_routes_are_skipped_with_reason(path: str, reason: str) -> None:
    assert path.startswith("/")
    assert reason.strip()
