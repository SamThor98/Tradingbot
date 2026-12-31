"""Source contract for WAVE 6 grouped platform navigation."""

from __future__ import annotations

from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "webapp" / "static"
INDEX = STATIC / "index.html"
NAV_JS = STATIC / "modules" / "platformNav.js"
APP_JS = STATIC / "app.js"
ROUTER_JS = STATIC / "modules" / "router.js"


def test_index_exposes_grouped_nav_ticker_search_and_skip_link() -> None:
    html = INDEX.read_text(encoding="utf-8")
    assert 'class="skip-link"' in html
    assert 'href="#mainContent"' in html
    assert 'id="platformTickerSearch"' in html
    assert 'id="platformTickerInput"' in html
    assert 'id="platformNavDestinations"' in html
    for group in ("home", "ticker", "intel", "research", "ideas", "journal", "data", "lab", "system"):
        assert f'data-nav-group="{group}"' in html
    assert 'data-screen-mode="intel"' in html
    assert 'data-screen-mode="diagnostics"' in html
    assert 'data-screen-mode="operations"' in html
    assert 'data-screen-mode="research"' in html
    assert 'data-screen-mode="backtest"' in html
    assert "/static/platformNav.css" in html
    assert 'data-mobile-nav-group="intel"' in html
    assert 'id="platformNavMore"' in html


def test_app_aliases_new_screen_names_onto_existing_modes() -> None:
    src = APP_JS.read_text(encoding="utf-8")
    assert 'home: "operations"' in src
    assert 'ticker: "ticker"' in src
    assert "tickerHubSection" in src
    assert 'lab: "backtest"' in src
    assert "installPlatformNav" in src
    assert "researchEdgeSection" in src
    assert "decisionInboxSection" in src


def test_router_redirects_redundant_sector_and_mover_aliases() -> None:
    src = ROUTER_JS.read_text(encoding="utf-8")
    assert 'sectors: "researchSectorsSection"' in src
    assert 'movers: "researchScreenerSection"' in src
    nav = NAV_JS.read_text(encoding="utf-8")
    assert "researchSectorsSection" in nav
    assert "PANEL_HELP" in nav
    html = INDEX.read_text(encoding="utf-8")
    for dest in (
        "decisionInboxSection",
        "researchCompanySection",
        "researchSectorsSection",
        "scanSection",
        "osJournal",
        "filingIntelSection",
        "positionIntelSection",
        "osHome",
        "healthRibbon",
        "workflowPrimary",
        "themeStage2Section",
    ):
        assert f'id="{dest}"' in html
