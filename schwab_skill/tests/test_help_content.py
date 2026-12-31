"""Contracts for panel help content, inventory coverage, and tooltip assets."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

SKILL = Path(__file__).resolve().parent.parent
STATIC = SKILL / "webapp" / "static"
HELP_JSON = STATIC / "help" / "help_content.json"
HELP_JS = STATIC / "modules" / "helpContent.js"
HELP_CSS = STATIC / "helpContent.css"
INDEX_HTML = STATIC / "index.html"
APP_JS = STATIC / "app.js"
ROUTER_JS = STATIC / "modules" / "router.js"

REQUIRED_FIELDS = ("title", "purpose", "thesis_use", "colors_and_scores", "source_as_of")
REQUIRED_GLOSSARY = (
    "four_pillars",
    "catalyst_tiers",
    "inflection",
    "stage_2",
    "accumulation",
    "level_absorption",
    "r_multiple",
    "profit_factor",
    "holdout",
    "multiple_testing",
    "iwm_gate",
)
CLAIM_RE = re.compile(r"\b(guaranteed edge|this is proven live alpha|risk[- ]free profit)\b", re.I)


def _payload() -> dict[str, Any]:
    return json.loads(HELP_JSON.read_text(encoding="utf-8"))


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


def test_help_assets_exist() -> None:
    assert HELP_JSON.is_file()
    assert HELP_JS.is_file()
    assert HELP_CSS.is_file()
    assert HELP_JSON.stat().st_size < 5 * 1024 * 1024


def test_help_json_schema() -> None:
    payload = _payload()
    assert payload["schema_version"] == 1
    assert isinstance(payload["entries"], dict)
    assert isinstance(payload["glossary"], dict)
    assert isinstance(payload["tour"]["steps"], list)
    assert payload["tour"]["storage_key"] == "tradingbot.helpContent.tourDismissed"
    for key, entry in payload["entries"].items():
        for field in REQUIRED_FIELDS:
            assert isinstance(entry.get(field), str) and entry[field].strip(), f"{key}.{field}"
        blob = " ".join(str(entry[field]) for field in REQUIRED_FIELDS)
        assert CLAIM_RE.search(blob) is None, key
    for key in REQUIRED_GLOSSARY:
        term = payload["glossary"][key]
        assert term["term"]
        assert term["definition"]
        assert "proven live alpha" not in term["definition"].lower()
    assert "not proven live alpha" in payload["disclaimer"]
    step_ids = [step["id"] for step in payload["tour"]["steps"]]
    assert step_ids == [
        "search_ticker",
        "open_hub",
        "four_pillars",
        "catalysts_filings",
        "flows_personality",
        "signal_lab",
        "journal",
    ]
    for step in payload["tour"]["steps"]:
        assert step["selectors"]


def _screen_section_ids() -> list[str]:
    app = APP_JS.read_text(encoding="utf-8")
    match = re.search(r"const SCREEN_SECTIONS = Object\.freeze\(\{(.*?)\n\}\);", app, flags=re.S)
    assert match is not None
    return re.findall(r'"([^"]+)"', match.group(1))


def _alias_targets() -> set[str]:
    router = ROUTER_JS.read_text(encoding="utf-8")
    match = re.search(r"export const SECTION_ALIASES = Object\.freeze\(\{(.*?)\n\}\);", router, flags=re.S)
    assert match is not None
    return set(re.findall(r':\s*"([^"]+)"', match.group(1)))


def test_every_screen_and_panel_has_help() -> None:
    payload = _payload()
    entries = payload["entries"]
    missing: list[str] = []
    for path in sorted((STATIC / "screens").glob("*.js")):
        if path.stem not in entries:
            missing.append(f"screens/{path.name}")
    for path in sorted((STATIC / "panels").glob("*.js")):
        if path.stem not in entries:
            missing.append(f"panels/{path.name}")
        mapped = payload["module_map"].get(path.stem)
        if not mapped or mapped not in entries:
            missing.append(f"module_map/{path.stem}")
    for section_id in _screen_section_ids():
        if section_id not in entries:
            missing.append(f"SCREEN_SECTIONS/{section_id}")
    for target in sorted(_alias_targets()):
        if target not in entries:
            missing.append(f"SECTION_ALIASES/{target}")
    html = INDEX_HTML.read_text(encoding="utf-8")
    for mode in sorted(set(re.findall(r'data-screen-mode="([^"]+)"', html))):
        if mode not in entries:
            missing.append(f"screen-mode/{mode}")
    assert missing == []


def test_help_js_syntax_and_a11y_hooks() -> None:
    source = HELP_JS.read_text(encoding="utf-8")
    for needle in (
        "aria-expanded",
        "aria-describedby",
        "Escape",
        "Enter",
        "platformHelp.js",
        "installHelpPopovers",
        "tradingbot.helpContent.tourDismissed",
        "resolveTourSteps",
    ):
        assert needle in source
    css = HELP_CSS.read_text(encoding="utf-8")
    assert ":focus-visible" in css
    assert "prefers-reduced-motion" in css
    node = _node_bin()
    if not node:
        return
    proc = subprocess.run(
        [node, "--check", str(HELP_JS)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
