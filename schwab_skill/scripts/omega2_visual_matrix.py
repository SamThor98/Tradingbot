"""Read-only visual matrix for the local operator dashboard.

Drives headless Chromium against https://127.0.0.1:8182/ across
8 widths x 2 themes x 2 densities x 5 screens and records layout,
accessibility, contrast, and state measurements.

Safety:
- Only the local 8182 origin is navigated.
- Every non-GET request is aborted before it leaves the browser.
- The only controls actuated are workspace navigation tabs and the
  theme/density selects.
- The operator secret is read through webapp.local_auth and is redacted
  from every stored string.

Run from schwab_skill/:
    .venv\\Scripts\\python.exe scripts\\omega2_visual_matrix.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

LOG = logging.getLogger("omega2_visual_matrix")

BASE_URL = "https://127.0.0.1:8182/"
ORIGIN = "https://127.0.0.1:8182"
DEFAULT_OUT = SKILL_DIR / "validation_artifacts" / "omega2" / "visual_matrix_latest.json"
DEFAULT_SHOTS = SKILL_DIR / "validation_artifacts" / "omega2" / "visual"

VIEWPORTS: dict[int, int] = {
    3840: 2160,
    2560: 1440,
    1920: 1080,
    1440: 900,
    1280: 800,
    1024: 768,
    768: 1024,
    390: 844,
}
THEMES = ("light", "dark")
DENSITIES = ("comfortable", "compact")
SCREENS = ("operations", "research", "intel", "diagnostics", "backtest")
SCREEN_LABELS = {
    "operations": "Today",
    "research": "Research",
    "intel": "Intel",
    "diagnostics": "System",
    "backtest": "Backtest",
}
# Static assets the page itself references. GET only.
STATIC_CDN_HOSTS = frozenset({"fonts.googleapis.com", "fonts.gstatic.com", "unpkg.com"})
MOBILE_MAX_WIDTH = 768

DEFAULT_SCREENSHOTS = (
    (1440, "light", "comfortable", "operations"),
    (1440, "dark", "comfortable", "research"),
    (1920, "dark", "compact", "backtest"),
    (1024, "light", "comfortable", "diagnostics"),
    (768, "dark", "compact", "intel"),
    (390, "dark", "compact", "research"),
    (390, "light", "comfortable", "diagnostics"),
    (3840, "dark", "comfortable", "operations"),
)


class Redactor:
    def __init__(self, secrets: list[str]) -> None:
        self._secrets = [s for s in secrets if s]

    def __call__(self, value: Any) -> Any:
        if isinstance(value, str):
            for secret in self._secrets:
                if secret in value:
                    value = value.replace(secret, "[redacted]")
            return value
        if isinstance(value, list):
            return [self(v) for v in value]
        if isinstance(value, dict):
            return {k: self(v) for k, v in value.items()}
        return value


def load_operator_secret() -> tuple[str, str, str]:
    """Return (secret, cookie_name, session_token) without logging either."""
    from webapp.local_auth import SESSION_COOKIE, configured_operator_secret, issue_session_token

    secret = configured_operator_secret(create_local_file=False)
    if not secret:
        raise SystemExit("No local operator secret is configured; cannot authenticate.")
    return secret, SESSION_COOKIE, issue_session_token(secret)


class NetworkGuard:
    """Abort non-GET traffic and foreign origins. Optionally hold or rewrite GET JSON."""

    def __init__(self, *, allow_cdn: bool = True) -> None:
        self.allow_cdn = allow_cdn
        self.blocked: Counter[str] = Counter()
        self.blocked_urls: set[str] = set()
        self.external: Counter[str] = Counter()
        self.hold: asyncio.Event | None = None
        self.stale_rewrite = False
        self.rewritten = 0

    async def handle(self, route: Any) -> None:
        req = route.request
        parts = urlsplit(req.url)
        origin = f"{parts.scheme}://{parts.netloc}"
        method = req.method.upper()
        if method != "GET":
            self.blocked[f"{method} {parts.path}"] += 1
            self.blocked_urls.add(req.url)
            await route.abort("blockedbyclient")
            return
        if origin != ORIGIN:
            if self.allow_cdn and parts.scheme == "https" and parts.hostname in STATIC_CDN_HOSTS:
                self.external[f"allowed {parts.hostname}"] += 1
                await route.continue_()
                return
            self.external[f"blocked {parts.hostname}"] += 1
            self.blocked_urls.add(req.url)
            await route.abort("blockedbyclient")
            return
        path = parts.path
        is_private_api = path.startswith("/api/") and path not in (
            "/api/public-config",
            "/api/auth/session",
            "/api/health",
        )
        if is_private_api and req.resource_type != "eventsource":
            if self.hold is not None:
                await self.hold.wait()
            if self.stale_rewrite:
                await self._rewrite_stale(route)
                return
        await route.continue_()

    async def _rewrite_stale(self, route: Any) -> None:
        try:
            resp = await route.fetch(timeout=60000)
            body = await resp.body()
            ctype = resp.headers.get("content-type", "")
            if "json" not in ctype:
                await route.fulfill(response=resp, body=body)
                return
            payload = json.loads(body)
            if _mark_stale(payload):
                self.rewritten += 1
            headers = {k: v for k, v in resp.headers.items() if k.lower() not in ("content-length", "content-encoding")}
            await route.fulfill(status=resp.status, headers=headers, body=json.dumps(payload))
        except Exception as exc:  # noqa: BLE001 - probe must not crash the run
            LOG.debug("stale rewrite skipped: %s", type(exc).__name__)
            try:
                await route.abort("failed")
            except Exception:  # noqa: BLE001
                pass


def _mark_stale(node: Any, depth: int = 0) -> bool:
    """Mark provenance stale inside a browser-side copy of a GET response."""
    if depth > 4:
        return False
    changed = False
    if isinstance(node, dict):
        prov = node.get("provenance")
        if isinstance(prov, dict) and prov.get("kind"):
            prov["stale"] = True
            prov["is_stale"] = True
            prov["stale_reason"] = prov.get("stale_reason") or "Visual matrix stale probe."
            changed = True
        if isinstance(node.get("freshness"), str):
            node["freshness"] = "stale"
            changed = True
        if "is_stale" in node and isinstance(node["is_stale"], bool):
            node["is_stale"] = True
            changed = True
        for key, value in node.items():
            if key != "provenance" and isinstance(value, (dict, list)):
                changed = _mark_stale(value, depth + 1) or changed
    elif isinstance(node, list):
        for value in node[:50]:
            if isinstance(value, (dict, list)):
                changed = _mark_stale(value, depth + 1) or changed
    return changed


class PageMonitor:
    def __init__(self, page: Any, guard: NetworkGuard) -> None:
        self.guard = guard
        self.errors: list[dict[str, str]] = []
        self.http_failures: Counter[str] = Counter()
        self.inflight: set[Any] = set()
        self.last_activity = time.monotonic()
        self.dialogs: list[str] = []
        page.on("console", self._on_console)
        page.on("pageerror", self._on_pageerror)
        page.on("request", self._on_request)
        page.on("requestfinished", self._on_done)
        page.on("requestfailed", self._on_done)
        page.on("response", self._on_response)
        page.on("dialog", self._on_dialog)

    def _on_console(self, msg: Any) -> None:
        if msg.type != "error":
            return
        url = (msg.location or {}).get("url", "") or ""
        kind = "blocked_by_automation" if url in self.guard.blocked_urls else "console_error"
        self.errors.append({"kind": kind, "text": msg.text[:400], "url": urlsplit(url).path if url else ""})

    def _on_pageerror(self, err: Any) -> None:
        self.errors.append({"kind": "page_error", "text": str(err)[:400], "url": ""})

    def _on_request(self, req: Any) -> None:
        if "/api/" in req.url and req.resource_type != "eventsource" and req.method == "GET":
            self.inflight.add(req)
            self.last_activity = time.monotonic()

    def _on_done(self, req: Any) -> None:
        if req in self.inflight:
            self.inflight.discard(req)
            self.last_activity = time.monotonic()

    def _on_response(self, resp: Any) -> None:
        if resp.status >= 400 and resp.url.startswith(ORIGIN):
            self.http_failures[f"{resp.status} {urlsplit(resp.url).path}"] += 1

    async def _on_dialog(self, dialog: Any) -> None:
        self.dialogs.append(dialog.type)
        await dialog.dismiss()

    def drain(self) -> list[dict[str, str]]:
        out, self.errors = self.errors, []
        return out

    async def settle(self, timeout: float, quiet: float = 0.8) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if not self.inflight and time.monotonic() - self.last_activity >= quiet:
                return True
            await asyncio.sleep(0.15)
        return False


SWITCH_JS = """
([screen, theme, density]) => {
  const setSelect = (id, value) => {
    const el = document.getElementById(id);
    if (!el || el.tagName !== 'SELECT') return false;
    if (el.value !== value) {
      el.value = value;
      el.dispatchEvent(new Event('change', { bubbles: true }));
    }
    return true;
  };
  const themeOk = setSelect('colorThemeSelect', theme);
  const densityOk = setSelect('densitySelect', density);
  const tab = document.querySelector(`#workspaceTabs .screen-switch-btn[data-screen-mode="${screen}"]`);
  if (!tab) return { ok: false, themeOk, densityOk };
  if (!document.body.classList.contains(`ui-screen-${screen}`) || tab.getAttribute('aria-selected') !== 'true') {
    tab.click();
  }
  window.scrollTo(0, 0);
  return { ok: true, themeOk, densityOk };
}
"""

MEASURE_JS = r"""
(opts) => {
  const { screen, theme, density, screens, labels, mobileMax, contrastLimit } = opts;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const root = document.documentElement;
  const body = document.body;
  const r1 = (n) => Math.round(n * 10) / 10;

  const visCache = new WeakMap();
  const visible = (el) => {
    if (!el || !(el instanceof Element)) return false;
    if (visCache.has(el)) return visCache.get(el);
    let ok = el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
    if (ok) {
      const r = el.getBoundingClientRect();
      ok = r.width > 1 && r.height > 1;
    }
    if (ok && el.closest('.visually-hidden, .sr-only, [aria-hidden="true"]')) ok = false;
    visCache.set(el, ok);
    return ok;
  };
  const desc = (el) => {
    if (!el) return '';
    const parts = [];
    let cur = el;
    for (let i = 0; cur && cur !== body && i < 3; i++) {
      if (cur.id) { parts.unshift('#' + cur.id); break; }
      const cls = typeof cur.className === 'string' ? cur.className.trim().split(/\s+/).filter(Boolean).slice(0, 2) : [];
      parts.unshift(cur.tagName.toLowerCase() + (cls.length ? '.' + cls.join('.') : ''));
      cur = cur.parentElement;
    }
    const host = el.closest('[id]');
    const s = parts.join(' > ');
    return host && !s.includes('#' + host.id) ? `#${host.id} ${s}` : s;
  };
  const text = (el, n = 80) => ((el && (el.innerText || el.textContent)) || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const rect = (el) => {
    const r = el.getBoundingClientRect();
    return { x: r1(r.left), y: r1(r.top), w: r1(r.width), h: r1(r.height) };
  };

  // ---- color helpers ----
  const cv = document.createElement('canvas');
  cv.width = cv.height = 1;
  const cx = cv.getContext('2d', { willReadFrequently: true });
  const colorCache = new Map();
  const parseColor = (c) => {
    if (!c) return [0, 0, 0, 0];
    if (colorCache.has(c)) return colorCache.get(c);
    let out;
    const m = c.match(/^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?\s*\)$/);
    if (m) {
      let a = m[4] === undefined ? 1 : parseFloat(m[4]);
      if (m[4] && m[4].endsWith('%')) a /= 100;
      out = [+m[1], +m[2], +m[3], a];
    } else {
      const s = c.match(/^color\(srgb\s+([\d.e-]+)\s+([\d.e-]+)\s+([\d.e-]+)(?:\s*\/\s*([\d.e-]+))?\s*\)$/);
      if (s) {
        out = [s[1] * 255, s[2] * 255, s[3] * 255, s[4] === undefined ? 1 : +s[4]];
      } else {
        cx.clearRect(0, 0, 1, 1);
        cx.fillStyle = '#000';
        cx.fillStyle = c;
        cx.fillRect(0, 0, 1, 1);
        const d = cx.getImageData(0, 0, 1, 1).data;
        out = [d[0], d[1], d[2], d[3] / 255];
      }
    }
    colorCache.set(c, out);
    return out;
  };
  const over = (fg, bg) => {
    const a = fg[3];
    return [fg[0] * a + bg[0] * (1 - a), fg[1] * a + bg[1] * (1 - a), fg[2] * a + bg[2] * (1 - a), 1];
  };
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
  };
  const ratio = (a, b) => {
    const la = lum(a), lb = lum(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  };
  const hex = (c) => '#' + c.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
  const styleCache = new WeakMap();
  const cs = (el) => {
    let s = styleCache.get(el);
    if (!s) { s = getComputedStyle(el); styleCache.set(el, s); }
    return s;
  };
  const bgCache = new WeakMap();
  const background = (el) => {
    if (!el) return { colors: [[255, 255, 255, 1]], image: false };
    if (bgCache.has(el)) return bgCache.get(el);
    const s = cs(el);
    const base = parseColor(s.backgroundColor);
    const img = s.backgroundImage && s.backgroundImage !== 'none' ? s.backgroundImage : '';
    let res;
    if (base[3] >= 0.999 && !img) {
      res = { colors: [base], image: false };
    } else {
      const parent = base[3] >= 0.999 ? { colors: [base], image: false } : background(el.parentElement);
      let colors = base[3] > 0 && base[3] < 0.999 ? parent.colors.map((p) => over(base, p)) : parent.colors;
      let image = parent.image;
      if (img) {
        if (img.includes('url(')) image = true;
        const stops = img.match(/(rgba?\([^)]*\)|color\([^)]*\)|oklch\([^)]*\)|oklab\([^)]*\))/g) || [];
        if (stops.length && !img.includes('url(')) {
          const under = colors[0];
          const uniq = [...new Set(stops)].slice(0, 4).map((st) => over(parseColor(st), under));
          colors = uniq;
        }
      }
      res = { colors, image };
    }
    bgCache.set(el, res);
    return res;
  };
  const opacityCache = new WeakMap();
  const opacityOf = (el) => {
    if (!el) return 1;
    if (opacityCache.has(el)) return opacityCache.get(el);
    const o = parseFloat(cs(el).opacity || '1') * opacityOf(el.parentElement);
    opacityCache.set(el, o);
    return o;
  };
  const contrastOf = (el) => {
    const s = cs(el);
    const fill = s.webkitTextFillColor || s.color;
    let fg = parseColor(fill);
    if (fg[3] === 0) return null;
    const bg = background(el);
    const op = opacityOf(el);
    fg = [fg[0], fg[1], fg[2], fg[3] * op];
    let worst = Infinity, worstBg = bg.colors[0], worstFg = fg;
    for (const b of bg.colors) {
      const f = over(fg, b);
      const rr = ratio(f, b);
      if (rr < worst) { worst = rr; worstBg = b; worstFg = f; }
    }
    const size = parseFloat(s.fontSize);
    const weight = parseInt(s.fontWeight, 10) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    return { ratio: worst, need: large ? 3 : 4.5, fg: hex(worstFg), bg: hex(worstBg), size, weight, image: bg.image, opacity: op };
  };

  // ---- overflow ----
  const docOverflow = root.scrollWidth > root.clientWidth + 1;
  const bodyOverflow = body.scrollWidth > body.clientWidth + 1;
  const main = document.getElementById('mainContent');
  const mainStyle = main ? cs(main) : null;
  const mainOverflow = main ? main.scrollWidth > main.clientWidth + 1 : false;
  const clipped = [];
  const offenders = new Set();
  const all = main ? main.querySelectorAll('*') : [];
  const limitRight = root.clientWidth + 1;
  for (const el of all) {
    if (el instanceof SVGElement && el.tagName.toLowerCase() !== 'svg') continue;
    const r = el.getBoundingClientRect();
    if (r.width <= 1 || r.height <= 1) continue;
    if (r.right <= limitRight && r.left >= -1) continue;
    if (!visible(el)) continue;
    let p = el.parentElement, contained = false;
    while (p && p !== body && p !== root) {
      if (offenders.has(p)) { contained = true; break; }
      const ps = cs(p);
      if (p !== main && /(auto|scroll|hidden|clip)/.test(ps.overflowX)) {
        const pr = p.getBoundingClientRect();
        if (pr.right <= limitRight && pr.left >= -1) { contained = true; break; }
      }
      p = p.parentElement;
    }
    if (contained) continue;
    offenders.add(el);
    if (clipped.length < 8) clipped.push({ el: desc(el), left: r1(r.left), right: r1(r.right), position: cs(el).position });
  }
  const overflow = {
    document_overflow_x: docOverflow,
    scroll_width: root.scrollWidth,
    client_width: root.clientWidth,
    html_overflow_x: cs(root).overflowX,
    body_overflow_x: cs(body).overflowX,
    body_overflow: bodyOverflow,
    body_scroll_width: body.scrollWidth,
    main_overflow: mainOverflow,
    main_overflow_x: mainStyle ? mainStyle.overflowX : null,
    main_scroll_width: main ? main.scrollWidth : null,
    main_client_width: main ? main.clientWidth : null,
    offscreen_elements: offenders.size,
    offscreen_samples: clipped,
  };

  // ---- topbar ----
  const topbar = document.querySelector('.app-topbar');
  const dock = document.querySelector('.mobile-primary-dock');
  const dockVisible = visible(dock);
  const dockRect = dockVisible ? dock.getBoundingClientRect() : null;
  const fold = dockRect && dockRect.top > 0 ? Math.min(vh, dockRect.top) : vh;
  let top = { present: !!topbar };
  if (topbar) {
    const tr = topbar.getBoundingClientRect();
    const controls = [...topbar.querySelectorAll('a, button, select, .desk-status-chip')].filter(visible);
    const out = [], overlaps = [];
    const rects = controls.map((c) => [c, c.getBoundingClientRect()]);
    for (const [c, r] of rects) {
      if (r.left < -1 || r.right > vw + 1 || r.bottom > tr.bottom + 1 || r.top < tr.top - 1) out.push(desc(c));
    }
    for (let i = 0; i < rects.length; i++) {
      for (let j = i + 1; j < rects.length; j++) {
        const a = rects[i][1], b = rects[j][1];
        const ix = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (ix > 2 && iy > 2) overlaps.push(`${desc(rects[i][0])} / ${desc(rects[j][0])}`);
      }
    }
    const rows = new Set(rects.map(([, r]) => Math.round(r.top / 12)));
    const ts = cs(topbar);
    const actions = topbar.querySelector('.app-topbar-actions');
    const menuBtn = document.getElementById('workspaceMenuBtn');
    const tabs = document.getElementById('workspaceTabs');
    top = {
      present: true,
      mobile: vw <= mobileMax,
      height: r1(tr.height),
      viewport_fraction: Math.round((tr.height / vh) * 1000) / 1000,
      position: ts.position,
      display: ts.display,
      actions_wrap: actions ? cs(actions).flexWrap : null,
      actions_overflow_x: actions ? cs(actions).overflowX : null,
      control_rows: rows.size,
      visible_controls: controls.length,
      clipped_controls: out,
      overlapping_controls: overlaps.slice(0, 6),
      theme_select_visible: visible(document.getElementById('colorThemeSelect')),
      density_select_visible: visible(document.getElementById('densitySelect')),
      tabs_visible: visible(tabs),
      menu_button_visible: visible(menuBtn),
      dock_visible: dockVisible,
      dock_height: dockRect ? r1(dockRect.height) : 0,
      dock_position: dockVisible ? cs(dock).position : null,
    };
  }

  // ---- holdings ----
  let holdings = { applicable: screen === 'research' };
  if (screen === 'research') {
    const rows = [...document.querySelectorAll('#portfolioBody tr')].filter(visible);
    const real = rows.filter((r) => !r.querySelector('td[colspan]'));
    const first = real[0] || null;
    const wrap = document.getElementById('schwabPositionsWrap');
    const fr = first ? first.getBoundingClientRect() : null;
    const wrapR = wrap && visible(wrap) ? wrap.getBoundingClientRect() : null;
    const fully = real.filter((r) => {
      const b = r.getBoundingClientRect();
      return b.top >= 0 && b.bottom <= fold && (!wrapR || b.bottom <= wrapR.bottom + 1);
    }).length;
    holdings = {
      applicable: true,
      loaded: real.length > 0,
      rows: real.length,
      fold_y: r1(fold),
      table_top: wrapR ? r1(wrapR.top) : null,
      first_row_top: fr ? r1(fr.top) : null,
      first_row_bottom: fr ? r1(fr.bottom) : null,
      first_row_label: first ? text(first.cells[0], 24) : (rows[0] ? text(rows[0], 60) : ''),
      first_row_starts_above_fold: fr ? fr.top < fold : false,
      first_row_fully_visible: fr ? fr.top >= 0 && fr.bottom <= fold : false,
      rows_fully_visible: fully,
      horizontal_scroll: wrap ? wrap.scrollWidth > wrap.clientWidth + 1 : false,
    };
  }

  // ---- provenance ----
  const provSel = '.provenance-badge, .prov-chip, [data-freshness]:not(.provenance-host):not([data-provenance-kind]), #researchSummaryFresh, #deskMarketStatus';
  const provEls = [...document.querySelectorAll(provSel)].filter((el) => !el.closest('dialog'));
  const provVisible = provEls.filter(visible);
  const provIssues = [];
  let titleOnly = 0, truncated = 0, unlabeled = 0;
  const clippedByAncestor = (el) => {
    const r = el.getBoundingClientRect();
    let p = el;
    for (let i = 0; p && p !== body && i < 4; i++, p = p.parentElement) {
      const s = cs(p);
      const clamp = s.webkitLineClamp && s.webkitLineClamp !== 'none';
      if (clamp || s.textOverflow === 'ellipsis' || /(hidden|clip)/.test(s.overflowX) || /(hidden|clip)/.test(s.overflowY)) {
        if (p === el && (p.scrollWidth > p.clientWidth + 1 || p.scrollHeight > p.clientHeight + 2)) return p;
        if (p !== el) {
          const pr = p.getBoundingClientRect();
          if (r.bottom > pr.bottom + 2 || r.right > pr.right + 2 || r.top < pr.top - 2) return p;
        }
      }
    }
    return null;
  };
  const provSamples = [];
  for (const el of provVisible) {
    const label = (el.getAttribute('aria-label') || text(el, 120)).trim();
    const title = el.getAttribute('title') || '';
    const isBadge = el.classList.contains('provenance-badge') || el.classList.contains('prov-chip');
    const focusable = el.tabIndex >= 0;
    if (!label) unlabeled++;
    if (isBadge && title && !el.getAttribute('aria-label') && !el.getAttribute('aria-describedby') && !focusable) titleOnly++;
    const clip = clippedByAncestor(el);
    if (clip) {
      truncated++;
      if (provIssues.length < 6) provIssues.push({ el: desc(el), clipped_by: desc(clip), text: label.slice(0, 60) });
    }
    if (provSamples.length < 6) provSamples.push({ el: desc(el), text: label.slice(0, 70), freshness: el.getAttribute('data-freshness') || el.parentElement?.getAttribute('data-freshness') || null });
  }
  const hiddenFreshness = [];
  for (const id of ['researchSummaryFreshHint', 'portfolioMeta', 'scanFresh', 'intelFresh', 'heroKpiSignalsFresh']) {
    const el = document.getElementById(id);
    if (!el || visible(el)) continue;
    const host = el.parentElement;
    if (host && visible(host) && text(el)) hiddenFreshness.push({ el: '#' + id, text: text(el, 60) });
  }
  const provenance = {
    visible_markers: provVisible.length,
    badges: provVisible.filter((e) => e.classList.contains('provenance-badge') || e.classList.contains('prov-chip')).length,
    unlabeled,
    title_only_details: titleOnly,
    truncated,
    hidden_in_visible_parent: hiddenFreshness,
    issues: provIssues,
    samples: provSamples,
  };

  // ---- contrast ----
  const failures = new Map();
  let sampled = 0, failed = 0, indeterminate = 0;
  const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  const candidates = [];
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (!node.nodeValue || !node.nodeValue.trim()) continue;
    const el = node.parentElement;
    if (!el || seen.has(el)) continue;
    seen.add(el);
    candidates.push(el);
  }
  for (const el of document.querySelectorAll('input:not([type=checkbox]):not([type=radio]):not([type=hidden]), select, textarea')) {
    if (!seen.has(el)) candidates.push(el);
  }
  for (const el of candidates) {
    if (sampled >= contrastLimit) break;
    if (/^(SCRIPT|STYLE|OPTION|NOSCRIPT|TITLE)$/.test(el.tagName) || el instanceof SVGElement) continue;
    if (!visible(el)) continue;
    if (el.closest(':disabled, [aria-disabled="true"], .skip-link')) continue;
    if (el.matches('input, textarea') && !el.value) continue;
    const c = contrastOf(el);
    if (!c) continue;
    sampled++;
    if (c.image) { indeterminate++; continue; }
    if (c.ratio + 0.005 < c.need) {
      failed++;
      const key = `${desc(el)}|${c.fg}|${c.bg}`;
      const prev = failures.get(key);
      if (prev) { prev.count++; continue; }
      failures.set(key, { el: desc(el), ratio: Math.round(c.ratio * 100) / 100, need: c.need, fg: c.fg, bg: c.bg, size: r1(c.size), weight: c.weight, opacity: Math.round(c.opacity * 100) / 100, text: text(el, 40), count: 1 });
    }
  }
  const failList = [...failures.values()].sort((a, b) => a.ratio - b.ratio);
  let lightSurfaces = 0;
  const lightSamples = [];
  if (theme === 'dark') {
    for (const el of document.querySelectorAll('#mainContent *, .app-topbar, .mobile-primary-dock')) {
      if (el instanceof SVGElement || el.matches('.btn.primary, .is-active, .active, [aria-selected="true"], [aria-pressed="true"]')) continue;
      const own = parseColor(cs(el).backgroundColor);
      if (own[3] < 0.5) continue;
      const r = el.getBoundingClientRect();
      if (r.width < 120 || r.height < 24 || !visible(el)) continue;
      const b = background(el).colors[0];
      if (lum(b) > 0.4) {
        lightSurfaces++;
        if (lightSamples.length < 6) lightSamples.push({ el: desc(el), bg: hex(b) });
      }
    }
  }
  const contrast = {
    sampled,
    failures: failed,
    distinct_failures: failList.length,
    indeterminate_image_backgrounds: indeterminate,
    worst: failList.slice(0, 25),
    light_surfaces_in_dark: lightSurfaces,
    light_surface_samples: lightSamples,
  };

  // ---- density ----
  const firstVisible = (sel) => [...document.querySelectorAll(sel)].find(visible) || null;
  const pad = (el) => (el ? r1(parseFloat(cs(el).paddingTop) + parseFloat(cs(el).paddingBottom)) : null);
  const card = firstVisible('#mainContent .card');
  const cell = firstVisible('#mainContent table td');
  const kpi = firstVisible('.today-summary-kpi, .research-summary-kpi, .system-summary-kpi');
  const ctx = document.getElementById('screenContextCard');
  const densitySel = document.getElementById('densitySelect');
  const themeSel = document.getElementById('colorThemeSelect');
  const dens = {
    applied: body.dataset.density || null,
    select: densitySel ? densitySel.value : null,
    matches: body.dataset.density === density && (!densitySel || densitySel.value === density),
    theme_applied: body.dataset.colorTheme || null,
    theme_matches: body.dataset.colorTheme === theme && root.dataset.colorTheme === theme && (!themeSel || themeSel.value === theme),
    body_background: hex(background(body).colors[0]),
    topbar_padding_y: pad(topbar),
    context_padding_y: ctx && visible(ctx) ? pad(ctx) : null,
    card: card ? desc(card) : null,
    card_padding_y: pad(card),
    cell_padding_y: pad(cell),
    kpi_padding_y: pad(kpi),
    cards_padding_y_total: r1([...document.querySelectorAll('#mainContent .card')].filter(visible).reduce((a, e) => a + pad(e), 0)),
    cards_margin_bottom_total: r1([...document.querySelectorAll('#mainContent .card')].filter(visible).reduce((a, e) => a + parseFloat(cs(e).marginBottom || '0'), 0)),
    cells_padding_y_avg: (() => {
      const cells = [...document.querySelectorAll('#mainContent table td, #mainContent table th')].filter(visible);
      return cells.length ? r1(cells.reduce((a, e) => a + pad(e), 0) / cells.length) : null;
    })(),
    document_height: root.scrollHeight,
  };

  // ---- charts ----
  const chartSel = '#scanDetailChartContainer, #tickerChartContainer, #decisionEraPfChart, #tradingChart, #btEquityChart, #btDrawdownChart, #cockpitSpyChart, .os-chart, .decision-pf-chart, .bt-spark, .bt-bar-list, .risk-wr-chart, [class*="sparkline"], .tv-lightweight-charts';
  const chartEls = [...document.querySelectorAll(chartSel)].filter(visible);
  const outer = chartEls.filter((el) => !chartEls.some((o) => o !== el && o.contains(el)));
  const charts = [];
  for (const el of outer.slice(0, 20)) {
    const r = el.getBoundingClientRect();
    const canvases = [...el.querySelectorAll('canvas')];
    const svgs = [...el.querySelectorAll('svg')];
    const marks = el.querySelectorAll('path, polyline, line, rect, circle, [class*="bar"], [class*="fill"], [class*="spark"], [style*="width"], [style*="height"]');
    let canvasInk = null;
    if (canvases.length) {
      canvasInk = false;
      for (const c of canvases) {
        if (!c.width || !c.height) continue;
        try {
          const t = document.createElement('canvas');
          t.width = 64; t.height = 32;
          const g = t.getContext('2d', { willReadFrequently: true });
          g.drawImage(c, 0, 0, 64, 32);
          const d = g.getImageData(0, 0, 64, 32).data;
          const colors = new Set();
          for (let i = 0; i < d.length; i += 4) colors.add((d[i] >> 3) + ',' + (d[i + 1] >> 3) + ',' + (d[i + 2] >> 3) + ',' + (d[i + 3] >> 6));
          if (colors.size > 3) { canvasInk = true; break; }
        } catch (e) { canvasInk = null; }
      }
    }
    const placeholder = /placeholder/.test(el.className) || (!canvases.length && !svgs.length && marks.length === 0);
    const parent = el.parentElement ? el.parentElement.getBoundingClientRect() : r;
    charts.push({
      el: desc(el),
      w: r1(r.width),
      h: r1(r.height),
      canvases: canvases.length,
      svgs: svgs.length,
      marks: marks.length,
      canvas_ink: canvasInk,
      state: placeholder ? 'empty_or_placeholder' : (canvasInk === false ? 'blank_canvas' : 'rendered'),
      overflows_parent: r.right > parent.right + 2 || r.right > vw + 1,
      labelled: !!(el.getAttribute('aria-label') || el.querySelector('[aria-label], [role="img"]')),
      note: placeholder ? text(el, 60) : '',
    });
  }
  const chart = {
    library_loaded: typeof window.LightweightCharts !== 'undefined',
    visible: outer.length,
    rendered: charts.filter((c) => c.state === 'rendered').length,
    empty: charts.filter((c) => c.state === 'empty_or_placeholder').length,
    blank: charts.filter((c) => c.state === 'blank_canvas').length,
    items: charts,
  };

  // ---- navigation ----
  const tabs = [...document.querySelectorAll('#workspaceTabs .screen-switch-btn[data-screen-mode]')];
  const dockTabs = [...document.querySelectorAll('[data-mobile-screen]')];
  const selected = tabs.filter((t) => t.getAttribute('aria-selected') === 'true').map((t) => t.dataset.screenMode);
  const dockActive = dockTabs.filter((t) => t.getAttribute('aria-current') === 'page').map((t) => t.dataset.mobileScreen);
  const activeTab = tabs.find((t) => t.dataset.screenMode === screen);
  const targetId = activeTab ? activeTab.getAttribute('aria-controls') : null;
  const target = targetId ? document.getElementById(targetId) : null;
  const urlScreen = new URL(location.href).searchParams.get('screen');
  const eyebrows = [...document.querySelectorAll('[data-mode-eyebrow]')].filter(visible).map((e) => e.dataset.modeEyebrow);
  const tabOrder = tabs.map((t) => t.dataset.screenMode);
  const dockOrder = dockTabs.map((t) => t.dataset.mobileScreen);
  const labelMismatch = [];
  for (const s of screens) {
    const t = tabs.find((x) => x.dataset.screenMode === s);
    const d = dockTabs.find((x) => x.dataset.mobileScreen === s);
    const tl = t ? (t.querySelector('.tab-label')?.textContent || '').trim() : '';
    const dl = d ? d.textContent.trim() : '';
    if (tl !== labels[s] || (d && dl !== tl)) labelMismatch.push(s);
  }
  const navProblems = [];
  if (!body.classList.contains(`ui-screen-${screen}`)) navProblems.push('body_class');
  if (selected.length !== 1 || selected[0] !== screen) navProblems.push('tab_selection');
  if (dockTabs.length && (dockActive.length !== 1 || dockActive[0] !== screen)) navProblems.push('dock_selection');
  if (urlScreen !== screen) navProblems.push('url');
  if (!target) navProblems.push('missing_aria_controls_target');
  else if (!visible(target)) navProblems.push('aria_controls_target_hidden');
  if (eyebrows.length && (eyebrows.length !== 1 || eyebrows[0] !== screen)) navProblems.push('eyebrow');
  if (tabOrder.join() !== screens.join()) navProblems.push('tab_order');
  if (dockTabs.length && dockOrder.join() !== tabOrder.join()) navProblems.push('dock_order');
  if (labelMismatch.length) navProblems.push('labels');
  const reachable = top.tabs_visible || top.menu_button_visible || dockVisible;
  if (!reachable) navProblems.push('nav_unreachable');
  const nav = {
    consistent: navProblems.length === 0,
    problems: navProblems,
    selected_tab: selected,
    dock_active: dockActive,
    url_screen: urlScreen,
    aria_controls: targetId,
    eyebrow: eyebrows,
    title: (document.getElementById('screenContextTitle')?.textContent || '').trim(),
    reachable_via: [top.tabs_visible && 'tabs', top.menu_button_visible && 'menu', dockVisible && 'dock'].filter(Boolean),
  };

  // ---- states ----
  const states = measureStates();
  function measureStates() {
    const count = (sel, attr) => {
      const out = {};
      for (const el of document.querySelectorAll(sel)) {
        if (!visible(el)) continue;
        const v = el.getAttribute(attr) || '';
        out[v] = (out[v] || 0) + 1;
      }
      return out;
    };
    const asyncStates = count('[data-async-state]', 'data-async-state');
    const dataStates = count('[data-state]', 'data-state');
    const freshness = count('[data-freshness]', 'data-freshness');
    const loadingEls = [...document.querySelectorAll('[data-async-state="loading"], [data-state="loading"], .async-state--loading, [aria-busy="true"], .skeleton, [class*="skeleton"]')].filter(visible);
    const staleEls = [...document.querySelectorAll('.stale-data-warning, [data-freshness="stale"], [data-async-state="stale"], [data-state="stale"]')].filter(visible);
    const staleWarnings = [...document.querySelectorAll('.stale-data-warning')].filter(visible);
    const loadingText = [];
    for (const el of document.querySelectorAll('#mainContent [data-freshness], #mainContent [data-state], #mainContent [aria-live]')) {
      if (loadingText.length >= 6) break;
      if (!visible(el)) continue;
      const t = text(el, 70);
      if (/^(loading|checking|waiting|awaiting|computing)\b/i.test(t) || /\bis loading\b/i.test(t)) loadingText.push({ el: desc(el), text: t });
    }
    const warnSamples = staleWarnings.slice(0, 4).map((w) => {
      const c = contrastOf(w);
      return { el: desc(w), text: text(w, 90), role: w.getAttribute('role'), contrast: c ? Math.round(c.ratio * 100) / 100 : null, clipped: !!clippedByAncestor(w) };
    });
    const staleText = [...document.querySelectorAll('#mainContent .operator-alert__detail, #mainContent [data-state="partial"]')]
      .filter((el) => visible(el) && /\bstale\b/i.test(text(el, 600)) && !el.querySelector('.stale-data-warning, .operator-alert__detail'))
      .slice(0, 4).map((el) => ({ el: desc(el), text: text(el, 90) }));
    const hiddenStale = [...document.querySelectorAll('[data-freshness="stale"]')]
      .filter((el) => !visible(el) && cs(el).display !== 'contents' && !el.closest('details:not([open])') && visible(el.closest('.card, section, article')))
      .map((el) => ({ el: desc(el), text: text(el, 60) }));
    const staleNoText = [...document.querySelectorAll('[data-freshness="stale"]')].filter(visible).filter((el) => !/stale|older|outdated/i.test(text(el, 400))).map(desc).slice(0, 6);
    return {
      async_states: asyncStates,
      data_states: dataStates,
      freshness,
      loading_count: loadingEls.length,
      loading_samples: loadingEls.slice(0, 5).map(desc),
      loading_text: loadingText,
      stale_count: staleEls.length,
      stale_warnings: staleWarnings.length,
      stale_warning_samples: warnSamples,
      stale_without_text: staleNoText,
      stale_text_notices: staleText,
      hidden_stale_markers: hiddenStale,
      error_count: (asyncStates.error || 0) + (dataStates.error || 0),
    };
  }

  // ---- scan triage invariant ----
  let triage = null;
  if (screen === 'operations') {
    triage = [...document.querySelectorAll('#scanSection .scan-candidates-table--triage')].map((t) => {
      const ths = t.querySelectorAll('thead tr:first-child th');
      const last = ths[ths.length - 1];
      const tr = t.getBoundingClientRect();
      const head = t.tHead;
      const stacked = !!head && cs(head).display === 'none';
      const measured = last && visible(t) && !stacked;
      return {
        columns: ths.length,
        visible: visible(t),
        stacked,
        table_layout: cs(t).tableLayout,
        actions_width: measured ? r1(last.getBoundingClientRect().width) : null,
        actions_right_gap: measured ? r1(tr.right - last.getBoundingClientRect().right) : null,
      };
    });
  }

  return {
    viewport: { width: vw, height: vh },
    overflow,
    holdings,
    topbar: top,
    provenance,
    contrast,
    density: dens,
    charts: chart,
    navigation: nav,
    states,
    scan_triage: triage,
    open_dialogs: [...document.querySelectorAll('dialog[open]')].map((d) => d.id || 'dialog'),
  };
}
"""


def _opts(screen: str, theme: str, density: str, contrast_limit: int) -> dict[str, Any]:
    return {
        "screen": screen,
        "theme": theme,
        "density": density,
        "screens": list(SCREENS),
        "labels": SCREEN_LABELS,
        "mobileMax": MOBILE_MAX_WIDTH,
        "contrastLimit": contrast_limit,
    }


async def new_context(browser: Any, auth: tuple[str, str, str], guard: NetworkGuard, width: int) -> Any:
    secret, cookie_name, token = auth
    storage = [
        {"name": "tradingbot.api_key", "value": secret},
        {"name": "tradingbot.ui.color_theme", "value": "light"},
        {"name": "tradingbot.ui.density", "value": "comfortable"},
        {"name": "tradingbot.ui.feature_guide_seen", "value": "1"},
        {"name": "tradingbot.scan.auto_run_at", "value": str(int(time.time() * 1000))},
    ]
    storage += [{"name": f"tradingbot.ui.screen_seen.{s}", "value": "1"} for s in SCREENS]
    context = await browser.new_context(
        ignore_https_errors=True,
        viewport={"width": width, "height": VIEWPORTS.get(width, 900)},
        device_scale_factor=1,
        reduced_motion="reduce",
        service_workers="block",
        color_scheme="light",
        storage_state={
            "cookies": [
                {
                    "name": cookie_name,
                    "value": token,
                    "domain": "127.0.0.1",
                    "path": "/",
                    "expires": time.time() + 3600,
                    "httpOnly": True,
                    "secure": True,
                    "sameSite": "Strict",
                }
            ],
            "origins": [{"origin": ORIGIN, "localStorage": storage}],
        },
    )
    await context.route("**/*", guard.handle)
    return context


async def open_dashboard(page: Any, screen: str) -> None:
    await page.goto(f"{BASE_URL}?screen={screen}", wait_until="domcontentloaded", timeout=60000)
    await page.wait_for_function(
        "() => document.getElementById('colorThemeSelect')?.value === (localStorage.getItem('tradingbot.ui.color_theme'))",
        timeout=60000,
    )
    await page.evaluate("() => document.fonts ? document.fonts.ready.then(() => true) : true")


async def apply_combo(page: Any, screen: str, theme: str, density: str) -> None:
    res = await page.evaluate(SWITCH_JS, [screen, theme, density])
    if not res.get("ok") or not res.get("themeOk") or not res.get("densityOk"):
        raise RuntimeError(f"Could not apply combination {screen}/{theme}/{density}: {res}")
    await page.wait_for_timeout(260)
    await page.evaluate(
        "() => { window.scrollTo(0, 0); return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))); }"
    )


def split_errors(errors: list[dict[str, str]]) -> dict[str, Any]:
    real = [e for e in errors if e["kind"] != "blocked_by_automation"]
    return {
        "count": len(real),
        "items": real[:10],
        "blocked_by_automation": len(errors) - len(real),
    }


async def run_matrix(browser: Any, auth: tuple[str, str, str], args: argparse.Namespace) -> dict[str, Any]:
    guard = NetworkGuard(allow_cdn=not args.block_cdn)
    widths = args.widths
    context = await new_context(browser, auth, guard, 1440 if 1440 in widths else widths[0])
    page = await context.new_page()
    mon = PageMonitor(page, guard)
    await open_dashboard(page, "operations")

    session = await page.evaluate(
        "() => fetch('/api/auth/session').then((r) => r.json()).then((b) => !!(b.data && b.data.authenticated))"
    )
    if not session:
        raise RuntimeError("Operator session cookie was not accepted by the dashboard.")
    health = await page.evaluate("() => fetch('/api/health').then((r) => r.json()).then((b) => b.data || b)")

    warmup: dict[str, Any] = {}
    for screen in args.screens:
        await apply_combo(page, screen, "light", "comfortable")
        settled = await mon.settle(args.warmup_timeout)
        warmup[screen] = {"settled": settled, "console": split_errors(mon.drain())}
        LOG.info("warmup %s settled=%s", screen, settled)

    shot_dir = Path(args.screenshot_dir)
    wanted = set() if args.no_screenshots else set(DEFAULT_SCREENSHOTS)
    shots: list[str] = []
    rows: list[dict[str, Any]] = []
    for width in widths:
        await page.set_viewport_size({"width": width, "height": VIEWPORTS.get(width, 900)})
        await page.wait_for_timeout(300)
        for theme in args.themes:
            for density in args.densities:
                for screen in args.screens:
                    await apply_combo(page, screen, theme, density)
                    await mon.settle(args.settle_timeout, quiet=0.2)
                    await page.evaluate("() => window.scrollTo(0, 0)")
                    data = await page.evaluate(MEASURE_JS, _opts(screen, theme, density, args.contrast_limit))
                    row = {
                        "width": width,
                        "height": VIEWPORTS.get(width, 900),
                        "theme": theme,
                        "density_mode": density,
                        "screen": screen,
                    }
                    row.update(data)
                    row["console"] = split_errors(mon.drain())
                    rows.append(row)
                    if (width, theme, density, screen) in wanted:
                        shot_dir.mkdir(parents=True, exist_ok=True)
                        path = shot_dir / f"{args.screenshot_prefix}{screen}_{width}_{theme}_{density}.png"
                        await page.screenshot(path=str(path), full_page=False)
                        shots.append(_rel(path))
        LOG.info("measured width %s (%s rows)", width, len(rows))

    # Persistence check: a reload should keep the stored compact density and dark theme.
    await apply_combo(page, args.screens[0], "dark", "compact")
    await page.reload(wait_until="domcontentloaded", timeout=60000)
    await page.wait_for_function("() => document.getElementById('densitySelect')?.value === 'compact'", timeout=60000)
    await page.wait_for_timeout(1500)
    persistence = await page.evaluate(
        "() => ({ density: document.body.dataset.density, theme: document.body.dataset.colorTheme,"
        " density_select: document.getElementById('densitySelect').value })"
    )
    persistence["ok"] = persistence["density"] == "compact" and persistence["theme"] == "dark"
    persistence["console"] = split_errors(mon.drain())

    result = {
        "runtime": {
            k: health.get(k)
            for k in ("revision", "tree", "uncommitted", "status")
            if isinstance(health, dict) and k in health
        },
        "authenticated": True,
        "warmup": warmup,
        "rows": rows,
        "screenshots": shots,
        "preference_persistence": persistence,
        "network": {
            "blocked_non_get": dict(guard.blocked),
            "external": dict(guard.external),
            "http_failures": dict(mon.http_failures),
            "dialogs_dismissed": mon.dialogs,
        },
    }
    await context.close()
    return result


async def run_state_probe(browser: Any, auth: tuple[str, str, str], args: argparse.Namespace) -> dict[str, Any]:
    """Exercise loading and stale-data rendering with browser-side interception only."""
    out: dict[str, Any] = {"loading": [], "stale": []}
    probe_widths = [w for w in (1440, 390) if w in args.widths] or [args.widths[0]]
    for width in probe_widths:
        for screen in args.screens:
            guard = NetworkGuard(allow_cdn=not args.block_cdn)
            guard.hold = asyncio.Event()
            context = await new_context(browser, auth, guard, width)
            page = await context.new_page()
            mon = PageMonitor(page, guard)
            try:
                await open_dashboard(page, screen)
                await page.wait_for_timeout(1200)
                held = await page.evaluate(MEASURE_JS, _opts(screen, "light", "comfortable", 200))
                guard.hold.set()
                settled = await mon.settle(args.warmup_timeout)
                after = await page.evaluate(MEASURE_JS, _opts(screen, "light", "comfortable", 200))
                out["loading"].append(
                    {
                        "width": width,
                        "screen": screen,
                        "while_held": held["states"],
                        "held_overflow_x": held["overflow"]["document_overflow_x"],
                        "settled": settled,
                        "after_release": after["states"],
                        "console": split_errors(mon.drain()),
                    }
                )
            except Exception as exc:  # noqa: BLE001
                out["loading"].append({"width": width, "screen": screen, "error": type(exc).__name__})
            finally:
                guard.hold.set()
                await context.close()

        guard = NetworkGuard(allow_cdn=not args.block_cdn)
        guard.stale_rewrite = True
        context = await new_context(browser, auth, guard, width)
        page = await context.new_page()
        mon = PageMonitor(page, guard)
        try:
            await open_dashboard(page, args.screens[0])
            for screen in args.screens:
                await apply_combo(page, screen, "light", "comfortable")
                await mon.settle(args.warmup_timeout)
                for theme in ("light", "dark"):
                    await apply_combo(page, screen, theme, "comfortable")
                    data = await page.evaluate(MEASURE_JS, _opts(screen, theme, "comfortable", 200))
                    out["stale"].append(
                        {
                            "width": width,
                            "screen": screen,
                            "theme": theme,
                            "states": data["states"],
                            "provenance_truncated": data["provenance"]["truncated"],
                            "overflow_x": data["overflow"]["document_overflow_x"],
                        }
                    )
            out.setdefault("stale_meta", []).append(
                {"width": width, "rewritten_responses": guard.rewritten, "console": split_errors(mon.drain())}
            )
        except Exception as exc:  # noqa: BLE001
            out["stale"].append({"width": width, "error": type(exc).__name__})
        finally:
            await context.close()
    return out


def probe_for_row(probe: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    """Attach the nearest exercised loading/stale probe result for this screen."""

    def nearest(items: list[dict[str, Any]], **match: str) -> dict[str, Any] | None:
        hits = [i for i in items if "error" not in i and all(i.get(k) == v for k, v in match.items())]
        return min(hits, key=lambda i: abs(i["width"] - row["width"]), default=None)

    load = nearest(probe["loading"], screen=row["screen"])
    stale = nearest(probe["stale"], screen=row["screen"], theme=row["theme"])
    out: dict[str, Any] = {}
    if load:
        held = load["while_held"]
        out["loading_probe_width"] = load["width"]
        out["loading_indicated"] = bool(held["loading_count"] or held["loading_text"])
        out["loading_cleared"] = load["after_release"]["loading_count"] == 0
    if stale:
        st = stale["states"]
        out["stale_probe_width"] = stale["width"]
        out["stale_indicated"] = st["stale_count"] > 0
        out["stale_warnings"] = st["stale_warnings"]
        ratios = [w["contrast"] for w in st["stale_warning_samples"] if w["contrast"] is not None]
        out["stale_warning_min_contrast"] = min(ratios) if ratios else None
    return out


CHART_DISCLOSURES = (
    ("research", "#cockpitMergedPanel", None),
    ("backtest", "#backtestLiveMonitorWrap", None),
    ("diagnostics", "#decisionDashboardCard", "decide"),
)

OPEN_DISCLOSURE_JS = """
([sel, lane]) => {
  if (lane) document.querySelector(`.system-lane-nav__btn[data-system-lane="${lane}"]`)?.click();
  const el = document.querySelector(sel);
  if (!el) return false;
  for (let d = el.closest('details'); d; d = d.parentElement?.closest('details')) d.open = true;
  el.scrollIntoView({ block: 'center' });
  return true;
}
"""


async def run_chart_probe(browser: Any, auth: tuple[str, str, str], args: argparse.Namespace) -> list[dict[str, Any]]:
    """Open read-only disclosures that host charts and measure them."""
    out: list[dict[str, Any]] = []
    for width in [w for w in (1440, 390) if w in args.widths] or [args.widths[0]]:
        guard = NetworkGuard(allow_cdn=not args.block_cdn)
        context = await new_context(browser, auth, guard, width)
        page = await context.new_page()
        mon = PageMonitor(page, guard)
        try:
            await open_dashboard(page, "operations")
            for screen, sel, lane in CHART_DISCLOSURES:
                if screen not in args.screens:
                    continue
                await apply_combo(page, screen, "dark", "comfortable")
                await mon.settle(args.warmup_timeout)
                found = await page.evaluate(OPEN_DISCLOSURE_JS, [sel, lane])
                await page.wait_for_timeout(800)
                await mon.settle(args.warmup_timeout)
                await page.evaluate(OPEN_DISCLOSURE_JS, [sel, None])
                await page.wait_for_timeout(800)
                data = await page.evaluate(MEASURE_JS, _opts(screen, "dark", "comfortable", 1))
                out.append(
                    {
                        "width": width,
                        "screen": screen,
                        "disclosure": sel,
                        "found": found,
                        "charts": data["charts"],
                        "console": split_errors(mon.drain()),
                    }
                )
        except Exception as exc:  # noqa: BLE001
            out.append({"width": width, "error": type(exc).__name__})
        finally:
            await context.close()
    return out


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def count(pred: Any) -> int:
        return sum(1 for r in rows if pred(r))

    def key(r: dict[str, Any]) -> str:
        return f"{r['width']}/{r['theme']}/{r['density_mode']}/{r['screen']}"

    dark = [r for r in rows if r["theme"] == "dark"]
    contrast_agg: dict[str, dict[str, Any]] = {}
    for r in dark:
        for f in r["contrast"]["worst"]:
            k = f"{f['el']}|{f['fg']}|{f['bg']}"
            agg = contrast_agg.setdefault(k, {**f, "combos": 0, "screens": set()})
            agg["combos"] += 1
            agg["screens"].add(r["screen"])
    top_contrast = sorted(contrast_agg.values(), key=lambda a: (a["ratio"], -a["combos"]))
    for a in top_contrast:
        a["screens"] = sorted(a["screens"])

    by_combo = {(r["width"], r["theme"], r["density_mode"], r["screen"]): r for r in rows}
    density_pairs = []
    for (w, t, d, s), r in by_combo.items():
        if d != "comfortable" or (w, t, "compact", s) not in by_combo:
            continue
        c = by_combo[(w, t, "compact", s)]
        a, b = r["density"], c["density"]
        reduced = [
            m
            for m in (
                "topbar_padding_y",
                "context_padding_y",
                "cards_padding_y_total",
                "cells_padding_y_avg",
                "kpi_padding_y",
                "document_height",
            )
            if a[m] is not None and b[m] is not None and b[m] < a[m] - 0.5
        ]
        density_pairs.append(
            {
                "combo": f"{w}/{t}/{s}",
                "reduced": reduced,
                "height_delta": b["document_height"] - a["document_height"],
                "cards_padding_delta": round(b["cards_padding_y_total"] - a["cards_padding_y_total"], 1),
            }
        )

    research = [r for r in rows if r["holdings"].get("applicable")]
    console_msgs: Counter[str] = Counter()
    for r in rows:
        for e in r["console"]["items"]:
            console_msgs[f"{e['kind']}: {e['text'][:160]}"] += 1

    nav_problems: Counter[str] = Counter()
    for r in rows:
        nav_problems.update(r["navigation"]["problems"])

    topbar_by_width: dict[str, Any] = {}
    grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        grouped[r["width"]].append(r)
    for w, rs in grouped.items():
        tb = [r["topbar"] for r in rs]
        topbar_by_width[str(w)] = {
            "max_height": max(t.get("height", 0) for t in tb),
            "max_viewport_fraction": max(t.get("viewport_fraction", 0) for t in tb),
            "position": sorted({str(t.get("position")) for t in tb}),
            "dock_visible": all(t.get("dock_visible") for t in tb),
            "tabs_visible": all(t.get("tabs_visible") for t in tb),
            "menu_button_visible": any(t.get("menu_button_visible") for t in tb),
            "theme_select_visible": all(t.get("theme_select_visible") for t in tb),
            "density_select_visible": all(t.get("density_select_visible") for t in tb),
            "clipped_controls": sorted({c for t in tb for c in t.get("clipped_controls", [])}),
            "overlapping_controls": sorted({c for t in tb for c in t.get("overlapping_controls", [])}),
        }

    offscreen: Counter[str] = Counter()
    for r in rows:
        for o in r["overflow"]["offscreen_samples"]:
            offscreen[f"{r['screen']} {o['el']}"] += 1

    prov_issues: Counter[str] = Counter()
    for r in rows:
        for i in r["provenance"]["issues"]:
            prov_issues[f"{r['screen']} {i['el']} clipped_by {i['clipped_by']}"] += 1
        for h in r["provenance"]["hidden_in_visible_parent"]:
            prov_issues[f"{r['screen']} {r['density_mode']} hidden {h['el']}"] += 1

    charts: dict[str, Counter[str]] = defaultdict(Counter)
    for r in rows:
        for c in r["charts"]["items"]:
            charts[f"{r['screen']} {c['el']}"][c["state"]] += 1

    return {
        "combinations": len(rows),
        "viewport_mismatch": [key(r) for r in rows if r["viewport"]["width"] != r["width"]],
        "document_overflow": [key(r) for r in rows if r["overflow"]["document_overflow_x"]],
        "body_overflow": count(lambda r: r["overflow"]["body_overflow"]),
        "main_overflow": count(lambda r: r["overflow"]["main_overflow"]),
        "combos_with_offscreen_elements": count(lambda r: r["overflow"]["offscreen_elements"] > 0),
        "offscreen_elements": dict(offscreen.most_common(20)),
        "holdings": {
            "measured": len(research),
            "loaded": sum(1 for r in research if r["holdings"]["loaded"]),
            "first_row_fully_visible": sum(1 for r in research if r["holdings"]["first_row_fully_visible"]),
            "first_row_starts_above_fold": sum(1 for r in research if r["holdings"]["first_row_starts_above_fold"]),
            "below_fold": [
                {"combo": key(r), "first_row_top": r["holdings"]["first_row_top"], "fold_y": r["holdings"]["fold_y"]}
                for r in research
                if not r["holdings"]["first_row_fully_visible"]
            ],
        },
        "topbar_by_width": topbar_by_width,
        "provenance": {
            "combos_without_markers": [key(r) for r in rows if r["provenance"]["visible_markers"] == 0],
            "combos_with_truncation": count(lambda r: r["provenance"]["truncated"] > 0),
            "combos_with_title_only_details": count(lambda r: r["provenance"]["title_only_details"] > 0),
            "combos_with_unlabeled": count(lambda r: r["provenance"]["unlabeled"] > 0),
            "issues": dict(prov_issues.most_common(25)),
        },
        "dark_contrast": {
            "combos": len(dark),
            "combos_with_failures": sum(1 for r in dark if r["contrast"]["failures"]),
            "max_failures_in_combo": max((r["contrast"]["failures"] for r in dark), default=0),
            "light_surfaces_in_dark": max((r["contrast"]["light_surfaces_in_dark"] for r in dark), default=0),
            "distinct": len(top_contrast),
            "worst": top_contrast[:40],
        },
        "light_contrast_max_failures": max(
            (r["contrast"]["failures"] for r in rows if r["theme"] == "light"), default=0
        ),
        "density": {
            "attribute_mismatch": [key(r) for r in rows if not r["density"]["matches"]],
            "theme_mismatch": [key(r) for r in rows if not r["density"]["theme_matches"]],
            "pairs": len(density_pairs),
            "pairs_without_reduction": [p["combo"] for p in density_pairs if not p["reduced"]],
            "pairs_compact_taller": [p for p in density_pairs if p["height_delta"] > 0],
        },
        "charts": {
            "library_loaded": all(r["charts"]["library_loaded"] for r in rows) if rows else False,
            "blank_canvas_combos": [key(r) for r in rows if r["charts"]["blank"]],
            "overflowing": sorted(
                {f"{r['screen']} {c['el']}" for r in rows for c in r["charts"]["items"] if c["overflows_parent"]}
            ),
            "by_chart": {k: dict(v) for k, v in charts.items()},
        },
        "navigation": {
            "inconsistent": count(lambda r: not r["navigation"]["consistent"]),
            "problems": dict(nav_problems),
        },
        "states": {
            "combos_still_loading": [key(r) for r in rows if r["states"]["loading_count"]],
            "combos_with_stale": count(lambda r: r["states"]["stale_count"] > 0),
            "combos_with_errors": count(lambda r: r["states"]["error_count"] > 0),
        },
        "console": {
            "combos_with_errors": count(lambda r: r["console"]["count"] > 0),
            "messages": dict(console_msgs.most_common(20)),
        },
        "scan_triage_columns": sorted({t["columns"] for r in rows for t in (r.get("scan_triage") or [])}),
        "open_dialogs": sorted({d for r in rows for d in r["open_dialogs"]}),
    }


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(SKILL_DIR).as_posix()
    except ValueError:
        return str(path)


async def launch(pw: Any, channel: str) -> tuple[Any, str]:
    candidates = [channel] if channel != "auto" else ["chrome", "msedge", "chromium"]
    last: Exception | None = None
    for cand in candidates:
        try:
            kwargs: dict[str, Any] = {"headless": True}
            if cand != "chromium":
                kwargs["channel"] = cand
            return await pw.chromium.launch(**kwargs), cand
        except Exception as exc:  # noqa: BLE001
            last = exc
    raise RuntimeError(f"No Chromium-based browser could be launched: {last}")


async def amain(args: argparse.Namespace) -> int:
    from playwright.async_api import async_playwright

    auth = load_operator_secret()
    redact = Redactor([auth[0], auth[2]])
    started = time.monotonic()
    async with async_playwright() as pw:
        browser, channel = await launch(pw, args.channel)
        try:
            version = browser.version
            result = await run_matrix(browser, auth, args)
            probe = None if args.skip_state_probe else await run_state_probe(browser, auth, args)
            chart_probe = None if args.skip_state_probe else await run_chart_probe(browser, auth, args)
        finally:
            await browser.close()

    rows = result.pop("rows")
    if probe:
        for row in rows:
            row["states"]["probe"] = probe_for_row(probe, row)
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "dashboard": BASE_URL,
        "browser": {"channel": channel, "version": version},
        "duration_sec": round(time.monotonic() - started, 1),
        "method": {
            "viewports": {str(w): VIEWPORTS.get(w, 900) for w in args.widths},
            "themes": args.themes,
            "densities": args.densities,
            "screens": args.screens,
            "session": "One authenticated page; each screen warmed once, then viewport/theme/density/screen switched in place.",
            "network": "All non-GET requests aborted. Foreign origins aborted except GET static font/chart CDN assets.",
            "overflow": "documentElement.scrollWidth > clientWidth + 1; html/body use overflow-x: clip, so offscreen elements are also counted.",
            "contrast": "WCAG 2.x AA on visible text elements (4.5 normal, 3.0 large); disabled controls excluded; gradient stops worst-cased.",
            "state_probe": "Separate contexts: private API GETs held to observe loading; GET JSON provenance rewritten stale in-browser only.",
        },
        **result,
        "summary": summarize(rows),
        "state_probe": probe,
        "chart_probe": chart_probe,
        "rows": rows,
    }
    payload = redact(payload)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, out)
    s = payload["summary"]
    LOG.info(
        "wrote %s: %s combos, overflow=%s, dark contrast combos=%s, nav inconsistent=%s, console combos=%s",
        _rel(out),
        s["combinations"],
        len(s["document_overflow"]),
        s["dark_contrast"]["combos_with_failures"],
        s["navigation"]["inconsistent"],
        s["console"]["combos_with_errors"],
    )
    return 0


def _csv(allowed: tuple[str, ...]) -> Any:
    def parse(raw: str) -> list[str]:
        vals = [v.strip() for v in raw.split(",") if v.strip()]
        bad = [v for v in vals if v not in allowed]
        if bad or not vals:
            raise argparse.ArgumentTypeError(f"expected values from {', '.join(allowed)}")
        return vals

    return parse


def _widths(raw: str) -> list[int]:
    vals = [int(v) for v in raw.split(",") if v.strip()]
    if not vals or any(v < 320 or v > 7680 for v in vals):
        raise argparse.ArgumentTypeError("widths must be between 320 and 7680")
    return vals


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--output", default=str(DEFAULT_OUT))
    p.add_argument("--screenshot-dir", default=str(DEFAULT_SHOTS))
    p.add_argument("--screenshot-prefix", default="latest_")
    p.add_argument("--no-screenshots", action="store_true")
    p.add_argument("--widths", type=_widths, default=list(VIEWPORTS))
    p.add_argument("--themes", type=_csv(THEMES), default=list(THEMES))
    p.add_argument("--densities", type=_csv(DENSITIES), default=list(DENSITIES))
    p.add_argument("--screens", type=_csv(SCREENS), default=list(SCREENS))
    p.add_argument("--channel", default="auto", choices=("auto", "chrome", "msedge", "chromium"))
    p.add_argument("--warmup-timeout", type=float, default=25.0)
    p.add_argument("--settle-timeout", type=float, default=2.0)
    p.add_argument("--contrast-limit", type=int, default=2500)
    p.add_argument("--skip-state-probe", action="store_true")
    p.add_argument("--block-cdn", action="store_true", help="Also block the font and chart CDN GETs.")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    return asyncio.run(amain(parse_args(argv)))


if __name__ == "__main__":
    raise SystemExit(main())
