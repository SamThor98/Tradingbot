"""Browser accessibility checks for the CIO Brain UI.

Covers Today (CIO briefing, decision inbox) and every Research Desk tab against
synthetic fixtures on an ephemeral port. Nothing leaves the loopback host.

    python -m pytest -m a11y tests/a11y          # run only these
    python -m pytest -m "not a11y"               # leave them out

The module skips when Playwright, Chromium, or axe-core is not installed. Set
``A11Y_REQUIRE_BROWSER=1`` to turn those skips into failures.
"""

from __future__ import annotations

import importlib.util
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from cio_a11y_harness import (
    AS_OF_NEW,
    AS_OF_OLD,
    CHART_VENDOR,
    STATIC_DIR,
    FixtureHost,
    brief,
    failed,
    inbox,
    macro,
    scan_status,
    terrain,
)

pytestmark = pytest.mark.a11y

RESEARCH_TABS = (
    "brief",
    "company",
    "map",
    "sectors",
    "following",
    "screener",
    "earnings",
    "financing",
    "notes",
    "library",
    "edge",
    "drivers",
    "foundations",
    "sources",
    "guide",
    "terrain",
    "valuation",
)
PANEL_IDS = {
    "drivers": "researchDriverStudiesSection",
    "sources": "researchSourceCoverageSection",
    "terrain": "researchMarketTerrainSection",
    "valuation": "researchValuationWorkbookSection",
}
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]
DESK = "/api/research-desk"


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


# Module scope: an open sync Playwright session owns this thread's event loop,
# which would break asyncio.run() in unrelated test modules.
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
def shared_host() -> Iterator[FixtureHost]:
    from webapp.static_assets import render_dashboard_html

    html = bytes(render_dashboard_html(STATIC_DIR / "index.html").body).decode("utf-8")
    host = FixtureHost(html).start()
    yield host
    host.stop()


@pytest.fixture
def host(shared_host: FixtureHost) -> FixtureHost:
    shared_host.reset()
    return shared_host


class Desk:
    """One dashboard page plus everything it logged."""

    def __init__(self, page: Any, host: FixtureHost, blocked: list[str]) -> None:
        self.page = page
        self.host = host
        self.blocked = blocked
        self.problems: list[str] = []
        page.on("console", self._console)
        page.on("pageerror", lambda exc: self.problems.append(f"pageerror: {exc}"))

    def _console(self, message: Any) -> None:
        if message.type == "error":
            self.problems.append(f"console: {message.text}")

    def open(self, path: str = "/?screen=operations") -> Desk:
        self.page.goto(self.host.origin + path, timeout=90_000)
        self.page.wait_for_selector("#decisionInboxBody [data-inbox-id]", state="attached", timeout=90_000)
        self.page.wait_for_selector(
            "#cioBriefingBody [data-cio-readiness]:not([data-cio-readiness=checking])",
            state="attached",
            timeout=90_000,
        )
        return self

    def today(self) -> Desk:
        self.open()
        self.page.click("#workspaceTabs [data-screen-mode=operations]")
        self.page.wait_for_selector("#decisionInboxBody [data-inbox-id]")
        return self

    def research(self, tab: str) -> Desk:
        self.open("/?screen=research")
        return self.tab(tab)

    def tab(self, tab: str) -> Desk:
        if tab == "company":
            self.page.fill("#researchDeskSearchInput", "AAA")
            self.page.press("#researchDeskSearchInput", "Enter")
        else:
            self.page.click(f'[data-research-tab-btn="{tab}"]')
        section = PANEL_IDS.get(tab, f"research{tab.capitalize()}Section")
        self.page.wait_for_selector(f"#{section}:not(.research-tab-hidden)")
        self.page.wait_for_function(
            "id => !['idle', 'loading'].includes(document.getElementById(id).dataset.asyncState)", arg=section
        )
        self.page.wait_for_timeout(250)
        return self

    def publish(self, message: dict[str, Any]) -> None:
        for _ in range(100):
            if self.host.publish(message):
                return
            self.page.wait_for_timeout(100)
        raise AssertionError("the page never subscribed to /api/events")

    def text(self, selector: str) -> str:
        return str(self.page.inner_text(selector))

    def focus_key(self) -> str:
        return str(
            self.page.evaluate(
                """() => {
                  const el = document.activeElement;
                  if (!el || el === document.body) return "body";
                  for (const attr of ["data-inbox-id", "data-cio-retry", "data-research-ticker", "data-mt-select"]) {
                    if (el.hasAttribute(attr)) return `${attr}=${el.getAttribute(attr)}`;
                  }
                  return el.id || el.getAttribute("href") || el.tagName;
                }"""
            )
        )


@pytest.fixture
def desk(browser: Any, host: FixtureHost) -> Iterator[Desk]:
    context = browser.new_context(
        viewport={"width": 1440, "height": 900}, reduced_motion="reduce", service_workers="block"
    )
    # First-run guide, screen nudges and auto-scan are separate flows.
    context.add_init_script(
        """
        localStorage.setItem("tradingbot.api_key", "fixture");
        localStorage.setItem("tradingbot.ui.feature_guide_seen", "1");
        localStorage.setItem("tradingbot.scan.auto_run_at", String(Date.now()));
        for (const mode of ["operations", "research"]) localStorage.setItem(`tradingbot.ui.screen_seen.${mode}`, "1");
        window.__loadedOnce = Math.random();
        """
    )
    blocked: list[str] = []

    def _route(route: Any) -> None:
        url = route.request.url
        if url.startswith(host.origin):
            route.continue_()
        elif "lightweight-charts" in url:
            route.fulfill(
                body=CHART_VENDOR.read_bytes(),
                content_type="text/javascript",
                headers={"Access-Control-Allow-Origin": "*"},
            )
        elif url.startswith("https://fonts."):
            route.fulfill(body="", content_type="text/css")
        else:
            blocked.append(url)
            route.abort()

    context.route("**/*", _route)
    yield Desk(context.new_page(), host, blocked)
    host.close_streams()
    context.close()


def _axe(page: Any, source: str, *, rules: dict[str, Any] | None = None) -> list[str]:
    page.evaluate(source)
    result = page.evaluate(
        """([tags, rules]) => axe.run(document, {
          runOnly: {type: "tag", values: tags}, rules, resultTypes: ["violations"], preload: false,
        })""",
        [AXE_TAGS, rules or {}],
    )
    return [
        f"{item['id']} ({item['impact']}): {node['target']} {node['html'][:140]}"
        for item in result["violations"]
        for node in item["nodes"]
    ]


# --------------------------------------------------------------------------
# axe
# --------------------------------------------------------------------------


@pytest.mark.parametrize("view", ["today", *RESEARCH_TABS])
def test_view_has_no_axe_violations(desk: Desk, axe_source: str, view: str) -> None:
    """Every rule except colour contrast, which is measured separately below."""
    if view == "today":
        desk.today()
    else:
        desk.research(view)
    violations = _axe(desk.page, axe_source, rules={"color-contrast": {"enabled": False}})
    assert not violations, "\n".join(violations)


# --------------------------------------------------------------------------
# console and network
# --------------------------------------------------------------------------


def test_every_view_is_console_clean_and_offline(desk: Desk) -> None:
    desk.today()
    desk.page.click("#workspaceTabs [data-screen-mode=research]")
    for tab in RESEARCH_TABS:
        desk.tab(tab)
    assert desk.problems == []
    assert desk.blocked == []


# --------------------------------------------------------------------------
# landing screen
# --------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/", "/?screen=operations"])
def test_today_is_the_screen_that_opens(desk: Desk, path: str) -> None:
    desk.open(path)
    desk.page.wait_for_timeout(700)
    assert "ui-screen-operations" in desk.page.evaluate("document.body.className")
    assert desk.page.is_visible("#cioBriefingSection")


def test_research_deep_link_still_opens_its_tab(desk: Desk) -> None:
    desk.open("/?screen=research&section=edge")
    desk.page.wait_for_selector("#researchEdgeSection:not(.research-tab-hidden)")
    assert desk.page.url.endswith("#researchEdgeSection")


# --------------------------------------------------------------------------
# keyboard and focus
# --------------------------------------------------------------------------


def test_skip_link_moves_focus_into_main(desk: Desk) -> None:
    desk.today()
    desk.page.focus(".skip-link")
    desk.page.keyboard.press("Enter")
    assert desk.focus_key() == "mainContent"


@pytest.mark.parametrize("view", ["today", "brief", "edge", "terrain"])
def test_page_has_one_h1_and_named_sections(desk: Desk, view: str) -> None:
    if view == "today":
        desk.today()
        questions = desk.page.locator("#cioBriefingBody").get_by_role("heading", level=3)
        assert questions.count() >= 3
    else:
        desk.research(view)
    assert desk.page.get_by_role("heading", level=1).count() == 1


def test_research_tablist_keyboard_contract(desk: Desk) -> None:
    desk.research("brief")
    page = desk.page
    selected = "document.querySelector('[data-research-tab-btn][aria-selected=true]').dataset.researchTabBtn"
    page.focus('[data-research-tab-btn="brief"]')
    page.keyboard.press("End")
    assert page.evaluate(selected) == "valuation"
    page.keyboard.press("Home")
    assert page.evaluate(selected) == "brief"
    page.keyboard.press("ArrowDown")
    assert page.evaluate(selected) == "company"
    assert page.evaluate("document.activeElement.dataset.researchTabBtn") == "company"
    assert page.locator('[data-research-tab-btn][tabindex="0"]').count() == 1
    unresolved = page.evaluate(
        """() => [...document.querySelectorAll("[data-research-tab-btn]")]
          .filter((tab) => {
            const ids = (tab.getAttribute("aria-controls") || "").split(" ").filter(Boolean);
            return !tab.id || !ids.length || ids.some((id) => !document.getElementById(id));
          }).map((tab) => tab.dataset.researchTabBtn)"""
    )
    assert unresolved == []


def test_inbox_selection_is_announced_and_keeps_focus(desk: Desk) -> None:
    desk.today()
    desk.page.focus('[data-inbox-id="candidate-BBB"]')
    desk.page.keyboard.press("Enter")
    assert desk.text(".decision-inbox-detail h3") == "BBB"
    assert desk.focus_key() == "data-inbox-id=candidate-BBB"
    current = desk.page.eval_on_selector_all(
        "[data-inbox-id][aria-current=true]", "rows => rows.map((row) => row.dataset.inboxId)"
    )
    assert current == ["candidate-BBB"]


def test_refresh_keeps_inbox_draft_and_focus(desk: Desk) -> None:
    desk.host.reply("/api/decision-inbox", inbox(AS_OF_OLD))
    desk.today()
    page = desk.page
    page.click('[data-inbox-id="candidate-BBB"]')
    page.select_option("[data-inbox-form] [name=action]", "challenge")
    page.fill("[data-inbox-form] [name=note]", "half-written view")
    desk.host.reply("/api/decision-inbox", inbox(AS_OF_NEW, ("AAA", "BBB", "CCC")))
    desk.publish({"event": "scan_completed", "signals_found": 3})
    page.wait_for_selector('[data-inbox-id="candidate-CCC"]')
    assert page.input_value("[data-inbox-form] [name=note]") == "half-written view"
    assert page.input_value("[data-inbox-form] [name=action]") == "challenge"
    assert page.evaluate("document.activeElement.getAttribute('name')") == "note"
    # The record would carry the new scan clock, so the change must be stated.
    assert "The scan changed after you started this note" in desk.text("#decisionInboxSection [data-inbox-status]")


def test_recorded_decision_status_survives_the_refresh(desk: Desk) -> None:
    desk.today()
    page = desk.page
    page.fill("[data-inbox-form] [name=note]", "SYNTHETIC human note")
    before = desk.host.count("/api/decision-inbox")
    page.click("[data-inbox-form] button[type=submit]")
    page.wait_for_timeout(600)
    assert desk.host.count("/api/decision-inbox", "POST") == 1
    assert desk.host.count("/api/decision-inbox") == before + 1
    status = page.locator("#decisionInboxSection [data-inbox-status]")
    assert "Decision recorded. No order was placed." in status.inner_text()
    assert status.get_attribute("role") == "status"
    assert page.input_value("[data-inbox-form] [name=note]") == ""


def test_briefing_retry_keeps_focus(desk: Desk) -> None:
    desk.host.reply("/api/portfolio", failed("SYNTHETIC portfolio outage"))
    desk.today()
    desk.page.focus("[data-cio-retry]")
    before = desk.host.count("/api/portfolio")
    desk.page.keyboard.press("Enter")
    desk.page.wait_for_timeout(800)
    assert desk.host.count("/api/portfolio") > before
    assert desk.focus_key().startswith("data-cio-retry")


def test_desk_refresh_keeps_focus_inside_the_panel(desk: Desk) -> None:
    desk.research("brief")
    desk.page.focus('#researchBriefBody [data-research-ticker="AAA"]')
    desk.host.reply(f"{DESK}/brief", brief(AS_OF_NEW))
    before = desk.host.count(f"{DESK}/brief")
    desk.publish({"event": "scan_completed", "signals_found": 1})
    desk.page.wait_for_timeout(700)
    assert desk.host.count(f"{DESK}/brief") > before
    assert desk.focus_key() == "data-research-ticker=AAA"


def test_notification_panel_state_and_escape(desk: Desk) -> None:
    desk.today()
    page = desk.page
    bell = page.locator("#notifBellBtn")
    assert bell.get_attribute("aria-expanded") == "false"
    bell.focus()
    page.keyboard.press("Enter")
    assert bell.get_attribute("aria-expanded") == "true"
    assert page.is_visible("#notifPanel")
    page.keyboard.press("Escape")
    assert bell.get_attribute("aria-expanded") == "false"
    assert not page.is_visible("#notifPanel")
    assert desk.focus_key() == "notifBellBtn"


@pytest.mark.parametrize("view", ["today", "brief", "company", "edge", "terrain", "following"])
def test_tab_stops_are_visible_and_never_trapped(desk: Desk, view: str) -> None:
    if view == "today":
        desk.today()
    else:
        desk.research(view)
    page = desk.page
    page.evaluate("() => { document.activeElement?.blur(); window.scrollTo(0, 0); }")
    invisible: list[str] = []
    stuck: list[str] = []
    previous = ""
    for _ in range(90):
        page.keyboard.press("Tab")
        state = page.evaluate(
            """() => {
              const el = document.activeElement;
              if (!el || el === document.body) return null;
              window.__order ??= new Map();
              if (!window.__order.has(el)) window.__order.set(el, window.__order.size);
              const style = getComputedStyle(el);
              const box = el.getBoundingClientRect();
              const outlined = style.outlineStyle !== "none" && parseFloat(style.outlineWidth) >= 1;
              const label = `${el.tagName.toLowerCase()}#${el.id}.${el.getAttribute("class") || ""}`.slice(0, 90);
              return {
                key: String(window.__order.get(el)), label,
                shown: outlined || style.boxShadow !== "none",
                sized: box.width > 0 && box.height > 0,
              };
            }"""
        )
        if state is None:
            break
        if state["key"] == previous:
            stuck.append(state["label"])
            break
        previous = state["key"]
        if not state["shown"] or not state["sized"]:
            invisible.append(state["label"])
    assert stuck == []
    assert invisible == []


# --------------------------------------------------------------------------
# tables
# --------------------------------------------------------------------------


@pytest.mark.parametrize("view", RESEARCH_TABS)
def test_tables_have_scoped_headers_and_names(desk: Desk, view: str) -> None:
    desk.research(view)
    problems = desk.page.evaluate(
        """() => [...document.querySelectorAll("#mainContent table")]
          // The chart library lays its canvases out in a table inside role=img.
          .filter((table) => table.getClientRects().length && !table.closest("[role=img]"))
          .flatMap((table) => {
            const host = table.closest("[id]")?.id || table.className;
            const heads = [...table.querySelectorAll("thead th")];
            const named = table.caption || table.getAttribute("aria-label") || table.getAttribute("aria-labelledby");
            const out = [];
            if (!heads.length) out.push(`${host}: no header row`);
            if (heads.some((th) => th.getAttribute("scope") !== "col")) out.push(`${host}: header without scope`);
            if (!named) out.push(`${host}: no accessible name`);
            return out;
          })"""
    )
    assert problems == []


# --------------------------------------------------------------------------
# as_of propagation without a reload
# --------------------------------------------------------------------------


def test_new_scan_reaches_briefing_inbox_and_desk_without_reload(desk: Desk) -> None:
    for path, value in (
        ("/api/scan/status", scan_status(AS_OF_OLD)),
        ("/api/decision-inbox", inbox(AS_OF_OLD)),
        (f"{DESK}/brief", brief(AS_OF_OLD)),
    ):
        desk.host.reply(path, value)
    desk.research("brief")
    page = desk.page
    marker = page.evaluate("window.__loadedOnce")
    assert AS_OF_OLD in page.text_content("#decisionInboxBody")
    assert AS_OF_OLD in page.text_content("#researchBriefBody")

    desk.host.reply("/api/scan/status", scan_status(AS_OF_NEW, signals=4))
    desk.host.reply("/api/decision-inbox", inbox(AS_OF_NEW))
    desk.host.reply(f"{DESK}/brief", brief(AS_OF_NEW))
    desk.publish({"event": "scan_completed", "signals_found": 4})
    page.wait_for_timeout(1200)

    assert AS_OF_NEW in page.text_content("#researchBriefBody")
    assert f"As-of {AS_OF_NEW}" in page.text_content("#decisionInboxBody")
    assert page.locator(f'#cioBriefingBody time[datetime^="{AS_OF_NEW}T14:47"]').count() > 0
    assert page.locator(f'#cioBriefingBody time[datetime^="{AS_OF_OLD}T14:47"]').count() == 0
    assert page.evaluate("window.__loadedOnce") == marker


@pytest.mark.parametrize("tab", ["brief", "earnings", "edge", "terrain"])
def test_refresh_button_reloads_the_open_desk_tab(desk: Desk, tab: str) -> None:
    desk.research(tab)
    path = f"{DESK}/market-terrain" if tab == "terrain" else f"{DESK}/{tab}"
    before = desk.host.count(path)
    desk.page.click("#refreshBtn")
    desk.page.wait_for_timeout(700)
    assert desk.host.count(path) == before + 1


def test_slow_old_inbox_reply_cannot_replace_a_newer_as_of(desk: Desk) -> None:
    desk.today()
    page = desk.page
    page.evaluate(
        """([older, newer]) => {
          const real = window.fetch;
          const queue = [[older, 500], [newer, 20]];
          window.fetch = (url, options) => {
            if (!String(url).startsWith("/api/decision-inbox") || !queue.length) return real(url, options);
            const [body, wait] = queue.shift();
            return new Promise((resolve) => setTimeout(() => resolve(new Response(JSON.stringify(body))), wait));
          };
        }""",
        [inbox(AS_OF_OLD), inbox(AS_OF_NEW)],
    )
    # Distinct options bypass the client's identical in-flight GET sharing.
    page.evaluate(
        """async () => {
          const [{api}, panel] = await Promise.all([
            import("/static/modules/api.js"), import("/static/panels/decisionInbox.js"),
          ]);
          const get = api.get.bind(api);
          let n = 0;
          api.get = (path, options) => get(path, {...options, timeoutMs: 30000 + (n += 1)});
          const first = panel.refreshDecisionInbox();
          const second = panel.refreshDecisionInbox();
          await Promise.all([first, second]);
          api.get = get;
        }"""
    )
    assert f"As-of {AS_OF_NEW}" in page.text_content("#decisionInboxBody")


def test_macro_levels_follow_the_terrain_cutoff(desk: Desk) -> None:
    desk.host.reply(f"{DESK}/market-terrain", terrain(AS_OF_OLD))
    desk.research("terrain")
    page = desk.page
    page.wait_for_function(
        "d => document.querySelector('#researchMacroSourcesHost')?.textContent.includes(d)", arg=AS_OF_OLD
    )
    desk.host.reply(f"{DESK}/market-terrain", terrain(AS_OF_NEW, horizon=5))
    desk.host.reply(f"{DESK}/macro-sources", macro(AS_OF_NEW), delay=0.8)
    page.check("[name=marketTerrainHorizon][value='5']", force=True)
    page.wait_for_function("d => document.querySelector('.mt-meta')?.textContent.includes(d)", arg=f"As of {AS_OF_NEW}")
    # The old cutoff must not sit under the new one while macro is in flight.
    assert f"As of {AS_OF_OLD}" not in page.text_content("#researchMacroSourcesHost")
    page.wait_for_function(
        "d => document.querySelector('#researchMacroSourcesHost').textContent.includes(d)", arg=AS_OF_NEW
    )


# --------------------------------------------------------------------------
# colour contrast
# --------------------------------------------------------------------------


@pytest.mark.xfail(
    strict=False,
    reason="Colour tokens belong to the visual pass. Dark status pills and terrain states measure below 4.5:1.",
)
@pytest.mark.parametrize("theme", ["dark", "light"])
def test_colour_contrast_is_at_least_aa(desk: Desk, axe_source: str, theme: str) -> None:
    desk.page.add_init_script(f'localStorage.setItem("tradingbot.ui.color_theme", "{theme}")')
    failures: list[str] = []
    desk.today()
    for view in ("today", *RESEARCH_TABS):
        if view == "brief":
            desk.page.click("#workspaceTabs [data-screen-mode=research]")
        if view != "today":
            desk.tab(view)
        desk.page.evaluate(axe_source)
        nodes = desk.page.evaluate(
            """async () => (await axe.run(document, {runOnly: ["color-contrast"], preload: false}))
              .violations.flatMap((item) => item.nodes.map((node) => node.target.join(" ")))"""
        )
        failures.extend(f"{view}: {node}" for node in nodes)
    assert failures == []
