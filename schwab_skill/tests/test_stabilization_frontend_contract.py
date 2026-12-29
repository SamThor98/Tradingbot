"""Stabilization contracts for desktop topbar, retest copy, and Today boot."""

from __future__ import annotations

from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "webapp" / "static"
CSS = STATIC / "readability.css"
APP = STATIC / "app.js"


def test_desktop_topbar_stays_one_row_from_1440() -> None:
    css = CSS.read_text(encoding="utf-8")
    assert '@media (min-width: 1440px)' in css
    block = css.split("@media (min-width: 1440px)", 1)[1]
    assert 'grid-template-areas: "brand tabs actions"' in block
    assert "#scanBtn" in block
    assert "#deskCommandBtn" in block
    assert 'data-screen-mode="backtest"' in block


def test_retest_helper_copy_wraps_instead_of_clipping() -> None:
    css = CSS.read_text(encoding="utf-8")
    assert "#retestStatusSection .operator-alert__detail" in css
    assert "overflow-wrap: anywhere" in css
    assert "#retestStatusSection .section-title small" in css


def test_today_opening_panels_do_not_wait_for_boot_settle() -> None:
    src = APP.read_text(encoding="utf-8")
    assert "startTodayOpeningPanels" in src
    assert "void refreshCatalystScorecard();" in src
    assert "void refreshRetestStatus();" in src
    defer = src.split("const deferTodaySidePanels", 1)[1].split("function safeInit", 1)[0]
    assert "refreshCatalystScorecard" not in defer
    assert "refreshRetestStatus" not in defer
    assert "refreshThreeMindsPaper" in defer


def test_light_muted_soft_token_is_dark_enough_for_aa() -> None:
    css = CSS.read_text(encoding="utf-8")
    assert "--ol-muted-soft: #545c57;" in css
    assert "--ol-muted-soft: #6b726c;" not in css
