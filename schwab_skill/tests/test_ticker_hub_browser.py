"""Playwright smoke: ticker hub screen renders independent sections.

Deselected by default. Run with::

    python -m pytest tests/test_ticker_hub_browser.py -m browser_smoke
"""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Iterator

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import Browser, Playwright  # noqa: E402
from playwright.sync_api import Error as PlaywrightError  # noqa: E402

pytestmark = pytest.mark.browser_smoke

API_KEY = "pytest-operator-key"
RESERVED_PORTS = frozenset({8000, 8182, 8183, 8765})
SECTION_IDS = (
    "price_action",
    "capital_flow",
    "four_pillar_brief",
    "catalysts",
    "filing_intel",
    "xbrl_inflection",
    "insiders",
    "institutions",
    "short_interest",
    "earnings",
    "sic_profile",
    "company_history",
    "journal",
    "bench",
    "peers",
    "synapses",
)


@pytest.fixture(scope="module")
def served() -> Iterator[str]:
    import uvicorn

    from webapp.main import app

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    port = 0
    for _ in range(20):
        listener.close()
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        if port not in RESERVED_PORTS:
            break
    else:
        listener.close()
        raise AssertionError(f"ticker hub server bound a reserved port: {port}")
    server = uvicorn.Server(uvicorn.Config(app, lifespan="off", log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 60
        while not server.started:
            assert thread.is_alive() and time.monotonic() < deadline, "ticker hub server did not start"
            time.sleep(0.05)
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        server.force_exit = True
        thread.join(90)
        listener.close()
        assert not thread.is_alive(), "ticker hub server did not stop"


@pytest.fixture(scope="module")
def chromium(playwright: Playwright) -> Iterator[Browser]:
    try:
        browser = playwright.chromium.launch()
    except PlaywrightError as exc:
        pytest.skip(f"chromium is not installed (python -m playwright install chromium): {exc}")
    yield browser
    browser.close()


def test_ticker_hub_page_renders_sections(served: str, chromium: Browser) -> None:
    context = chromium.new_context(viewport={"width": 1280, "height": 800}, service_workers="block")
    context.add_init_script(f"localStorage.setItem('tradingbot.api_key', '{API_KEY}')")
    signed_in = context.request.post(f"{served}/api/auth/session", data={"api_key": API_KEY})
    assert signed_in.ok, signed_in.text()
    page = context.new_page()
    page.goto(
        f"{served}/?screen=ticker&symbol=PLAB",
        wait_until="domcontentloaded",
        timeout=90000,
    )
    page.wait_for_selector("#tickerHubSection", timeout=45000)
    page.wait_for_selector("#tickerHubHeading", timeout=60000)
    assert page.locator("body.ui-screen-ticker").count() == 1
    assert page.locator("#navTickerSearchInput").count() == 1
    for section_id in SECTION_IDS:
        card = page.locator(f"[data-ticker-hub-section='{section_id}']")
        assert card.count() == 1, section_id
        assert card.locator(".ticker-hub-why").count() == 1
        assert card.locator(".ticker-hub-stamp").count() == 1
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.locator("#tickerHubSection").is_visible()
    assert (
        page.locator(".ticker-hub-grid").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length")
        == 1
    )
    context.close()
