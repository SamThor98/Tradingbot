"""Smoke contract for Terminal Pro Research Desk page."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from webapp import main as webapp_main

STATIC = Path(__file__).resolve().parents[1] / "webapp" / "static" / "terminal"

LEGACY_BLOAT = (
    "What this tells you",
    "data-theme",
    "Pro Mode",
    "Dark Mode",
    "Comfort Mode",
    'screen=research',
    "/static/index.html",
)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> TestClient:
    monkeypatch.delenv("WEB_API_KEY", raising=False)
    monkeypatch.delenv("WEB_LOCAL_OPERATOR_KEY", raising=False)
    monkeypatch.setattr("webapp.local_auth.LOCAL_OPERATOR_KEY_PATH", tmp_path / "missing_operator_key")
    with TestClient(webapp_main.app) as test_client:
        yield test_client


def test_research_route_serves_terminal_html(client: TestClient) -> None:
    for path in ("/research", "/research/"):
        res = client.get(path)
        assert res.status_code == 200
        html = res.text
        assert "Research Desk" in html or "RESEARCH QUEUE" in html
        assert "/static/terminal/styles.css" in html
        assert "/static/terminal/research.css" in html
        assert "/static/terminal/research.js" in html
        assert 'href="/research"' in html
        assert 'aria-current="page"' in html
        for needle in LEGACY_BLOAT:
            assert needle not in html, f"legacy bloat {needle!r} in {path}"


def test_research_static_assets_exist() -> None:
    assert (STATIC / "research.html").is_file()
    assert (STATIC / "research.css").is_file()
    assert (STATIC / "research.js").is_file()


def test_research_js_syntax() -> None:
    js_path = STATIC / "research.js"
    proc = subprocess.run(
        ["node", "--check", str(js_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_research_wave2_visual_contracts() -> None:
    css = (STATIC / "research.css").read_text(encoding="utf-8")
    js = (STATIC / "research.js").read_text(encoding="utf-8")
    mobile = css.split("@media (max-width: 768px)", 1)[1]
    assert "grid-template-columns: minmax(0, 1fr)" in mobile
    assert "display: flex" in mobile
    assert "flex-direction: column" in mobile
    assert "width: 100%" in mobile
    assert "box-sizing: border-box" in mobile
    assert "maybeDefaultPopulatedView" in js
    assert 'setView("hypotheses", { fromUser: false })' in js
    assert 'setView("studies", { fromUser: false })' in js
    assert "userPickedView" in js
    assert "res.status === 200" in js
    assert 'setSyncMode("live")' in js
    assert ".page-sync-badge[hidden]" in css
    assert "display: none" in css.split(".page-sync-badge[hidden]", 1)[1][:80]
    assert "/api/research-desk/alpha-disposition-evidence" in js
    assert "/api/signal-lab/signals" in js
    assert "/api/research-desk/alpha-digest" in js