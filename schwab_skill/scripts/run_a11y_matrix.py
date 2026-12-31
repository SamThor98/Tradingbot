#!/usr/bin/env python3
"""Playwright WCAG 2.2 AA and multi-viewport browser acceptance matrix.

Boots ``webapp.main:app`` on an ephemeral loopback port with a throwaway
SQLite database. Never binds 8000, 8182, 8183, or 8765. Never reads
``schwab_skill/.env``. Reports land in a temp directory unless ``--out``
is set.

From ``schwab_skill/``::

    python scripts/run_a11y_matrix.py
    python scripts/run_a11y_matrix.py --quick --out %TEMP%\\a11y-matrix
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

SKILL_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = SKILL_DIR / "webapp" / "static"
INDEX_HTML = STATIC_DIR / "index.html"
TOKENS_CSS = STATIC_DIR / "platformA11yTokens.css"
CHART_VENDOR = STATIC_DIR / "vendor" / "lightweight-charts-4.1.3.standalone.production.js"

RESERVED_PORTS = frozenset({8000, 8182, 8183, 8765})
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
API_KEY_ENV = "WEB_API_KEY"
READY_PREFIX = "A11Y_MATRIX_READY"
DEFAULT_API_KEY = "a11y-matrix-operator-key"

VIEWPORTS: dict[str, tuple[int, int]] = {
    "mobile": (375, 812),
    "tablet": (768, 1024),
    "desktop": (1440, 900),
}
THEMES = ("light", "dark")
SCREENS: dict[str, str] = {
    "operations": "/?screen=operations",
    "cockpit": "/?screen=cockpit",
    "research": "/?screen=research",
    "backtest": "/?screen=backtest",
    "positionIntel": "/?screen=intel&section=positionintel",
    "diagnostics": "/?screen=diagnostics",
    "settings": "/?screen=settings",
    "os": "/os",
}
SCREEN_BODY_CLASS = {
    "operations": "ui-screen-operations",
    "cockpit": "ui-screen-research",
    "research": "ui-screen-research",
    "backtest": "ui-screen-backtest",
    "positionIntel": "ui-screen-intel",
    "diagnostics": "ui-screen-diagnostics",
    "settings": "ui-screen-diagnostics",
    "os": "ui-screen-backtest",
}
QUICK_VIEWPORTS = ("mobile", "desktop")
CREDENTIAL_ENV_KEYS = (
    "ALPHA_VANTAGE_API_KEY",
    "DISCORD_BOT_TOKEN",
    "DISCORD_WEBHOOK_URL",
    "EODHD_API_KEY",
    "FINNHUB_API_KEY",
    "FRED_API_KEY",
    "MIROFISH_API_KEY",
    "OPENAI_API_KEY",
    "POLYGON_API_KEY",
    "SCHWAB_ACCOUNT_APP_KEY",
    "SCHWAB_ACCOUNT_APP_SECRET",
    "SCHWAB_APP_KEY",
    "SCHWAB_APP_SECRET",
    "SCHWAB_CLIENT_ID",
    "SCHWAB_CLIENT_SECRET",
    "SCHWAB_MARKET_APP_KEY",
    "SCHWAB_MARKET_APP_SECRET",
    "SHARADAR_API_KEY",
    "STRIPE_SECRET_KEY",
    "XAI_API_KEY",
)
IGNORED_CONSOLE_MARKERS = (
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "unpkg.com",
    "lightweight-charts",
    "net::ERR_FAILED",
    "Failed to load resource",
    "Download the React DevTools",
)

AUDIT_JS = r"""
() => {
  const visible = (el) => {
    if (!el || el.nodeType !== 1) return false;
    if (el.closest("[hidden], [aria-hidden='true']")) return false;
    const style = getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") return false;
    const box = el.getBoundingClientRect();
    return box.width > 0 && box.height > 0;
  };
  const accName = (el) => {
    const labelledBy = (el.getAttribute("aria-labelledby") || "").trim();
    if (labelledBy) {
      const text = labelledBy.split(/\s+/).map((id) => (document.getElementById(id)?.textContent || "").trim()).join(" ").trim();
      if (text) return text;
    }
    const aria = (el.getAttribute("aria-label") || "").trim();
    if (aria) return aria;
    if (el.id) {
      const label = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (label && (label.textContent || "").trim()) return (label.textContent || "").trim();
    }
    const parentLabel = el.closest("label");
    if (parentLabel && (parentLabel.textContent || "").trim()) return (parentLabel.textContent || "").trim();
    const title = (el.getAttribute("title") || "").trim();
    if (title) return title;
    const text = (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
    if (text) return text;
    const imgAlt = (el.querySelector("img[alt]")?.getAttribute("alt") || "").trim();
    if (imgAlt) return imgAlt;
    const placeholder = (el.getAttribute("placeholder") || "").trim();
    if (placeholder) return placeholder;
    return "";
  };
  const findings = [];
  const skip = document.querySelector("a.skip-link[href='#mainContent']");
  if (!skip) findings.push({check: "skip_link", detail: "skip-to-main link is missing"});
  else {
    skip.focus();
    if (document.activeElement !== skip) findings.push({check: "skip_link", detail: "skip-to-main link is not focusable"});
  }
  const banner = document.querySelector("[role='banner'], header");
  const nav = document.querySelector("[role='navigation'], nav");
  const main = document.querySelector("main, [role='main']");
  if (!banner) findings.push({check: "landmarks", detail: "banner landmark missing"});
  if (!nav) findings.push({check: "landmarks", detail: "navigation landmark missing"});
  if (!main) findings.push({check: "landmarks", detail: "main landmark missing"});
  const headings = [...document.querySelectorAll("h1,h2,h3,h4,h5,h6")].filter(visible);
  const h1s = headings.filter((el) => el.tagName === "H1");
  if (h1s.length !== 1) findings.push({check: "headings", detail: `expected one visible h1, found ${h1s.length}`});
  let previous = 0;
  for (const heading of headings) {
    const level = Number(heading.tagName.slice(1));
    if (previous && level > previous + 1) {
      findings.push({check: "headings", detail: `heading level skipped from h${previous} to h${level}: ${(heading.textContent || "").trim().slice(0, 80)}`});
    }
    previous = level;
  }
  const ids = [...document.querySelectorAll("[id]")].map((el) => el.id).filter(Boolean);
  const seen = new Map();
  for (const id of ids) seen.set(id, (seen.get(id) || 0) + 1);
  for (const [id, count] of seen.entries()) {
    if (count > 1) findings.push({check: "duplicate_ids", detail: `#${id} appears ${count} times`});
  }
  const controls = [...document.querySelectorAll("button, a[href], input, select, textarea")].filter((el) => {
    if (el.matches("input[type='hidden']")) return false;
    return visible(el);
  });
  for (const el of controls) {
    if (!accName(el)) {
      const label = `${el.tagName.toLowerCase()}${el.id ? "#" + el.id : ""}`;
      findings.push({check: "accessible_name", detail: `${label} has no accessible name`});
    }
  }
  const root = document.documentElement;
  const overflow = Math.max(root.scrollWidth, document.body.scrollWidth) - root.clientWidth;
  if (overflow > 2) findings.push({check: "overflow", detail: `horizontal overflow ${overflow}px`});
  return findings;
}
"""

FOCUS_JS = r"""
() => {
  const el = document.activeElement;
  if (!el || el === document.body) return {ok: true, label: "body", key: "body"};
  const style = getComputedStyle(el);
  const outlined = style.outlineStyle !== "none" && parseFloat(style.outlineWidth) >= 1;
  const shadowed = style.boxShadow && style.boxShadow !== "none";
  const label = `${el.tagName.toLowerCase()}${el.id ? "#" + el.id : ""}`;
  const key = [
    el.tagName,
    el.id || "",
    el.getAttribute("href") || "",
    el.getAttribute("data-screen-mode") || "",
    el.getAttribute("data-inbox-id") || "",
    (el.innerText || el.getAttribute("aria-label") || "").trim().slice(0, 60),
  ].join("|");
  return {ok: Boolean(outlined || shadowed), label, key};
}
"""


@dataclass
class Finding:
    check: str
    detail: str

    def as_dict(self) -> dict[str, str]:
        return {"check": self.check, "detail": self.detail}


@dataclass
class CaseResult:
    screen: str
    viewport: str
    theme: str
    url: str
    findings: list[Finding] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.findings

    def as_dict(self) -> dict[str, Any]:
        return {
            "screen": self.screen,
            "viewport": self.viewport,
            "theme": self.theme,
            "url": self.url,
            "ok": self.ok,
            "findings": [item.as_dict() for item in self.findings],
        }


@dataclass
class MatrixReport:
    origin: str
    port: int
    started_at: str
    finished_at: str
    screens: list[str]
    viewports: list[str]
    themes: list[str]
    cases: list[CaseResult]
    json_path: str
    markdown_path: str

    @property
    def ok(self) -> bool:
        return all(case.ok for case in self.cases)

    def as_dict(self) -> dict[str, Any]:
        failed = [case for case in self.cases if not case.ok]
        finding_count = sum(len(case.findings) for case in self.cases)
        return {
            "ok": self.ok,
            "origin": self.origin,
            "port": self.port,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "screens": self.screens,
            "viewports": self.viewports,
            "themes": self.themes,
            "cases": [case.as_dict() for case in self.cases],
            "summary": {
                "cases": len(self.cases),
                "failed_cases": len(failed),
                "findings": finding_count,
            },
            "json_path": self.json_path,
            "markdown_path": self.markdown_path,
        }


class _IndexParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: list[str] = []
        self.headings: list[str] = []
        self.lang = ""
        self.has_viewport = False
        self.has_skip = False
        self.has_main = False
        self.has_banner = False
        self.has_nav = False
        self.unnamed_buttons: list[str] = []
        self._button_attrs: dict[str, str] | None = None
        self._button_text: list[str] = []
        self._capture_button = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = {key: (value or "") for key, value in attrs}
        if tag == "html":
            self.lang = data.get("lang", "")
        if tag == "meta" and data.get("name") == "viewport":
            self.has_viewport = True
        if "id" in data:
            self.ids.append(data["id"])
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.headings.append(tag)
        if tag == "a" and "skip-link" in data.get("class", "") and data.get("href") == "#mainContent":
            self.has_skip = True
        if tag == "main" or data.get("role") == "main":
            self.has_main = True
        if tag == "header" or data.get("role") == "banner":
            self.has_banner = True
        if tag == "nav" or data.get("role") == "navigation":
            self.has_nav = True
        if tag == "button":
            self._capture_button = True
            self._button_attrs = data
            self._button_text = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "button" and self._capture_button:
            attrs = self._button_attrs or {}
            text = "".join(self._button_text).strip()
            named = bool(text or attrs.get("aria-label") or attrs.get("aria-labelledby") or attrs.get("title"))
            if not named:
                self.unnamed_buttons.append(attrs.get("id") or attrs.get("class") or "button")
            self._capture_button = False
            self._button_attrs = None
            self._button_text = []

    def handle_data(self, data: str) -> None:
        if self._capture_button:
            self._button_text.append(data)


def structural_html_findings(html: str | None = None) -> list[Finding]:
    """Fast HTML checks that do not need a browser."""
    source = INDEX_HTML.read_text(encoding="utf-8") if html is None else html
    parser = _IndexParser()
    parser.feed(source)
    findings: list[Finding] = []
    if parser.lang.lower() != "en":
        findings.append(Finding("html_lang", f"html lang is {parser.lang!r}, expected 'en'"))
    if not parser.has_viewport:
        findings.append(Finding("viewport", "viewport meta tag is missing"))
    if not parser.has_skip:
        findings.append(Finding("skip_link", "skip-to-main link is missing"))
    if not parser.has_main:
        findings.append(Finding("landmarks", "main landmark missing"))
    if not parser.has_banner:
        findings.append(Finding("landmarks", "banner landmark missing"))
    if not parser.has_nav:
        findings.append(Finding("landmarks", "navigation landmark missing"))
    h1_count = parser.headings.count("h1")
    if h1_count != 1:
        findings.append(Finding("headings", f"expected one h1, found {h1_count}"))
    previous = 0
    for tag in parser.headings:
        level = int(tag[1])
        if previous and level > previous + 1:
            findings.append(Finding("headings", f"heading level skipped from h{previous} to h{level}"))
        previous = level
    counts: dict[str, int] = {}
    for item in parser.ids:
        counts[item] = counts.get(item, 0) + 1
    for item, count in counts.items():
        if count > 1:
            findings.append(Finding("duplicate_ids", f"#{item} appears {count} times"))
    for button in parser.unnamed_buttons:
        findings.append(Finding("accessible_name", f"button {button} has no accessible name"))
    return findings


def tokens_css_findings(css: str | None = None) -> list[Finding]:
    source = TOKENS_CSS.read_text(encoding="utf-8") if css is None else css
    required = (
        ":focus-visible",
        "--platform-a11y-focus-light",
        "--platform-a11y-focus-dark",
        "--platform-a11y-touch-min: 44px",
        "prefers-reduced-motion: reduce",
        ".visually-hidden",
        "overflow-x: auto",
        "min-height: var(--platform-a11y-touch-min)",
    )
    return [Finding("tokens_css", f"missing {token}") for token in required if token not in source]


def bind_ephemeral_port(host: str = "127.0.0.1") -> tuple[socket.socket, int]:
    last_port = 0
    for _ in range(20):
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, 0))
        port = int(listener.getsockname()[1])
        last_port = port
        if port not in RESERVED_PORTS:
            listener.listen(128)
            return listener, port
        listener.close()
    raise RuntimeError(f"a11y matrix bound a reserved port: {last_port}")


def isolated_child_env(db_path: Path, api_key: str, base: Mapping[str, str] | None = None) -> dict[str, str]:
    env = dict(base or os.environ)
    for key in CREDENTIAL_ENV_KEYS:
        env.pop(key, None)
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    env[API_KEY_ENV] = api_key
    env["WEBAPP_SKIP_ALEMBIC"] = "1"
    env["WEBAPP_STARTUP_JOB_RECOVERY"] = "0"
    env["WEBAPP_STARTUP_OPERATOR_CLOCK"] = "0"
    env["SCHWAB_AUTO_REFRESH"] = "0"
    env["A11Y_MATRIX_CHILD"] = "1"
    env["A11Y_MATRIX_WORKDIR"] = str(db_path.parent)
    env["PYTEST_CURRENT_TEST"] = "a11y_matrix_isolated"
    env["PYTHONUNBUFFERED"] = "1"
    return env


def _block_repo_dotenv() -> None:
    if str(SKILL_DIR) not in sys.path:
        sys.path.insert(0, str(SKILL_DIR))
    import config

    config._load_env = lambda skill_dir=None: {}
    config.bootstrap_dotenv_into_environ = lambda skill_dir=None: []
    config.clear_env_cache()


def _checkout_sqlite_path() -> Path:
    return (SKILL_DIR / "webapp" / "webapp.db").resolve()


def _assert_isolated_database(db_url: str) -> Path:
    if not db_url.startswith("sqlite:"):
        raise RuntimeError("a11y matrix child requires an isolated sqlite DATABASE_URL")
    raw = db_url.split("sqlite:///", 1)[-1]
    db_path = Path(raw).resolve()
    if db_path == _checkout_sqlite_path():
        raise RuntimeError("a11y matrix refused to open the checkout webapp.db")
    return db_path


def _redirect_runtime_writes(work: Path) -> None:
    """Keep dashboard snapshots and audit lines out of the checkout."""
    runtime = work / ".runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    import webapp.main as main
    from webapp.routes import government_news, retest_status

    main.AUDIT_LOG_PATH = work / "audit.log"
    main._BACKTEST_HUB_SNAPSHOT = runtime / "backtest_hub_summary.json"
    government_news._SNAPSHOT_PATH = runtime / "government_news_snapshot.json"
    retest_status._SNAPSHOT_DIR = runtime / "retest_snapshots"

    from core import decision_inbox, research_desk

    def _desk_root(_skill_dir: Path) -> Path:
        path = runtime / "research_desk"
        path.mkdir(parents=True, exist_ok=True)
        return path

    research_desk.desk_root = _desk_root
    decision_inbox.desk_root = _desk_root


def serve_child() -> int:
    """Child process: bind port 0 and serve the dashboard until killed."""
    _block_repo_dotenv()
    db_url = (os.environ.get("DATABASE_URL") or "").strip()
    db_path = _assert_isolated_database(db_url)
    work = Path(os.environ.get("A11Y_MATRIX_WORKDIR") or db_path.parent)
    if str(SKILL_DIR) not in sys.path:
        sys.path.insert(0, str(SKILL_DIR))
    import uvicorn

    from webapp.main import app

    _redirect_runtime_writes(work)
    listener, port = bind_ephemeral_port()
    origin = f"http://127.0.0.1:{port}"
    print(f"{READY_PREFIX} {json.dumps({'port': port, 'origin': origin})}", flush=True)
    server = uvicorn.Server(uvicorn.Config(app, lifespan="off", log_level="warning"))
    server.run(sockets=[listener])
    return 0


@contextmanager
def ephemeral_dashboard(*, api_key: str | None = None) -> Iterator[tuple[str, int, Path]]:
    """Yield ``(origin, port, workdir)`` for an isolated dashboard process."""
    key = api_key or DEFAULT_API_KEY
    work = Path(tempfile.mkdtemp(prefix="a11y-matrix-"))
    db_path = work / "a11y-matrix.db"
    stderr_path = work / "server.stderr.log"
    env = isolated_child_env(db_path, key)
    stderr_handle = stderr_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "--serve-child"],
        cwd=str(SKILL_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=stderr_handle,
        text=True,
    )
    origin = ""
    port = 0
    try:
        deadline = time.monotonic() + 60
        assert proc.stdout is not None
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                stderr_handle.flush()
                detail = stderr_path.read_text(encoding="utf-8")[-2000:]
                raise RuntimeError(f"a11y matrix server exited before ready: {detail}")
            line = proc.stdout.readline()
            if not line:
                time.sleep(0.05)
                continue
            if line.startswith(READY_PREFIX):
                payload = json.loads(line[len(READY_PREFIX) :].strip())
                port = int(payload["port"])
                origin = str(payload["origin"])
                break
        if not origin:
            raise RuntimeError("a11y matrix server did not become ready")
        if port in RESERVED_PORTS:
            raise RuntimeError(f"a11y matrix server bound reserved port {port}")
        yield origin, port, work
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
        stderr_handle.close()
        shutil.rmtree(work, ignore_errors=True)


def _console_ignored(text: str) -> bool:
    return any(marker in text for marker in IGNORED_CONSOLE_MARKERS)


def _install_network_guard(context: Any, origin: str) -> None:
    origin_host = urlsplit(origin).hostname

    def handle(route: Any) -> None:
        parts = urlsplit(route.request.url)
        host = (parts.hostname or "").lower()
        if host in LOOPBACK_HOSTS or host == origin_host:
            route.continue_()
            return
        if "lightweight-charts" in route.request.url and CHART_VENDOR.is_file():
            route.fulfill(
                body=CHART_VENDOR.read_bytes(),
                content_type="text/javascript",
                headers={"Access-Control-Allow-Origin": "*"},
            )
            return
        if host.endswith("fonts.googleapis.com") or host.endswith("fonts.gstatic.com"):
            route.fulfill(body="", content_type="text/css")
            return
        route.abort()

    context.route("**/*", handle)


def _wait_for_screen(page: Any, screen: str) -> None:
    page.wait_for_selector("#mainContent", timeout=20000)
    body_class = SCREEN_BODY_CLASS[screen]
    page.wait_for_function(
        "cls => document.body.classList.contains(cls)",
        arg=body_class,
        timeout=20000,
    )
    page.wait_for_timeout(400)


def _palette_open(page: Any) -> bool:
    return bool(page.evaluate("() => document.getElementById('cmdPaletteDialog')?.classList.contains('open')"))


def _escape_checks(page: Any) -> list[Finding]:
    findings: list[Finding] = []
    page.evaluate("() => { document.activeElement?.blur(); }")
    # shortcuts.js matches e.key === "k". Playwright's Control+K emits "K",
    # which is also what Caps Lock produces, so both chords are probed.
    page.keyboard.press("Control+k")
    opened_lower = False
    try:
        page.wait_for_selector("#cmdPaletteDialog.open", timeout=2000)
        opened_lower = True
    except Exception:
        opened_lower = _palette_open(page)
    if opened_lower:
        page.keyboard.press("Escape")
        if _palette_open(page):
            findings.append(Finding("escape", "Escape did not close the command palette"))
    page.evaluate("() => { document.activeElement?.blur(); }")
    page.keyboard.press("Control+K")
    page.wait_for_timeout(200)
    if not _palette_open(page):
        findings.append(Finding("keyboard", "Control+K did not open the command palette (shortcut matches only e.key === 'k')"))
    else:
        page.keyboard.press("Escape")

    if not opened_lower:
        search = page.locator("#deskCommandBtn")
        if search.count():
            search.click()
            page.wait_for_timeout(200)
        if not _palette_open(page):
            findings.append(Finding("escape", "command palette did not open"))
            return findings
        page.keyboard.press("Escape")
        if _palette_open(page):
            findings.append(Finding("escape", "Escape did not close the command palette"))

    page.keyboard.press("Tab")
    trapped = page.evaluate(
        """() => {
          const dialog = document.getElementById("cmdPaletteDialog");
          return Boolean(dialog && dialog.classList.contains("open") && dialog.contains(document.activeElement));
        }"""
    )
    if trapped:
        findings.append(Finding("escape", "focus stayed trapped in the command palette after Escape"))

    bell = page.locator("#notifBellBtn")
    if bell.count():
        bell.click()
        expanded = bell.get_attribute("aria-expanded")
        if expanded != "true":
            findings.append(Finding("escape", "notification panel did not open"))
        else:
            page.keyboard.press("Escape")
            if bell.get_attribute("aria-expanded") != "false":
                findings.append(Finding("escape", "Escape did not close the notification panel"))
    return findings


def _focus_visible_checks(page: Any, tabs: int = 12) -> list[Finding]:
    findings: list[Finding] = []
    page.evaluate("() => { document.activeElement?.blur(); window.scrollTo(0, 0); }")
    previous = ""
    for _ in range(tabs):
        page.keyboard.press("Tab")
        state = page.evaluate(FOCUS_JS)
        label = str(state.get("label") or "")
        key = str(state.get("key") or label)
        if key and key == previous:
            findings.append(Finding("focus_visible", f"keyboard trap at {label}"))
            break
        previous = key
        if label != "body" and not state.get("ok"):
            findings.append(Finding("focus_visible", f"no visible focus indicator on {label}"))
    return findings


def audit_page(page: Any, *, screen: str, viewport: str, theme: str, url: str, problems: Sequence[str]) -> CaseResult:
    findings = [Finding(str(item["check"]), str(item["detail"])) for item in page.evaluate(AUDIT_JS)]
    findings.extend(_focus_visible_checks(page))
    findings.extend(_escape_checks(page))
    for problem in problems:
        findings.append(Finding("console", problem))
    return CaseResult(screen=screen, viewport=viewport, theme=theme, url=url, findings=findings)


def _axe_findings(page: Any) -> list[Finding]:
    try:
        import importlib.util

        spec = importlib.util.find_spec("axe_playwright_python")
        locations = list(spec.submodule_search_locations or []) if spec else []
        source = ""
        for location in locations:
            script = Path(location) / "axe.min.js"
            if script.is_file():
                source = script.read_text(encoding="utf-8")
                break
        if not source:
            return []
        page.evaluate(source)
        result = page.evaluate(
            """() => axe.run(document, {
              runOnly: {type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]},
              rules: {"color-contrast": {enabled: false}},
              resultTypes: ["violations"],
              preload: false,
            })"""
        )
    except Exception as exc:
        return [Finding("axe", f"axe-core could not run: {exc}")]
    findings: list[Finding] = []
    for item in result.get("violations") or []:
        for node in item.get("nodes") or []:
            target = ",".join(node.get("target") or [])
            findings.append(Finding("axe", f"{item.get('id')} ({item.get('impact')}): {target}"))
    return findings


def _open_context(browser: Any, origin: str, viewport: str, theme: str, api_key: str) -> Any:
    width, height = VIEWPORTS[viewport]
    context = browser.new_context(
        viewport={"width": width, "height": height},
        reduced_motion="reduce",
        service_workers="block",
        color_scheme=theme,
    )
    context.add_init_script(
        f"""
        localStorage.setItem("tradingbot.api_key", {json.dumps(api_key)});
        localStorage.setItem("tradingbot.ui.color_theme", {json.dumps(theme)});
        localStorage.setItem("tradingbot.ui.feature_guide_seen", "1");
        localStorage.setItem("tradingbot.scan.auto_run_at", String(Date.now()));
        for (const mode of ["operations", "research", "intel", "diagnostics", "backtest"]) {{
          localStorage.setItem(`tradingbot.ui.screen_seen.${{mode}}`, "1");
        }}
        """
    )
    _install_network_guard(context, origin)
    signed_in = context.request.post(f"{origin}/api/auth/session", data={"api_key": api_key})
    if not signed_in.ok:
        context.close()
        raise RuntimeError(f"operator session failed: {signed_in.status}")
    return context


def run_matrix(
    *,
    out_dir: Path | None = None,
    screens: Sequence[str] | None = None,
    viewports: Sequence[str] | None = None,
    themes: Sequence[str] | None = None,
    quick: bool = False,
    include_axe: bool = True,
    api_key: str | None = None,
) -> MatrixReport:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright is not installed") from exc

    selected_screens = list(screens or SCREENS)
    selected_viewports = list(viewports or (QUICK_VIEWPORTS if quick else VIEWPORTS))
    selected_themes = list(themes or THEMES)
    for name in selected_screens:
        if name not in SCREENS:
            raise ValueError(f"unknown screen {name}")
    for name in selected_viewports:
        if name not in VIEWPORTS:
            raise ValueError(f"unknown viewport {name}")
    for name in selected_themes:
        if name not in THEMES:
            raise ValueError(f"unknown theme {name}")

    destination = Path(out_dir) if out_dir else Path(tempfile.mkdtemp(prefix="a11y-matrix-report-"))
    destination.mkdir(parents=True, exist_ok=True)
    started = datetime.now(UTC).replace(microsecond=0).isoformat()
    key = api_key or DEFAULT_API_KEY
    cases: list[CaseResult] = []

    with ephemeral_dashboard(api_key=key) as (origin, port, _work):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for screen in selected_screens:
                    for viewport in selected_viewports:
                        for theme in selected_themes:
                            context = _open_context(browser, origin, viewport, theme, key)
                            page = context.new_page()
                            problems: list[str] = []

                            def _console(message: Any, bucket: list[str] = problems) -> None:
                                if message.type == "error" and not _console_ignored(message.text):
                                    bucket.append(f"console: {message.text}")

                            page.on("console", _console)
                            page.on("pageerror", lambda exc, bucket=problems: bucket.append(f"pageerror: {exc}"))
                            target = origin + SCREENS[screen]
                            page.goto(target, wait_until="domcontentloaded", timeout=30000)
                            _wait_for_screen(page, screen)
                            case = audit_page(
                                page,
                                screen=screen,
                                viewport=viewport,
                                theme=theme,
                                url=page.url,
                                problems=problems,
                            )
                            if include_axe:
                                case.findings.extend(_axe_findings(page))
                            cases.append(case)
                            context.close()
            finally:
                browser.close()

    finished = datetime.now(UTC).replace(microsecond=0).isoformat()
    json_path = destination / "a11y_matrix.json"
    markdown_path = destination / "a11y_matrix.md"
    report = MatrixReport(
        origin=origin,
        port=port,
        started_at=started,
        finished_at=finished,
        screens=selected_screens,
        viewports=selected_viewports,
        themes=selected_themes,
        cases=cases,
        json_path=str(json_path),
        markdown_path=str(markdown_path),
    )
    json_path.write_text(json.dumps(report.as_dict(), indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    return report


def render_markdown(report: MatrixReport) -> str:
    payload = report.as_dict()
    summary = payload["summary"]
    lines = [
        "# Platform a11y matrix",
        "",
        f"- Origin: `{report.origin}`",
        f"- Port: `{report.port}`",
        f"- Cases: {summary['cases']}",
        f"- Failed cases: {summary['failed_cases']}",
        f"- Findings: {summary['findings']}",
        f"- Result: {'PASS' if report.ok else 'ISSUES'}",
        "",
        "| Screen | Viewport | Theme | Result | Findings |",
        "|---|---|---|---|---|",
    ]
    for case in report.cases:
        detail = "; ".join(f"{item.check}: {item.detail}" for item in case.findings[:6]) or "—"
        if len(case.findings) > 6:
            detail += f"; +{len(case.findings) - 6} more"
        lines.append(
            f"| {case.screen} | {case.viewport} | {case.theme} | {'PASS' if case.ok else 'ISSUES'} | {detail} |"
        )
    lines.append("")
    return "\n".join(lines)


def _parse_csv(value: str | None, allowed: Iterable[str]) -> list[str] | None:
    if not value:
        return None
    allowed_set = set(allowed)
    items = [part.strip() for part in value.split(",") if part.strip()]
    unknown = [item for item in items if item not in allowed_set]
    if unknown:
        raise SystemExit(f"unknown values: {', '.join(unknown)}")
    return items


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the platform WCAG 2.2 AA browser matrix")
    parser.add_argument("--serve-child", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--out", type=Path, default=None, help="Directory for JSON and Markdown reports")
    parser.add_argument("--quick", action="store_true", help="Mobile + desktop only")
    parser.add_argument("--screens", default="", help="Comma-separated screen ids")
    parser.add_argument("--viewports", default="", help="Comma-separated viewport ids")
    parser.add_argument("--themes", default="", help="Comma-separated themes")
    parser.add_argument("--no-axe", action="store_true", help="Skip optional axe-core checks")
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.serve_child:
        return serve_child()
    report = run_matrix(
        out_dir=args.out,
        screens=_parse_csv(args.screens, SCREENS),
        viewports=_parse_csv(args.viewports, VIEWPORTS),
        themes=_parse_csv(args.themes, THEMES),
        quick=args.quick,
        include_axe=not args.no_axe,
        api_key=secrets.token_hex(16),
    )
    print(f"{'PASS' if report.ok else 'ISSUES'} {report.json_path}")
    print(report.markdown_path)
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
