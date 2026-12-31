"""axe-core checks for every primary platform screen on an ephemeral port."""

from __future__ import annotations

import importlib.util
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from cio_a11y_harness import STATIC_DIR, FixtureHost

pytestmark = pytest.mark.a11y

SCREENS = (
    ("/?screen=operations", "home"),
    ("/?screen=research&section=company&ticker=AAA", "ticker"),
    ("/?screen=research&section=brief", "research"),
    ("/?screen=operations&section=scan", "ideas"),
    ("/?screen=operations&section=scorecard", "journal"),
    ("/?screen=research&section=data-sources", "data"),
    ("/?screen=backtest&section=os", "lab"),
    ("/?screen=intel", "intel"),
    ("/?screen=diagnostics", "system"),
)
SERIOUS = {"serious", "critical"}


def _unavailable(reason: str) -> None:
    if (os.environ.get("A11Y_REQUIRE_BROWSER") or "").strip() == "1":
        pytest.fail(reason)
    pytest.skip(reason)


@pytest.fixture(scope="module")
def axe_source() -> str:
    spec = importlib.util.find_spec("axe_playwright_python")
    locations = list(spec.submodule_search_locations or []) if spec else []
    for location in locations:
        script = Path(location) / "axe.min.js"
        if script.is_file():
            return script.read_text(encoding="utf-8")
    _unavailable("axe-core is not installed (pip install axe-playwright-python)")
    raise AssertionError("unreachable")


@pytest.fixture(scope="module")
def browser() -> Iterator[Any]:
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        _unavailable("Playwright is not installed")
    with sync_playwright() as playwright:
        try:
            instance = playwright.chromium.launch()
        except Error as exc:
            _unavailable(f"Chromium could not start: {str(exc).splitlines()[0]}")
        yield instance
        instance.close()


@pytest.fixture(scope="module")
def host() -> Iterator[FixtureHost]:
    from webapp.static_assets import render_dashboard_html

    html = bytes(render_dashboard_html(STATIC_DIR / "index.html").body).decode("utf-8")
    fixture = FixtureHost(html).start()
    yield fixture
    fixture.stop()


def _serious(violations: list[dict[str, Any]]) -> list[str]:
    out: list[str] = []
    for item in violations:
        if str(item.get("impact") or "") not in SERIOUS:
            continue
        nodes = item.get("nodes") or []
        target = ""
        if nodes:
            target = str((nodes[0].get("target") or [""])[0])
        out.append(f"{item.get('id')}: {item.get('help')} ({target})")
    return out


@pytest.mark.parametrize(("path", "name"), SCREENS)
def test_platform_screens_have_no_serious_axe_violations(
    browser: Any,
    host: FixtureHost,
    axe_source: str,
    path: str,
    name: str,
) -> None:
    context = browser.new_context(
        viewport={"width": 1280, "height": 800},
        reduced_motion="reduce",
        service_workers="block",
    )
    context.add_init_script(
        """
        localStorage.setItem("tradingbot.api_key", "fixture");
        localStorage.setItem("tradingbot.ui.feature_guide_seen", "1");
        """
    )
    page = context.new_page()
    page.goto(host.origin + path, wait_until="domcontentloaded")
    page.wait_for_selector("#mainContent")
    page.wait_for_selector("#workspaceTabs [data-nav-group]")
    page.wait_for_function("() => /ui-screen-/.test(document.body.className)")
    page.wait_for_timeout(700)
    page.add_script_tag(content=axe_source)
    result = page.evaluate(
        """async () => {
          return await axe.run(document, {
            runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
          });
        }"""
    )
    context.close()
    failures = _serious(result.get("violations") or [])
    assert not failures, f"{name} {path} serious/critical axe violations: {failures}"


@pytest.mark.parametrize(("path", "name"), SCREENS)
def test_phone_screens_have_no_serious_axe_violations(
    browser: Any,
    host: FixtureHost,
    axe_source: str,
    path: str,
    name: str,
) -> None:
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        reduced_motion="reduce",
        service_workers="block",
    )
    context.add_init_script(
        """
        localStorage.setItem("tradingbot.api_key", "fixture");
        localStorage.setItem("tradingbot.ui.feature_guide_seen", "1");
        """
    )
    page = context.new_page()
    page.goto(host.origin + path, wait_until="domcontentloaded")
    page.wait_for_selector(".mobile-primary-dock [data-mobile-nav-group=home]")
    page.wait_for_function("() => /ui-screen-/.test(document.body.className)")
    page.wait_for_timeout(700)
    overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    page.add_script_tag(content=axe_source)
    result = page.evaluate(
        """async () => await axe.run(document, {
          runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
        })"""
    )
    context.close()
    assert overflow <= 8, f"phone {name} overflow {overflow}px"
    failures = _serious(result.get("violations") or [])
    assert not failures, f"phone {name} {path} serious/critical axe violations: {failures}"
