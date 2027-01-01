"""Integration contract for the Terminal Pro v3 pages on the shared kit."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from webapp import main as webapp_main

STATIC = Path(__file__).resolve().parents[1] / "webapp" / "static"
KIT = STATIC / "proto" / "terminal"
HOME = STATIC / "terminal" / "index.html"

PAGES = {
    "/ticker": "ticker",
    "/research": "research",
    "/ideas": "ideas",
    "/journal": "journal",
    "/data": "data",
    "/intel": "intel",
    "/lab": "lab",
    "/system": "system",
}


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> TestClient:
    monkeypatch.delenv("WEB_API_KEY", raising=False)
    monkeypatch.delenv("WEB_LOCAL_OPERATOR_KEY", raising=False)
    monkeypatch.setattr("webapp.local_auth.LOCAL_OPERATOR_KEY_PATH", tmp_path / "missing_operator_key")
    with TestClient(webapp_main.app) as test_client:
        yield test_client


@pytest.mark.parametrize("route,page", sorted(PAGES.items()))
def test_v3_route_serves_shared_kit_page(client: TestClient, route: str, page: str) -> None:
    for path in (route, route + "/"):
        res = client.get(path)
        assert res.status_code == 200, path
        html = res.text
        assert "/static/proto/terminal/kit.css" in html
        assert "/static/proto/terminal/tokens.css" in html
        assert f"/static/proto/terminal/{page}.js" in html
        assert "/static/terminal/styles.css" not in html
        assert "What this tells you" not in html


def test_ticker_deep_link_serves_ticker_page(client: TestClient) -> None:
    res = client.get("/ticker/ETON")
    assert res.status_code == 200
    assert "/static/proto/terminal/ticker.js" in res.text


def test_classic_views_stay_reachable(client: TestClient) -> None:
    for path in ("/classic", "/?screen=research", "/?screen=ticker&symbol=ETON"):
        res = client.get(path)
        assert res.status_code == 200
        assert 'id="tickerHubSection"' in res.text


def test_home_nav_links_to_v3_pages() -> None:
    html = HOME.read_text(encoding="utf-8")
    for route in PAGES:
        assert f'href="{route}"' in html, route
    assert 'href="/classic"' in html
    for old in ("screen=ticker", "screen=research", "screen=ideas", "screen=journal", "screen=data", "screen=intel", "screen=backtest", "screen=diagnostics"):
        assert old not in html, old


def test_kit_nav_lists_every_page_and_is_documented() -> None:
    kit = (KIT / "kit.js").read_text(encoding="utf-8")
    for route in ["/", *PAGES.keys(), "/classic"]:
        assert f'href: "{route}"' in kit, route
    readme = (KIT / "README.md").read_text(encoding="utf-8")
    assert "mountHeader" in readme and "bindPalette" in readme


def test_pages_use_the_shared_kit_header() -> None:
    for page in PAGES.values():
        js = (KIT / f"{page}.js").read_text(encoding="utf-8")
        assert "kit.js" in js, page
        assert "mountHeader" in js, page


def test_journal_pillar_chips_do_not_wrap() -> None:
    css = (KIT / "kit.css").read_text(encoding="utf-8")
    block = css.rsplit(".pillar-leds {", 1)[1].split("}", 1)[0]
    assert "flex-wrap: nowrap" in block


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_v3_js_syntax() -> None:
    for name in ["kit", *PAGES.values()]:
        proc = subprocess.run(["node", "--check", str(KIT / f"{name}.js")], capture_output=True, text=True, check=False)
        assert proc.returncode == 0, f"{name}: {proc.stderr or proc.stdout}"


def test_research_page_contracts() -> None:
    js = (KIT / "research.js").read_text(encoding="utf-8")
    css = (KIT / "research.css").read_text(encoding="utf-8")
    assert "maybeDefaultPopulatedView" in js
    assert "/api/research-desk/alpha-disposition-evidence" in js
    assert "/api/signal-lab/signals" in js
    assert "/api/research-desk/alpha-digest" in js
    assert "[object Object]" not in js
    assert "labelOf(drivers.driver)" in js
    assert "@media (max-width: 768px)" in css


def test_intel_page_is_read_only() -> None:
    js = (KIT / "intel.js").read_text(encoding="utf-8")
    assert "/api/filing-intel/run" not in js
    assert "/api/filing-intel/ask" not in js
    assert "place_order" not in js
    assert "/classic?screen=ticker" not in js


