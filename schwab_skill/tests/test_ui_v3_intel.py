"""Smoke checks for the Terminal Pro Intel tape page."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

SKILL_DIR = Path(__file__).resolve().parents[1]
INTEL_HTML = SKILL_DIR / "webapp" / "static" / "terminal" / "intel.html"
INTEL_JS = SKILL_DIR / "webapp" / "static" / "terminal" / "intel.js"
INTEL_CSS = SKILL_DIR / "webapp" / "static" / "terminal" / "intel.css"


def test_intel_static_files_exist() -> None:
    assert INTEL_HTML.is_file()
    assert INTEL_JS.is_file()
    assert INTEL_CSS.is_file()
    html = INTEL_HTML.read_text(encoding="utf-8")
    assert "/static/terminal/styles.css" in html
    assert 'href="/intel"' in html
    assert 'aria-current="page"' in html
    js = INTEL_JS.read_text(encoding="utf-8")
    assert "escapeHtml" in js
    assert "/api/filing-intel/run" not in js
    assert "/api/filing-intel/ask" not in js
    assert "place_order" not in js


def test_intel_route_serves_html() -> None:
    from webapp.main import app

    client = TestClient(app)
    for path in ("/intel", "/intel/"):
        response = client.get(path)
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")
        text = response.text
        assert "INSTANT PREVIEW" in text
        assert "/static/terminal/intel.js" in text
        assert "/static/terminal/styles.css" in text
        assert 'id="syncPill"' in text
        assert 'id="paletteModal"' in text
        assert "FILING INTEL" in text
