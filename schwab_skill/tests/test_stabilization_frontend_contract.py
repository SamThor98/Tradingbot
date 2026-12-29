"""Stabilization contracts for desktop topbar, retest copy, and Today boot."""

from __future__ import annotations

from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "webapp" / "static"
CSS = STATIC / "readability.css"
APP = STATIC / "app.js"


def test_desktop_topbar_stays_one_row_from_1440() -> None:
    css = CSS.read_text(encoding="utf-8")
    assert "@media (min-width: 1440px)" in css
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


def test_running_scan_repaints_today_instead_of_the_stale_last_scan() -> None:
    src = APP.read_text(encoding="utf-8")
    wait = src.split("async function waitForScanCompletion", 1)[1].split("function openQueueScanDialog", 1)[0]
    assert "localScanPollActive = true;" in wait
    assert "paintTodayBoot();" in wait
    resume = src.split("async function maybeResumeLocalScanPolling", 1)[1].split(
        "function applyEntryTimingExperimentPreflight", 1
    )[0]
    assert 'scanBtn.textContent = "Scanning...";' in resume
    landing = src.split("function resolveLandingFrameState", 1)[1].split("function refreshLandingFrameState", 1)[0]
    assert "scanRunning: Boolean(localScanPollActive)" in landing


def test_today_opening_panels_do_not_wait_for_boot_settle() -> None:
    src = APP.read_text(encoding="utf-8")
    assert "startTodayOpeningPanels" in src
    assert "void refreshCatalystScorecard();" in src
    assert "void refreshRetestStatus();" in src
    defer = src.split("const deferTodaySidePanels", 1)[1].split("function safeInit", 1)[0]
    assert "refreshCatalystScorecard" not in defer
    assert "refreshRetestStatus" not in defer
    assert "refreshThreeMindsPaper" in defer


def test_scan_completion_polls_summary_then_fetches_full_lifecycle() -> None:
    src = APP.read_text(encoding="utf-8")
    wait = src.split("async function waitForScanCompletion", 1)[1].split("function openQueueScanDialog", 1)[0]
    assert 'api.get("/api/scan-lifecycle?view=summary"' in wait
    assert 'api.get("/api/scan-lifecycle"' in wait
    resume = src.split("async function maybeResumeLocalScanPolling", 1)[1].split(
        "function applyEntryTimingExperimentPreflight", 1
    )[0]
    assert 'api.get("/api/scan-lifecycle?view=summary"' in resume


def test_light_muted_soft_token_is_dark_enough_for_aa() -> None:
    css = CSS.read_text(encoding="utf-8")
    assert "--ol-muted-soft: #545c57;" in css
    assert "--ol-muted-soft: #6b726c;" not in css


def test_research_provenance_wraps_instead_of_clamping() -> None:
    css = CSS.read_text(encoding="utf-8")
    meta = css.split('html body[data-theme="editorial"] #portfolioMeta {', 2)[-1].split("}", 1)[0]
    hint = css.split(
        'html body[data-theme="editorial"][data-density="compact"] #researchSummaryFreshHint',
        1,
    )[1].split("}", 1)[0]
    assert "overflow-wrap: anywhere" in meta
    assert "-webkit-line-clamp" not in meta
    assert "white-space: normal" in hint
    assert "text-overflow: ellipsis" not in hint


def test_light_fail_badge_uses_dark_text_on_pale_fill() -> None:
    css = CSS.read_text(encoding="utf-8")
    block = css.split(
        'html:not([data-color-theme="dark"]) body[data-theme="editorial"] .health-badge.bg-red-900 {',
        1,
    )[1].split("}", 1)[0]
    assert "#6f1c1c" in block
    assert "#f8ecec" in block
    dark = css.split(
        'html body[data-theme="editorial"][data-color-theme="dark"] .health-badge.bg-red-900 {',
        1,
    )[1].split("}", 1)[0]
    assert "#3a2222" in dark
    assert "#f3c4c4" in dark


def test_scan_filters_and_tables_stay_inside_the_pane() -> None:
    css = CSS.read_text(encoding="utf-8")
    assert 'html body[data-theme="editorial"] #scanSection .qualified-table-wrap' in css
    wrap = css.rsplit("#scanSection .qualified-table-wrap", 1)[-1].split("}", 1)[0]
    assert "overflow-x: auto" in wrap
    btn = css.split(
        'html:not([data-color-theme="dark"]) body[data-theme="editorial"] .scan-status-filter__btn {',
        1,
    )[1].split("}", 1)[0]
    assert "opacity: 1" in btn
    assert "#2f3833" in btn
    assert 'html body[data-theme="editorial"] [data-tooltip]::before' in css
    assert (
        "content: none" in css.split('html body[data-theme="editorial"] [data-tooltip]::before', 1)[1].split("}", 1)[0]
    )
