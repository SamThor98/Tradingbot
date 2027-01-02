"""Asset contracts for the standalone platform help module."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
REPO = SKILL.parent
HELP_JS = SKILL / "webapp" / "static" / "modules" / "platformHelp.js"
HELP_CSS = SKILL / "webapp" / "static" / "platformHelp.css"
INDEX_HTML = SKILL / "webapp" / "static" / "index.html"
APP_JS = SKILL / "webapp" / "static" / "app.js"
SCAN_TABLE = SKILL / "webapp" / "static" / "panels" / "scanTable.js"
USER_GUIDE = REPO / "docs" / "platform" / "user_guide.md"

REQUIRED_KEYS = (
    "four_pillars",
    "catalyst_tiers",
    "capital_flow_accumulation",
    "stock_personality",
    "business_about_to_inflect",
    "dilution_warning",
    "point_in_time",
    "holdout_seal_2020",
    "multiple_testing_bonferroni",
    "top5_removed_robustness",
    "form4_cluster_buy",
    "institutional_13f_flow",
    "finra_days_to_cover",
    "iwm_200_day_gate",
    "ready_bench_zones",
)

REQUIRED_EXPORTS = (
    "PLATFORM_GLOSSARY",
    "installHelpPopovers",
    "openOnboardingGuide",
    "shouldShowOnboarding",
    "renderPurposeBanner",
)


def test_help_assets_exist() -> None:
    assert HELP_JS.is_file()
    assert HELP_CSS.is_file()
    assert USER_GUIDE.is_file()


def test_help_is_mounted_on_the_dashboard() -> None:
    html = INDEX_HTML.read_text(encoding="utf-8")
    app = APP_JS.read_text(encoding="utf-8")
    scan = SCAN_TABLE.read_text(encoding="utf-8")
    assert "/static/platformHelp.css" in html
    assert 'id="platformHelpBtn"' in html
    assert "installPlatformHelp" in app
    assert "openOnboardingGuide" in app
    assert 'class="scan-ticker"' in scan
    assert 'tickerHubAnchor(ticker, "Hub")' in scan
    screen = (SKILL / "webapp" / "static" / "screens" / "tickerHub.js").read_text(encoding="utf-8")
    assert "escapeHtml(message)" in screen
    assert 'data-purpose-screen="ticker"' in html


def _node_bin() -> str | None:
    found = shutil.which("node")
    if found:
        return found
    bundled = (
        Path.home()
        / "AppData"
        / "Local"
        / "Programs"
        / "cursor"
        / "resources"
        / "app"
        / "resources"
        / "helpers"
        / "node.exe"
    )
    return str(bundled) if bundled.is_file() else None


def test_help_js_syntax() -> None:
    node = _node_bin()
    if not node:
        pytest.skip("node is not installed")
    assert node is not None
    proc = subprocess.run(
        [node, "--check", str(HELP_JS)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_glossary_completeness_and_exports() -> None:
    source = HELP_JS.read_text(encoding="utf-8")
    for key in REQUIRED_KEYS:
        assert re.search(rf"\b{re.escape(key)}\s*:", source), key
        assert "whyItMatters" in source
        assert "summary" in source
    for name in REQUIRED_EXPORTS:
        assert "export " in source
        assert name in source
    assert "Why it matters for your thesis" in source
    assert "proven live alpha" not in source
    assert "localStorage" in source
    assert "aria-expanded" in source
    assert "aria-describedby" in source
    assert "data-help-key" in source


def test_css_accessibility_contracts() -> None:
    css = HELP_CSS.read_text(encoding="utf-8")
    assert ":focus-visible" in css
    assert "prefers-reduced-motion" in css
    assert "max-width: 640px" in css
    assert 'data-color-theme="dark"' in css
    assert "--ph-text:" in css
    assert "--ph-muted:" in css


def test_user_guide_covers_workflow_screens_and_guardrails() -> None:
    text = USER_GUIDE.read_text(encoding="utf-8")
    for needle in (
        "Three-minute thesis workflow",
        "IWM",
        "Ticker Hub",
        "Signal Lab",
        "four pillars",
        "Point-in-time",
        "2020+ holdout seal",
        "Bonferroni",
        "Top-5-removed",
        "Never treat",
        "proven live alpha",
    ):
        assert needle in text
