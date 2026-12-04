"""Scan-detail side-panel chart: local library fallback and display wiring."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

STATIC = Path(__file__).resolve().parents[1] / "webapp" / "static"
VENDOR = STATIC / "vendor" / "lightweight-charts-4.1.3.standalone.production.js"
EXPECTED_SRI = "sha384-JZigAjwiaZtkUbA44CWkPaT3iBb/mU5pO6QOANp+OqHd4q+1+7MG1kzp2OOP9ZfP"


def _sri_sha384(data: bytes) -> str:
    import base64

    return "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode()


def test_vendored_lightweight_charts_matches_pinned_sri() -> None:
    data = VENDOR.read_bytes()
    assert b"LightweightCharts" in data
    assert _sri_sha384(data) == EXPECTED_SRI


def test_dashboard_falls_back_to_vendored_chart_library() -> None:
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "lightweight-charts@4.1.3" in html
    assert "data-fallback-src=\"/static/vendor/lightweight-charts-4.1.3.standalone.production.js" in html
    assert "fallbackApplied" in html
    assert EXPECTED_SRI in html


def test_scan_detail_chart_reserves_visible_box_and_full_width() -> None:
    css = (STATIC / "readability.css").read_text(encoding="utf-8")
    assert "#scanDetailPanel:not([data-state=\"empty\"]) .scan-detail-chart" in css
    assert "min-height: clamp(220px, 32vh, 320px)" in css
    # Canvas must have an explicit width so flex + overflow:hidden cannot
    # collapse the Lightweight Charts host to zero.
    assert ".scan-detail-chart-canvas {\n  width: 100%;" in css


def test_scan_detail_chart_loads_in_parallel_and_guards_stale_fetches() -> None:
    app_js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "Promise.all([loadScanDetailBrief(row), renderScanDetailChart(ticker)])" in app_js
    assert "function toScanDetailCandlestickData(candles)" in app_js
    assert "if (gen !== _scanDetailChartGen) return" in app_js
    assert "Loading price chart" in app_js


@pytest.fixture
def client() -> TestClient:
    from webapp import main as webapp_main

    with TestClient(webapp_main.app) as test_client:
        yield test_client


def test_vendored_chart_library_is_served(client: TestClient) -> None:
    resp = client.get("/static/vendor/lightweight-charts-4.1.3.standalone.production.js")
    assert resp.status_code == 200
    assert b"LightweightCharts" in resp.content
    assert _sri_sha384(resp.content) == EXPECTED_SRI
