"""CIO acceptance browser matrix: every Research view at 3 viewports and 2 cutoffs.

Deselected by default. Run it with::

    python -m playwright install chromium
    python -m pytest tests/test_cio_acceptance_browser.py -m browser_smoke

The real dashboard app is served from this process on an ephemeral loopback port
over the synthetic evidence in ``cio_acceptance_world``. No running dashboard is
needed and requests to other hosts never leave the browser.
"""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import pytest
from cio_acceptance_world import (
    AS_OF,
    EARLIER_AS_OF,
    LOOPBACK,
    MODE_FIXTURE,
    World,
    acceptance_world,
    checkout_files,
)

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import (  # noqa: E402
    Browser,
    BrowserContext,
    ConsoleMessage,
    Page,
    Playwright,
    Request,
    Response,
    Route,
)
from playwright.sync_api import Error as PlaywrightError  # noqa: E402

pytestmark = pytest.mark.browser_smoke

API_KEY = "pytest-operator-key"
RESERVED_PORTS = frozenset({8000, 8182, 8183, 8765})
VIEWPORTS = {"desktop": (1440, 900), "tablet": (820, 1180), "phone": (390, 844)}
COMBINATIONS = [(name, as_of) for name in VIEWPORTS for as_of in (AS_OF, EARLIER_AS_OF)]
SETTLE_TIMEOUT_S = 45.0
QUIET_S = 0.4
# The chart library is pinned by an integrity hash, so its offline stub is always refused.
BLOCKED_CHART_LIBRARY = (
    "Failed to find a valid digest in the 'integrity' attribute",
    "https://unpkg.com/lightweight-charts",
)


@dataclass(frozen=True)
class View:
    """A Research tab: the section it opens, the desk routes it must call, and the state it must reach."""

    section: str
    calls: frozenset[str] = frozenset()
    state: str = "success"


def _view(section: str, *calls: str, state: str = "success") -> View:
    return View(section, frozenset(f"/api/research-desk/{name}" for name in calls), state)


VIEWS = {
    # The broker boundary is stubbed out, so holdings must show their error state.
    "portfolio": _view("portfolioSection", state="error"),
    "brief": _view("researchBriefSection", "brief"),
    "map": _view("researchMapSection", "map"),
    "sectors": _view("researchSectorsSection", "sectors"),
    "earnings": _view("researchEarningsSection", "earnings"),
    "financing": _view("researchFinancingSection", "financing"),
    # Company, valuation and check wait for a ticker before they request anything.
    "company": _view("researchCompanySection", state="empty"),
    "screener": _view("researchScreenerSection", "screener", "cached-screener", state="empty"),
    "notes": _view("researchNotesSection", "notes"),
    "library": _view("researchLibrarySection", "library", state="empty"),
    "following": _view("researchFollowingSection", "following"),
    "edge": _view("researchEdgeSection", "edge", "prospective-evidence", "prospective-readiness-audit"),
    "drivers": _view(
        "researchDriverStudiesSection",
        "driver-studies",
        "industry-total-return-evidence",
        "relationship-study",
        "tail-risk-evidence",
    ),
    "foundations": _view("researchFoundationsSection", "foundations"),
    "sources": _view(
        "researchSourceCoverageSection",
        "source-coverage",
        "data-repair-readiness",
        "benchmark-qualification-evidence",
    ),
    "guide": _view("researchGuideSection", "guide"),
    "terrain": _view("researchMarketTerrainSection", "market-terrain", "macro-sources"),
    "valuation": _view("researchValuationWorkbookSection"),
    "check": _view("quickCheckSection", state="static"),
}

# The UI hardcodes most cutoffs, so the matrix sets as_of on the wire instead.
FLEXIBLE_CUTOFF_ROUTES = frozenset(
    f"/api/research-desk/{name}"
    for name in (
        "driver-studies",
        "industry-study",
        "market-terrain",
        "valuation-prefill",
        "watchlist-market-data",
        "macro-sources",
    )
)
FIXED_CUTOFF_ROUTES = frozenset(
    f"/api/research-desk/{name}"
    for name in (
        "cached-screener",
        "company-operating-history",
        "relationship-study",
        "tail-risk-evidence",
        "benchmark-qualification-evidence",
    )
)
AS_OF_ROUTES = FLEXIBLE_CUTOFF_ROUTES | FIXED_CUTOFF_ROUTES


@dataclass(frozen=True)
class Served:
    world: World
    url: str


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Served]:
    import uvicorn

    before = checkout_files()
    with acceptance_world(MODE_FIXTURE, tmp_path_factory.mktemp("cio-browser")) as world:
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
            raise AssertionError(f"acceptance server bound a reserved port: {port}")
        # lifespan off: the bot loop and schedulers must not start.
        server = uvicorn.Server(uvicorn.Config(world.app, lifespan="off", log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 20
            while not server.started:
                assert thread.is_alive() and time.monotonic() < deadline, "the acceptance server did not start"
                time.sleep(0.05)
            yield Served(world, f"http://127.0.0.1:{port}")
        finally:
            server.should_exit = True
            server.force_exit = True
            thread.join(30)
            listener.close()
            assert not thread.is_alive(), "the acceptance server did not stop"
    assert checkout_files() == before, "the served dashboard wrote to the checkout"


@pytest.fixture(scope="module")
def chromium(playwright: Playwright) -> Iterator[Browser]:
    try:
        browser = playwright.chromium.launch()
    except PlaywrightError as exc:
        pytest.skip(f"chromium is not installed (python -m playwright install chromium): {exc}")
    yield browser
    browser.close()


def _with_as_of(url: str, as_of: str) -> str:
    parts = urlsplit(url)
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True) if key != "as_of"]
    return urlunsplit(parts._replace(query=urlencode([*query, ("as_of", as_of)])))


def _open_context(browser: Browser, served: Served, viewport: str, as_of: str) -> BrowserContext:
    width, height = VIEWPORTS[viewport]
    context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
    context.add_init_script(f"localStorage.setItem('tradingbot.api_key', '{API_KEY}')")

    def handle(route: Route) -> None:
        parts = urlsplit(route.request.url)
        if parts.hostname not in LOOPBACK:
            kinds = {"stylesheet": "text/css", "script": "text/javascript"}
            content_type = kinds.get(route.request.resource_type, "text/plain")
            route.fulfill(status=200, content_type=content_type, body="", headers={"access-control-allow-origin": "*"})
        elif parts.path in AS_OF_ROUTES:
            route.continue_(url=_with_as_of(route.request.url, as_of))
        else:
            route.continue_()

    context.route(lambda url: url.startswith("http"), handle)
    # Sign in first, as a returning operator would. The session cookie is what authenticates /api/events.
    signed_in = context.request.post(f"{served.url}/api/auth/session", data={"api_key": API_KEY})
    assert signed_in.ok, signed_in.text()
    return context


@dataclass
class Watch:
    """Everything the browser complained about, and the desk requests still in flight."""

    page: Page
    problems: list[str] = field(default_factory=list)
    pending: set[Request] = field(default_factory=set)
    desk_paths: set[str] = field(default_factory=set)
    dated: list[Response] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.page.on("console", self._console)
        self.page.on("pageerror", lambda error: self.problems.append(f"uncaught: {error}"))
        self.page.on("request", self._started)
        self.page.on("response", self._answered)
        self.page.on("requestfinished", lambda request: self.pending.discard(request))
        self.page.on("requestfailed", lambda request: self.pending.discard(request))

    def _console(self, message: ConsoleMessage) -> None:
        if message.type == "error" and not all(part in message.text for part in BLOCKED_CHART_LIBRARY):
            self.problems.append(f"console: {message.text} @ {message.location.get('url', '')}")

    def _started(self, request: Request) -> None:
        path = urlsplit(request.url).path
        if path.startswith("/api/research-desk/"):
            self.pending.add(request)
            self.desk_paths.add(path)

    def _answered(self, response: Response) -> None:
        if urlsplit(response.url).path in AS_OF_ROUTES:
            self.dated.append(response)

    def settle(self, section: str) -> str:
        """Wait until the section has left its loading state and desk requests are quiet."""
        locator = self.page.locator(f"#{section}")
        locator.wait_for(state="visible", timeout=SETTLE_TIMEOUT_S * 1000)
        deadline = time.monotonic() + SETTLE_TIMEOUT_S
        quiet_since = time.monotonic()
        while True:
            self.page.wait_for_timeout(50)
            state = locator.get_attribute("data-async-state") or "static"
            if self.pending or state == "loading":
                quiet_since = time.monotonic()
            if time.monotonic() - quiet_since >= QUIET_S:
                return state
            assert time.monotonic() < deadline, f"{section} stuck: {state}, {[r.url for r in self.pending]}"


@dataclass(frozen=True)
class Combination:
    context: BrowserContext
    as_of: str


@pytest.fixture(scope="module", params=COMBINATIONS, ids=lambda combo: f"{combo[0]}-{combo[1]}")
def combination(request: pytest.FixtureRequest, chromium: Browser, served: Served) -> Iterator[Combination]:
    viewport, as_of = request.param
    context = _open_context(chromium, served, viewport, as_of)
    yield Combination(context, as_of)
    context.close()


@pytest.mark.parametrize("name", VIEWS)
def test_research_view_loads_without_console_errors(combination: Combination, served: Served, name: str) -> None:
    view = VIEWS[name]
    page = combination.context.new_page()
    watch = Watch(page)
    try:
        page.goto(f"{served.url}/?screen=research", wait_until="domcontentloaded")
        # On a phone the tab strip is collapsed, so click the tab itself.
        page.locator(f'[data-research-tab-btn="{name}"]').first.evaluate("button => button.click()")
        assert watch.settle(view.section) == view.state
        assert page.locator(f"#{view.section}").inner_text().strip()
        assert view.calls <= watch.desk_paths
        for response in watch.dated:
            data = response.json()["data"]
            assert data["as_of"] == combination.as_of, response.url
            fixed = urlsplit(response.url).path in FIXED_CUTOFF_ROUTES
            assert (data["status"] == "invalid") is (fixed and combination.as_of != AS_OF), (
                response.url,
                data["status"],
            )
        assert watch.problems == []
    finally:
        page.close()
    assert served.world.order_calls == []
    assert served.world.network_attempts == []


def test_the_watcher_reports_console_and_page_errors(chromium: Browser) -> None:
    """Without this, a broken listener would make the whole matrix pass."""
    page = chromium.new_page()
    watch = Watch(page)
    page.evaluate("console.error('planted console error')")
    page.evaluate("setTimeout(() => { throw new Error('planted page error') })")
    page.wait_for_timeout(100)
    page.close()
    assert [problem.split(":")[0] for problem in watch.problems] == ["console", "uncaught"]
